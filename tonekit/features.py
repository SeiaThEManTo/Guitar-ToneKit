# -*- coding: utf-8 -*-
"""吉他轨音色特征提取。

设计原则（来自音频推理链路的经验教训）：
1. 格式统一层只做「采样率统一 + 声道统一 + float32 + 幅度归一化」，
   不做任何按时长截断，保证分析覆盖整首曲子；
2. 所有指标同时输出原始值(raw)与 0~1 归一化分数(scores)，
   推荐引擎只消费归一化分数，UI 展示原始值与解读；
3. 启发式指标都会给出 evidence 文字，说明「软件听到了什么」，
   而不是给出无法解释的黑盒结论。

注意：这些是「音色倾向」估计，不是效果器型号识别。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import librosa
import soundfile as sf

TARGET_SR = 44100
HOP = 512


def load_audio(path: str | Path, target_sr: int = TARGET_SR) -> tuple[np.ndarray, int]:
    """读取音频为 (samples, channels) float32、统一到 target_sr 的立体声。

    输入可以是 wav/flac/ogg/mp3（取决于 soundfile/libsndfile 支持）。
    单声道会复制为双声道；不截断、不裁剪。
    """
    data, sr = sf.read(str(path), always_2d=True, dtype="float32")
    if sr != target_sr:
        # resample 期望 (channels, samples)
        data = librosa.resample(data.T, orig_sr=sr, target_sr=target_sr).T
        data = np.ascontiguousarray(data, dtype="float32")
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1).astype("float32")
    return data, target_sr


def _to_mono(data: np.ndarray) -> np.ndarray:
    return data.mean(axis=1).astype("float32")


def _band_energy(y: np.ndarray, sr: int, lo: float, hi: float) -> float:
    stft = np.abs(librosa.stft(y, n_fft=4096, hop_length=HOP))
    freqs = librosa.fft_frequencies(sr=sr, n_fft=4096)
    mask = (freqs >= lo) & (freqs < hi)
    return float(stft[mask].sum())


def _detect_delay_ms(y: np.ndarray, sr: int) -> tuple[float | None, float]:
    """用起音包络自相关寻找 90~600ms 的重复周期（延迟回声或节奏）。

    返回 (延迟毫秒, 置信度 0~1)。置信度低时调用方应采用风格默认值。
    """
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=HOP)
    onset_env = onset_env - onset_env.mean()
    if np.max(np.abs(onset_env)) < 1e-6:
        return None, 0.0
    ac = np.correlate(onset_env, onset_env, mode="full")[len(onset_env) - 1:]
    ac /= ac[0] + 1e-9
    frame_ms = HOP / sr * 1000.0
    min_lag = int(90 / frame_ms)
    max_lag = int(600 / frame_ms)
    if max_lag >= len(ac):
        max_lag = len(ac) - 1
    if min_lag >= max_lag:
        return None, 0.0
    seg = ac[min_lag:max_lag]
    peak_idx = int(np.argmax(seg))
    strength = float(seg[peak_idx])
    # 自相关峰需要明显高于平均水平才算可信
    mean_level = float(np.mean(seg))
    confidence = float(np.clip((strength - mean_level) / max(strength, 1e-6), 0, 1))
    return (min_lag + peak_idx) * frame_ms, confidence


def _estimate_rt60(y: np.ndarray, sr: int) -> float | None:
    """从结尾衰减段拟合混响时间 RT60（秒）。失败返回 None。"""
    if len(y) < sr * 2:
        return None
    tail = y[-int(sr * 2):]
    rms = librosa.feature.rms(y=tail, frame_length=2048, hop_length=512)[0]
    rms = rms + 1e-8
    # 找尾部能量开始衰减的区间：从第一个低于峰值 6dB 的帧之后
    peak = rms.max()
    start = int(np.argmax(rms < peak * 0.5))
    if start >= len(rms) - 4:
        return None
    env = rms[start:]
    if env[0] <= env[-1] * 2:
        return None  # 没有明显衰减（可能是持续音）
    t = np.arange(len(env)) * 512 / sr
    slope, _ = np.polyfit(t, np.log(env), 1)
    if slope >= -0.05:  # 衰减太慢或不衰减，不可靠
        return None
    rt60 = -6.9078 / slope
    return float(np.clip(rt60, 0.1, 4.0))


def _hum_ratio(y: np.ndarray, sr: int) -> tuple[float, float]:
    """检测 50Hz（中国/欧标）与 60Hz（美标）市电哼声能量占比。"""
    total = _band_energy(y, sr, 40, 100)
    e50 = _band_energy(y, sr, 48, 52)
    e60 = _band_energy(y, sr, 58, 62)
    denom = total + 1e-9
    return e50 / denom, e60 / denom


def extract_features(audio: str | Path | np.ndarray, sr: int | None = None) -> dict[str, Any]:
    """提取吉他轨音色特征。audio 可以是文件路径或已解码数组。"""
    if isinstance(audio, (str, Path)):
        data, sr = load_audio(audio)
    else:
        if sr is None:
            raise ValueError("传入数组时必须同时提供 sr")
        data = audio
    y = _to_mono(data)
    duration = len(y) / sr

    # ---- 基础电平 ----
    peak = float(np.max(np.abs(y))) + 1e-9
    rms = float(np.sqrt(np.mean(y ** 2))) + 1e-9
    crest = peak / rms  # 峰值因子，越小越被压缩

    frame_length = 2048
    rms_env = librosa.feature.rms(y=y, frame_length=frame_length, hop_length=HOP)[0] + 1e-9
    p95 = float(np.percentile(rms_env, 95))
    p10 = float(np.percentile(rms_env, 10))
    dynamic_db = float(20 * np.log10((p95 / p10) + 1e-9))
    noise_floor_db = float(20 * np.log10(p10))

    # ---- 频谱 ----
    centroid = float(np.mean(librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=HOP)))
    rolloff = float(np.mean(librosa.feature.spectral_rolloff(y=y, sr=sr, hop_length=HOP, roll_percent=0.85)))
    hf = _band_energy(y, sr, 6000, sr / 2 - 100)
    total_e = _band_energy(y, sr, 60, sr / 2 - 100) + 1e-9
    hf_ratio = hf / total_e
    low_ratio = _band_energy(y, sr, 60, 250) / total_e
    grit_ratio = _band_energy(y, sr, 2000, 8000) / total_e

    # ---- 失真代理指标 ----
    clip_ratio = float(np.mean(np.abs(y) > 0.95))
    # 失真会显著增加 2-8kHz 谐波能量与削波；二者加权
    distortion_score = float(np.clip(grit_ratio * 1.6 + clip_ratio * 4.0, 0, 1))

    # ---- 压缩代理：峰值因子 + 动态范围 ----
    crest_score = float(np.clip((14.0 - crest) / 9.0, 0, 1))
    dyn_score = float(np.clip((24.0 - dynamic_db) / 14.0, 0, 1))
    compression_score = float(np.clip(0.6 * crest_score + 0.4 * dyn_score, 0, 1))

    # ---- 明亮度 ----
    brightness_score = float(np.clip((centroid - 1000) / 4000.0, 0, 1))

    # ---- 延迟 / 混响 ----
    delay_ms, delay_conf = _detect_delay_ms(y, sr)
    rt60 = _estimate_rt60(y, sr)
    reverb_score = float(np.clip((rt60 - 0.2) / 2.2, 0, 1)) if rt60 else 0.0

    # ---- 市电哼声 ----
    hum50, hum60 = _hum_ratio(y, sr)
    hum = max(hum50, hum60)

    # ---- 速度（供延迟按拍点同步参考）----
    try:
        tempo = float(librosa.beat.tempo(y=y, sr=sr, hop_length=HOP)[0])
    except Exception:
        tempo = 0.0

    scores = {
        "brightness": round(brightness_score, 3),
        "distortion": round(distortion_score, 3),
        "compression": round(compression_score, 3),
        "reverb": round(reverb_score, 3),
        "noise": round(float(np.clip(hum * 4.0, 0, 1)), 3),
        "low_end": round(float(np.clip(low_ratio * 2.0, 0, 1)), 3),
    }

    evidence: list[str] = []
    evidence.append(
        f"频谱质心 {centroid:.0f} Hz（明亮度 {scores['brightness']:.0%}），"
        f"高频能量占比 {hf_ratio:.1%}。"
    )
    evidence.append(
        f"峰值因子 {crest:.1f}（约 {20*np.log10(crest):.1f} dB），"
        f"动态范围约 {dynamic_db:.1f} dB，压缩倾向 {scores['compression']:.0%}。"
    )
    if clip_ratio > 0.001:
        evidence.append(f"检测到 {clip_ratio:.2%} 样本接近满幅削波，存在明显失真/削波。")
    else:
        evidence.append("未见明显数字削波，失真主要来自箱头/效果器染色。")
    if delay_ms is not None and delay_conf > 0.25:
        evidence.append(f"起音重复周期约 {delay_ms:.0f} ms（可信度 {delay_conf:.0%}），可能是延迟回声或节奏周期。")
    else:
        evidence.append("未检测到高可信度的延迟回声，将采用风格默认延迟时间。")
    if rt60:
        evidence.append(f"尾音衰减估计 RT60 ≈ {rt60:.2f} s，混响倾向 {scores['reverb']:.0%}。")
    if hum > 0.02:
        evidence.append(f"检测到 {50 if hum50 >= hum60 else 60}Hz 附近市电哼声，高增益链建议加噪声门。")

    return {
        "duration_s": round(duration, 2),
        "sr": sr,
        "scores": scores,
        "raw": {
            "centroid_hz": round(centroid, 1),
            "rolloff_hz": round(rolloff, 1),
            "hf_ratio": round(hf_ratio, 4),
            "grit_ratio": round(grit_ratio, 4),
            "clip_ratio": round(clip_ratio, 5),
            "crest_factor": round(crest, 2),
            "dynamic_range_db": round(dynamic_db, 2),
            "noise_floor_db": round(noise_floor_db, 1),
            "delay_ms": round(delay_ms, 1) if delay_ms else None,
            "delay_confidence": round(delay_conf, 3),
            "reverb_rt60_s": round(rt60, 2) if rt60 else None,
            "hum_ratio_50hz": round(hum50, 4),
            "hum_ratio_60hz": round(hum60, 4),
            "tempo_bpm": round(tempo, 1),
        },
        "evidence": evidence,
    }
