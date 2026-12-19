"""Synthesize a studio-mixed stereo soundtrack and cut-synced foley for the promo video."""

from __future__ import annotations

import json
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

SAMPLE_RATE = 48_000
DURATION_SECONDS = 24.0
TOTAL_SAMPLES = int(SAMPLE_RATE * DURATION_SECONDS)


def lowpass(signal: np.ndarray, cutoff_hz: float, order: int = 2) -> np.ndarray:
    """Apply a zero-phase Butterworth low-pass filter to a mono or stereo array."""
    nyquist = SAMPLE_RATE * 0.5
    norm = min(max(cutoff_hz / nyquist, 1e-4), 0.99)
    sos = butter(order, norm, btype="low", output="sos")
    return sosfiltfilt(sos, signal, axis=0)


def highpass(signal: np.ndarray, cutoff_hz: float, order: int = 2) -> np.ndarray:
    """Apply a zero-phase Butterworth high-pass filter."""
    nyquist = SAMPLE_RATE * 0.5
    norm = min(max(cutoff_hz / nyquist, 1e-4), 0.99)
    sos = butter(order, norm, btype="high", output="sos")
    return sosfiltfilt(sos, signal, axis=0)


def bandpass(signal: np.ndarray, low_hz: float, high_hz: float, order: int = 2) -> np.ndarray:
    """Apply a zero-phase Butterworth band-pass filter."""
    nyquist = SAMPLE_RATE * 0.5
    lo = min(max(low_hz / nyquist, 1e-4), 0.95)
    hi = min(max(high_hz / nyquist, lo + 1e-3), 0.99)
    sos = butter(order, [lo, hi], btype="band", output="sos")
    return sosfiltfilt(sos, signal, axis=0)


def add_stereo_event(
    mix: np.ndarray, start_sec: float, left: np.ndarray, right: np.ndarray | None = None
) -> None:
    """Safely accumulate a stereo event into the master mix buffer."""
    if right is None:
        right = left
    start_idx = int(round(start_sec * SAMPLE_RATE))
    if start_idx >= TOTAL_SAMPLES or start_idx + len(left) <= 0:
        return
    src_start = max(0, -start_idx)
    dst_start = max(0, start_idx)
    count = min(len(left) - src_start, TOTAL_SAMPLES - dst_start)
    if count <= 0:
        return
    mix[dst_start : dst_start + count, 0] += left[src_start : src_start + count]
    mix[dst_start : dst_start + count, 1] += right[src_start : src_start + count]


