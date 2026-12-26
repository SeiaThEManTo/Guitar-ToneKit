# ToneKit · AI Guitar Stem Separation & Effects-Chain Builder

**Language / 言語：** [中文](README.md) · English (current) · [日本語](README.ja.md)

> Upload a song, let AI isolate the guitar stem, analyze its timbre, and get an
> effects chain with **signal-flow ordering guidance** and concrete settings for
> your **guitar brand/model and pickup configuration**, rendered for instant A/B
> listening.
>
> **Runs fully locally — your audio is never uploaded.**

ToneKit is for musicians learning transcription and tone matching. It does **not**
claim to "100% recreate the original tone": real records are shaped by recording,
amps, cabinets, mics, mastering and playing technique, and reliably identifying the
exact pedal models from a mix remains an open problem. ToneKit instead:

**separate stems → measure the real guitar timbre features → reverse-fit the knobs
on your multi-effects unit → constrain by your device's capabilities → A/B listen →
fine-tune with feedback**, explaining at every step what was heard, why a setting was
chosen, and why the chain is ordered that way. Genre templates are optional
references, not the default answer.

## Features

- **AI guitar separation** — Demucs `htdemucs_6s` six-stem model produces a standalone
  guitar track (optionally all stems). NVIDIA GPU acceleration with automatic CPU fallback.
- **Video input** — MP4/MOV/MKV/AVI/WebM/FLV/TS are accepted; ffmpeg (bundled via
  `imageio-ffmpeg`) extracts a 44.1 kHz stereo track automatically.
- **Guitar database** — 41 brands and 136+ models, including **Fender / Squier / Gibson /
  Epiphone / ESP / LTD / PRS / Strandberg / Ibanez / Jackson / Charvel / Schecter /
  Music Man / Suhr / Mayones / Ormsby / Aristides**; each model carries pickup layout
  and classic amp pairing.
- **Pickup layouts** — `SSS / HSS / SSH / HSH / HH / SS / SH / HS / P90`, with explicit
  neck/middle/bridge positions to avoid vendor naming ambiguity; coil type and P90 /
  Filter'Tron characteristics feed the recommendation.
- **Chain-order guidance (beginner core)** — standard signal flow:
  `tuner → wah → compressor → boost → fuzz/OD/distortion → gate → EQ → amp/cab →
  modulation → delay → reverb`, each with a plain-language reason and common exceptions,
  so beginners never arrange pedals at random.
- **🎯 Reverse-fitting from the original timbre (default mode)** — extracts brightness,
  distortion/clipping, compression dynamics, delay periodicity, reverb tail and mains
  hum, then maps each feature to a stage and parameter (distortion → drive, dynamics →
  ratio/threshold, autocorrelation → delay time, RT60 → reverb size/wet, spectral
  tilt → 3-band EQ). Produces a "timbre profile", evidence table and coverage score.
  Genre matching (14 templates) is optional.
- **Feedback loop** — in the web UI, "darker/brighter, more/less distortion, more/less
  delay/reverb" buttons retune and re-render instantly without re-separating.
- **Honest limits** — chorus/phaser/wah cannot be reliably identified from a mixed stem;
  ToneKit never guesses and marks them "manual". Separated stems still contain the
  original amp/cabinet and space tails, so DI tracks on your own gear are recommended
  for final verification.
- **Device-aware adaptation** — profiles for **VING Flybro FB-100**, **JOYO JAM BUDDY /
  JAM BUDDY II**, Zoom G1Xon/G1 Four, Boss GT-1/ME-80/GX-100, NUX MG-101/MG-300,
  Valeton GP-100, Mooer GE150/GE200, Line 6 POD Go/HX Stomp and more. Handles three
  real constraints: **block-count limits** (keep core blocks, cut decorative ones by
  priority), **mutually exclusive blocks** (e.g. shared drive/mod/spatial blocks on
  cheap units — genre decides what survives), and **limited parameters** (only knobs
  that actually exist are output; others are labeled factory-default/editor-only).
  Any custom unit via `--max-blocks`.
- **Hardware-style pedalboard UI** — a rack-style signal-flow graphic inspired by real
  multi-effects apps: dark chassis, colored outlined pedals (SVG icons + abbreviations),
  connection arrows, DRIVE/EQ/AMP·CAB dashed groups. **Click any pedal** to inspect its
  parameter panel (value bars, rationale, suggested position). Pure CSS — no JS required.
