# `voice-clean` — Universal AI Voice Cleanup & Mastering

Local, offline AI acoustic analyzer and 10-stage studio DSP mastering engine for AI coding agents and creators, inspired by **[Clean by GFXMentor (Model C-01)](https://www.gfxmentor.com/clean/)**.

Zero cloud uploads, zero file-size caps, zero paid API keys.

## What It Handles

- **12 Content Profiles (`--profile`)**: `auto`, `daily-vlog`, `master-polish`, `motovlog`, `moto-talk`, `reel`, `business-reel`, `podcast`, `interview`, `screencast`, `salvage`, `asr-prep`.
- **10 Voice EQ Presets (`--eq-preset`)**: `natural`, `broadcast`, `podcast-warm`, `crisp-reel`, `authority`, `de-boxy`, `helmet-clear`, `outdoor-walk`, `bright-air`, `radio-velvet`, plus ISO 10-band EQ (`--eq-10band`), `--warmth`, `--clarity`, `--air`, and AI **Pro Tone**.
- **Dual-Engine Noise Reduction**: Offline Xiph/RNNoise neural speech denoising (`sh`, `mp`, `bd`, `cb`, `lq`) + 48 kHz spectral profile gating (`noisereduce`), usable solo or in `hybrid` mode.
- **9 Real-World Production Safeguards**:
  1. Auto-centers one-ear wireless lav recordings (`left-only` / `right-only`).
  2. Independently levels & centers split-track 2-mic interviews (`L=Host`, `R=Guest`).
  3. Protects silent/ambient B-roll from `+40 dB` white-noise boosting (and copies zero-audio B-roll untouched in `batch`).
  4. Bypasses speech denoise on protected music/outro intervals (`--protect-ranges`).
  5. Surgical crossfaded room-tone patching (`--spot-clean`) for coughs, taps, and phone buzzes.
  6. Soft downward room-echo tightener (`--dereverb`).
  7. Chunked constant-memory streaming (`< 150 MB` RAM on 3-hour podcasts).
  8. Narrowband `.ogg`/`.opus` voice-note preservation + multi-container video lossless remuxing (`-c:v copy`).
  9. Instant 10s Before/After A/B check (`preview` subcommand).

## CLI Quick Start

```bash
# Auto-bootstrap happens automatically on first run (requires ffmpeg + Python 3.10+)
./scripts/voice-clean analyze "input.mp4"
./scripts/voice-clean preview "podcast.wav" -o "./ab-check" --profile podcast
./scripts/voice-clean clean "reel.mov" -o "reel-clean.mp4" --profile business-reel
./scripts/voice-clean batch "./raw" -o "./cleaned" --profile auto
```

See [SKILL.md](./SKILL.md), [references/profiles-and-presets.md](./references/profiles-and-presets.md), and [references/workflow-integration.md](./references/workflow-integration.md) for the complete specification.
