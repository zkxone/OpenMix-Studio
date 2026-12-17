import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
import pyloudnorm as pyln
from scipy import signal
from librosa.filters import chroma as chroma_bank
from .core import Track


def detect_key(chroma):
    names = "C C# D D# E F F# G G# A A# B".split()
    profiles = [
        [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88],
        [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17],
    ]
    scores = (
        [np.corrcoef(chroma, np.roll(p, k))[0, 1] for p in profiles for k in range(12)]
        if np.std(chroma) > 1e-8
        else []
    )
    key = "Unknown"
    if scores:
        idx = int(np.argmax(scores))
        key = names[idx % 12] + (" major" if idx < 12 else " minor")
    return key if scores and max(scores) > 0.45 else "Unknown"


def grid(flux):
    # 100 frames per second. Prefer a steady pulse close to dance tempos.
    x = np.maximum(flux - np.median(flux), 0)
    if len(x) < 300 or x.max() < 1e-5:
        return 0.0, ()
    ac = signal.correlate(x, x, method="fft")[len(x) - 1 :]
    lag = max(
        range(32, 101), key=lambda k: ac[k] * math.exp(-0.6 * math.log(k / 50) ** 2)
    )
    if ac[lag] < 0.12 * ac[0]:
        return 0.0, ()
    phase = max(range(lag), key=lambda k: x[k::lag].sum())
    peaks = signal.find_peaks(x, distance=20, prominence=x.max() * 0.05)[0]
    if len(peaks) < 4:
        return 0.0, ()
    beats = []
    expected = phase
    while expected < len(x):
        j = np.searchsorted(peaks, expected)
        near = min(peaks[max(0, j - 1) : j + 1], key=lambda p: abs(p - expected))
        pos = int(near) if abs(near - expected) < lag * 0.18 else expected
        if pos + 4 < len(x):
            beats.append((pos + 4) / 100)
        expected = pos + lag
    return float(round(60 * (len(beats) - 1) / (beats[-1] - beats[0]), 2)), tuple(beats)


def decode(path):
    try:
        with sf.SoundFile(path) as f:
            if f.channels <= 2 and f.samplerate >= 8000:
                return f.read(dtype="float32", always_2d=True), f.samplerate
    except sf.LibsndfileError:
        pass
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "decoded.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-v",
                "error",
                "-protocol_whitelist",
                "file",
                "-i",
                str(path),
                "-vn",
                "-ac",
                "2",
                "-ar",
                "44100",
                "-c:a",
                "pcm_f32le",
                str(out),
            ],
            check=True,
            timeout=300,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return sf.read(out, dtype="float32", always_2d=True)


def analyze_file(path):
    path = Path(path).resolve(strict=True)
    audio, sr = decode(path)
    if not audio.size or not np.isfinite(audio).all():
        raise ValueError("Empty or invalid audio")
    seconds = len(audio) / sr
    peak = float(np.max(np.abs(audio)))
    rms = float(np.sqrt(np.mean(audio**2, dtype=np.float64)))
    loud = None
    if seconds >= 0.4 and peak:
        with np.errstate(divide="ignore", invalid="ignore"):
            value = pyln.Meter(sr).integrated_loudness(audio)
        if np.isfinite(value):
            loud = round(float(value), 2)
    wave = tuple(
        np.maximum.reduceat(
            np.max(np.abs(audio), axis=1),
            np.arange(0, len(audio), max(1, math.ceil(len(audio) / 12000))),
        ).tolist()
    )
    g = math.gcd(sr, 12000)
    y = signal.resample_poly(audio.mean(axis=1), 12000 // g, sr // g)
    del audio
    bank = chroma_bank(sr=12000, n_fft=2048)
    chroma = np.zeros(12)
    flux = []
    prev = np.zeros((1025, 1))
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y, 1024), 2048)[::120]
    for i in range(0, len(frames), 1024):
        spec = np.abs(np.fft.rfft(frames[i : i + 1024] * np.hanning(2048))).T
        chroma += bank @ (spec**2).sum(axis=1)
        flux.extend(np.maximum(0, np.diff(spec, axis=1, prepend=prev)).sum(axis=0))
        prev = spec[:, -1:]
    bpm, beats = grid(np.asarray(flux[: math.ceil(seconds * 100)]))
    return Track(
        str(path),
        bpm,
        detect_key(chroma),
        seconds,
        round(20 * math.log10(max(rms, 1e-10)), 2),
        loud,
        round(20 * math.log10(peak), 2) if peak else None,
        beats,
        wave,
        beats[::32],
    )
