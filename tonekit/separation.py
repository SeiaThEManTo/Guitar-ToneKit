# -*- coding: utf-8 -*-
"""AI 吉他分轨（Demucs）。

工程约定：
- 输入统一为 44.1kHz 立体声 float32（Demucs 模型采样率），不截断整首曲子；
- apply_model 内部按 overlap 分段处理长音频，覆盖完整时长；
- 6 轨模型 htdemucs_6s 输出 drums/bass/other/vocals/guitar/piano；
- 显卡不可用时自动回退 CPU（较慢但可跑）。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

from .features import load_audio, TARGET_SR
from .media import extract_audio, is_video

PROJECT_ROOT = Path(__file__).resolve().parent.parent
# 一键下载脚本会把权重放到 models/hub/checkpoints/，
# 存在时优先离线加载，无需联网（见 scripts/download_models.py）。
LOCAL_TORCH_HOME = PROJECT_ROOT / "models"

MODELS = {
    "htdemucs_6s": "六轨（含吉他/钢琴），默认推荐",
    "htdemucs": "四轨（吉他混在 other 中），速度快",
    "htdemucs_ft": "四轨微调版，质量略高但更慢",
}


def enable_local_model_dir() -> bool:
    """若项目内置了 models/hub/checkpoints/*.th，则让 torch.hub 优先使用它。

    返回是否启用了本地模型目录。必须在 ``import demucs`` 之前调用。
    用户显式设置 TORCH_HOME 时尊重其选择（setdefault）。
    """
    ckpt_dir = LOCAL_TORCH_HOME / "hub" / "checkpoints"
    if ckpt_dir.exists() and any(ckpt_dir.glob("*.th")):
        os.environ.setdefault("TORCH_HOME", str(LOCAL_TORCH_HOME))
        return True
    return False


def detect_device() -> str:
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


def separate_guitar(
    input_path: str | Path,
    out_dir: str | Path,
    model_name: str = "htdemucs_6s",
    device: str | None = None,
    save_all_stems: bool = False,
) -> dict[str, Any]:
    """分离吉他轨并保存 WAV，返回输出文件与运行信息。"""
    enable_local_model_dir()
    import torch
    from demucs.pretrained import get_model
    from demucs.apply import apply_model

    input_path = Path(input_path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 视频（MP4/MOV/MKV...）先自动提取音轨为 WAV
    extracted_audio = None
    audio_path = input_path
    if is_video(input_path):
        extracted_audio = out_dir / f"{input_path.stem}.extracted.wav"
        extract_audio(input_path, extracted_audio, sample_rate=TARGET_SR)
        audio_path = extracted_audio

    data, sr = load_audio(audio_path, target_sr=TARGET_SR)
    if sr != TARGET_SR:
        # load_audio 已重采样，这里只是防御性检查
        raise RuntimeError(f"采样率异常: {sr}")

    device = device or detect_device()
    model = get_model(model_name)
    model.to(device)
    model.eval()

    wav = torch.from_numpy(np.ascontiguousarray(data.T)).float().unsqueeze(0).to(device)

    with torch.no_grad():
        # split=True 时长音频自动分段，overlap 保证分段边界连续
        sources = apply_model(
            model,
            wav,
            device=device,
            shifts=1,
            split=True,
            overlap=0.25,
            progress=False,
        )[0]

    sources = sources.detach().cpu().numpy()  # (stems, 2, n)
    if "guitar" not in model.sources:
        raise RuntimeError(
            f"模型 {model_name} 不包含 guitar 轨，可选: {model.sources}；请使用 htdemucs_6s。"
        )

    guitar_idx = model.sources.index("guitar")
    guitar = sources[guitar_idx].T  # (n, 2)
    guitar_path = out_dir / f"{input_path.stem}.guitar.wav"
    sf.write(str(guitar_path), guitar, TARGET_SR, subtype="PCM_16")

    saved = {"guitar": str(guitar_path)}
    if save_all_stems:
        for i, name in enumerate(model.sources):
            if name == "guitar":
                continue
            p = out_dir / f"{input_path.stem}.{name}.wav"
            sf.write(str(p), sources[i].T, TARGET_SR, subtype="PCM_16")
            saved[name] = str(p)

    return {
        "input": str(input_path),
        "extracted_audio": str(extracted_audio) if extracted_audio else None,
        "model": model_name,
        "device": device,
        "duration_s": round(data.shape[0] / sr, 2),
        "sources": model.sources,
        "outputs": saved,
        "guitar_path": str(guitar_path),
    }
