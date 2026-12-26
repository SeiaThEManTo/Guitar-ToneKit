# -*- coding: utf-8 -*-
"""Guitar Pro 式「乐谱 → 吉他干声音源」模块。

两条音源路径（采样优先，合成兜底，与常见 GP RSE 思路一致）：
1. 采样：把你自己吉他的单音干声放进 samples/ 目录，文件名用 MIDI 音符号
   （如 45.wav = A2，64.wav = E4）或音名（A2.wav）；播放时按目标音高自动变调。
2. 合成：没有采样时，用 Karplus-Strong 物理建模（延迟反馈弦振动）实时合成电吉他，
   无需任何外部音源。

输出的干声 WAV 再交给 chain.render_chain 套上推荐效果链，即得到
「乐谱音符 → 你的/合成吉他 → 目标效果器」的调制音色对照。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
import mido
from scipy.signal import lfilter

from .features import load_audio, TARGET_SR

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIRS = [PROJECT_ROOT / "samples", Path(__file__).resolve().parent / "data" / "samples"]

_NOTE_BASE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_SHARP = {"#": 1, "b": -1}


def midi_to_freq(note: int) -> float:
    return 440.0 * (2.0 ** ((note - 69) / 12.0))


def note_name_to_midi(name: str) -> int | None:
    """解析 'A2' / 'E#4' / 'Bb3' 这类音名。"""
    m = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d+)", name.strip())
    if not m:
        return None
    letter, accidental, octave = m.group(1).upper(), m.group(2), int(m.group(3))
    semitone = _NOTE_BASE[letter] + _SHARP.get(accidental, 0)
    return 12 * (octave + 1) + semitone


def midi_from_filename(path: Path) -> int | None:
    stem = path.stem.strip()
    if re.fullmatch(r"\d{1,3}", stem):
        note = int(stem)
        return note if 0 <= note <= 127 else None
    return note_name_to_midi(stem)


def scan_samples() -> dict[int, Path]:
    """扫描采样目录，返回 {MIDI 音符号: 文件路径}（每个音高取第一个匹配）。"""
    found: dict[int, Path] = {}
    for d in SAMPLE_DIRS:
        if not d.exists():
            continue
        for f in sorted(d.glob("*")):
            if f.suffix.lower() not in (".wav", ".flac", ".ogg", ".mp3", ".m4a"):
                continue
            note = midi_from_filename(f)
            if note is not None and note not in found:
                found[note] = f
    return found


def _ks_note(freq: float, dur_s: float, velocity: float, sr: int,
             rng: np.random.Generator) -> np.ndarray:
    """Karplus-Strong 拨弦合成（用 lfilter 实现延迟反馈，速度快）。"""
    n_delay = max(2, int(round(sr / freq)))
    total = int((dur_s + 0.25) * sr)
    exc = rng.standard_normal(total).astype("float64")
    # 拨弦激励：极短起音噪声
    attack = max(2, int(0.004 * sr))
    exc[:attack] *= np.linspace(0.0, 1.0, attack)
    # y[n] = x[n] + 0.5*y[n-N] + 0.5*y[n-N-1]
    a = np.zeros(n_delay + 2)
    a[0] = 1.0
    a[n_delay] = -0.5
    a[n_delay + 1] = -0.5
    y = lfilter([1.0], a, exc)
    # 包络：短促拨弦衰减更快，长音保留延音
    t = np.arange(len(y)) / sr
    decay = 2.2 + 7.0 / max(dur_s, 0.25)
    y *= np.exp(-t * decay)
    y *= max(0.15, velocity / 127.0)
    fade = min(int(0.012 * sr), len(y))
    if fade > 1:
        y[-fade:] *= np.linspace(1.0, 0.0, fade)
    return y.astype("float32")


def _sample_note(path: Path, root_note: int, target_note: int, dur_s: float,
                 velocity: float, sr: int) -> np.ndarray:
    """加载采样并按音高比变调（重采样），截取到音符时长。"""
    data, fs = load_audio(path, target_sr=sr)
    mono = data.mean(axis=1)
    ratio = midi_to_freq(target_note) / midi_to_freq(root_note)
    if abs(ratio - 1.0) > 0.001:
        # 改变播放速率实现变调：ratio>1 音高升高、时长变短
        import librosa
        mono = librosa.resample(mono, orig_sr=sr, target_sr=float(sr * ratio))
    n = int((dur_s + 0.12) * sr)
    if len(mono) > n:
        mono = mono[:n]
    # 起音/释放包络，避免截断爆音
    fade_in = min(int(0.005 * sr), len(mono))
    fade_out = min(int(0.02 * sr), len(mono))
    if fade_in > 1:
        mono[:fade_in] *= np.linspace(0, 1, fade_in)
    if fade_out > 1:
        mono[-fade_out:] *= np.linspace(1, 0, fade_out)
    mono *= max(0.2, velocity / 127.0)
    return mono.astype("float32")


def _parse_midi(midi_path: str | Path) -> list[dict[str, Any]]:
    """合并所有轨道，返回音符事件 [{start, note, velocity, duration}]（秒）。"""
    mid = mido.MidiFile(midi_path)
    tpb = mid.ticks_per_beat
    tempo = 500000.0
    now = 0.0
    active: dict[int, tuple[float, int]] = {}
    notes: list[dict[str, Any]] = []

    for msg in mido.merge_tracks(mid.tracks):
        if tpb:
            now += mido.tick2second(msg.time, tpb, tempo)
        else:
            now += msg.time  # 非常规 MIDI 的兜底
        if msg.type == "set_tempo":
            tempo = msg.tempo
        elif msg.type == "note_on" and msg.velocity > 0:
            active[msg.note] = (now, msg.velocity)
        elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
            start, vel = active.pop(msg.note, (None, 0))
            if start is not None:
                notes.append({
                    "start": start,
                    "note": msg.note,
                    "velocity": vel,
                    "duration": max(0.08, now - start),
                })
    return notes


def render_midi_to_wav(midi_path: str | Path, output_wav: str | Path,
                       sr: int = TARGET_SR) -> dict[str, Any]:
    """把 MIDI 渲染成吉他干声 WAV（单声道复制为立体声）。

    返回统计信息：音符数、使用采样数、合成音符数、时长。
    """
    notes = _parse_midi(midi_path)
    if not notes:
        raise ValueError("MIDI 中没有找到音符（note_on），请确认是吉他旋律/和弦 MIDI。")

    samples = scan_samples()
    rng = np.random.default_rng(20261226)
    total_s = max(n["start"] + n["duration"] for n in notes) + 0.3
    mix = np.zeros(int(total_s * sr), dtype="float64")

    n_sampled = 0
    n_synth = 0
    for ev in notes:
        note = ev["note"]
        # 选最近的采样音高
        sample_path = None
        root_note = None
        if samples:
            nearest = min(samples.keys(), key=lambda k: abs(k - note))
            if abs(nearest - note) <= 12:  # 超过一个八度的变调失真太大，走合成
                sample_path = samples[nearest]
                root_note = nearest
        if sample_path is not None:
            y = _sample_note(sample_path, root_note, note, ev["duration"],
                              ev["velocity"], sr)
            n_sampled += 1
        else:
            y = _ks_note(midi_to_freq(note), ev["duration"], ev["velocity"], sr, rng)
            n_synth += 1
        start = int(ev["start"] * sr)
        end = min(len(mix), start + len(y))
        if end > start:
            mix[start:end] += y[: end - start]

    peak = float(np.max(np.abs(mix))) if mix.size else 0.0
    if peak > 0:
        mix = mix / peak * 0.85
    stereo = np.repeat(mix[:, None], 2, axis=1).astype("float32")

    output_wav = Path(output_wav)
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(output_wav), stereo, sr, subtype="PCM_16")

    return {
        "notes": len(notes),
        "sampled": n_sampled,
        "synthesized": n_synth,
        "samples_available": len(samples),
        "duration_s": round(len(mix) / sr, 2),
        "output": str(output_wav),
    }
