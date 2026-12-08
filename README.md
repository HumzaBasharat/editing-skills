# Editing Skills (`editing-skills`)

An open-source monorepo of production-grade **AI Agent Skills** for video, audio, podcast, reel, and creator post-production workflows.

Compatible out of the box with **Claude Code**, **Google Antigravity**, **Cursor**, **Codex**, and the open [`npx skills`](https://skills.sh/) ecosystem. Everything runs **100% locally and offline** (FFmpeg + local neural DSP — zero paid cloud audio APIs, zero file-size caps, zero data uploaded).

---

## Skills Catalog

| Skill | Path | Summary |
| :--- | :--- | :--- |
| **[`voice-clean`](./skills/voice-clean)** | `skills/voice-clean` | Autonomous AI acoustic analyzer + 10-stage studio voice cleanup, dual-engine noise reduction (RNNoise neural + 48 kHz spectral gating), stereo mic repair, 10 Voice EQ presets, Auto Pro Tone, room-echo control, surgical room-tone spot cleaning, creative Whoosh/Echo throws, and two-pass EBU R128 loudness mastering across **12 content profiles** (Vlogs, Motovlogs, Reels/Shorts, Business Reels, Podcasts, 2-Mic Interviews, Screencasts, Voice Notes, and ASR prep). |

*(More editing skills — cut-list assembly, vertical short reframing, ASR captioning, and NLE QC — live in `skills/<skill-name>/` as they are added to this monorepo.)*

---

## Quick Installation

### Option 1 — Via `npx skills` (Open Agent Skills CLI)

```bash
npx skills add HumzaBasharat/editing-skills
```

### Option 2 — Clone & One-Command Link (Antigravity + Claude Code + Codex)

```bash
git clone https://github.com/HumzaBasharat/editing-skills.git ~/editing-skills
cd ~/editing-skills
./scripts/install.sh
```

`./scripts/install.sh` symlinks every skill in `skills/*` into your active local agent skill directories (`~/.claude/skills/` and `~/.gemini/config/skills/`, or a custom `--target <dir>`) and pre-initializes any skill Python virtual environments.

### System Prerequisites

- **macOS or Linux**
- **FFmpeg 6.0+** (FFmpeg 7/8/9+ recommended with `arnndn`, `adeclick`, `adeclip`, `adynamicequalizer`, `deesser`, `agate`, `speechnorm`, and `loudnorm` — standard in `brew install ffmpeg` or `apt install ffmpeg`)
- **Python 3.10+** (`voice-clean` automatically bootstraps its isolated `.venv` on first run)

---

## Architecture of `voice-clean`

```mermaid
flowchart LR
    A["Input Media\n(MP4/MOV/MKV/WEBM\nWAV/MP3/M4A/OGG)"] --> B["AI Acoustic Pre-Analyzer\n• LUFS / LRA / True Peak\n• SNR & Quiet Window\n• Stereo L/R & 2-Mic Check\n• 50/60 Hz Hum Welch PSD\n• Wind, Clicks & Spectral Tilt"]
    B --> C["Stage 0–2: Repair\n• Room-Tone Spot Clean\n• 1-Ear Lav / 2-Mic Balance\n• De-Clip, Low-Cut & Hum Notch"]
    C --> D["Stage 3–5: Denoise & Space\n• Neural RNN (arnndn)\n• 48 kHz Spectral Profile\n• Soft Room-Echo Tightener\n• Protected Music Ranges"]
    D --> E["Stage 6–8: Tone & FX\n• Dynamic Wind/Mud EQ\n• 10 Voice Presets + Pro Tone\n• Adaptive De-Esser & 3:1 Leveler\n• Tape Warmth + Whoosh/Echo FX"]
    E --> F["Stage 9–10: Master & Lock\n• 2-Pass EBU R128 Loudnorm\n• Post-AAC -1.5 dBTP Ceiling\n• 0.0 ms Sample-Exact WAV or\n  Lossless -c:v copy Video"]
```

### Fast CLI Examples (`voice-clean`)

```bash
# 1. Run AI acoustic diagnostics & automatic profile recommendation
~/editing-skills/skills/voice-clean/scripts/voice-clean analyze "clip.mp4"

# 2. Clean & master a Founder / Business Reel (-14.0 LUFS, lossless -c:v copy video)
~/editing-skills/skills/voice-clean/scripts/voice-clean clean "reel.mov" \
  -o "reel-master.mp4" --profile business-reel

# 3. Clean a Motorcycle / Helmet-Cam ride (cuts wind thump while keeping natural engine immersion)
~/editing-skills/skills/voice-clean/scripts/voice-clean clean "ride.mp4" \
  -o "ride-master.mp4" --profile motovlog

# 4. Master a Podcast WAV (-16.0 LUFS) and patch a cough at 14.2s–14.65s with natural room tone
~/editing-skills/skills/voice-clean/scripts/voice-clean clean "podcast-raw.wav" \
  -o "podcast-master.wav" --profile podcast --spot-clean "14.20-14.65"

# 5. Render an instant 10-second Before/After A/B check on a 2-hour recording
~/editing-skills/skills/voice-clean/scripts/voice-clean preview "long-episode.wav" \
  -o "./ab-preview" --profile interview
```

---

## Monorepo Layout

```text
editing-skills/
├── README.md
├── CONTRIBUTING.md
├── LICENSE
├── scripts/
│   └── install.sh                 # Symlinks all skills/* into agent skill directories
└── skills/
    └── voice-clean/               # Self-contained agent skill package
        ├── SKILL.md               # Agent activation & operating runbook
        ├── README.md              # Human CLI & profile documentation
        ├── requirements.txt       # Isolated Python DSP dependencies
        ├── scripts/               # Executable CLI & DSP engine
        ├── references/            # Deep profile, EQ preset & NLE integration specs
        └── resources/models/      # Offline RNNoise neural speech models (.rnnn)
```

---

## Credits & Acknowledgements

- **`voice-clean`** signal-chain ergonomics, voice preset philosophy, manual room-tone spot cleaning, and creative Whoosh/Echo word throws are inspired by **[Clean by GFXMentor (Model C-01)](https://www.gfxmentor.com/clean/)** by Imran Ali Dina.
- Powered by **[FFmpeg](https://ffmpeg.org/)**, **[Xiph RNNoise](https://jmvalin.ca/demo/rnnoise/)** & **[`GregorR/rnnoise-models`](https://github.com/GregorR/rnnoise-models)**, **[`noisereduce`](https://github.com/timsainb/noisereduce)**, **NumPy**, **SciPy**, and **SoundFile**.

## License

Released under the [MIT License](./LICENSE).
