---
name: voice-clean
description: >-
  Universal AI voice cleanup, noise reduction, vocal tone enhancement, stereo channel repair,
  and EBU R128 loudness mastering across all content channels and formats — Daily YouTube Vlogs,
  NLE Episode Masters, Motovlogs / Helmet-Cam rides, Personal Reels / Shorts / TikToks,
  Business / Founder / Startup Reels (LinkedIn, IG, product demos), Podcasts, Multi-Speaker
  Interviews, Loom / Zoom / Screencasts, WhatsApp Voice Notes, and Voiceovers. Modeled on and
  extending GFXMentor Clean (Model C-01) as a local, offline, autonomous AI analyzer + 10-stage
  studio DSP engine. Activate whenever the user asks to clean voice or audio, fix one-ear /
  uneven mics, remove background noise / AC / fan / wind / hum / echo / keyboard clicks / mouth
  clicks / harsh sibilance, enhance or master speech audio, or automatically clean audio during
  any video, reel, motovlog, daily vlog, screencast, or podcast editing workflow.
---

# `voice-clean` — Universal AI Voice Cleanup & Mastering

Autonomous, local, offline AI voice cleanup, stereo repair, and mastering engine modeled on **GFXMentor Clean (`Model C-01`)** and engineered for **every content format and real-world recording edge case**.

- **Executable CLI**: [scripts/voice-clean](./scripts/voice-clean) (wraps [scripts/voice_clean.py](./scripts/voice_clean.py) in its dedicated `.venv`)
- **Subcommands**: `analyze`, `clean`, `preview` (instant 10s Before/After A/B check), `batch`
- **Offline Neural Models**: Bundled in `resources/models/` (`sh.rnnn`, `mp.rnnn`, `bd.rnnn`, `cb.rnnn`, `lq.rnnn`)
- **Deep References**:
  - [references/profiles-and-presets.md](./references/profiles-and-presets.md) — All 12 content profiles, 10 Voice EQ presets (`01`–`10`), ISO 10-band EQ, neural models, and Whoosh/Echo FX specs
  - [references/workflow-integration.md](./references/workflow-integration.md) — Integration recipes for NLE masters (DaVinci Resolve / Premiere / Final Cut), Motovlogs, Shorts/Reels, Business Reels, Screencasts, Interviews, and Podcasts

---

## Autonomous AI Analysis & 10-Stage Studio Pipeline

Every `clean` (or `analyze`) run inspects the media (`MP4`, `MOV`, `MKV`, `WEBM`, `WAV`, `MP3`, `M4A`, `AAC`, `FLAC`, `OGG`, `OPUS`, `AIFF`) and automatically handles both standard cleanup and production edge cases:

1. **Stereo & Dual-Mic Auto-Repair (`--stereo-mode auto`)**:
   - **Dead single-ear wireless lav (`left-only` / `right-only`, `>= 18 dB` L/R imbalance)**: Automatically centers the active voice channel to dual-mono stereo so viewers never hear audio in only one AirPod/earbud.
   - **Split-track 2-mic stereo (`split-2mic`, uncorrelated L=Host / R=Guest on DJI Mic / Zoom)**: Independently levels both speakers before centering them cleanly.
2. **Silent / Ambient-Only B-Roll Safeguard**: Detects no-audio video B-roll (passthrough in `batch` or `--passthrough-no-audio`) and low-energy ambient B-roll (`< -48 dBFS` speech), **capping loudness gain** so quiet cutaways are never boosted `+40 dB` into roaring white noise.
3. **Surgical Spot Clean (Room-Tone Patch)**: Replaces coughs, throat clears, table bumps, or phone buzzes (`--spot-clean START-END,...`) with equal-power crossfaded **room tone** sampled from the recording's own quietest window (never a dead digital-zero dropout).
4. **De-Clip & Adaptive Low-Cut**: Auto-engages `adeclip` when clipped peaks exist; applies 2-pole Butterworth `highpass` (`75–120 Hz` scaled to wind/rumble energy).
5. **Smart 50 / 60 Hz Hum + Harmonics Removal**: 1 Hz Welch PSD prominence detector notches 50 Hz (Europe/Asia/UK grid) or 60 Hz (Americas grid) + 2nd–4th harmonics (`Q=35`) **only when real hum exists**.
6. **Mouth-Click, Keyboard-Clack & Pop Removal**: Adaptive `adeclick` (`small` for saliva/mouth ticks, `large` for keyboard clicks, mic taps, and wind pops).
7. **Dual-Engine Noise Reduction (`ai` | `profile` | `hybrid`) + Music Protection**:
   - `ai`: Native FFmpeg 9 `arnndn` RNN speech denoiser with SNR-adaptive wet/dry `mix`.
   - `profile`: Chunk-streamed (`< 150 MB` RAM even on 3-hour podcasts) native 48 kHz `noisereduce` spectral gating on an auto-detected or manual (`--noise-sample START-END`) quiet window.
   - `hybrid`: 48 kHz spectral profile pre-clean + neural RNN speech pass (default for `screencast` laptop fans and `salvage` extreme noise).
   - **Music/Nasheed Protection (`--protect-ranges START-END,...`)**: Bypasses speech denoise/gate during deliberate musical intros, transitions, or blackout nasheed outros on full timelines.
