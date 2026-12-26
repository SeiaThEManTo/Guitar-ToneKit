# -*- coding: utf-8 -*-
"""把推荐结果渲染成真实音频：pedalboard 效果链 + 可选 IR 箱体。

设计要点：
- 渲染顺序严格使用 chain_order 已排好的 steps，不依赖模板书写顺序；
- 不同 pedalboard 版本参数名不同（如 Distortion 的 drive_db），
  用「签名解析 + 自适应过滤」保证跨版本可运行；
- 箱头模拟优先使用 irs/<amp_id>.wav 脉冲响应（用户自备，注意版权），
  没有 IR 时用增益+滤波做算法近似，并在报告中明确标注；
- pedalboard 未内置的效果（wah/tremolo 等）会被跳过并提示，不假装处理过。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
import pedalboard

from .features import load_audio, TARGET_SR

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IR_DIRS = [PROJECT_ROOT / "irs", Path(__file__).resolve().parent / "data" / "irs"]

# 各插件构造参数白名单（按 pedalboard 0.9.x 实测签名）
SUPPORTED_PARAMS: dict[str, set[str]] = {
    "Compressor": {"threshold_db", "ratio", "attack_ms", "release_ms"},
    "NoiseGate": {"threshold_db", "ratio", "attack_ms", "release_ms"},
    "Distortion": {"drive_db"},
    "Gain": {"gain_db"},
    "Chorus": {"rate_hz", "depth", "centre_delay_ms", "feedback", "mix"},
    "Phaser": {"rate_hz", "depth", "centre_frequency_hz", "feedback", "mix"},
    "Delay": {"delay_seconds", "feedback", "mix"},
    "Reverb": {"room_size", "damping", "wet_level", "dry_level", "width"},
    "Limiter": {"threshold_db", "release_ms"},
    "LowShelfFilter": {"cutoff_frequency_hz", "gain_db", "q"},
    "HighShelfFilter": {"cutoff_frequency_hz", "gain_db", "q"},
    "PeakFilter": {"cutoff_frequency_hz", "gain_db", "q"},
    "Convolution": {"impulse_response_filename", "mix"},
}


def _parse_supported_names(exc_text: str) -> set[str]:
    """从 TypeError 的重载签名文本中解析第一个构造函数的参数名。"""
    match = re.search(r"supported:\s*(.*?)(?:Invoked with:|$)", exc_text, re.S)
    block = match.group(1) if match else exc_text
    first_line = block.splitlines()[0] if block else ""
    return set(re.findall(r"([A-Za-z_][A-Za-z0-9_]*)\s*:", first_line))


def _safe_init(class_name: str, params: dict[str, Any]):
    """按当前 pedalboard 版本构造插件；不支持的参数自动过滤。

    返回 (plugin | None, warning | None)。
    """
    cls = getattr(pedalboard, class_name, None)
    if cls is None:
        return None, f"pedalboard 未提供 {class_name}"

    allowed = SUPPORTED_PARAMS.get(class_name)
    kwargs = dict(params)
    if allowed is not None:
        kwargs = {k: v for k, v in kwargs.items() if k in allowed}

    try:
        return cls(**kwargs), None
    except TypeError as exc:
        parsed = _parse_supported_names(str(exc))
        if parsed:
            filtered = {k: v for k, v in kwargs.items() if k in parsed}
            dropped = set(kwargs) - set(filtered)
            try:
                inst = cls(**filtered)
                warn = f"{class_name} 忽略了不支持的参数: {sorted(dropped)}" if dropped else None
                return inst, warn
            except TypeError:
                pass
        try:
            return cls(), f"{class_name} 已用默认参数创建（参数不兼容）"
        except Exception as exc2:
            return None, f"{class_name} 创建失败: {exc2}"


def _find_ir(amp_id: str | None) -> Path | None:
    if not amp_id:
        return None
    for d in IR_DIRS:
        for ext in (".wav", ".WAV"):
            p = d / f"{amp_id}{ext}"
            if p.exists():
                return p
    return None


def _drive_to_db(drive: float, lo: float = 4.0, span: float = 34.0) -> float:
    """把 0~1 的归一化 drive 映射为 pedalboard 的 drive_db（非线性 tanh 增益）。"""
    return float(np.clip(lo + drive * span, 0, 60))


def _build_eq(p: dict[str, Any]):
    plugins = []
    # 设备适配会把设备不开放的频率键投影掉，这里用标准频率兜底，
    # 保证只保留 dB 参数时渲染器仍能生成三段滤波。
    if "low_db" in p:
        inst, _ = _safe_init("LowShelfFilter", {
            "cutoff_frequency_hz": p.get("low_hz", 120), "gain_db": p["low_db"],
        })
        if inst:
            plugins.append(inst)
    if "mid_db" in p:
        inst, _ = _safe_init("PeakFilter", {
            "cutoff_frequency_hz": p.get("mid_hz", 800), "gain_db": p["mid_db"],
        })
        if inst:
            plugins.append(inst)
    if "high_db" in p:
        inst, _ = _safe_init("HighShelfFilter", {
            "cutoff_frequency_hz": p.get("high_hz", 3800), "gain_db": p["high_db"],
        })
        if inst:
            plugins.append(inst)
    return plugins


def _build_plugin(step: dict[str, Any]):
    """返回 (插件列表, 提示或None)。"""
    effect = step["effect"]
    p = dict(step.get("params", {}))

    if effect == "eq":
        return _build_eq(p), None

    if effect == "delay":
        if "delay_ms" in p:
            p["delay_seconds"] = p.pop("delay_ms") / 1000.0
        inst, err = _safe_init("Delay", p)
        return ([inst] if inst else []), err

    if effect == "boost":
        inst, err = _safe_init("Gain", {"gain_db": p.get("gain_db", 0)})
        return ([inst] if inst else []), err

    if effect == "compressor":
        plugins = []
        inst, err = _safe_init("Compressor", p)
        if inst:
            plugins.append(inst)
        if p.get("makeup_db"):
            gain, _ = _safe_init("Gain", {"gain_db": p["makeup_db"]})
            if gain:
                plugins.append(gain)
        return plugins, err

    if effect in ("overdrive", "distortion", "fuzz"):
        # pedalboard 没有独立 Overdrive/Fuzz：统一用 tanh 失真近似，
        # 通过 drive_db 区分过载（低驱动）/失真（高驱动）/法兹（更高驱动）
        drive = float(p.get("drive", 0.5))
        if effect == "overdrive":
            drive_db = _drive_to_db(drive, lo=3.0, span=20.0)
            note = "pedalboard 无独立过载算法，用低驱动失真近似；tone/level 旋钮需在设备或 DAW 中调整。"
        elif effect == "fuzz":
            drive_db = _drive_to_db(drive, lo=10.0, span=32.0)
            note = "pedalboard 无独立法兹算法，用高驱动失真近似；建议在 DAW 中替换为 Fuzz 插件。"
        else:
            drive_db = _drive_to_db(drive, lo=6.0, span=36.0)
            note = None
        inst, err = _safe_init("Distortion", {"drive_db": drive_db})
        if inst:
            return [inst], err or note
        return [], err

    if effect == "flanger":
        # 用合唱+极短中心延迟近似镶边
        inst, err = _safe_init("Chorus", {
            "rate_hz": p.get("rate_hz", 0.8),
            "depth": p.get("depth", 0.5),
            "mix": p.get("mix", 0.4),
            "centre_delay_ms": 1.5,
        })
        return ([inst] if inst else []), (err or "pedalboard 无镶边算法，已用短延迟合唱近似。")

    class_map = {
        "noise_gate": "NoiseGate",
        "chorus": "Chorus",
        "phaser": "Phaser",
        "reverb": "Reverb",
        "limiter": "Limiter",
    }
    if effect == "reverb":
        # 保持干声为 1.0，湿声由 wet_level 控制
        p.setdefault("dry_level", 1.0)
    cls_name = class_map.get(effect)
    if not cls_name:
        return [], f"{effect} 无本地渲染实现（可能需要外部插件或真实设备）"
    inst, err = _safe_init(cls_name, p)
    return ([inst] if inst else []), err


def _build_amp(step: dict[str, Any], amp_info: dict | None):
    """箱头前级阶段：增益等级 + 音色滤波近似（箱体由独立的 cabinet 环节处理）。"""
    amp_id = step.get("amp_id")
    plugins = []
    gain_class = (amp_info or {}).get("gain_class", "crunch")
    needs_gain = 0.3 if gain_class == "clean" else (0.55 if gain_class == "crunch" else 0.8)
    drive_db = _drive_to_db(0.12 + needs_gain * 0.55, lo=2.0, span=30.0)
    dist, err = _safe_init("Distortion", {"drive_db": drive_db})
    if dist is not None:
        plugins.append(dist)
    bright = (amp_info or {}).get("brightness", 0.6)
    high_db = (bright - 0.6) * 10
    low_db = (0.55 - bright) * 6
    for filt, params in (
        ("LowShelfFilter", {"cutoff_frequency_hz": 180, "gain_db": low_db}),
        ("HighShelfFilter", {"cutoff_frequency_hz": 4500, "gain_db": high_db}),
    ):
        inst, _ = _safe_init(filt, params)
        if inst is not None:
            plugins.append(inst)
    notes = ["箱头前级为算法近似（增益+音色滤波）；箱体染色见 CAB 环节。"]
    return plugins, notes


def _write_synthetic_cab_ir(path: Path, sr: int = TARGET_SR,
                            seconds: float = 0.07, seed: int = 7) -> Path:
    """生成一个简化的 4x12 吉他箱体脉冲响应（衰减噪声+早期反射+低通）。"""
    rng = np.random.default_rng(seed)
    n = int(sr * seconds)
    t = np.arange(n) / sr
    ir = rng.standard_normal(n).astype("float64") * np.exp(-t * 52.0)
    # 简单滑动平均模拟喇叭高频衰减
    k = 7
    ir = np.convolve(ir, np.ones(k) / k, mode="same")
    # 早期反射（房间/麦克风）
    for delay_ms, gain in ((9, 0.55), (17, 0.35), (27, 0.22), (41, 0.15)):
        d = int(sr * delay_ms / 1000.0)
        if d < n:
            ir[d] += gain
    # 80-160Hz 低频隆起（箱体共振）
    ir += 0.12 * np.sin(2 * np.pi * 110 * t) * np.exp(-t * 40.0)
    ir /= np.max(np.abs(ir)) + 1e-9
    sf.write(str(path), ir.astype("float32"), sr, subtype="PCM_16")
    return path


def _build_cabinet(step: dict[str, Any], workdir: Path):
    """箱体/麦克风：优先真实 IR 卷积；没有 IR 时用合成箱体脉冲响应卷积。"""
    amp_id = step.get("amp_id")
    plugins: list[Any] = []
    notes: list[str] = []

    ir = _find_ir(amp_id)
    if ir is not None:
        inst, err = _safe_init("Convolution", {"impulse_response_filename": str(ir)})
        if inst is not None:
            plugins.append(inst)
            notes.append(f"CAB 已加载真实箱体 IR：{ir.name}")
            return plugins, notes
        notes.append(f"IR 加载失败，改用合成箱体：{err}")

    workdir.mkdir(parents=True, exist_ok=True)
    synth_path = workdir / "_synthetic_cab_ir.wav"
    try:
        _write_synthetic_cab_ir(synth_path)
        inst, err = _safe_init("Convolution", {"impulse_response_filename": str(synth_path)})
        if inst is not None:
            plugins.append(inst)
            notes.append(
                "CAB 未找到匹配 IR，已用内置合成 4x12 箱体脉冲响应近似；"
                f"把 {amp_id or 'amp'}.wav 放入 irs/ 目录即可替换为真实箱体+麦克风采样。"
            )
            return plugins, notes
        notes.append(f"合成箱体卷积创建失败：{err}")
    except Exception as exc:  # noqa: BLE001
        notes.append(f"合成箱体生成失败，已跳过箱体环节：{exc}")
    return plugins, notes


def render_chain(
    input_audio: str | Path,
    output_path: str | Path,
    recommendation: dict[str, Any],
    sr: int = TARGET_SR,
) -> dict[str, Any]:
    """按推荐结果渲染处理后的音频，返回渲染报告。"""
    data, sr = load_audio(input_audio, target_sr=sr)
    output_path = Path(output_path)

    plugins: list[Any] = []
    applied: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    notes: list[str] = []

    amp_info = recommendation.get("amp")

    for step in recommendation["steps"]:
        effect = step["effect"]
        if effect == "amp_sim":
            amps, amp_notes = _build_amp(step, amp_info)
            plugins.extend(amps)
            notes.extend(amp_notes)
            applied.append({"effect": effect, "name": step["name"], "detail": "箱头前级阶段"})
            continue
        if effect == "cabinet":
            cabs, cab_notes = _build_cabinet(step, output_path.parent)
            plugins.extend(cabs)
            notes.extend(cab_notes)
            applied.append({"effect": effect, "name": step["name"], "detail": "箱体/IR 阶段"})
            continue
        built, err = _build_plugin(step)
        if built:
            plugins.extend(built)
            applied.append({"effect": effect, "name": step["name"], "params": step.get("params", {})})
            if err:
                notes.append(err)
        else:
            skipped.append({"effect": effect, "name": step["name"], "reason": err or "不支持"})

    board = pedalboard.Pedalboard(plugins)
    processed = board(data.T.astype("float32"), sr)  # pedalboard 输入 (channels, samples)
    processed = np.asarray(processed, dtype="float32").T  # 回到 (samples, channels)

    peak = float(np.max(np.abs(processed))) if processed.size else 0.0
    if peak > 1.0:
        processed = processed / peak * 0.98
        notes.append("输出峰值超过 0dBFS，已做安全归一化。")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_path), processed, sr, subtype="PCM_16")

    return {
        "output": str(output_path),
        "sample_rate": sr,
        "duration_s": round(processed.shape[0] / sr, 2),
        "applied": applied,
        "skipped": skipped,
        "notes": notes,
        "peak_before_normalize": round(peak, 3),
    }
