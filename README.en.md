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
  with feedback tweaks. If your recording already includes the FB-100 cabinet
  simulation, tick "recording already includes amp/cab" to skip the software AMP/CAB and
  avoid double coloration. Note: processing the separated original stem is a secondary
  treatment; the DI reference is the true expectation on your instrument.
- **CLI + web UI** — scriptable command line plus a Gradio interface with upload,
  linked brand selection, device profiles, A/B listening and JSON export.

### Recording dry guitar without a DI box (VING FB-100)

The FB-100 enumerates as a **2-in/2-out USB audio interface** on most computers
(MIDI is driver-free), but `FX REC` records the effects-chain output, so create a
"near-dry" preset on the device first.

> ⚠️ **Windows Code 10 audio error**: if "VING FB-100 Audio" shows a yellow warning
> (Code 10, cannot start) in Device Manager, reset the unit with the pinhole reset
> button, change the USB cable and plug directly into a PC port. If it persists, get
> the official companion software/firmware from <http://www.musicving.com/?XZ/>
> (the newer manual notes a Windows driver may be required) or ask support
> (phone/WeChat 15116105851).

1. Connect USB to a computer and use free software such as Audacity; select FB-100 USB as input;
2. Create a preset on the FB-100 (or official app): drive off/zero, cleanest AMP model,
   **CAB bypassed/no IR** if available, flat EQ, MOD/DLY/RVB off;
3. Plug guitar into IN; use GLOBAL input level to set peaks around −6 dBFS (no clipping);
4. Record a familiar phrase (single notes and chords), export WAV and upload it to the
   dry-guitar section; tick "recording already includes amp/cab";
5. If CAB cannot be fully bypassed, the recording carries slight cabinet coloration —
   the option above skips the software AMP/CAB so drive/EQ/spatial effects still apply
   correctly.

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