- **Separate CAB stage** — AMP (preamp) and CAB (cabinet/mic) are independent stages,
  matching the FB-100's AMP/CAB modules. Real IRs from `irs/<amp_id>.wav` when present;
  otherwise a built-in synthesized 4×12 impulse response. One-box units merge CAB into
  AMP without double-counting blocks.
- **Guitar Pro–style MIDI source** — upload a `.mid` exported from Guitar Pro; notes are
  synthesized with a Karplus-Strong physical model (place your own mono notes in
  `samples/` named by MIDI note number, e.g. `45.wav` = A2, and they are pitch-shifted
  and preferred), then run through the same chain.
- **Local rendering** — Spotify `pedalboard`; real cabinet/mic IRs supported in `irs/`,
  clearly-labeled algorithmic approximations otherwise.
- **Your own DI reference (most accurate comparison)** — upload your guitar's dry DI
  track (audio or video; video is extracted automatically). The same fitted parameters
  are applied to it, producing "your guitar + target rig" reference audio, kept in sync
  with feedback tweaks. If your recording already includes your unit's cabinet/amp
  simulation, tick "recording already includes amp/cab" to skip the software AMP/CAB and
  avoid double coloration. Note: processing the separated original stem is a secondary
  treatment; the DI reference is the true expectation on your instrument. A generic
  recording guide is below (the FB-100 is one worked example).
- **CLI + web UI** — scriptable command line plus a Gradio interface with upload,
  linked brand selection, device profiles, A/B listening and JSON export.

### How to record dry guitar (generic guide for any multi-effects unit / interface)

Your gear may be Boss, Zoom, NUX, Line 6, Mooer, Joyo, VING or anything else — the
workflow is identical. The goal is a clean guitar signal with **no drive, compression,
modulation, delay or reverb coloring**, which is the most accurate input for predicting
the tone your own rig will produce.

**Step 1 — Build a "clean preset" on your effects unit**

- DRV / drive / distortion: off or 0;
- AMP: choose the cleanest clean/Tube Preamp-style model;
- CAB: bypass / "no IR" / direct-out if possible; if it cannot be disabled, remember this
  and tick "recording already includes amp/cab" in ToneKit;
- EQ: all centered (0);
- MOD / DLY / RVB: chorus, phaser, delay and reverb all off;
- Gate may stay (low threshold) or be switched off.

**Step 2 — Connect guitar to the computer (choose one)**

1. **USB direct (most common)**: connect the unit via USB; most multi-effects units
   contain a USB audio interface — select its USB input in your recording software;
2. **Standalone audio interface**: run the unit's OUT (clean preset) or a DI box into the
   interface's instrument/line input;
3. **Only speaker/headphone output available**: use a 6.35 mm→3.5 mm cable into the
   PC's Line In (avoid the mic input for a high-impedance guitar); or record via phone
   OTG first and transfer the file.

**Step 3 — Record in software (Audacity / Adobe Audition / any DAW)**

1. Create a project at **44100 Hz** (matching ToneKit);
2. Select the correct input, enable input monitoring and **wear headphones** (feedback
   howl otherwise);
3. Play the loudest open chord and set input peaks around **−6 dBFS** (never hit 0);
4. Record 10–30 s: a single-note phrase plus a chord or two; redo mistakes freely;
5. Export **WAV (PCM 16/24-bit, 44.1 kHz)**; phone video files work too and are extracted
   automatically.

**Step 4 — Compare in ToneKit**

- Upload the WAV/video to section "② My dry guitar";
- If the recording already passed through the unit's cabinet/amp simulation (CAB left on
  in Step 1), tick "recording already includes amp/cab" so the software skips its own
  AMP/CAB and avoids double coloration;
- After rendering, use the feedback buttons (darker/brighter, more distortion…) to
  converge on the target.

> Why must it be dry? The AI-separated original stem already contains the song's
> distortion, amp and reverb tails, so processing it is a second treatment; a dry DI
> track contains only your guitar, and applying the fitted chain predicts "your guitar +
> your unit" realistically.

#### Example only: VING Flybro FB-100 (other brands work the same, menu names differ)

- Over USB it appears as a **2-in/2-out interface** on most PCs (MIDI is driver-free);
  `FX REC` records the chain output, so a clean preset (Step 1) is mandatory;
- Adjust input level with GLOBAL → **Input Level** (−20 to +20 dB);
- ⚠️ **Windows Code 10 audio error**: if "VING FB-100 Audio" shows a yellow warning in
  Device Manager, reset via the pinhole button, replace the cable and plug directly into
  a PC port. If it persists, get the companion software/firmware from
  <http://www.musicving.com/?XZ/> (the newer manual notes a Windows driver may be
  required) or contact support (phone/WeChat 15116105851).