def warm_pad_chord(freqs: list[float], duration_sec: float, cutoff_hz: float = 950.0) -> np.ndarray:
    """Generate a rich, detuned stereo analog pad chord with smooth ADSR envelope."""
    n = int(round(duration_sec * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    for i, f in enumerate(freqs):
        detune_l = 1.0 - 0.0022 * ((i % 2) * 2 - 1)
        detune_r = 1.0 + 0.0024 * ((i % 2) * 2 - 1)
        # Soft triangle + gentle 2nd/3rd harmonics (avoids buzzy synth harshness)
        ph_l = 2.0 * np.pi * f * detune_l * t + 0.3 * i
        ph_r = 2.0 * np.pi * f * detune_r * t + 1.1 * i
        voice_l = 0.72 * np.sin(ph_l) + 0.20 * np.sin(2.0 * ph_l) + 0.08 * np.sin(3.0 * ph_l)
        voice_r = 0.72 * np.sin(ph_r) + 0.20 * np.sin(2.0 * ph_r) + 0.08 * np.sin(3.0 * ph_r)
        left += voice_l
        right += voice_r

    stereo = np.stack([left, right], axis=1) / max(len(freqs), 1)
    stereo = lowpass(stereo, cutoff_hz, order=2)

    attack = min(int(0.45 * SAMPLE_RATE), n // 3)
    release = min(int(0.65 * SAMPLE_RATE), n // 3)
    env = np.ones(n, dtype=np.float64)
    if attack > 0:
        env[:attack] = np.sin(np.linspace(0.0, np.pi * 0.5, attack)) ** 2
    if release > 0:
        env[-release:] = np.cos(np.linspace(0.0, np.pi * 0.5, release)) ** 2
    return stereo * env[:, None]


def sub_hit(freq_start: float = 78.0, freq_end: float = 38.0, duration_sec: float = 0.85) -> np.ndarray:
    """Create a tight warm sub-bass impact with subtle harmonic body."""
    n = int(round(duration_sec * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    freq = freq_end + (freq_start - freq_end) * np.exp(-t * 11.0)
    phase = 2.0 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    amp = (1.0 - np.exp(-t * 180.0)) * np.exp(-t * 4.2)
    sig = (0.85 * np.sin(phase) + 0.15 * np.sin(2.0 * phase)) * amp
    sig = lowpass(sig[:, None], 160.0, order=2)[:, 0]
    return sig


def soft_pluck(freq: float, duration_sec: float = 0.35, pan: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Create a muted, wooden/glass studio pluck with stereo pan (-1..+1)."""
    n = int(round(duration_sec * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    env = (1.0 - np.exp(-t * 320.0)) * np.exp(-t * 11.0)
    tone = (
        0.65 * np.sin(2.0 * np.pi * freq * t)
        + 0.25 * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t * 18.0)
        + 0.10 * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t * 28.0)
    ) * env
    gain_l = np.cos((pan + 1.0) * np.pi * 0.25)
    gain_r = np.sin((pan + 1.0) * np.pi * 0.25)
    return tone * gain_l, tone * gain_r


def air_swish(rng: np.random.Generator, duration_sec: float = 0.55, peak_hz: float = 1600.0) -> np.ndarray:
    """Generate a smooth cinematic air transition swish."""
    n = int(round(duration_sec * SAMPLE_RATE))
    noise = rng.standard_normal((n, 2))
    # Slightly correlated stereo noise for cohesive center focus
    mono = rng.standard_normal(n)
    noise[:, 0] = 0.65 * mono + 0.35 * noise[:, 0]
    noise[:, 1] = 0.65 * mono + 0.35 * noise[:, 1]
    filtered = bandpass(noise, 260.0, peak_hz, order=2)
    t = np.linspace(0.0, 1.0, n)
    env = np.sin(np.pi * t) ** 2.2
    return filtered * env[:, None]


def tactile_tick(freq: float = 1250.0, pan: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Generate a crisp, understated UI click/tick."""
    n = int(0.06 * SAMPLE_RATE)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    env = (1.0 - np.exp(-t * 1400.0)) * np.exp(-t * 85.0)
    sig = (0.7 * np.sin(2.0 * np.pi * freq * t) + 0.3 * np.sin(2.0 * np.pi * freq * 2.1 * t)) * env
    gain_l = np.cos((pan + 1.0) * np.pi * 0.25)
    gain_r = np.sin((pan + 1.0) * np.pi * 0.25)
    return sig * gain_l, sig * gain_r


def confirmation_chime(freq: float, pan: float = 0.0) -> tuple[np.ndarray, np.ndarray]:
    """Generate a warm harmonic chime for QC checklist confirmations."""
    n = int(0.45 * SAMPLE_RATE)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    env = (1.0 - np.exp(-t * 450.0)) * np.exp(-t * 7.5)
    sig = (
        0.72 * np.sin(2.0 * np.pi * freq * t)
        + 0.22 * np.sin(2.0 * np.pi * freq * 2.0 * t) * np.exp(-t * 12.0)
        + 0.06 * np.sin(2.0 * np.pi * freq * 3.0 * t) * np.exp(-t * 20.0)
    ) * env
    gain_l = np.cos((pan + 1.0) * np.pi * 0.25)
    gain_r = np.sin((pan + 1.0) * np.pi * 0.25)
    return sig * gain_l, sig * gain_r


def add_stereo_delay(signal: np.ndarray, delay_l_ms: float = 187.5, delay_r_ms: float = 375.0, wet: float = 0.18) -> np.ndarray:
    """Apply subtle cross-fed studio delay for spatial depth."""
    out = signal.copy()
    dl = int(round(delay_l_ms * SAMPLE_RATE / 1000.0))
    dr = int(round(delay_r_ms * SAMPLE_RATE / 1000.0))
    if dl < len(out):
        out[dl:, 0] += wet * signal[:-dl, 1]
    if dr < len(out):
        out[dr:, 1] += wet * 0.8 * signal[:-dr, 0]
    return out


def build_soundtrack(output_wav: Path) -> dict[str, float]:
    """Render the full 24.0s stereo soundtrack and return peak/RMS diagnostics."""
    rng = np.random.default_rng(20261218)
    pad_bus = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float64)
    pluck_bus = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float64)
    foley_bus = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float64)

    # 1. Chord progression synced to S01..S06 (0, 3.5, 7.5, 11.5, 16.0, 19.5 -> 24.0)
    chords = [
        (0.0, 3.8, [146.83, 220.00, 293.66, 329.63, 349.23], 680.0, 0.24),   # S01 Dm9
        (3.4, 4.4, [116.54, 174.61, 220.00, 293.66, 349.23], 920.0, 0.26),   # S02 BbMaj7
        (7.4, 4.4, [98.00, 146.83, 220.00, 233.08, 293.66], 1050.0, 0.26),   # S03 Gm9
        (11.4, 2.5, [130.81, 196.00, 293.66, 329.63], 1150.0, 0.25),         # S04a Cadd9
        (13.6, 2.7, [110.00, 164.81, 196.00, 261.63], 1150.0, 0.25),         # S04b Am7
        (15.9, 2.0, [116.54, 174.61, 220.00, 293.66], 1250.0, 0.27),         # S05a BbMaj7
        (17.7, 2.1, [110.00, 146.83, 164.81, 220.00], 1350.0, 0.28),         # S05b Asus4
        (19.4, 4.6, [73.42, 146.83, 220.00, 293.66, 369.99, 440.00], 1200.0, 0.30),  # S06 DMaj resolve
    ]
    for start, dur, freqs, cutoff, gain in chords:
        pad = warm_pad_chord(freqs, dur, cutoff_hz=cutoff) * gain
        add_stereo_event(pad_bus, start, pad[:, 0], pad[:, 1])

    # 2. Rhythmic studio pulse bass & gentle melodic plucks during S02..S05 (3.5s..19.5s)
    arp_patterns = [
        (3.5, 7.5, [293.66, 349.23, 440.00, 587.33]),   # S02
        (7.5, 11.5, [293.66, 392.00, 440.00, 587.33]),  # S03
        (11.5, 16.0, [329.63, 392.00, 523.25, 587.33]), # S04
        (16.0, 19.5, [349.23, 440.00, 523.25, 659.25]), # S05
    ]
    for seg_start, seg_end, notes in arp_patterns:
        step = 0.25
        idx = 0
        t_cur = seg_start
        while t_cur < seg_end - 0.05:
            note = notes[idx % len(notes)]
            pan = -0.35 if (idx % 2 == 0) else 0.35
            pl, pr = soft_pluck(note, duration_sec=0.32, pan=pan)
            vel = 0.14 if (idx % 4 == 0) else 0.09
            add_stereo_event(pluck_bus, t_cur, pl * vel, pr * vel)
            if idx % 2 == 0:
                pulse_bass = sub_hit(freq_start=notes[0] * 0.26, freq_end=notes[0] * 0.25, duration_sec=0.28)
                add_stereo_event(pluck_bus, t_cur, pulse_bass * 0.14)
            idx += 1
            t_cur += step

    # 3. Cut-synced sub impacts & transition swishes
    cut_times = [0.0, 3.5, 7.5, 11.5, 16.0, 19.5]
    for i, ct in enumerate(cut_times):
        hit = sub_hit(freq_start=82.0, freq_end=36.71, duration_sec=0.95 if i in (0, 5) else 0.65)
        hit_gain = 0.34 if i in (0, 5) else 0.24
        add_stereo_event(foley_bus, ct, hit * hit_gain)
        if ct > 0.0:
            swish = air_swish(rng, duration_sec=0.55, peak_hz=1750.0)
            add_stereo_event(foley_bus, ct - 0.28, swish[:, 0] * 0.20, swish[:, 1] * 0.20)

    # S01 optical shutter accent at headline entrance (0.40s)
    tl, tr = tactile_tick(freq=1480.0, pan=0.15)
    add_stereo_event(foley_bus, 0.40, tl * 0.16, tr * 0.16)

    # S03 timeline playhead micro-ticks (8.0s, 8.75s, 9.5s, 10.25s)
    for idx, tick_t in enumerate([8.0, 8.75, 9.5, 10.25]):
        tl, tr = tactile_tick(freq=1120.0 + idx * 90.0, pan=-0.3 + idx * 0.2)
        add_stereo_event(foley_bus, tick_t, tl * 0.10, tr * 0.10)

    # S04 compositing layer lock swishes (12.0s, 12.7s, 13.4s)
    for idx, layer_t in enumerate([12.0, 12.7, 13.4]):
        sw = air_swish(rng, duration_sec=0.32, peak_hz=1400.0)
        add_stereo_event(foley_bus, layer_t - 0.12, sw[:, 0] * 0.12, sw[:, 1] * 0.12)
        tl, tr = tactile_tick(freq=980.0 + idx * 140.0, pan=-0.2 + idx * 0.2)
        add_stereo_event(foley_bus, layer_t, tl * 0.14, tr * 0.14)

    # S05 5-point QC checklist ascending confirmation chimes
    qc_notes = [587.33, 659.25, 739.99, 880.00, 1174.66]  # D5, E5, F#5, A5, D6
    for idx, note_hz in enumerate(qc_notes):
        ch_l, ch_r = confirmation_chime(note_hz, pan=-0.25 + idx * 0.125)
        add_stereo_event(foley_bus, 16.40 + idx * 0.44, ch_l * 0.13, ch_r * 0.13)

    # S06 final shimmer bell resolve
    end_l, end_r = confirmation_chime(587.33, pan=0.0)
    add_stereo_event(foley_bus, 19.50, end_l * 0.16, end_r * 0.16)
    end_h_l, end_h_r = confirmation_chime(880.00, pan=0.2)
    add_stereo_event(foley_bus, 19.55, end_h_l * 0.11, end_h_r * 0.11)

    # Spatialize pluck + foley, combine buses, apply gentle studio mastering
    pluck_bus = add_stereo_delay(pluck_bus, delay_l_ms=187.5, delay_r_ms=375.0, wet=0.22)
    foley_bus = add_stereo_delay(foley_bus, delay_l_ms=120.0, delay_r_ms=210.0, wet=0.14)

    master = pad_bus + pluck_bus + foley_bus
    master = highpass(master, 26.0, order=2)
    # Soft analog tape-style saturation
    master = np.tanh(master * 1.15) / 1.15

    # Clean fade-in (25 ms) and smooth fade-out (last 1.4 s)
    fade_in = int(0.025 * SAMPLE_RATE)
    fade_out = int(1.4 * SAMPLE_RATE)
    master[:fade_in] *= np.linspace(0.0, 1.0, fade_in)[:, None]
    master[-fade_out:] *= (np.cos(np.linspace(0.0, np.pi * 0.5, fade_out)) ** 2)[:, None]

    # Normalize to -1.5 dBFS peak ceiling (approx 0.841)
    peak = float(np.max(np.abs(master)))
    target_peak = 10.0 ** (-1.5 / 20.0)
    if peak > 1e-6:
        master = master * (target_peak / peak)

    rms = float(np.sqrt(np.mean(master ** 2)))
    peak_db = 20.0 * np.log10(float(np.max(np.abs(master))) + 1e-12)
    rms_db = 20.0 * np.log10(rms + 1e-12)

    pcm16 = np.clip(np.round(master * 32767.0), -32768, 32767).astype("<i2")
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm16.tobytes())

    return {
        "duration_sec": DURATION_SECONDS,
        "sample_rate": SAMPLE_RATE,
        "peak_dbfs": round(peak_db, 2),
        "rms_dbfs": round(rms_db, 2),
    }


if __name__ == "__main__":
    out_path = Path(__file__).resolve().parent / "assets" / "audio" / "soundtrack.wav"
    stats = build_soundtrack(out_path)
    print(json.dumps({"output": str(out_path), **stats}, indent=2))
