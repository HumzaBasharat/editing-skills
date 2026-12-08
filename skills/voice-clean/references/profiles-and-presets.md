# Profiles, Voice EQ Presets, Edge-Case Safeguards & FX Specs

Complete reference for `voice-clean` (`scripts/voice_clean.py`).

---

## 1. All 12 Content & Channel Profiles (`--profile`)

| Profile | Aliases | Target LUFS | True Peak | LRA | Low-Cut | Denoise Engine & Mix (Noisy / Clean) | Neural Model | Default EQ Preset | Room Dereverb | Saturation | Intended Use |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :--- |
| **`auto`** | — | Auto | `-1.5 dBTP` | Auto | Adaptive | Adaptive | Auto | Auto | Auto | Auto | Routes automatically from aspect ratio, stereo layout, sample rate, LRA, wind, and SNR. |
| **`daily-vlog`** | `daily`, `vlog` | `-15.0` | `-1.5 dBTP` | `9.0 LU` | `80 Hz` | `ai` (`72%` / `38%`) | `sh.rnnn` | `natural` | `0%` | `10%` | Individual or assembled Daily YouTube vlog scenes; natural room/street authenticity. |
| **`master-polish`** | `vlog-master`, `resolve-master` | `-15.0` | `-1.5 dBTP` | `9.5 LU` | `75 Hz` | `ai` (`42%` / `20%`) | `mp.rnnn` | `natural` | `0%` | `8%` | Post-Resolve full-episode master containing dialogue + SFX/nasheed outro. Gentle glue & exact `-15 LUFS`. |
| **`motovlog`** | `moto`, `moto-ride`, `helmet` | `-14.5` | `-1.5 dBTP` | `9.0 LU` | `120 Hz` | `ai` (`48%` / `30%`) | `bd.rnnn` | `helmet-clear` | `0%` | `8%` | Motorcycle helmet-cam rides: cuts wind thump (`< 120 Hz` + dynamic `165 Hz`) while preserving engine & road immersion. |
| **`moto-talk`** | `outdoor-talk` | `-15.0` | `-1.5 dBTP` | `8.5 LU` | `95 Hz` | `ai` (`75%` / `45%`) | `bd.rnnn` | `outdoor-walk` | `0%` | `12%` | Roadside stops, helmet-off talking heads, windy street walk-and-talks. |
| **`reel`** | `short`, `shorts`, `personal-reel`, `tiktok` | `-14.0` | `-1.5 dBTP` | `7.0 LU` | `90 Hz` | `ai` (`82%` / `48%`) | `sh.rnnn` | `crisp-reel` | `15%` | `20%` | Vertical `9:16` Personal Reels, YouTube Shorts, and TikToks (smartphone speaker clarity). |
| **`business-reel`** | `founder-reel`, `linkedin`, `saas-reel`, `commercial` | `-14.0` | `-1.5 dBTP` | `6.5 LU` | `85 Hz` | `ai` (`88%` / `58%`) | `mp.rnnn` | `authority` | `30%` | `25%` | Startup / Founder Reels (LinkedIn, IG, SaaS product demos) — studio floor, room-echo control, founder authority. |
| **`podcast`** | `voiceover`, `studio`, `talk` | `-16.0` | `-1.5 dBTP` | `8.0 LU` | `80 Hz` | `ai` (`90%` / `60%`) | `mp.rnnn` | `podcast-warm` | `25%` | `30%` | Solo podcasts, essays, narrations (`-16 LUFS` Apple/Spotify stereo standard). |
| **`interview`** | `two-speaker`, `street-interview`, `2mic`, `guest` | `-15.0` | `-1.5 dBTP` | `7.5 LU` | `85 Hz` | `ai` (`84%` / `52%`) | `mp.rnnn` | `broadcast` | `25%` | `20%` | 2+ speakers at different mic distances or split-track dual lavs (`150 ms` fast upward speech leveler, `14 dB` max lift). |
| **`screencast`** | `loom`, `demo`, `tutorial`, `meeting`, `zoom`, `call` | `-14.5` | `-1.5 dBTP` | `7.0 LU` | `90 Hz` | `hybrid` (`88%` / `62%`) | `mp.rnnn` | `de-boxy` | `35%` | `15%` | SaaS demos, Loom walkthroughs, Zoom/Meet calls — `hybrid` laptop-fan denoise + `large` keyboard/mouse de-click. |
| **`salvage`** | `extreme-noise`, `voice-note`, `whatsapp` | `-15.0` | `-1.5 dBTP` | `7.5 LU` | `105 Hz` | `hybrid` (`94%` / `75%`) | `cb.rnnn` | `de-boxy` | `40%` | `15%` | Severe noise (`SNR < 9 dB`, generators, traffic) or narrowband (`8–24 kHz`) WhatsApp `.ogg`/`.opus` voice notes. |
| **`asr-prep`** | `whisper`, `transcribe` | `-16.0` | `-1.0 dBTP` | `7.0 LU` | `100 Hz` | `ai` (`85%` / `60%`) | `cb.rnnn` | `helmet-clear` | `0%` | `0%` | `16 kHz` mono PCM WAV strictly for speech-to-text accuracy (never for viewer playback). |

---

## 2. Built-In Production Edge-Case Safeguards

1. **One-Ear Wireless Lav Auto-Centering (`--stereo-mode auto`)**:
   - Detects stereo recordings where one channel is `>= 18 dB` quieter than the other (`left-only` or `right-only` wireless receiver bug) and duplicates the active voice channel across both L & R automatically.
