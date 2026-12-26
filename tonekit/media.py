# -*- coding: utf-8 -*-
"""视频/容器文件的音频提取（MP4/MOV/MKV/AVI/WebM/FLV/TS 等）。

ffmpeg 探测顺序：
1. 系统 PATH 中的 ffmpeg；
2. imageio-ffmpeg 包自带的 ffmpeg.exe（pip install imageio-ffmpeg）；
3. 项目 tools/ffmpeg/ 目录（允许用户自行放置便携版）。

提取目标统一为 44.1kHz 立体声 PCM WAV，与 Demucs 输入契约一致。
"""

from __future__ import annotations

import glob
import shutil
import subprocess
from pathlib import Path

VIDEO_EXTENSIONS = {
    ".mp4", ".m4v", ".mov", ".mkv", ".avi", ".webm", ".flv",
    ".ts", ".wmv", ".mpg", ".mpeg", ".3gp", ".rmvb",
}

AUDIO_EXTENSIONS = {
    ".wav", ".mp3", ".flac", ".ogg", ".m4a", ".aac", ".wma", ".aiff", ".opus",
}


def is_video(path: str | Path) -> bool:
    return Path(path).suffix.lower() in VIDEO_EXTENSIONS


def find_ffmpeg() -> str:
    """返回可用的 ffmpeg 可执行文件路径，找不到时抛出带指引的异常。"""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg

    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception:
        pass

    # 项目内便携目录：tools/ffmpeg/**/bin/ffmpeg.exe（不用通配符直接拼路径）
    project_root = Path(__file__).resolve().parent.parent
    candidates = glob.glob(str(project_root / "tools" / "ffmpeg" / "**" / "ffmpeg.exe"), recursive=True)
    if candidates:
        return candidates[0]

    raise RuntimeError(
        "未找到 ffmpeg：视频提取需要它。请执行 "
        "`pip install imageio-ffmpeg`（会自动携带 ffmpeg.exe），"
        "或将便携版 ffmpeg 放到项目 tools/ffmpeg/ 目录。"
    )


def extract_audio(
    input_path: str | Path,
    output_wav: str | Path,
    sample_rate: int = 44100,
) -> Path:
    """从视频中提取音频为指定采样率的立体声 WAV。

    成功返回 output_wav；输入本身是音频时直接返回原路径（不重复转码）。
    """
    input_path = Path(input_path)
    output_wav = Path(output_wav)

    if not is_video(input_path):
        if input_path.suffix.lower() in AUDIO_EXTENSIONS:
            return input_path
        # 未知扩展名也尝试直接交给后续音频解码
        return input_path

    ffmpeg = find_ffmpeg()
    output_wav.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(input_path),
        "-vn",                       # 丢弃视频流
        "-ac", "2",                  # 立体声
        "-ar", str(sample_rate),     # Demucs 要求 44.1kHz
        "-c:a", "pcm_s16le",
        str(output_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0 or not output_wav.exists() or output_wav.stat().st_size == 0:
        detail = (proc.stderr or "").strip()
        raise RuntimeError(
            f"视频音频提取失败：{input_path.name}\n"
            f"常见原因：文件损坏、没有音轨、或编码不受支持。\n{detail[-800:]}"
        )
    return output_wav