8. **Soft Room-Echo Tightener (`--dereverb`) & Dynamic EQ**: Soft downward expander (`agate` `1.75:1` gentle floor, never chopping breaths) tucks untreated office/bedroom slapback tails; dynamic EQ ducks `165 Hz` wind blasts and `285 Hz` room boxiness.
9. **10 Voice EQ Presets + Auto "Pro Tone" + De-Esser + Leveler + Tape Warmth**: 10 presets (`natural`, `broadcast`, `podcast-warm`, `crisp-reel`, `authority`, `de-boxy`, `helmet-clear`, `outdoor-walk`, `bright-air`, `radio-velvet`), narrowband-safe AI **Pro Tone**, macro knobs (`--warmth`, `--clarity`, `--air`), 10-band EQ, adaptive `deesser`, profile-tuned compressor/leveler, chunk-streamed `tanh` tape warmth, and optional **Whoosh-In / Echo Throws**.
10. **Two-Pass True-Peak EBU R128 Mastering & Exact-Duration Lock**: Pass-1 measure + Pass-2 linear `loudnorm` + post-AAC true-peak-safe ceiling (`<= -1.5 dBTP`), `0.0 ms` sample-exact WAV lock, and lossless `-c:v copy` video remuxing.

---

## The 12 Content Profiles (`--profile`)

- **`auto`**: Auto-selects from aspect ratio, stereo layout, SNR, wind, dynamic range, and sample rate.
- **`daily-vlog`** (`-15.0 LUFS`): Raw/single-clip Daily YouTube vlog scenes — cleans noise/hum/clicks while preserving authentic street & room air.
- **`master-polish`** (`-15.0 LUFS`): Full rendered NLE/Resolve episode masters (`*-master.mp4`) that already contain transitions or blackout nasheeds — gentle glue, tonal polish, and exact `-15 LUFS` mastering. Pair with `--protect-ranges` on musical outros.
- **`motovlog`** (`-14.5 LUFS`): Helmet-cam riding — `120 Hz` wind cut + dynamic `165 Hz` wind-roar ducking + `~48%` blended neural denoise + `helmet-clear` EQ so engine, exhaust, and road immersion stay 100% natural.
- **`moto-talk`** (`-15.0 LUFS`): Roadside stops & windy street walk-and-talks.
- **`reel`** (`-14.0 LUFS`): Personal `9:16` Reels, YouTube Shorts, and TikToks (`crisp-reel` mobile-speaker punch).
- **`business-reel`** (`-14.0 LUFS`): Startup / Founder / LinkedIn / Product Reels (`authority` EQ + `60%` Pro Tone + `30%` room-echo tightener + `25%` warmth).
- **`podcast`** (`-16.0 LUFS`): Solo podcasts, essays, and studio voiceovers (`podcast-warm` EQ + `30%` tape warmth).
- **`interview`** (`-15.0 LUFS`): 2+ speakers at uneven distances (e.g. host + guest/interviewee) or split-track dual lavs — fast upward speech leveler (`14 dB` range) so quiet voices never disappear.
- **`screencast`** (`-14.5 LUFS`): Product demos, Loom walkthroughs, Zoom/Meet calls, and tutorials (`hybrid` laptop-fan denoise + `large` keyboard/mouse de-click + `35%` room-echo tightener).
- **`salvage`** (`-15.0 LUFS`): Emergency rescue for heavy generator/traffic noise (`SNR < 9 dB`) or narrowband (`8–24 kHz`) voice notes (`.ogg`/`.opus`) (`hybrid` + `cb.rnnn`).
- **`asr-prep`** (`-16.0 LUFS`): `16 kHz` mono WAV strictly for Whisper / speech-to-text transcription input.

---

## Quick Command Patterns

Run using the skill's launcher (`scripts/voice-clean`, e.g. `~/.claude/skills/voice-clean/scripts/voice-clean` or `<skill-dir>/scripts/voice-clean`):

```bash
# 1. Diagnose acoustics, stereo L/R health, hum, wind, SNR & recommended profile
./scripts/voice-clean analyze "clip.mp4"

# 2. Instant 10-second Before vs After A/B preview on a 1-hour podcast or motovlog
./scripts/voice-clean preview "episode.wav" -o "/tmp/ab-check" --profile podcast

# 3. Clean & master a video (lossless -c:v copy, never overwrites input)
./scripts/voice-clean clean "reel.mov" -o "reel-clean.mp4" --profile business-reel

# 4. Polish an NLE episode master while protecting a music/vocal outro at 1120s-1130s
./scripts/voice-clean clean "episode-020-master.mp4" \
  -o "episode-020-UPLOAD.mp4" --profile master-polish --protect-ranges "1120-1130"

# 5. Batch-clean a whole folder safely (auto-copies video-only B-roll untouched)
./scripts/voice-clean batch "./raw_clips" -o "./cleaned_clips" --profile auto
```
