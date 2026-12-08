#!/usr/bin/env python3
"""voice_clean.py — Universal AI Voice Cleanup, Noise Reduction & Audio Mastering Engine.

Modeled on and extending GFXMentor Clean (Model C-01) for full local, offline,
autonomous AI acoustic analysis and 8-stage studio mastering across all channels:
  1. auto           — Smart content, aspect-ratio & acoustic auto-router
  2. daily-vlog     — Daily YouTube Vlogs (-15.0 LUFS, authentic voice & room/street air)
  3. master-polish  — Full NLE/Resolve master with intro/transitions/nasheed outro (-15.0 LUFS, music-safe)
  4. motovlog       — Motorcycle / Helmet-Cam rides (-14.5 LUFS, wind tamer + natural engine immersion)
  5. moto-talk      — Roadside stops & windy outdoor walk-and-talks (-15.0 LUFS)
  6. reel           — Personal Reels / YouTube Shorts / TikToks (-14.0 LUFS, mobile speaker punch)
  7. business-reel  — Founder / Startup / LinkedIn Reels (-14.0 LUFS, studio authority + room tightener)
  8. podcast        — Solo Podcasts, Essays & Voiceovers (-16.0 LUFS, broadcast warmth + tape drive)
  9. interview      — 2+ Speakers / Uneven Mics / Split Dual-Lavs (-15.0/-16.0 LUFS, upward guest leveler)
 10. screencast     — Product Demos, Loom, Zoom/Meet, Tutorials (-14.5 LUFS, keyboard de-click + fan hybrid)
 11. salvage        — Extreme Noise / Generator / Traffic / WhatsApp Voice Notes (-15.0 LUFS, deep hybrid rescue)
 12. asr-prep       — 16 kHz Mono WAV strictly for Whisper / Omnilingual Speech-to-Text

Edge cases handled automatically:
  - Single-ear Left-only / Right-only wireless lav mics in stereo containers -> auto-centered to dual-mono
  - Split-track 2-mic stereo (L=Host, R=Guest on DJI Mic / Zoom) -> per-channel level + centered mix
  - Silent / Ambient-only B-roll (< -48 dBFS speech) -> protected against +40 dB white-noise loudness blowup
  - No-audio B-roll clips in batch folders -> gracefully copied/skipped without crashing batch runs
  - Protected timeline ranges (--protect-ranges START-END) -> bypasses speech denoise on nasheed/music outros
  - Untreated room echo / slapback -> gentle downward expander / room-tail tightener (--dereverb)
  - Long 1-3 hour podcasts -> chunked streaming spectral & saturation passes (< 150 MB constant RAM)
  - Narrowband (8-24 kHz) WhatsApp .ogg/.opus/.m4a & VFR .webm/.mkv/.mov/.mp4 containers
  - Instant 10-second Before/After A/B spot-check (`preview` subcommand)
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import scipy.signal as sps
import soundfile as sf

SKILL_ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = SKILL_ROOT / "resources" / "models"

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".m4v", ".webm", ".avi", ".mts"}
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".aiff", ".aif"}

ISO_10BAND_HZ = [31.5, 63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0]

EQ_PRESETS: dict[str, list[tuple[float, float, float, str]]] = {
    "natural": [
        (280.0, 1.4, -1.2, "peak"),
        (3200.0, 1.1, 1.2, "peak"),
        (11000.0, 0.7, 0.8, "highshelf"),
    ],
    "broadcast": [
        (140.0, 1.1, 1.5, "peak"),
        (260.0, 1.5, -2.0, "peak"),
        (3500.0, 1.0, 2.2, "peak"),
        (12000.0, 0.7, 1.5, "highshelf"),
    ],
    "podcast-warm": [
        (135.0, 1.0, 2.2, "peak"),
        (300.0, 1.5, -2.5, "peak"),
        (3000.0, 1.1, 1.6, "peak"),
        (10500.0, 0.7, 1.0, "highshelf"),
    ],
    "crisp-reel": [
        (130.0, 1.2, -0.8, "peak"),
        (320.0, 1.5, -2.2, "peak"),
        (2800.0, 1.1, 2.8, "peak"),
        (4500.0, 1.2, 2.0, "peak"),
        (11500.0, 0.7, 2.0, "highshelf"),
    ],
    "authority": [
        (145.0, 1.0, 2.0, "peak"),
        (310.0, 1.6, -2.8, "peak"),
        (3300.0, 1.0, 2.4, "peak"),
        (12000.0, 0.7, 1.6, "highshelf"),
    ],
    "de-boxy": [
        (290.0, 1.6, -3.5, "peak"),
        (460.0, 1.7, -2.0, "peak"),
        (3400.0, 1.1, 2.0, "peak"),
        (11000.0, 0.7, 1.0, "highshelf"),
    ],
    "helmet-clear": [
        (240.0, 1.4, -3.8, "peak"),
        (420.0, 1.6, -2.2, "peak"),
        (2900.0, 1.0, 3.2, "peak"),
        (4600.0, 1.2, 2.4, "peak"),
        (13500.0, 0.7, -2.0, "highshelf"),
    ],
    "outdoor-walk": [
        (150.0, 1.1, 1.4, "peak"),
        (210.0, 1.6, -2.2, "peak"),
        (3200.0, 1.1, 2.2, "peak"),
        (11500.0, 0.7, 1.2, "highshelf"),
    ],
    "bright-air": [
        (280.0, 1.5, -1.5, "peak"),
        (3600.0, 1.1, 1.8, "peak"),
        (10500.0, 0.7, 3.0, "highshelf"),
    ],
    "radio-velvet": [
        (125.0, 1.0, 2.6, "peak"),
        (290.0, 1.5, -2.4, "peak"),
        (2200.0, 1.6, -0.8, "peak"),
        (3800.0, 1.2, 1.4, "peak"),
        (11000.0, 0.7, 1.2, "highshelf"),
    ],
}

PROFILE_ALIASES: dict[str, str] = {
    "auto": "auto",
    "daily-vlog": "daily-vlog",
    "daily": "daily-vlog",
    "vlog": "daily-vlog",
    "master-polish": "master-polish",
    "vlog-master": "master-polish",
    "resolve-master": "master-polish",
    "motovlog": "motovlog",
    "moto": "motovlog",
    "moto-ride": "motovlog",
    "helmet": "motovlog",
    "moto-talk": "moto-talk",
    "outdoor-talk": "moto-talk",
    "reel": "reel",
    "short": "reel",
    "shorts": "reel",
    "personal-reel": "reel",
    "tiktok": "reel",
    "business-reel": "business-reel",
    "founder-reel": "business-reel",
    "linkedin": "business-reel",
    "saas-reel": "business-reel",
    "commercial": "business-reel",
    "podcast": "podcast",
    "voiceover": "podcast",
    "studio": "podcast",
    "talk": "podcast",
    "interview": "interview",
    "two-speaker": "interview",
    "street-interview": "interview",
    "2mic": "interview",
    "guest": "interview",
    "screencast": "screencast",
    "loom": "screencast",
    "demo": "screencast",
    "tutorial": "screencast",
    "meeting": "screencast",
    "zoom": "screencast",
    "call": "screencast",
    "salvage": "salvage",
    "extreme-noise": "salvage",
    "voice-note": "salvage",
    "whatsapp": "salvage",
    "asr-prep": "asr-prep",
    "whisper": "asr-prep",
    "transcribe": "asr-prep",
}

PROFILES: dict[str, dict[str, Any]] = {
    "daily-vlog": {
        "lufs": -15.0, "tp": -1.5, "lra": 9.0, "lowcut_hz": 80,
        "denoise_mode": "ai", "denoise_noisy": 72.0, "denoise_clean": 38.0,
        "neural_model": "sh", "eq_preset": "natural", "pro_tone": 35.0,
        "saturation": 10.0, "declick": "small", "click_sens": 45.0,
        "comp_ratio": 3.0, "dynaud_frame": 250, "dynaud_gauss": 13, "dynaud_max_gain": 9.0,
        "wind_tamer": False, "dereverb_pct": 0.0,
    },
    "master-polish": {
        "lufs": -15.0, "tp": -1.5, "lra": 9.5, "lowcut_hz": 75,
        "denoise_mode": "ai", "denoise_noisy": 42.0, "denoise_clean": 20.0,
        "neural_model": "mp", "eq_preset": "natural", "pro_tone": 25.0,
        "saturation": 8.0, "declick": "small", "click_sens": 35.0,
        "comp_ratio": 2.5, "dynaud_frame": 350, "dynaud_gauss": 17, "dynaud_max_gain": 7.0,
        "wind_tamer": False, "dereverb_pct": 0.0,
    },
    "motovlog": {
        "lufs": -14.5, "tp": -1.5, "lra": 9.0, "lowcut_hz": 120,
        "denoise_mode": "ai", "denoise_noisy": 48.0, "denoise_clean": 30.0,
        "neural_model": "bd", "eq_preset": "helmet-clear", "pro_tone": 40.0,
        "saturation": 8.0, "declick": "large", "click_sens": 45.0,
        "comp_ratio": 3.2, "dynaud_frame": 250, "dynaud_gauss": 13, "dynaud_max_gain": 10.0,
        "wind_tamer": True, "dereverb_pct": 0.0,
    },
    "moto-talk": {
        "lufs": -15.0, "tp": -1.5, "lra": 8.5, "lowcut_hz": 95,
        "denoise_mode": "ai", "denoise_noisy": 75.0, "denoise_clean": 45.0,
        "neural_model": "bd", "eq_preset": "outdoor-walk", "pro_tone": 45.0,
        "saturation": 12.0, "declick": "small", "click_sens": 50.0,
        "comp_ratio": 3.0, "dynaud_frame": 220, "dynaud_gauss": 11, "dynaud_max_gain": 9.5,
        "wind_tamer": True, "dereverb_pct": 0.0,
    },
    "reel": {
        "lufs": -14.0, "tp": -1.5, "lra": 7.0, "lowcut_hz": 90,
        "denoise_mode": "ai", "denoise_noisy": 82.0, "denoise_clean": 48.0,
        "neural_model": "sh", "eq_preset": "crisp-reel", "pro_tone": 50.0,
        "saturation": 20.0, "declick": "small", "click_sens": 55.0,
        "comp_ratio": 3.2, "dynaud_frame": 200, "dynaud_gauss": 11, "dynaud_max_gain": 8.5,
        "wind_tamer": False, "dereverb_pct": 15.0,
    },
    "business-reel": {
        "lufs": -14.0, "tp": -1.5, "lra": 6.5, "lowcut_hz": 85,
        "denoise_mode": "ai", "denoise_noisy": 88.0, "denoise_clean": 58.0,
        "neural_model": "mp", "eq_preset": "authority", "pro_tone": 60.0,
        "saturation": 25.0, "declick": "small", "click_sens": 60.0,
        "comp_ratio": 3.2, "dynaud_frame": 200, "dynaud_gauss": 11, "dynaud_max_gain": 8.0,
        "wind_tamer": False, "dereverb_pct": 30.0,
    },
    "podcast": {
        "lufs": -16.0, "tp": -1.5, "lra": 8.0, "lowcut_hz": 80,
        "denoise_mode": "ai", "denoise_noisy": 90.0, "denoise_clean": 60.0,
        "neural_model": "mp", "eq_preset": "podcast-warm", "pro_tone": 55.0,
        "saturation": 30.0, "declick": "small", "click_sens": 65.0,
        "comp_ratio": 3.0, "dynaud_frame": 250, "dynaud_gauss": 13, "dynaud_max_gain": 7.5,
        "wind_tamer": False, "dereverb_pct": 25.0,
    },
    "interview": {
        "lufs": -15.0, "tp": -1.5, "lra": 7.5, "lowcut_hz": 85,
        "denoise_mode": "ai", "denoise_noisy": 84.0, "denoise_clean": 52.0,
        "neural_model": "mp", "eq_preset": "broadcast", "pro_tone": 50.0,
        "saturation": 20.0, "declick": "small", "click_sens": 55.0,
        "comp_ratio": 3.5, "dynaud_frame": 150, "dynaud_gauss": 7, "dynaud_max_gain": 14.0,
        "wind_tamer": False, "dereverb_pct": 25.0,
    },
    "screencast": {
        "lufs": -14.5, "tp": -1.5, "lra": 7.0, "lowcut_hz": 90,
        "denoise_mode": "hybrid", "denoise_noisy": 88.0, "denoise_clean": 62.0,
        "neural_model": "mp", "eq_preset": "de-boxy", "pro_tone": 55.0,
        "saturation": 15.0, "declick": "large", "click_sens": 75.0,
        "comp_ratio": 3.2, "dynaud_frame": 200, "dynaud_gauss": 11, "dynaud_max_gain": 9.0,
        "wind_tamer": False, "dereverb_pct": 35.0,
    },
    "salvage": {
        "lufs": -15.0, "tp": -1.5, "lra": 7.5, "lowcut_hz": 105,
        "denoise_mode": "hybrid", "denoise_noisy": 94.0, "denoise_clean": 75.0,
        "neural_model": "cb", "eq_preset": "de-boxy", "pro_tone": 60.0,
        "saturation": 15.0, "declick": "large", "click_sens": 70.0,
        "comp_ratio": 3.5, "dynaud_frame": 180, "dynaud_gauss": 9, "dynaud_max_gain": 11.0,
        "wind_tamer": True, "dereverb_pct": 40.0,
    },
    "asr-prep": {
        "lufs": -16.0, "tp": -1.0, "lra": 7.0, "lowcut_hz": 100,
        "denoise_mode": "ai", "denoise_noisy": 85.0, "denoise_clean": 60.0,
        "neural_model": "cb", "eq_preset": "helmet-clear", "pro_tone": 40.0,
        "saturation": 0.0, "declick": "small", "click_sens": 50.0,
        "comp_ratio": 3.0, "dynaud_frame": 200, "dynaud_gauss": 11, "dynaud_max_gain": 12.0,
        "wind_tamer": True, "dereverb_pct": 0.0,
    },
}

_EBUR128_I = re.compile(r"Integrated loudness:\s*\n\s*I:\s*([-0-9.]+)\s*LUFS")
_EBUR128_LRA = re.compile(r"Loudness range:\s*\n\s*LRA:\s*([-0-9.]+)\s*LU")
_EBUR128_PEAK = re.compile(r"True peak:\s*\n\s*Peak:\s*([-0-9.]+)\s*dBFS")


@dataclass
class MediaProbe:
    path: str
    duration_sec: float
    has_video: bool
    has_audio: bool
    video_codec: str | None
    audio_codec: str | None
    width: int | None
    height: int | None
    sample_rate: int | None
    channels: int | None
    audio_streams_count: int = 0


@dataclass
class StereoDiagnosis:
    layout: str  # "mono" | "balanced-stereo" | "left-only" | "right-only" | "split-2mic"
    left_rms_dbfs: float | None
    right_rms_dbfs: float | None
    lr_diff_db: float
    lr_correlation: float
    recommended_fix: str  # "none" | "center-left" | "center-right" | "balance-split-2mic"


@dataclass
class AcousticAnalysis:
    media: MediaProbe
    stereo: StereoDiagnosis
    is_ambient_broll: bool
    speech_activity_pct: float
    best_speech_window: tuple[float, float]
    integrated_lufs: float | None
    lra_lu: float | None
    true_peak_dbfs: float | None
    speech_rms_dbfs: float
    noise_floor_dbfs: float
    estimated_snr_db: float
    best_noise_window: tuple[float, float]
    detected_hum_hz: int | None
    hum_prominence_db: float
    wind_rumble_level: str
    sub_energy_ratio_db: float
    clipped_samples: int
    needs_declip: bool
    click_density_per_sec: float
    recommended_declick: str
    sibilance_ratio_db: float
    recommended_deesser_pct: float
    spectral_bands_rel_db: dict[str, float]
    pro_tone_adjustments: list[dict[str, float]]
    recommended_profile: str
    recommendation_reasons: list[str] = field(default_factory=list)


def _bin(name: str) -> str:
    p = shutil.which(name)
    if not p:
        raise RuntimeError(f"Required binary '{name}' not found on PATH.")
    return p


def _run(cmd: list[str], timeout: float = 1800.0) -> subprocess.CompletedProcess[str]:
    res = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=timeout)
    if res.returncode != 0:
        tail = " | ".join((res.stderr or "").strip().splitlines()[-6:])
        raise RuntimeError(f"Command failed ({res.returncode}): {' '.join(cmd[:4])} ... -> {tail}")
    return res


def probe_media_file(path: Path) -> MediaProbe:
    res = _run([
        _bin("ffprobe"), "-v", "error",
        "-show_entries", "format=duration:stream=codec_type,codec_name,width,height,sample_rate,channels",
        "-of", "json", str(path),
    ])
    data = json.loads(res.stdout)
    streams = data.get("streams", [])
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]
    v_stream = v_streams[0] if v_streams else None
    a_stream = a_streams[0] if a_streams else None

    dur_raw = data.get("format", {}).get("duration")
    dur = float(dur_raw) if dur_raw not in (None, "N/A", "") else 0.0

    return MediaProbe(
        path=str(path),
        duration_sec=round(dur, 4),
        has_video=v_stream is not None,
        has_audio=a_stream is not None,
        video_codec=v_stream.get("codec_name") if v_stream else None,
        audio_codec=a_stream.get("codec_name") if a_stream else None,
        width=int(v_stream["width"]) if v_stream and v_stream.get("width") else None,
        height=int(v_stream["height"]) if v_stream and v_stream.get("height") else None,
        sample_rate=int(a_stream["sample_rate"]) if a_stream and a_stream.get("sample_rate") else None,
        channels=int(a_stream["channels"]) if a_stream and a_stream.get("channels") else None,
        audio_streams_count=len(a_streams),
    )


def measure_ebur128(path: Path) -> dict[str, float | None]:
    res = _run([
        _bin("ffmpeg"), "-hide_banner", "-i", str(path),
        "-vn", "-af", "ebur128=peak=true", "-f", "null", "-",
    ])
    txt = (res.stderr or "") + "\n" + (res.stdout or "")

    def _last(pat: re.Pattern[str]) -> float | None:
        m = pat.findall(txt)
        if not m:
            return None
        val = float(m[-1])
        return round(val, 2) if math.isfinite(val) and val > -70.0 else None

    return {
        "integrated_lufs": _last(_EBUR128_I),
        "lra_lu": _last(_EBUR128_LRA),
        "true_peak_dbfs": _last(_EBUR128_PEAK),
    }


def _dbfs(rms: float) -> float:
    return round(20.0 * math.log10(max(rms, 1e-9)), 2)


def _extract_analysis_audio(path: Path, media: MediaProbe, sr: int = 48000) -> tuple[np.ndarray, float]:
    """Extract float32 audio (preserving up to 2 channels for stereo L/R diagnostics).
    Samples up to 3 representative 60s windows on files > 180s for < 2s speed."""
    ff = _bin("ffmpeg")
    out_ch = "2" if (media.channels or 1) >= 2 else "1"
    dur = media.duration_sec
    with tempfile.TemporaryDirectory(prefix="vc-ana-") as td:
        if dur <= 180.0 or dur <= 0:
            wav_p = Path(td) / "full.wav"
            _run([ff, "-hide_banner", "-v", "error", "-y", "-i", str(path),
                  "-vn", "-ac", out_ch, "-ar", str(sr), "-c:a", "pcm_f32le", str(wav_p)])
            audio, _ = sf.read(str(wav_p), dtype="float32")
            return audio, 0.0

        offsets = [
            min(5.0, dur * 0.05),
            max(0.0, dur * 0.45 - 30.0),
            max(0.0, dur * 0.80 - 30.0),
        ]
        chunks: list[np.ndarray] = []
        for idx, off in enumerate(offsets):
            wav_p = Path(td) / f"seg{idx}.wav"
            _run([ff, "-hide_banner", "-v", "error", "-y",
                  "-ss", f"{off:.2f}", "-t", "60", "-i", str(path),
                  "-vn", "-ac", out_ch, "-ar", str(sr), "-c:a", "pcm_f32le", str(wav_p)])
            seg, _ = sf.read(str(wav_p), dtype="float32")
            if len(seg) > 0:
                chunks.append(seg)
        if not chunks:
            return np.zeros(sr, dtype=np.float32), 0.0
        return np.concatenate(chunks, axis=0), offsets[0]


def diagnose_stereo(raw_audio: np.ndarray) -> tuple[StereoDiagnosis, np.ndarray]:
    """Inspect L vs R channels for dead single-ear lav mics or split-track 2-mic recordings,
    and return (StereoDiagnosis, active_mono_signal_for_spectral_analysis)."""
    if raw_audio.ndim == 1 or raw_audio.shape[1] == 1:
        mono = raw_audio if raw_audio.ndim == 1 else raw_audio[:, 0]
        return StereoDiagnosis("mono", None, None, 0.0, 1.0, "none"), mono

    left = raw_audio[:, 0]
    right = raw_audio[:, 1]
    l_rms = float(np.sqrt(np.mean(left * left) + 1e-18))
    r_rms = float(np.sqrt(np.mean(right * right) + 1e-18))
    l_db = _dbfs(l_rms)
    r_db = _dbfs(r_rms)
    diff_db = round(abs(l_db - r_db), 2)

    # Compute correlation on non-silent samples
    energy_mask = (np.abs(left) + np.abs(right)) > 1e-4
    if np.sum(energy_mask) > 256:
        l_act, r_act = left[energy_mask], right[energy_mask]
        denom = float(np.std(l_act) * np.std(r_act))
        corr = round(float(np.mean((l_act - np.mean(l_act)) * (r_act - np.mean(r_act))) / denom), 3) if denom > 1e-12 else 1.0
    else:
        corr = 1.0

    # Case A: Dead channel (e.g. Left-only or Right-only wireless lav mic recorded in stereo)
    if diff_db >= 18.0 and max(l_db, r_db) > -55.0:
        if l_db > r_db:
            return StereoDiagnosis("left-only", l_db, r_db, diff_db, corr, "center-left"), left
        return StereoDiagnosis("right-only", l_db, r_db, diff_db, corr, "center-right"), right

    # Case B: Split-track dual-lav stereo (L=Host, R=Guest -> independent uncorrelated channels)
    if corr < 0.22 and l_db > -48.0 and r_db > -48.0:
        mono = 0.707 * (left + right)
        return StereoDiagnosis("split-2mic", l_db, r_db, diff_db, corr, "balance-split-2mic"), mono.astype(np.float32)

    mono = 0.5 * (left + right)
    return StereoDiagnosis("balanced-stereo", l_db, r_db, diff_db, corr, "none"), mono.astype(np.float32)


def analyze_acoustics(path: Path) -> AcousticAnalysis:
    media = probe_media_file(path)
    if not media.has_audio:
        raise RuntimeError(f"File has no audio stream: {path}")

    loud = measure_ebur128(path)
    sr = 48000
    raw_x, first_off = _extract_analysis_audio(path, media, sr=sr)
    if len(raw_x) < sr // 4:
        pad_shape = (sr // 2,) if raw_x.ndim == 1 else (sr // 2, raw_x.shape[1])
        raw_x = np.concatenate([raw_x, np.zeros(pad_shape, dtype=np.float32)], axis=0)

    stereo_diag, x = diagnose_stereo(raw_x)
    actual_dur = media.duration_sec if media.duration_sec > 0 else round(len(x) / sr, 4)
    if media.duration_sec <= 0:
        media.duration_sec = actual_dur

    # 1. Clipping & transient mouth-click detection
    clipped = int(np.sum(np.abs(raw_x) >= 0.985))
    needs_declip = clipped >= 8 or (loud["true_peak_dbfs"] is not None and loud["true_peak_dbfs"] >= -0.2)

    sos_hp3k = sps.butter(2, 3000.0 / (sr * 0.5), btype="highpass", output="sos")
    x_hp = sps.sosfilt(sos_hp3k, x)
    d2 = np.abs(np.diff(x_hp, n=2))
    med_d2 = float(np.median(d2)) + 1e-8
    spike_idx = np.flatnonzero(d2 > (med_d2 * 14.0))
    min_gap = int(0.008 * sr)
    distinct_clicks = 0
    last_i = -min_gap * 2
    for idx in spike_idx:
        if idx - last_i >= min_gap:
            distinct_clicks += 1
            last_i = int(idx)
    analyzed_sec = max(len(x) / sr, 0.5)
    click_density = round(distinct_clicks / analyzed_sec, 2)

    # 2. Frame-wise Speech vs Noise Floor, Speech Activity Ratio & Best Windows
    frame_len = int(0.020 * sr)
    n_frames = max(1, len(x) // frame_len)
    frames = x[: n_frames * frame_len].reshape(n_frames, frame_len)
    frame_rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    live_rms = frame_rms[frame_rms > 1e-6]
    if len(live_rms) < 10:
        live_rms = frame_rms

    noise_rms = float(np.percentile(live_rms, 12))
    speech_rms = float(np.percentile(live_rms, 88))
    noise_dbfs = _dbfs(noise_rms)
    speech_dbfs = _dbfs(speech_rms)
    snr_db = round(max(0.0, speech_dbfs - noise_dbfs), 1)

    # Speech activity detection & ambient/silent B-roll safeguard
    active_thresh = max(noise_rms * 2.5, 10.0 ** (-48.0 / 20.0))
    active_mask = frame_rms >= active_thresh
    speech_activity_pct = round(100.0 * float(np.mean(active_mask)), 1)
    is_ambient_broll = (
        speech_dbfs <= -48.0
        or (loud["integrated_lufs"] is None)
        or (loud["integrated_lufs"] <= -48.0)
        or (speech_activity_pct < 2.5 and snr_db < 6.0)
    )

    first_chunk_frames = min(n_frames, int(min(actual_dur, 60.0 if actual_dur > 180 else actual_dur) / 0.020))
    win_f = max(5, min(30, first_chunk_frames // 4))  # 0.6s quiet window
    best_start_sec, best_end_sec = 0.0, min(0.6, actual_dur)
    best_sp_start, best_sp_end = 0.0, min(10.0, actual_dur)
    if first_chunk_frames > win_f:
        csum = np.convolve(frame_rms[:first_chunk_frames], np.ones(win_f) / win_f, mode="valid")
        valid_quiet = np.where(csum > 1e-6)[0]
        best_idx = int(valid_quiet[np.argmin(csum[valid_quiet])]) if len(valid_quiet) > 0 else int(np.argmin(csum))
        best_start_sec = round(first_off + best_idx * 0.020, 3)
        best_end_sec = round(min(actual_dur, best_start_sec + win_f * 0.020), 3)

        sp_win_f = min(first_chunk_frames - 1, int(min(10.0, actual_dur * 0.8) / 0.020))
        if sp_win_f >= 10:
            sp_sum = np.convolve(frame_rms[:first_chunk_frames], np.ones(sp_win_f) / sp_win_f, mode="valid")
            sp_idx = int(np.argmax(sp_sum))
            best_sp_start = round(first_off + sp_idx * 0.020, 3)
            best_sp_end = round(min(actual_dur, best_sp_start + sp_win_f * 0.020), 3)

    # 3. 1 Hz Welch PSD for 50 / 60 Hz Mains Hum + Harmonics
    nperseg = min(len(x), sr)
    freqs, psd = sps.welch(x, fs=sr, nperseg=nperseg)
    psd_db = 10.0 * np.log10(np.maximum(psd, 1e-18))

    def _hum_score(base_hz: float) -> float:
        prominences: list[float] = []
        for mult in (1, 2, 3):
            f_t = base_hz * mult
            peak_mask = (freqs >= f_t - 1.5) & (freqs <= f_t + 1.5)
            flank_mask = ((freqs >= f_t - 14.0) & (freqs < f_t - 3.5)) | ((freqs > f_t + 3.5) & (freqs <= f_t + 14.0))
            if np.any(peak_mask) and np.any(flank_mask):
                p_val = float(np.max(psd_db[peak_mask]))
                f_val = float(np.median(psd_db[flank_mask]))
                prominences.append(max(0.0, p_val - f_val))
        return round(prominences[0] + 0.45 * sum(prominences[1:]), 2) if prominences else 0.0

    score_50 = _hum_score(50.0)
    score_60 = _hum_score(60.0)
    detected_hum: int | None = None
    hum_prom = max(score_50, score_60)
    if hum_prom >= 9.5:
        detected_hum = 50 if score_50 >= score_60 else 60

    # 4. Wind / Sub-Rumble & Active-Speech Spectral Balance (Auto Pro Tone)
    speech_frames = frames[active_mask]
    speech_sig = speech_frames.reshape(-1) if len(speech_frames) >= 10 else x
    f_sp, psd_sp = sps.welch(speech_sig, fs=sr, nperseg=min(len(speech_sig), 4096))

    def _band_db(lo: float, hi: float, f_arr: np.ndarray = f_sp, p_arr: np.ndarray = psd_sp) -> float:
        m = (f_arr >= lo) & (f_arr < hi)
        if not np.any(m):
            return -120.0
        df = float(f_arr[1] - f_arr[0]) if len(f_arr) > 1 else 1.0
        energy = float(np.sum(p_arr[m]) * df)
        return round(10.0 * math.log10(max(energy, 1e-18)), 2)

    core_db = _band_db(200.0, 2500.0)
    sub_db = _band_db(25.0, 115.0, freqs, psd)
    sub_ratio = round(sub_db - core_db, 2)
    if sub_ratio >= -1.5:
        wind_level = "heavy"
    elif sub_ratio >= -6.5:
        wind_level = "moderate"
    else:
        wind_level = "none"

    bands_rel = {
        "warmth_100_220": round(_band_db(100.0, 220.0) - core_db, 2),
        "boxy_240_480": round(_band_db(240.0, 480.0) - core_db, 2),
        "nasal_700_1300": round(_band_db(700.0, 1300.0) - core_db, 2),
        "clarity_2200_4800": round(_band_db(2200.0, 4800.0) - core_db, 2),
        "sibilance_5500_8800": round(_band_db(5500.0, 8800.0) - core_db, 2),
        "air_10000_15500": round(_band_db(10000.0, 15500.0) - core_db, 2),
    }

    pro_tone_adj: list[dict[str, float]] = []
    if not is_ambient_broll:
        warmth_delta = float(np.clip(-4.5 - bands_rel["warmth_100_220"], -2.5, 2.8))
        if abs(warmth_delta) >= 0.5:
            pro_tone_adj.append({"freq": 150.0, "q": 1.0, "gain_db": round(warmth_delta, 2)})

        boxy_excess = bands_rel["boxy_240_480"] - (-5.5)
        if boxy_excess > 0.6:
            pro_tone_adj.append({"freq": 300.0, "q": 1.5, "gain_db": round(-float(np.clip(boxy_excess * 0.7, 0.6, 3.5)), 2)})

        clarity_delta = float(np.clip(-11.5 - bands_rel["clarity_2200_4800"], -2.2, 3.2))
        if abs(clarity_delta) >= 0.5:
            pro_tone_adj.append({"freq": 3300.0, "q": 1.0, "gain_db": round(clarity_delta, 2)})

        # Avoid boosting non-existent air on narrowband <= 24 kHz voice notes (WhatsApp .opus/.ogg)
        src_sr = media.sample_rate or 48000
        if src_sr >= 32000 and wind_level != "heavy":
            air_delta = float(np.clip(-22.0 - bands_rel["air_10000_15500"], -2.0, 2.8))
            if abs(air_delta) >= 0.6:
                pro_tone_adj.append({"freq": 11500.0, "q": 0.7, "gain_db": round(air_delta, 2)})

    sib_rel = bands_rel["sibilance_5500_8800"]
    if sib_rel > -13.0:
        deess_pct = 55.0
    elif sib_rel > -17.5:
        deess_pct = 35.0
    elif sib_rel > -22.0:
        deess_pct = 20.0
    else:
        deess_pct = 12.0

    rec_declick = "large" if (wind_level == "heavy" or click_density >= 8.0) else "small"

    # 5. Smart 12-Profile Content Auto-Classifier
    reasons: list[str] = []
    name_low = path.name.lower()
    path_low = str(path).lower()
    ext_low = path.suffix.lower()
    is_vertical = bool(media.width and media.height and media.height > media.width)
    src_sr = media.sample_rate or 48000

    if stereo_diag.layout == "split-2mic":
        rec_profile = "interview"
        reasons.append("Detected split-track dual-lav stereo (L=Speaker 1, R=Speaker 2) -> interview profile.")
    elif ext_low in {".opus", ".ogg"} or src_sr <= 24000 or (snr_db < 9.0 and not is_ambient_broll and wind_level != "heavy"):
        rec_profile = "salvage"
        reasons.append(f"Narrowband ({src_sr} Hz) voice-note or severe noise floor (SNR {snr_db} dB) -> salvage rescue.")
    elif any(k in path_low for k in ("loom", "zoom", "screencast", "screen-recording", "tutorial", "walkthrough")):
        rec_profile = "screencast"
        reasons.append("Detected screen recording / meeting / demo -> screencast (keyboard de-click + fan hybrid).")
    elif "moto" in path_low or (name_low.startswith("dji_") and wind_level == "heavy"):
        rec_profile = "motovlog"
        reasons.append("Detected motorcycle/action-cam signature or heavy wind/engine low-end.")
    elif is_vertical:
        if any(k in path_low for k in ("linkedin", "founder", "business", "saas", "startup", "product", "commercial", "company")):
            rec_profile = "business-reel"
            reasons.append("Vertical 9:16 video in business/founder context -> business-reel (-14 LUFS, authority tone).")
        else:
            rec_profile = "reel"
            reasons.append("Vertical 9:16 video -> reel (-14 LUFS, crisp mobile speaker profile).")
    elif not media.has_video:
        if loud["lra_lu"] is not None and loud["lra_lu"] >= 11.5:
            rec_profile = "interview"
            reasons.append(f"Wide dynamic range ({loud['lra_lu']} LU) audio -> interview multi-speaker leveler.")
        else:
            rec_profile = "podcast"
            reasons.append("Audio-only recording -> podcast/voiceover standard (-16 LUFS, broadcast warmth).")
    elif name_low.endswith("-master.mp4") or "edited/daily-" in path_low:
        rec_profile = "master-polish"
        reasons.append("Detected rendered NLE master episode -> master-polish (-15 LUFS, music/outro safe).")
    elif "daily" in path_low or "vlog" in path_low:
        rec_profile = "daily-vlog"
        reasons.append("Horizontal 16:9 vlog clip -> daily-vlog (-15 LUFS, natural authenticity).")
    elif wind_level == "heavy":
        rec_profile = "motovlog"
        reasons.append("Heavy wind/vehicular sub-bass energy detected -> motovlog wind-safe profile.")
    elif any(k in path_low for k in ("startup", "product", "commercial", "demo", "pitch", "promo")):
        rec_profile = "business-reel"
        reasons.append("Business/startup video -> business-reel (-14 LUFS).")
    else:
        rec_profile = "daily-vlog"
        reasons.append("Defaulted to balanced horizontal video voice profile (daily-vlog, -15 LUFS).")

    if stereo_diag.recommended_fix != "none":
        reasons.append(f"Stereo fix queued: {stereo_diag.layout} -> {stereo_diag.recommended_fix}.")
    if is_ambient_broll:
        reasons.append("Ambient/silent B-roll detected (no active speech): loudness boost capped to prevent hiss blowup.")

    return AcousticAnalysis(
        media=media,
        stereo=stereo_diag,
        is_ambient_broll=is_ambient_broll,
        speech_activity_pct=speech_activity_pct,
        best_speech_window=(best_sp_start, best_sp_end),
        integrated_lufs=loud["integrated_lufs"],
        lra_lu=loud["lra_lu"],
        true_peak_dbfs=loud["true_peak_dbfs"],
        speech_rms_dbfs=speech_dbfs,
        noise_floor_dbfs=noise_dbfs,
        estimated_snr_db=snr_db,
        best_noise_window=(best_start_sec, best_end_sec),
        detected_hum_hz=detected_hum,
        hum_prominence_db=hum_prom,
        wind_rumble_level=wind_level,
        sub_energy_ratio_db=sub_ratio,
        clipped_samples=clipped,
        needs_declip=needs_declip,
        click_density_per_sec=click_density,
        recommended_declick=rec_declick,
        sibilance_ratio_db=sib_rel,
        recommended_deesser_pct=deess_pct,
        spectral_bands_rel_db=bands_rel,
        pro_tone_adjustments=pro_tone_adj,
        recommended_profile=rec_profile,
        recommendation_reasons=reasons,
    )


def _parse_ranges(spec: str | None) -> list[tuple[float, float]]:
    if not spec:
        return []
    out: list[tuple[float, float]] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        m = re.match(r"^([0-9.]+)\s*[-:]\s*([0-9.]+)$", part)
        if not m:
            raise ValueError(f"Invalid time range '{part}'. Expected START-END in seconds (e.g. 12.4-12.8).")
        a, b = float(m.group(1)), float(m.group(2))
        if b <= a:
            raise ValueError(f"End time must be > start time in '{part}'.")
        out.append((a, b))
    return out


def _protect_enable_expr(protect_ranges: list[tuple[float, float]]) -> str | None:
    """Build FFmpeg timeline enable expression that turns OFF speech denoise/gate during
    protected music/nasheed/SFX intervals (e.g. outro blackout music)."""
    if not protect_ranges:
        return None
    terms = [f"between(t,{a:.3f},{b:.3f})" for a, b in protect_ranges]
    return f"enable='not({'+'.join(terms)})'"


def _read_wav_slice(wav_path: Path, start_sec: float, end_sec: float) -> tuple[np.ndarray, int]:
    info = sf.info(str(wav_path))
    sr = info.samplerate
    i0 = max(0, min(info.frames, int(start_sec * sr)))
    i1 = max(i0, min(info.frames, int(end_sec * sr)))
    data, _ = sf.read(str(wav_path), start=i0, stop=i1, dtype="float32")
    return data, sr


def stream_spot_and_profile_prepass(
    in_wav: Path,
    out_wav: Path,
    *,
    spot_ranges: list[tuple[float, float]],
    room_window: tuple[float, float],
    run_profile_denoise: bool,
    noise_window: tuple[float, float],
    prop_decrease: float,
) -> None:
    """Memory-safe (< 150 MB RAM even on 3-hour podcasts!) Python pre-pass for:
      1) Room-tone crossfaded Spot-Clean
      2) Native 48 kHz Profile Spectral Gating (chunked overlap-add for long files)."""
    info = sf.info(str(in_wav))
    sr = info.samplerate
    total_frames = info.frames
    chs = info.channels

    room_clip, _ = _read_wav_slice(in_wav, room_window[0], room_window[1])
    if len(room_clip) < int(0.05 * sr):
        room_clip = np.zeros((int(0.2 * sr), chs) if chs > 1 else (int(0.2 * sr),), dtype=np.float32)

    noise_clip, _ = _read_wav_slice(in_wav, noise_window[0], noise_window[1])

    nr_mod = None
    if run_profile_denoise:
        import noisereduce as nr
        nr_mod = nr

    def _denoise_chunk(chunk: np.ndarray) -> np.ndarray:
        if not run_profile_denoise or nr_mod is None or len(chunk) < 512:
            return chunk
        has_nc = len(noise_clip) >= int(0.15 * sr)
        if chunk.ndim == 1:
            if has_nc:
                return nr_mod.reduce_noise(y=chunk, sr=sr, y_noise=noise_clip, prop_decrease=prop_decrease, stationary=True).astype(np.float32)
            return nr_mod.reduce_noise(y=chunk, sr=sr, prop_decrease=prop_decrease, stationary=False).astype(np.float32)
        out_c = []
        for c in range(chunk.shape[1]):
            nc = noise_clip[:, c] if noise_clip.ndim == 2 else noise_clip
            if has_nc:
                cl = nr_mod.reduce_noise(y=chunk[:, c], sr=sr, y_noise=nc, prop_decrease=prop_decrease, stationary=True)
            else:
                cl = nr_mod.reduce_noise(y=chunk[:, c], sr=sr, prop_decrease=prop_decrease, stationary=False)
            out_c.append(cl.astype(np.float32))
        return np.stack(out_c, axis=1)

    # Chunk size: 30s (1,440,000 frames @ 48 kHz) with 0.1s overlap for seamless STFT continuity
    block_n = 30 * sr
    overlap_n = int(0.10 * sr)

    if total_frames <= int(45 * sr):
        data, _ = sf.read(str(in_wav), dtype="float32")
        data = _apply_spot_to_buffer(data, sr, 0, spot_ranges, room_clip)
        data = _denoise_chunk(data)
        sf.write(str(out_wav), data, sr, subtype="FLOAT")
        return

    with sf.SoundFile(str(in_wav), "r") as fin, sf.SoundFile(
        str(out_wav), "w", samplerate=sr, channels=chs, subtype="FLOAT"
    ) as fout:
        pos = 0
        prev_tail: np.ndarray | None = None
        while pos < total_frames:
            read_start = max(0, pos - overlap_n) if pos > 0 else 0
            read_end = min(total_frames, pos + block_n + overlap_n)
            fin.seek(read_start)
            buf = fin.read(read_end - read_start, dtype="float32")
            buf = _apply_spot_to_buffer(buf, sr, read_start, spot_ranges, room_clip)
            proc = _denoise_chunk(buf)

            lead_trim = pos - read_start
            is_last = (pos + block_n) >= total_frames
            valid_end = len(proc) if is_last else (lead_trim + block_n)

            if prev_tail is not None and lead_trim >= overlap_n:
                # Crossfade overlap_n samples between prev_tail and proc[lead_trim - overlap_n : lead_trim]
                xf_a = prev_tail
                xf_b = proc[lead_trim - overlap_n : lead_trim]
                w = np.linspace(0.0, 1.0, len(xf_a), dtype=np.float32)
                if proc.ndim == 2:
                    w = w[:, None]
                fout.write((xf_a * (1.0 - w) + xf_b * w).astype(np.float32))

            if is_last:
                fout.write(proc[lead_trim:valid_end])
                prev_tail = None
            else:
                fout.write(proc[lead_trim : valid_end - overlap_n])
                prev_tail = proc[valid_end - overlap_n : valid_end].copy()
            pos += block_n


def _apply_spot_to_buffer(
    buf: np.ndarray,
    sr: int,
    buf_offset_frames: int,
    ranges: list[tuple[float, float]],
    room: np.ndarray,
) -> np.ndarray:
    if not ranges:
        return buf
    y = buf.copy()
    n = len(y)
    fade_n = max(16, int(0.018 * sr))
    for s_sec, e_sec in ranges:
        g0, g1 = int(s_sec * sr), int(e_sec * sr)
        i0 = max(0, g0 - buf_offset_frames)
        i1 = min(n, g1 - buf_offset_frames)
        seg_len = i1 - i0
        if seg_len <= 4:
            continue
        reps = (seg_len // len(room)) + 2
        tiled = np.tile(room, (reps,) + (1,) * (y.ndim - 1))[:seg_len].astype(np.float32)
        fn = min(fade_n, seg_len // 2)
        if fn > 1:
            t = np.linspace(0.0, math.pi / 2.0, fn, dtype=np.float32)
            win_in, win_out = np.sin(t), np.cos(t)
            if y.ndim == 2:
                win_in, win_out = win_in[:, None], win_out[:, None]
            if g0 >= buf_offset_frames:
                tiled[:fn] = y[i0 : i0 + fn] * win_out + tiled[:fn] * win_in
            if g1 <= buf_offset_frames + n:
                tiled[-fn:] = tiled[-fn:] * win_out + y[i1 - fn : i1] * win_in
        y[i0:i1] = tiled
    return y


def stream_tape_and_fx_postpass(
    in_wav: Path,
    out_wav: Path,
    *,
    sat_pct: float,
    whoosh_spec: str | None,
    echo_spec: str | None,
    fx_output: str,
) -> None:
    """Chunk-streamed analog tape warmth saturation (constant tiny RAM on 3h podcasts) +
    creative Whoosh-In / Echo Throws."""
    info = sf.info(str(in_wav))
    sr, chs, total = info.samplerate, info.channels, info.frames

    def _sat(chunk: np.ndarray) -> np.ndarray:
        if sat_pct <= 0.5:
            return chunk
        amt = float(np.clip(sat_pct / 100.0, 0.0, 1.0))
        drive = 1.0 + amt * 1.85
        norm = math.tanh(drive)
        wet = np.tanh(chunk * drive) / max(norm, 1e-6)
        mix = 0.45 * amt + 0.15
        return ((1.0 - mix) * chunk + mix * wet).astype(np.float32)

    if not whoosh_spec and not echo_spec:
        # Pure streaming saturation in 60s blocks -> near-zero RAM
        block_n = 60 * sr
        with sf.SoundFile(str(in_wav), "r") as fin, sf.SoundFile(
            str(out_wav), "w", samplerate=sr, channels=chs, subtype="FLOAT"
        ) as fout:
            for block in fin.blocks(blocksize=block_n, dtype="float32"):
                fout.write(_sat(block))
        return

    # FX throws (Reels/Hooks): load & synthesize whoosh/echo
    arr, _ = sf.read(str(in_wav), dtype="float32")
    arr = _sat(arr)
    arr = synthesize_fx_throws(arr, sr, whoosh_spec, echo_spec, output_mode=fx_output)
    sf.write(str(out_wav), arr, sr, subtype="FLOAT")


def synthesize_fx_throws(
    clean_audio: np.ndarray,
    sr: int,
    whoosh_spec: str | None,
    echo_spec: str | None,
    output_mode: str = "mix",
) -> np.ndarray:
    n = len(clean_audio)
    chs = 1 if clean_audio.ndim == 1 else clean_audio.shape[1]
    wet_total = np.zeros_like(clean_audio, dtype=np.float32)

    def _to_shape(sig_1d: np.ndarray) -> np.ndarray:
        return sig_1d if clean_audio.ndim == 1 else np.repeat(sig_1d[:, None], chs, axis=1)

    if whoosh_spec:
        parts = whoosh_spec.split(":")
        t_peak = float(parts[0])
        amt = float(parts[1]) / 100.0 if len(parts) > 1 else 0.60
        swell_n = int(0.62 * sr)
        end_idx = max(0, min(n, int(t_peak * sr)))
        start_idx = max(0, end_idx - swell_n)
        actual_n = end_idx - start_idx
        if actual_n > 64:
            rng = np.random.default_rng(42)
            noise = rng.standard_normal(actual_n).astype(np.float32)
            sos_bp = sps.butter(2, [280.0 / (sr * 0.5), 5200.0 / (sr * 0.5)], btype="bandpass", output="sos")
            whoosh = sps.sosfilt(sos_bp, noise)
            env = np.power(np.linspace(0.0, 1.0, actual_n, dtype=np.float32), 2.8)
            fade_tail = min(int(0.035 * sr), actual_n // 4)
            if fade_tail > 2:
                env[-fade_tail:] *= np.linspace(1.0, 0.0, fade_tail, dtype=np.float32)
            peak = float(np.max(np.abs(whoosh))) + 1e-6
            whoosh = (whoosh / peak) * env * (0.28 * amt)
            wet_total[start_idx:end_idx] += _to_shape(whoosh)

    if echo_spec:
        parts = echo_spec.split(":")
        rng_list = _parse_ranges(parts[0])
        style = parts[1].strip().lower() if len(parts) > 1 else "dramatic"
        if rng_list:
            w_s, w_e = rng_list[0]
            i0 = max(0, min(n, int(w_s * sr)))
            i1 = max(i0, min(n, int(w_e * sr)))
            word = clean_audio[i0:i1].copy()
            if len(word) > 32:
                mono_word = word if word.ndim == 1 else np.mean(word, axis=1)
                cfg = {
                    "dramatic": (0.320, 0.50, 0.52, (160.0, 4500.0), 0),
                    "telephone": (0.260, 0.46, 0.48, (520.0, 2800.0), 0),
                    "pitch-drop": (0.300, 0.50, 0.50, (140.0, 4200.0), 1),
                    "tape": (0.340, 0.52, 0.50, (180.0, 3200.0), 2),
                }.get(style, (0.320, 0.50, 0.52, (160.0, 4500.0), 0))
                delay_s, fb, vol, (flo, fhi), special = cfg
                sos_col = sps.butter(2, [flo / (sr * 0.5), fhi / (sr * 0.5)], btype="bandpass", output="sos")
                tap = mono_word.astype(np.float32)
                for rep in range(1, 7):
                    tap = sps.sosfilt(sos_col, tap).astype(np.float32)
                    if special == 1:
                        ratio = 1.0 + 0.045 * rep
                        tap_place = sps.resample(tap, int(len(tap) * ratio)).astype(np.float32)
                    elif special == 2:
                        tap_place = np.tanh(tap * 1.6).astype(np.float32)
                    else:
                        tap_place = tap
                    gain = vol * (fb ** (rep - 1))
                    pos = i0 + int(rep * delay_s * sr)
                    if pos >= n:
                        break
                    end_p = min(n, pos + len(tap_place))
                    wet_total[pos:end_p] += _to_shape(tap_place[: end_p - pos] * gain)

    if output_mode == "tail":
        return wet_total
    return np.clip(clean_audio + wet_total, -0.99, 0.99).astype(np.float32)


def build_ffmpeg_dsp_chain(
    *,
    analysis: AcousticAnalysis,
    profile_name: str,
    stereo_mode: str,
    denoise_mode: str,
    denoise_strength: float | None,
    neural_model: str | None,
    hum_mode: str,
    lowcut_arg: str,
    declick_mode: str,
    click_sens: float | None,
    dereverb_arg: str,
    protect_ranges: list[tuple[float, float]],
    eq_preset: str | None,
    warmth_db: float,
    clarity_db: float,
    air_db: float,
    pro_tone_pct: float | None,
    eq_10band: list[float] | None,
    deesser_arg: str,
    leveler_on: bool,
) -> tuple[str, dict[str, Any]]:
    p = PROFILES[profile_name]
    decisions: dict[str, Any] = {"profile": profile_name, "ambient_broll_protected": analysis.is_ambient_broll}
    filters: list[str] = []
    prot_expr = _protect_enable_expr(protect_ranges)
    prot_suffix = f":{prot_expr}" if prot_expr else ""

    # 0. Stereo Channel Repair (Dead single-ear lav centering & Split-Track 2-Mic balancing)
    st_action = "none"
    if stereo_mode == "center-left":
        filters.append("pan=stereo|c0=c0|c1=c0")
        st_action = "center-left"
    elif stereo_mode == "center-right":
        filters.append("pan=stereo|c0=c1|c1=c1")
        st_action = "center-right"
    elif stereo_mode == "split-2mic":
        filters.append("speechnorm=p=0.88:e=4:c=3:t=0.05:l=false,pan=stereo|c0=0.7*c0+0.7*c1|c1=0.7*c0+0.7*c1")
        st_action = "balance-split-2mic"
    elif stereo_mode == "auto":
        fix = analysis.stereo.recommended_fix
        if fix == "center-left":
            filters.append("pan=stereo|c0=c0|c1=c0")
            st_action = "auto-center-left"
        elif fix == "center-right":
            filters.append("pan=stereo|c0=c1|c1=c1")
            st_action = "auto-center-right"
        elif fix == "balance-split-2mic":
            filters.append("speechnorm=p=0.88:e=4:c=3:t=0.05:l=false,pan=stereo|c0=0.7*c0+0.7*c1|c1=0.7*c0+0.7*c1")
            st_action = "auto-balance-split-2mic"
    decisions["stereo_repair"] = st_action

    # 1. De-clip
    if analysis.needs_declip:
        filters.append("adeclip")
        decisions["declip"] = True
    else:
        decisions["declip"] = False

    # 2. Low-cut
    if lowcut_arg == "off":
        lowcut_hz = 0
    elif lowcut_arg == "auto":
        lowcut_hz = int(p["lowcut_hz"])
        if analysis.wind_rumble_level == "heavy" and lowcut_hz < 115:
            lowcut_hz = 115
        elif analysis.wind_rumble_level == "moderate" and lowcut_hz < 90:
            lowcut_hz = 90
    else:
        lowcut_hz = int(float(lowcut_arg))
    if lowcut_hz > 0:
        filters.append(f"highpass=f={lowcut_hz}:poles=2{prot_suffix}")
    decisions["lowcut_hz"] = lowcut_hz

    # 3. 50 / 60 Hz Hum + Harmonics
    hum_hz: int | None = None
    if hum_mode == "auto":
        hum_hz = analysis.detected_hum_hz
    elif hum_mode in ("50", "60"):
        hum_hz = int(hum_mode)
    if hum_hz:
        for h_mult, att_db in ((1, -24), (2, -18), (3, -14), (4, -10)):
            filters.append(f"equalizer=f={hum_hz * h_mult}:t=q:w=35:g={att_db}")
    decisions["hum_notch_hz"] = hum_hz

    # 4. De-click (Mouth clicks, keyboard clacks, pops)
    eff_declick = (p["declick"] if analysis.recommended_declick == "small" else analysis.recommended_declick) if declick_mode == "auto" else declick_mode
    sens = float(p["click_sens"] if click_sens is None else click_sens)
    if eff_declick in ("small", "large"):
        thresh = round(4.0 - 2.5 * (np.clip(sens, 0.0, 100.0) / 100.0), 2)
        if eff_declick == "small":
            filters.append(f"adeclick=w=32:o=75:t={thresh}:b=1.5{prot_suffix}")
        else:
            filters.append(f"adeclick=w=55:o=75:t={max(1.8, thresh + 0.3):.2f}:b=2.5{prot_suffix}")
    decisions["declick"] = {"mode": eff_declick, "sensitivity": sens}

    # 5. Neural RNN Speech Denoising (arnndn) — bypassed during protected music ranges!
    model_key = (neural_model or p["neural_model"]).lower()
    model_path = MODELS_DIR / f"{model_key}.rnnn"
    if not model_path.exists():
        model_path = MODELS_DIR / "sh.rnnn"

    if denoise_strength is not None:
        strength_pct = float(np.clip(denoise_strength, 0.0, 100.0))
    elif analysis.is_ambient_broll:
        strength_pct = 20.0
    else:
        alpha = float(np.clip((34.0 - analysis.estimated_snr_db) / 18.0, 0.0, 1.0))
        strength_pct = round(p["denoise_clean"] + alpha * (p["denoise_noisy"] - p["denoise_clean"]), 1)

    if denoise_mode in ("ai", "hybrid") and strength_pct > 1.0:
        nn_pct = strength_pct * (0.88 if denoise_mode == "hybrid" else 1.0)
        mix_val = round(float(np.clip(nn_pct / 100.0, 0.05, 0.96)), 3)
        safe_m = str(model_path).replace("\\", "/").replace(":", "\\:")
        filters.append(f"arnndn=m={safe_m}:mix={mix_val}{prot_suffix}")
        decisions["neural_denoise"] = {"model": model_path.name, "mix": mix_val, "mode": denoise_mode}
    else:
        decisions["neural_denoise"] = {"mode": denoise_mode, "mix": 0.0}

    # 6. Soft Room-Tail Tightener / Downward Expander (--dereverb, never a hard breath-chopping gate)
    derev_pct = float(p["dereverb_pct"] if dereverb_arg == "auto" else np.clip(float(dereverb_arg), 0.0, 100.0))
    if derev_pct >= 5.0 and not analysis.is_ambient_broll:
        # Place gentle downward expander just above the quiet noise floor to tuck slapback tails
        gate_db = float(np.clip(analysis.noise_floor_dbfs + 7.5, -52.0, -26.0))
        gate_thr = round(10.0 ** (gate_db / 20.0), 5)
        # range: 1.0 = no reduction, 0.25 = -12 dB max gentle reduction
        max_red_lin = round(float(np.clip(1.0 - 0.78 * (derev_pct / 100.0), 0.18, 0.90)), 3)
        filters.append(
            f"agate=mode=downward:threshold={gate_thr}:ratio=1.75:range={max_red_lin}:"
            f"attack=8:release=240:knee=4{prot_suffix}"
        )
    decisions["dereverb_pct"] = derev_pct

    # 7. Dynamic EQ: Wind-blast tamer & Pro-Tone boxy-room mud ducking
    eff_pro_tone = 0.0 if analysis.is_ambient_broll else float(p["pro_tone"] if pro_tone_pct is None else np.clip(pro_tone_pct, 0.0, 100.0))
    if p["wind_tamer"] or analysis.wind_rumble_level in ("moderate", "heavy"):
        filters.append(
            f"adynamicequalizer=dfrequency=165:dqfactor=1.5:tfrequency=165:tqfactor=1.4:"
            f"threshold=16:ratio=3.0:range=7:mode=cutabove:auto=adaptive{prot_suffix}"
        )
        decisions["dynamic_wind_tamer"] = True
    if eff_pro_tone >= 25.0:
        filters.append(
            f"adynamicequalizer=dfrequency=285:dqfactor=1.8:tfrequency=285:tqfactor=1.8:"
            f"threshold=18:ratio=2.2:range=4.5:mode=cutabove:auto=adaptive{prot_suffix}"
        )

    # 8. Voice EQ Preset + Auto Pro-Tone Curve + Macro Knobs + 10-Band EQ
    chosen_preset = (eq_preset or p["eq_preset"]).lower()
    if chosen_preset not in EQ_PRESETS:
        raise ValueError(f"Unknown EQ preset '{chosen_preset}'. Choose from: {', '.join(EQ_PRESETS)}")

    if not analysis.is_ambient_broll:
        for freq, q_val, gain_db, ftype in EQ_PRESETS[chosen_preset]:
            if abs(gain_db) >= 0.1:
                t_flag = "h" if ftype == "highshelf" else "q"
                filters.append(f"equalizer=f={freq:g}:t={t_flag}:w={q_val:g}:g={gain_db:g}{prot_suffix}")

        if eff_pro_tone > 0.0:
            scale = eff_pro_tone / 100.0
            for adj in analysis.pro_tone_adjustments:
                g = round(adj["gain_db"] * scale, 2)
                if abs(g) >= 0.25:
                    t_flag = "h" if adj["freq"] >= 10000 else "q"
                    filters.append(f"equalizer=f={adj['freq']:g}:t={t_flag}:w={adj['q']:g}:g={g:g}{prot_suffix}")

    if abs(warmth_db) >= 0.1:
        filters.append(f"equalizer=f=155:t=q:w=0.95:g={warmth_db:g}")
    if abs(clarity_db) >= 0.1:
        filters.append(f"equalizer=f=3200:t=q:w=1.05:g={clarity_db:g}")
    if abs(air_db) >= 0.1:
        filters.append(f"equalizer=f=11500:t=h:w=0.70:g={air_db:g}")

    if eq_10band:
        for freq_c, g_val in zip(ISO_10BAND_HZ, eq_10band):
            if abs(g_val) >= 0.1:
                filters.append(f"equalizer=f={freq_c:g}:t=q:w=1.41:g={g_val:g}")

    decisions["eq"] = {
        "preset": chosen_preset,
        "pro_tone_pct": eff_pro_tone,
        "warmth_db": warmth_db,
        "clarity_db": clarity_db,
        "air_db": air_db,
    }

    # 9. Adaptive De-Esser
    deess_pct = 0.0 if analysis.is_ambient_broll else (
        analysis.recommended_deesser_pct if deesser_arg == "auto" else float(np.clip(float(deesser_arg), 0.0, 100.0))
    )
    if deess_pct >= 5.0:
        intensity = round(float(np.clip(deess_pct / 100.0, 0.05, 0.85)), 2)
        filters.append(f"deesser=i={intensity}:m=0.50:f=0.52:s=o{prot_suffix}")
    decisions["deesser_pct"] = deess_pct

    # 10. Smooth Voice Leveler (bypassed on silent/ambient-only B-roll so noise isn't pumped!)
    eff_leveler = leveler_on and not analysis.is_ambient_broll
    if eff_leveler:
        ratio = p["comp_ratio"]
        df_ms = p["dynaud_frame"]
        dg = p["dynaud_gauss"]
        max_g = p["dynaud_max_gain"]
        # Use threshold bound `b=1` / `s` protection via moderate max gain; faster window for `interview`
        filters.append(f"acompressor=threshold=-22dB:ratio={ratio:g}:attack=8:release=120:knee=4:makeup=2dB")
        filters.append(f"dynaudnorm=f={df_ms}:g={dg}:p=0.90:m={max_g:g}{prot_suffix}")
    decisions["leveler"] = eff_leveler
    decisions["protected_ranges"] = protect_ranges

    out_sr = 16000 if profile_name == "asr-prep" else 48000
    filters.append(f"aresample={out_sr}")
    return ",".join(filters), decisions


def two_pass_loudnorm_to_wav(
    in_wav: Path,
    out_wav: Path,
    *,
    target_lufs: float,
    target_tp: float,
    target_lra: float,
    sample_rate: int,
    mono: bool,
    pcm_codec: str,
    is_ambient_broll: bool = False,
) -> dict[str, Any]:
    ff = _bin("ffmpeg")
    limit_lin = round(10.0 ** ((target_tp - 0.75) / 20.0), 4)
    ch_args = ["-ac", "1"] if mono else []

    if is_ambient_broll:
        # Never boost silent/ambient-only B-roll up to -14 LUFS! Just protect true peak ceiling.
        _run([
            ff, "-hide_banner", "-v", "error", "-y", "-i", str(in_wav),
            "-af", f"aresample={sample_rate},alimiter=limit={limit_lin}:level=false",
            *ch_args, "-ar", str(sample_rate), "-c:a", pcm_codec, str(out_wav),
        ])
        return {"ambient_broll_gain_capped": True}

    res1 = subprocess.run([
        ff, "-hide_banner", "-i", str(in_wav),
        "-af", f"loudnorm=I={target_lufs:g}:TP={target_tp:g}:LRA={target_lra:g}:print_format=json",
        "-f", "null", "-",
    ], capture_output=True, text=True, errors="replace", check=False)
    txt1 = res1.stderr or ""
    m_json = re.search(r"\{\s*\"input_i\"[\s\S]*?\}", txt1)

    if m_json:
        stats = json.loads(m_json.group(0))
        in_i = float(stats["input_i"])
        if math.isfinite(in_i) and in_i > -65.0:
            ln_filter = (
                f"loudnorm=I={target_lufs:g}:TP={target_tp:g}:LRA={target_lra:g}:"
                f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
                f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
                f"offset={stats['target_offset']}:linear=true,"
                f"aresample={sample_rate},alimiter=limit={limit_lin}:level=false"
            )
            _run([
                ff, "-hide_banner", "-v", "error", "-y", "-i", str(in_wav),
                "-af", ln_filter, *ch_args, "-ar", str(sample_rate), "-c:a", pcm_codec, str(out_wav),
            ])
            return stats

    fallback_af = f"aresample={sample_rate},alimiter=limit={limit_lin}:level=false"
    _run([
        ff, "-hide_banner", "-v", "error", "-y", "-i", str(in_wav),
        "-af", fallback_af, *ch_args, "-ar", str(sample_rate), "-c:a", pcm_codec, str(out_wav),
    ])
    return {"fallback_quiet_limiter_only": True}


def lock_exact_wav_duration(wav_path: Path, target_duration_sec: float) -> int:
    info = sf.info(str(wav_path))
    if target_duration_sec <= 0:
        return info.frames
    sr = info.samplerate
    target_frames = int(round(target_duration_sec * sr))
    if info.frames == target_frames:
        return target_frames
    # For very long files (> 45s), only adjust if frame count differs, streaming safely
    if total_mb := (info.frames * info.channels * 4) / (1024 * 1024) > 256:
        tmp_p = wav_path.with_suffix(".trim.wav")
        written = 0
        with sf.SoundFile(str(wav_path), "r") as fin, sf.SoundFile(
            str(tmp_p), "w", samplerate=sr, channels=info.channels, subtype=info.subtype
        ) as fout:
            for blk in fin.blocks(blocksize=60 * sr, dtype="float32"):
                need = target_frames - written
                if need <= 0:
                    break
                take = blk[:need]
                fout.write(take)
                written += len(take)
            if written < target_frames:
                pad_n = target_frames - written
                pad_shape = (pad_n, info.channels) if info.channels > 1 else (pad_n,)
                fout.write(np.zeros(pad_shape, dtype=np.float32))
        shutil.move(str(tmp_p), str(wav_path))
        return target_frames

    data, _ = sf.read(str(wav_path), dtype="float32")
    if len(data) > target_frames:
        data = data[:target_frames]
    elif len(data) < target_frames:
        pad_n = target_frames - len(data)
        pad_shape = (pad_n,) if data.ndim == 1 else (pad_n, data.shape[1])
        data = np.concatenate([data, np.zeros(pad_shape, dtype=np.float32)], axis=0)
    sf.write(str(wav_path), data, sr, subtype=info.subtype)
    return target_frames


def encode_final_output(
    *,
    ff: str,
    in_path: Path,
    mastered_wav: Path,
    out_path: Path,
    want_video: bool,
) -> None:
    """Export to any audio/video container cleanly (.mp4, .mov, .mkv, .webm, .wav, .mp3, .m4a, .aac, .flac, .ogg, .opus, .aiff)."""
    out_ext = out_path.suffix.lower()
    if want_video:
        if out_ext == ".webm":
            _run([
                ff, "-hide_banner", "-v", "error", "-y",
                "-i", str(in_path), "-i", str(mastered_wav),
                "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "0",
                "-c:v", "copy", "-c:a", "libopus", "-b:a", "192k", str(out_path),
            ])
        elif out_ext == ".mkv":
            _run([
                ff, "-hide_banner", "-v", "error", "-y",
                "-i", str(in_path), "-i", str(mastered_wav),
                "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000", str(out_path),
            ])
        else:
            _run([
                ff, "-hide_banner", "-v", "error", "-y",
                "-i", str(in_path), "-i", str(mastered_wav),
                "-map", "0:v:0", "-map", "1:a:0", "-map_metadata", "0",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                "-movflags", "+faststart", str(out_path),
            ])
        return

    if out_ext == ".wav":
        shutil.copy2(mastered_wav, out_path)
    elif out_ext == ".mp3":
        _run([ff, "-hide_banner", "-v", "error", "-y", "-i", str(mastered_wav),
              "-c:a", "libmp3lame", "-b:a", "320k", str(out_path)])
    elif out_ext in {".m4a", ".aac"}:
        mov_flags = ["-movflags", "+faststart"] if out_ext == ".m4a" else []
        _run([ff, "-hide_banner", "-v", "error", "-y", "-i", str(mastered_wav),
              "-c:a", "aac", "-b:a", "256k", *mov_flags, str(out_path)])
    elif out_ext == ".flac":
        _run([ff, "-hide_banner", "-v", "error", "-y", "-i", str(mastered_wav),
              "-c:a", "flac", str(out_path)])
    elif out_ext in {".opus", ".ogg"}:
        _run([ff, "-hide_banner", "-v", "error", "-y", "-i", str(mastered_wav),
              "-c:a", "libopus", "-b:a", "160k", str(out_path)])
    elif out_ext in {".aiff", ".aif"}:
        _run([ff, "-hide_banner", "-v", "error", "-y", "-i", str(mastered_wav),
              "-c:a", "pcm_s24be", str(out_path)])
    else:
        shutil.copy2(mastered_wav, out_path)


def default_output_path(in_path: Path, profile_name: str, wav_only: bool, fx_output: str) -> Path:
    if fx_output == "tail":
        return in_path.with_name(f"{in_path.stem}-fx-tail.wav")
    if wav_only or profile_name == "asr-prep":
        suffix = "asr-16k" if profile_name == "asr-prep" else "clean"
        return in_path.with_name(f"{in_path.stem}-{suffix}.wav")
    ext = in_path.suffix.lower()
    if ext in VIDEO_EXTS:
        out_ext = ".mp4" if ext in {".mp4", ".m4v", ".avi", ".mts"} else ext
        return in_path.with_name(f"{in_path.stem}-clean{out_ext}")
    if ext in AUDIO_EXTS:
        return in_path.with_name(f"{in_path.stem}-clean{ext}")
    return in_path.with_name(f"{in_path.stem}-clean.wav")


def clean_file(
    args: argparse.Namespace,
    input_path: Path,
    output_path: Path | None = None,
    allow_no_audio_passthrough: bool = False,
) -> dict[str, Any]:
    in_path = input_path.expanduser().resolve()
    if not in_path.exists():
        raise FileNotFoundError(f"Input file not found: {in_path}")

    media_pre = probe_media_file(in_path)
    if not media_pre.has_audio:
        if allow_no_audio_passthrough or getattr(args, "passthrough_no_audio", False):
            out_p = (output_path or in_path.with_name(f"{in_path.stem}-clean{in_path.suffix}")).expanduser().resolve()
            if out_p != in_path:
                out_p.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(in_path, out_p)
            return {
                "input": str(in_path),
                "output": str(out_p),
                "status": "passthrough_no_audio_stream",
                "profile_used": "none",
                "video_preserved_lossless": True,
                "duration_before_sec": media_pre.duration_sec,
                "duration_after_sec": media_pre.duration_sec,
                "duration_drift_ms": 0.0,
            }
        raise RuntimeError(f"File has no audio stream: {in_path} (pass --passthrough-no-audio to copy B-roll untouched)")

    analysis = analyze_acoustics(in_path)
    req_prof = PROFILE_ALIASES.get(args.profile.lower())
    if not req_prof:
        raise ValueError(f"Unknown profile '{args.profile}'. Valid: {', '.join(sorted(PROFILE_ALIASES))}")
    prof_name = analysis.recommended_profile if req_prof == "auto" else req_prof
    p_cfg = PROFILES[prof_name]

    out_path = (output_path or default_output_path(in_path, prof_name, args.wav_only, args.fx_output)).expanduser().resolve()
    if out_path == in_path:
        raise ValueError("Refusing to overwrite input file in-place. Provide a distinct -o output path.")
    if out_path.exists() and not args.overwrite:
        raise FileExistsError(f"Output already exists (pass --overwrite to replace): {out_path}")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    target_sr = 16000 if prof_name == "asr-prep" else 48000
    is_mono = prof_name == "asr-prep"
    pcm_codec = "pcm_s16le" if prof_name == "asr-prep" else "pcm_s24le"

    target_lufs = float(p_cfg["lufs"] if args.lufs is None else args.lufs)
    target_tp = float(p_cfg["tp"] if args.tp is None else args.tp)
    target_lra = float(p_cfg["lra"] if args.lra is None else args.lra)
    sat_pct = 0.0 if analysis.is_ambient_broll else float(
        p_cfg["saturation"] if args.saturation is None else np.clip(args.saturation, 0.0, 100.0)
    )
    eff_denoise_mode = p_cfg["denoise_mode"] if args.denoise_mode == "auto" else args.denoise_mode

    eq_10: list[float] | None = None
    if args.eq_10band:
        vals = [float(v.strip()) for v in args.eq_10band.split(",")]
        if len(vals) != 10:
            raise ValueError("--eq-10band requires exactly 10 comma-separated dB gains (31.5Hz..16kHz).")
        eq_10 = vals

    spot_ranges = _parse_ranges(args.spot_clean)
    protect_ranges = _parse_ranges(args.protect_ranges)
    noise_win = analysis.best_noise_window
    if args.noise_sample:
        ns = _parse_ranges(args.noise_sample)
        if ns:
            noise_win = ns[0]

    ff = _bin("ffmpeg")
    with tempfile.TemporaryDirectory(prefix="voice-clean-") as td:
        td_p = Path(td)
        stage_in = in_path

        # Stage 0: Chunked Memory-Safe Python Pre-Pass (Spot-Clean + Profile Spectral Gating)
        needs_py_pre = bool(spot_ranges) or eff_denoise_mode in ("profile", "hybrid")
        if needs_py_pre:
            raw_wav = td_p / "00_extracted.wav"
            _run([
                ff, "-hide_banner", "-v", "error", "-y", "-i", str(in_path),
                "-vn", "-ar", "48000", "-c:a", "pcm_f32le", str(raw_wav),
            ])
            pre_wav = td_p / "01_pre.wav"
            base_str = (args.denoise_strength if args.denoise_strength is not None else p_cfg["denoise_noisy"]) / 100.0
            prop = float(np.clip(0.38 * base_str if eff_denoise_mode == "hybrid" else base_str, 0.10, 0.95))
            stream_spot_and_profile_prepass(
                raw_wav,
                pre_wav,
                spot_ranges=spot_ranges,
                room_window=analysis.best_noise_window,
                run_profile_denoise=eff_denoise_mode in ("profile", "hybrid"),
                noise_window=noise_win,
                prop_decrease=prop,
            )
            stage_in = pre_wav

        # Stages 1-6: FFmpeg 9 Studio Stereo Repair + Neural + Room Tightener + Dynamic/Preset EQ + De-esser + Leveler
        dsp_chain, decisions = build_ffmpeg_dsp_chain(
            analysis=analysis,
            profile_name=prof_name,
            stereo_mode=args.stereo_mode,
            denoise_mode=eff_denoise_mode,
            denoise_strength=args.denoise_strength,
            neural_model=args.neural_model,
            hum_mode=args.hum,
            lowcut_arg=args.lowcut,
            declick_mode=args.declick,
            click_sens=args.click_sensitivity,
            dereverb_arg=args.dereverb,
            protect_ranges=protect_ranges,
            eq_preset=args.eq_preset,
            warmth_db=args.warmth,
            clarity_db=args.clarity,
            air_db=args.air,
            pro_tone_pct=args.pro_tone,
            eq_10band=eq_10,
            deesser_arg=args.deesser,
            leveler_on=not args.no_leveler,
        )
        decisions["spot_clean_ranges"] = spot_ranges
        decisions["noise_profile_window"] = noise_win if eff_denoise_mode in ("profile", "hybrid") else None
        decisions["saturation_pct"] = sat_pct

        mid_wav = td_p / "02_dsp.wav"
        _run([
            ff, "-hide_banner", "-v", "error", "-y", "-i", str(stage_in),
            "-vn", "-af", dsp_chain, "-c:a", "pcm_f32le", str(mid_wav),
        ])

        # Stage 7: Chunked Analog Tape Warmth Saturation & Creative FX Throws
        needs_py_post = sat_pct > 0.5 or bool(args.fx_whoosh) or bool(args.fx_echo)
        if needs_py_post:
            post_wav = td_p / "03_post_fx.wav"
            stream_tape_and_fx_postpass(
                mid_wav,
                post_wav,
                sat_pct=sat_pct,
                whoosh_spec=args.fx_whoosh,
                echo_spec=args.fx_echo,
                fx_output=args.fx_output,
            )
            master_in = post_wav
        else:
            master_in = mid_wav

        # Stage 8: Two-Pass True-Peak EBU R128 Mastering + Sample-Exact Duration Lock
        mastered_wav = td_p / "04_mastered.wav"
        if args.fx_output == "tail":
            _run([
                ff, "-hide_banner", "-v", "error", "-y", "-i", str(master_in),
                "-ar", str(target_sr), "-c:a", pcm_codec, str(mastered_wav),
            ])
        else:
            two_pass_loudnorm_to_wav(
                master_in,
                mastered_wav,
                target_lufs=target_lufs,
                target_tp=target_tp,
                target_lra=target_lra,
                sample_rate=target_sr,
                mono=is_mono,
                pcm_codec=pcm_codec,
                is_ambient_broll=analysis.is_ambient_broll,
            )

        exact_frames = lock_exact_wav_duration(mastered_wav, analysis.media.duration_sec)

        out_ext = out_path.suffix.lower()
        want_video = (
            analysis.media.has_video
            and not args.wav_only
            and args.fx_output != "tail"
            and prof_name != "asr-prep"
            and out_ext in VIDEO_EXTS
        )

        encode_final_output(
            ff=ff,
            in_path=in_path,
            mastered_wav=mastered_wav,
            out_path=out_path,
            want_video=want_video,
        )

    out_probe = probe_media_file(out_path)
    after_loud = measure_ebur128(out_path)
    dur_diff_ms = round(abs(out_probe.duration_sec - analysis.media.duration_sec) * 1000.0, 2)

    return {
        "input": str(in_path),
        "output": str(out_path),
        "status": "cleaned",
        "profile_used": prof_name,
        "video_preserved_lossless": want_video,
        "exact_audio_frames": exact_frames,
        "duration_before_sec": analysis.media.duration_sec,
        "duration_after_sec": out_probe.duration_sec,
        "duration_drift_ms": dur_diff_ms,
        "before": {
            "integrated_lufs": analysis.integrated_lufs,
            "lra_lu": analysis.lra_lu,
            "true_peak_dbfs": analysis.true_peak_dbfs,
            "noise_floor_dbfs": analysis.noise_floor_dbfs,
            "estimated_snr_db": analysis.estimated_snr_db,
            "detected_hum_hz": analysis.detected_hum_hz,
            "wind_rumble_level": analysis.wind_rumble_level,
            "stereo_layout": analysis.stereo.layout,
            "is_ambient_broll": analysis.is_ambient_broll,
        },
        "after": after_loud,
        "targets": {"lufs": target_lufs, "true_peak_dbfs": target_tp, "lra_lu": target_lra},
        "decisions": decisions,
    }


def preview_file(args: argparse.Namespace) -> dict[str, Any]:
    """Slice a fast 10s Before/After A/B snippet (auto-selecting active speech if --start omitted)."""
    in_path = Path(args.input).expanduser().resolve()
    analysis = analyze_acoustics(in_path)
    dur = min(float(args.duration), max(1.0, analysis.media.duration_sec))
    start = float(args.start) if args.start is not None else analysis.best_speech_window[0]
    start = max(0.0, min(max(0.0, analysis.media.duration_sec - dur), start))

    out_dir = Path(args.output_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    before_wav = out_dir / f"{in_path.stem}-preview-BEFORE.wav"
    after_wav = out_dir / f"{in_path.stem}-preview-AFTER.wav"

    ff = _bin("ffmpeg")
    _run([
        ff, "-hide_banner", "-v", "error", "-y",
        "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(in_path),
        "-vn", "-ar", "48000", "-c:a", "pcm_s24le", str(before_wav),
    ])
    args.wav_only = True
    args.overwrite = True
    rep = clean_file(args, before_wav, after_wav)
    rep["preview_window_sec"] = [round(start, 3), round(start + dur, 3)]
    rep["preview_before"] = str(before_wav)
    rep["preview_after"] = str(after_wav)
    return rep


def _print_analysis(a: AcousticAnalysis) -> None:
    m, st = a.media, a.stereo
    dim = f"{m.width}x{m.height}" if m.width and m.height else "audio-only"
    print(f"=== Voice-Clean AI Acoustic Analysis: {Path(m.path).name} ===")
    print(f"  Media       : {dim} | {m.duration_sec:.2f}s | {m.sample_rate} Hz | ch={m.channels} | a={m.audio_codec} v={m.video_codec}")
    print(f"  Stereo Check: {st.layout} (L={st.left_rms_dbfs} dBFS, R={st.right_rms_dbfs} dBFS, corr={st.lr_correlation}) -> fix={st.recommended_fix}")
    print(f"  Loudness    : {a.integrated_lufs} LUFS | LRA {a.lra_lu} LU | True Peak {a.true_peak_dbfs} dBFS")
    print(f"  Voice / SNR : Speech {a.speech_rms_dbfs} dBFS (activity {a.speech_activity_pct}%) | Noise {a.noise_floor_dbfs} dBFS | SNR {a.estimated_snr_db} dB | B-roll={a.is_ambient_broll}")
    print(f"  Windows     : Quiet={a.best_noise_window[0]:.2f}s-{a.best_noise_window[1]:.2f}s | ActiveSpeech={a.best_speech_window[0]:.2f}s-{a.best_speech_window[1]:.2f}s")
    print(f"  Diagnostics : Hum={a.detected_hum_hz or 'none'} ({a.hum_prominence_db} dB) | Wind/Rumble={a.wind_rumble_level} ({a.sub_energy_ratio_db} dB)")
    print(f"  Transients  : Clipped={a.clipped_samples} (declip={a.needs_declip}) | Clicks={a.click_density_per_sec}/s -> {a.recommended_declick}")
    print(f"  Tone & Ess  : Sibilance={a.sibilance_ratio_db} dB (de-esser {a.recommended_deesser_pct:.0f}%) | Pro-Tone bands={len(a.pro_tone_adjustments)}")
    print(f"  Recommended : --profile {a.recommended_profile}  ({'; '.join(a.recommendation_reasons)})")


def _print_clean_summary(rep: dict[str, Any]) -> None:
    if rep.get("status") == "passthrough_no_audio_stream":
        print(f"=== Voice-Clean Passthrough [no-audio B-roll] ===\n  Copied untouched: {rep['input']} -> {rep['output']}")
        return
    b, af, t = rep["before"], rep["after"], rep["targets"]
    d = rep["decisions"]
    nn = d["neural_denoise"]
    print(f"=== Voice-Clean Master Complete [{rep['profile_used']}] ===")
    print(f"  Input       : {rep['input']}")
    print(f"  Output      : {rep['output']} ({'video -c:v copy' if rep['video_preserved_lossless'] else 'audio export'})")
    print(f"  Duration    : {rep['duration_before_sec']:.3f}s -> {rep['duration_after_sec']:.3f}s (drift {rep['duration_drift_ms']} ms)")
    print(f"  Before      : {b['integrated_lufs']} LUFS | TP {b['true_peak_dbfs']} dBFS | LRA {b['lra_lu']} LU | SNR ~{b['estimated_snr_db']} dB | stereo={b['stereo_layout']}")
    print(f"  After       : {af['integrated_lufs']} LUFS (target {t['lufs']}) | TP {af['true_peak_dbfs']} dBFS (<= {t['true_peak_dbfs']}) | LRA {af['lra_lu']} LU")
    print(
        f"  Chain Applied: stereo={d['stereo_repair']} | lowcut={d['lowcut_hz']}Hz | hum={d['hum_notch_hz'] or 'off'} | "
        f"declick={d['declick']['mode']} | denoise={nn['mode']}(mix={nn['mix']}) | dereverb={d['dereverb_pct']:.0f}% | "
        f"eq={d['eq']['preset']}+ProTone({d['eq']['pro_tone_pct']:.0f}%) | deesser={d['deesser_pct']:.0f}% | sat={d['saturation_pct']:.0f}%"
    )


def _add_clean_args(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--profile", default="auto",
        help="Content profile: auto, daily-vlog, master-polish, motovlog, moto-talk, reel, business-reel, podcast, interview, screencast, salvage, asr-prep",
    )
    p.add_argument(
        "--stereo-mode", choices=["auto", "preserve", "center-left", "center-right", "split-2mic"], default="auto",
        help="Stereo handling: auto-detects & centers single-ear lavs and balances split-track 2-mic stereo (default: auto)",
    )
    p.add_argument("--denoise-mode", choices=["auto", "ai", "profile", "hybrid", "off"], default="auto", help="Noise reduction engine (default: auto per profile)")
    p.add_argument("--denoise-strength", type=float, default=None, help="Noise reduction strength 0..100 (default: adaptive per SNR & profile)")
    p.add_argument("--noise-sample", default=None, help="Manual quiet noise sample START-END in seconds for profile/hybrid mode")
    p.add_argument("--neural-model", choices=["sh", "mp", "bd", "cb", "lq"], default=None, help="Override RNNoise neural weights")
    p.add_argument("--hum", choices=["auto", "50", "60", "off"], default="auto", help="Mains hum + harmonic removal (default: auto)")
    p.add_argument("--lowcut", default="auto", help="High-pass rumble cut: auto, off, or frequency in Hz (e.g. 80, 120)")
    p.add_argument("--declick", choices=["auto", "small", "large", "off"], default="auto", help="Mouth-click / keyboard-click / pop removal mode")
    p.add_argument("--click-sensitivity", type=float, default=None, help="Click sensitivity 0..100")
    p.add_argument("--dereverb", default="auto", help="Soft downward room-echo tail tightener: auto or 0..100")
    p.add_argument("--protect-ranges", default=None, help="Comma-separated START-END second ranges to protect music/nasheed/SFX from speech denoise")
    p.add_argument("--eq-preset", default=None, help=f"Voice EQ preset ({', '.join(EQ_PRESETS)})")
    p.add_argument("--warmth", type=float, default=0.0, help="Warmth macro knob in dB (-12..+12 @ 155 Hz)")
    p.add_argument("--clarity", type=float, default=0.0, help="Clarity macro knob in dB (-12..+12 @ 3.2 kHz)")
    p.add_argument("--air", type=float, default=0.0, help="Air macro knob in dB (-12..+12 @ 11.5 kHz)")
    p.add_argument("--pro-tone", type=float, default=None, help="Auto Pro-Tone adaptive voice balance 0..100")
    p.add_argument("--eq-10band", default=None, help="10 comma-separated dB values for ISO 10-band graphic EQ (31.5Hz..16kHz)")
    p.add_argument("--deesser", default="auto", help="De-esser amount: auto or 0..100")
    p.add_argument("--no-leveler", action="store_true", help="Bypass voice compressor and speech leveler")
    p.add_argument("--saturation", type=float, default=None, help="Analog tape warmth drive 0..100")
    p.add_argument("--lufs", type=float, default=None, help="Override target integrated loudness LUFS (e.g. -14, -15, -16)")
    p.add_argument("--tp", type=float, default=None, help="Override true-peak ceiling in dBTP (default -1.5)")
    p.add_argument("--lra", type=float, default=None, help="Override target loudness range LRA in LU")
    p.add_argument("--spot-clean", default=None, help="Comma-separated START-END second ranges to replace with crossfaded room tone (coughs/taps/clicks)")
    p.add_argument("--fx-whoosh", default=None, help="Whoosh-in riser before reveal word: TIME[:AMOUNT_PCT] (e.g. 2.40:60)")
    p.add_argument("--fx-echo", default=None, help="Echo throw on word range: START-END[:dramatic|telephone|pitch-drop|tape]")
    p.add_argument("--fx-output", choices=["mix", "tail"], default="mix", help="FX export mode: full mix or effect-only tail WAV")
    p.add_argument("--wav-only", action="store_true", help="Export sample-exact 24-bit 48kHz WAV instead of remuxing video")
    p.add_argument("--passthrough-no-audio", action="store_true", help="Copy silent video-only B-roll files untouched instead of raising an error")
    p.add_argument("--overwrite", action="store_true", help="Overwrite output file if it already exists")
    p.add_argument("--json", action="store_true", help="Print machine-readable JSON output")


def main() -> int:
    parser = argparse.ArgumentParser(description="Universal AI Voice Cleanup & Multi-Channel Audio Mastering Engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ana = sub.add_parser("analyze", help="Run AI acoustic diagnostics, stereo check & profile recommendation")
    p_ana.add_argument("input", help="Input audio or video file")
    p_ana.add_argument("--json", action="store_true", help="Output JSON diagnostics")

    p_cln = sub.add_parser("clean", help="Analyze, clean, enhance, and master an audio or video file")
    p_cln.add_argument("input", help="Input audio or video file")
    p_cln.add_argument("-o", "--output", default=None, help="Output file path (defaults to <stem>-clean.<ext>)")
    _add_clean_args(p_cln)

    p_pre = sub.add_parser("preview", help="Render an instant 10s Before vs After A/B WAV preview on long files")
    p_pre.add_argument("input", help="Input audio or video file")
    p_pre.add_argument("-o", "--output-dir", required=True, help="Directory to write <stem>-preview-BEFORE.wav and AFTER.wav")
    p_pre.add_argument("--start", type=float, default=None, help="Preview start second (defaults to auto-detected active speech)")
    p_pre.add_argument("--duration", type=float, default=10.0, help="Preview duration in seconds (default: 10)")
    _add_clean_args(p_pre)

    p_bat = sub.add_parser("batch", help="Batch-clean a directory or glob of media files (safe with no-audio B-roll)")
    p_bat.add_argument("inputs", nargs="+", help="Input directories, files, or glob patterns")
    p_bat.add_argument("-o", "--output-dir", required=True, help="Output directory for cleaned files & report")
    _add_clean_args(p_bat)

    args = parser.parse_args()

    if args.cmd == "analyze":
        p = Path(args.input).expanduser().resolve()
        mp = probe_media_file(p)
        if not mp.has_audio:
            info = {"media": asdict(mp), "status": "no_audio_stream", "recommended_action": "passthrough_broll"}
            print(json.dumps(info, indent=2) if args.json else f"=== {p.name}: Video-only B-roll (no audio stream) ===")
            return 0
        res = analyze_acoustics(p)
        if args.json:
            print(json.dumps(asdict(res), indent=2))
        else:
            _print_analysis(res)
        return 0

    if args.cmd == "clean":
        out_p = Path(args.output) if args.output else None
        rep = clean_file(args, Path(args.input), out_p)
        if args.json:
            print(json.dumps(rep, indent=2))
        else:
            _print_clean_summary(rep)
        return 0

    if args.cmd == "preview":
        rep = preview_file(args)
        if args.json:
            print(json.dumps(rep, indent=2))
        else:
            print(f"=== Voice-Clean A/B Preview ({rep['preview_window_sec'][0]}s - {rep['preview_window_sec'][1]}s) ===")
            print(f"  BEFORE : {rep['preview_before']}")
            print(f"  AFTER  : {rep['preview_after']}")
            _print_clean_summary(rep)
        return 0

    if args.cmd == "batch":
        out_dir = Path(args.output_dir).expanduser().resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        allowed = VIDEO_EXTS | AUDIO_EXTS
        files: list[Path] = []
        for item in args.inputs:
            p = Path(item).expanduser()
            if p.is_dir():
                files.extend(sorted(f for f in p.iterdir() if f.is_file() and f.suffix.lower() in allowed))
            elif any(ch in item for ch in "*?[]"):
                files.extend(sorted(Path(g) for g in glob.glob(os.path.expanduser(item)) if Path(g).suffix.lower() in allowed))
            elif p.is_file():
                files.append(p)
        if not files:
            raise RuntimeError("No matching audio/video files found for batch processing.")

        reports: list[dict[str, Any]] = []
        for f in files:
            def_name = default_output_path(f, PROFILE_ALIASES.get(args.profile.lower(), "daily-vlog"), args.wav_only, args.fx_output).name
            target = out_dir / def_name
            rep = clean_file(args, f, target, allow_no_audio_passthrough=True)
            reports.append(rep)
            if not args.json:
                _print_clean_summary(rep)

        report_file = out_dir / "voice-clean-report.json"
        report_file.write_text(json.dumps(reports, indent=2), encoding="utf-8")
        if args.json:
            print(json.dumps({"processed": len(reports), "report": str(report_file), "items": reports}, indent=2))
        else:
            print(f"\nBatch complete: {len(reports)} file(s) -> {report_file}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