- JOYO JAM BUDDY, Boss GT-1, Zoom G1Xon, NUX MG series and others follow exactly the same
  steps; only preset storage and USB drivers differ.

> For GP-style samples: record open-string notes (or frets 0–12) for all six strings,
> name them by MIDI note number (`40.wav`=E2, `43.wav`=G2, `45.wav`=A2, …) into `samples/`.

## Installation

Requires **Python 3.12** (very new versions such as 3.14 may break the dependency chain).

```powershell
# 1. Create a virtual environment
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2a. NVIDIA GPU (recommended; CUDA 12.1 PyTorch)
pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cu121
# Slow official source in China? Aliyun mirror wheels:
# https://mirrors.aliyun.com/pytorch-wheels/cu121/

# 2b. CPU-only machine
# pip install torch==2.5.1

# 3. Everything else (web UI, MIDI, ffmpeg)
pip install -r requirements.txt
# China mirror: -i https://pypi.tuna.tsinghua.edu.cn/simple
```

> Prefer double-click? `启动ToneKit.bat` starts the web app automatically (after the
> `.venv` setup above).

> 📦 **No source checkout needed?** Download the prebuilt wheel/sdist from
> [Releases](https://github.com/SeiaThEManTo/Guitar-ToneKit/releases) and run
> `pip install tonekit-0.0.1b1-py3-none-any.whl` (torch/demucs and other dependencies
> from `requirements.txt` are still required; deploy model weights as described below).
> GitHub Packages no longer offers a PyPI registry, so Python packages are distributed
> as Release assets.

## Windows portable build (no Python install)

Download `ToneKit-0.0.1b1-windows-portable.zip` from
[Releases](https://github.com/SeiaThEManTo/Guitar-ToneKit/releases), unzip and
**double-click `启动ToneKit.bat`**. The archive bundles the Python runtime, CPU
dependencies and the Demucs model (~1.5–2 GB extracted).

- Windows 10/11 x64 required; if `VCRUNTIME140.dll` is missing, install the
  [VC++ 2015-2022 x64 runtime](https://aka.ms/vs/17/release/vc_redist.x64.exe);
- CPU inference works without an NVIDIA GPU (a 90 s clip may take several minutes);
- Build it yourself: `powershell -ExecutionPolicy Bypass -File portable\build_portable.ps1`
  (add `-Cuda` for a CUDA build).

## Model deployment (important)

Separation needs the Demucs weights (`htdemucs_6s`, about **52.4 MB**). They download
automatically from the Meta official source on first use; for slow networks or
offline/air-gapped machines, deploy them explicitly:

```powershell
python scripts/download_models.py          # download and bundle into .\models (offline-copyable)
python scripts/download_models.py --check # readiness check
```

Full instructions (manual placement, `TORCH_HOME`, offline copying, CUDA/CPU, ffmpeg,
weight licensing) are in **[docs/MODEL_DEPLOYMENT.md](docs/MODEL_DEPLOYMENT.md)**
(Chinese / English / Japanese). Weights are git-ignored and are not distributed here;
their license follows the official Meta model card.

## Usage

### One command (recommended)

```powershell
# separate → analyze → recommend → render
python -m tonekit run "my_song.mp3" -o output --brand ltd --model ec1000

# With pickup layout and genre
python -m tonekit run "song.wav" --brand fender --model stratocaster --pickup SSS --style blues
```

Outputs: `*.guitar.wav` (separated stem), `recommendation.json` (full plan, order,
parameters, reasons, features), `*.tonekit.wav` (rendered chain).

### Step-by-step

```powershell
python -m tonekit brands
python -m tonekit pickups
python -m tonekit styles
python -m tonekit hardware

# Adapt to your multi-effects unit (blocks / exclusivity / parameters)
python -m tonekit run song.mp3 --brand esp --model ec1000 --hardware boss_me80
python -m tonekit recommend guitar.wav --hardware generic_multi --max-blocks 4

python -m tonekit separate song.mp3 -o output
python -m tonekit analyze output/song.guitar.wav
python -m tonekit recommend output/song.guitar.wav --brand prs --model custom24
python -m tonekit render output/song.guitar.wav --recommendation output/recommendation.json -o out.wav
```

### Web UI

```powershell
python webapp/app.py
# open http://127.0.0.1:7860
```

## Why this chain order?

| # | Stage | Reason |
|---|---|---|
| 1 | Tuner | Must be first so effect tails don't confuse it |
| 2 | Wah / pitch | Before distortion so the sweep is gain-colored |
| 3 | Compressor | Evens dynamics, sustains and drives the next gain stage |
| 4 | Boost | Clean gain into the amp; solo volume |
| 5 | Fuzz → OD → Distortion | Fuzz is sensitive to upstream signal, usually before OD |
| 6 | Noise gate | Tightens high-gain noise floor |
| 7 | EQ | Pre-amp shaping or post-loop mix adjustment |
| 8 | Amp/Cab | Core tone; an amp without cab sounds harsh |
| 9 | Chorus/phaser/flanger/tremolo | Cleaner after the amp |
| 10 | Delay | Clear echoes first, then reverb |
| 11 | Reverb | Usually last — space |

Exceptions (compression after distortion, gate before distortion, modulation in the
effects loop, etc.) appear in each recommendation's `warnings` and per-effect `tip`
fields. Ordering is mainstream practice, not dogma.

## Project layout

```
tonekit/
├── tonekit/
│   ├── separation.py    # Demucs separation (full length, 44.1k stereo contract)
│   ├── media.py         # video/audio detection and ffmpeg extraction
│   ├── features.py      # timbre features
│   ├── guitar_db.py     # brands/models/pickups database
│   ├── recommend.py     # reverse-fitting engine + genre templates + feedback
│   ├── hardware.py      # device constraints adaptation
│   ├── chain_order.py   # ordering rules and guidance copy
│   ├── chain.py         # pedalboard rendering + synth/real IR cabinet
│   ├── chain_visual.py  # pedalboard graphic and profile HTML
│   ├── midi_synth.py    # MIDI → Karplus-Strong / samples
│   ├── cli.py
│   └── data/            # guitars.yaml, pickups.yaml, styles.yaml, hardware.yaml
├── webapp/app.py        # Gradio UI
├── scripts/download_models.py
├── docs/MODEL_DEPLOYMENT.md
├── examples/            # demo MIDI
├── models/              # weights (generated, not committed)
├── irs/                 # your own IRs (not committed)
├── samples/             # your own guitar samples (not committed)
├── tests/
└── 启动ToneKit.bat       # Windows launcher
```

## Audio notes

- Separation and rendering use 44.1 kHz stereo float32; long audio is segmented
  internally by Demucs without truncation.
- The engine uses heuristic features — it is **not** pedal-model identification;
  settings are starting points for your ears.
- A detected "delay time" may be a song's rhythmic period; low confidence falls back
  to genre defaults with a warning.

## Copyright & compliance

- ToneKit is for **personal learning, transcription practice and research**. Respect
  musicians' rights; do not redistribute or commercially use separated/processed
  third-party works.
- This repository contains no commercial plugins, cabinet IRs or guitar samples. Only
  add licensed, CC0 or self-recorded assets to `irs/` and `samples/`.
- Demucs weights are published by Meta/Facebook Research under their own terms and
  are downloaded from official sources at first run; generated audio is for personal
  study only.
- The included demo MIDI is an original simple riff free for learning use.

## Feedback & Support

Real listening feedback drives the algorithm improvements. If you encounter stem
leakage, inaccurate tones, wrong device profiles, portable-build or model-download
issues, or want a new brand/model added:

- **GitHub Issues (preferred, audio/screenshots welcome)**:
  <https://github.com/SeiaThEManTo/Guitar-ToneKit/issues>
- **中文邮箱**: [351137462@qq.com](mailto:351137462@qq.com)
- **Email (English / 日本語)**: [ut100528@gmail.com](mailto:ut100528@gmail.com)

Please include the app version, Windows version, effects-unit model, the song/DI audio
and the downloadable `recommendation.json`. Audio is used only for algorithm improvement
and is never published or uploaded.

## Contributing

Brand and genre data are YAML. Add a model with one entry in
`tonekit/data/guitars.yaml`:

```yaml
- {id: my-model, name: My Model, pickup: HSH, amp: mesa_rectifier,
   tags: [metal], note: one-line character note}
```

Welcome: new brands/models, genre templates and parameter corrections, feature-algorithm
improvements, translations and test audio. Run `python tests/test_smoke.py` before PR.

## Roadmap

- [x] Demucs six-stem separation
- [x] Brand/pickup database and ordering guidance
- [x] Features + rule recommendation + pedalboard rendering
- [x] Gradio UI
- [ ] Stronger separation backends (BS-RoFormer / MelBand RoFormer)
- [ ] Chord/tablature recognition
- [ ] Feedback-driven parameter weight learning
- [ ] NAM neural amp models and IR management
- [ ] Windows portable build

## License

[MIT](LICENSE)