2. **Split-Track 2-Mic Balancing (`split-2mic`)**:
   - Detects uncorrelated (`corr < 0.22`) dual-active stereo channels (e.g., DJI Mic 2 Split Mode where Left = Host, Right = Guest), applies independent per-channel `speechnorm` leveling, and sums both voices cleanly to center.
3. **Silent / Ambient B-Roll Protection**:
   - Clips with no active speech (`speech_rms <= -48 dBFS` or `LUFS <= -48`) are flagged `is_ambient_broll=True` and bypass upward `dynaudnorm`/`loudnorm` boosting so quiet cutaways never turn into roaring hiss.
   - Video-only clips with `0` audio streams copy untouched in `batch` mode (or `--passthrough-no-audio`).
4. **Music / Nasheed / SFX Range Protection (`--protect-ranges START-END,...`)**:
   - Uses FFmpeg native timeline expressions (`enable='not(between(t,...))'`) so speech denoisers, click removers, and room gates turn off seamlessly during musical transitions or blackout nasheed outros without splitting the timeline.
5. **Untreated Room Echo Tightener (`--dereverb 0..100`)**:
   - Uses a soft downward expander (`1.75:1` ratio, smooth `240 ms` release, capped reduction range) placed `7.5 dB` above the measured noise floor to tuck down room slapback tails without ever hard-gating breaths.
6. **Narrowband Voice-Note Awareness (`<= 24 kHz`)**:
   - On `.ogg`/`.opus` WhatsApp notes or `16 kHz` phone calls, skips `11.5 kHz` Pro-Tone air boosting so upper-band quantization hiss is never amplified.
7. **Long-Form Constant-Memory Streaming**:
   - `30s` overlap-add streaming for 48 kHz spectral gating and `60s` block streaming for analog tape saturation keep RAM usage `< 150 MB` even on 3-hour 48 kHz podcasts.

---

## 3. The 10 Voice EQ Presets (`--eq-preset`)

| # | Preset ID | Character | Frequency Curve Summary |
| :-: | :--- | :--- | :--- |
| `01` | **`natural`** | Transparent & uncolored | `-1.2 dB @ 280 Hz`, `+1.2 dB @ 3.2 kHz`, `+0.8 dB @ 11 kHz` shelf. |
| `02` | **`broadcast`** | Balanced host / interview | `+1.5 dB @ 140 Hz`, `-2.0 dB @ 260 Hz`, `+2.2 dB @ 3.5 kHz`, `+1.5 dB @ 12 kHz` shelf. |
| `03` | **`podcast-warm`** | Close-mic radio warmth | `+2.2 dB @ 135 Hz`, `-2.5 dB @ 300 Hz`, `+1.6 dB @ 3.0 kHz`, `+1.0 dB @ 10.5 kHz` shelf. |
| `04` | **`crisp-reel`** | Phone-speaker punch | `-0.8 dB @ 130 Hz`, `-2.2 dB @ 320 Hz`, `+2.8 dB @ 2.8 kHz`, `+2.0 dB @ 4.5 kHz`, `+2.0 dB @ 11.5 kHz` shelf. |
| `05` | **`authority`** | Founder / keynote gravitas | `+2.0 dB @ 145 Hz`, `-2.8 dB @ 310 Hz`, `+2.4 dB @ 3.3 kHz`, `+1.6 dB @ 12 kHz` shelf. |
| `06` | **`de-boxy`** | Untreated room / office fix | `-3.5 dB @ 290 Hz`, `-2.0 dB @ 460 Hz`, `+2.0 dB @ 3.4 kHz`, `+1.0 dB @ 11 kHz` shelf. |
| `07` | **`helmet-clear`** | Inside-helmet / action-cam | `-3.8 dB @ 240 Hz`, `-2.2 dB @ 420 Hz`, `+3.2 dB @ 2.9 kHz`, `+2.4 dB @ 4.6 kHz`, `-2.0 dB @ 13.5 kHz` wind-whistle shelf. |
| `08` | **`outdoor-walk`** | Wireless lav outdoors | `+1.4 dB @ 150 Hz`, `-2.2 dB @ 210 Hz`, `+2.2 dB @ 3.2 kHz`, `+1.2 dB @ 11.5 kHz` shelf. |
| `09` | **`bright-air`** | Modern open sheen | `-1.5 dB @ 280 Hz`, `+1.8 dB @ 3.6 kHz`, `+3.0 dB @ 10.5 kHz` shelf. |
| `10` | **`radio-velvet`** | Smooth late-night voice | `+2.6 dB @ 125 Hz`, `-2.4 dB @ 290 Hz`, `-0.8 dB @ 2.2 kHz`, `+1.4 dB @ 3.8 kHz`, `+1.2 dB @ 11 kHz` shelf. |

---

## 4. ISO 10-Band Graphic EQ (`--eq-10band`) & Creative FX Throws

- **`--eq-10band`**: 10 comma-separated dB gains (`-12..+12`) at `31.5, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000 Hz`.
- **`--fx-whoosh TIME[:AMOUNT]`**: Filtered reverse-riser swell peaking into word onset at `TIME` seconds.
- **`--fx-echo START-END[:STYLE]`**: Word-throw delay (`dramatic`, `telephone`, `pitch-drop`, `tape`), exported as `--fx-output mix` (full voice + FX) or `--fx-output tail` (exact-length FX-only WAV for an NLE track underneath).
