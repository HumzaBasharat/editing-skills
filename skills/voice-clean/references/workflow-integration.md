# Workflow Integration Guide (All Channels, Formats & Edge Cases)

How `voice-clean` integrates cleanly into any video, audio, or NLE post-production workflow without altering source timestamps, video quality, or existing folder structures.

---

## 1. Non-Destructive Invariants

1. **Never overwrite camera originals.** Always write outputs to a distinct `-o` path, `edited/` folder, sidecar `.clean.wav`, or scratch folder.
2. **Zero-drift duration lock.** Output WAV sample count matches the input duration to the exact frame (`0.0 ms` drift), and video containers remux via `-c:v copy -map_metadata 0 -movflags +faststart` with zero video re-encoding.
3. **Post-encode True Peak guarantee.** The two-pass EBU R128 limiter reserves `0.75 dB` of inter-sample + lossy MDCT headroom so final `AAC` / `MP3` / `Opus` exports stay strictly `<= -1.5 dBTP`.

---

## 2. Channel & Format Recipes

### A. Daily YouTube Vlogs & NLE Episode Masters (`daily-vlog`, `master-polish`)
- **Full NLE Master (DaVinci Resolve / Premiere / Final Cut — with transitions or vocal/music outros)**:
  Use `--profile master-polish` and protect any intentional musical/nasheed outro range (`--protect-ranges START-END`):
  ```bash
  ~/.claude/skills/voice-clean/scripts/voice-clean clean \
    "./renders/episode-020-master.mp4" \
    -o "./renders/episode-020-UPLOAD.mp4" \
    --profile master-polish --protect-ranges "1140-1148"
  ```
- **Individual Noisy Talking Clips (or Multi-Speaker Street Conversations)**:
  Use `--profile daily-vlog` (or `--profile interview` when a guest/off-mic speaker is significantly quieter than the primary mic).

### B. Motorcycle / Action-Cam Journeys (`motovlog`, `moto-talk`)
- Run `--profile motovlog` on assembled ride cuts so helmet wind buffeting (`< 120 Hz` and `165 Hz` gusts) is tamed and helmet-mic speech cuts through clearly while **engine, exhaust, and road immersion remain completely natural**:
  ```bash
  ~/.claude/skills/voice-clean/scripts/voice-clean clean \
    "./motovlog/ride-001.mp4" \
    -o "./motovlog/ride-001-UPLOAD.mp4" \
    --profile motovlog
  ```
- Use `--profile moto-talk` for roadside helmet-off stops and windy outdoor walk-and-talks.

### C. Personal Reels, Shorts & TikToks (`reel`)
- Run on any vertical `9:16` clip or finished Short for `-14.0 LUFS` phone-speaker clarity, plus optional hook throws (`--fx-whoosh`, `--fx-echo`).

### D. Business / Founder / Startup Reels (`business-reel`) & SaaS Demos (`screencast`)
- **Talking-Head Founder Reels (LinkedIn, IG, Product Launches)**:
  `--profile business-reel` automatically fixes one-ear wireless lav glitches, strips office AC / 50–60 Hz hum / mouth clicks, tightens untreated room slapback (`30%` dereverb), and masters to `-14.0 LUFS` with `authority` EQ.
- **Loom / Zoom / Product Walkthroughs / Coding Tutorials**:
  `--profile screencast` engages `hybrid` spectral + neural denoising (eliminating steady laptop fan whine) + `large` transient de-clicking (taming mechanical/laptop keyboard & mouse clicks) and supports `.mp4`, `.mov`, `.mkv`, and `.webm` natively.

### E. Podcasts (`podcast`), 2-Mic Interviews (`interview`) & Voice Notes (`salvage`)
- **Long 1–3 Hour Podcasts**: Run `preview` first to inspect a 10-second active-speech A/B slice in ~1 second, then run `clean --profile podcast` (chunked streaming keeps RAM `< 150 MB`). Use `--spot-clean` to replace coughs or mic bumps with seamless room tone.
- **Split-Track 2-Mic Recordings (L=Host, R=Guest)**: Automatically detected and balanced per channel (`--stereo-mode auto` + `--profile interview`).
- **Voice Notes (`.ogg`/`.opus`) or Generator/Traffic Emergencies**: `--profile salvage` runs deep `hybrid` + `cb.rnnn` rescue without amplifying narrowband upper hiss.
