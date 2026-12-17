"""Directional A -> B planning. Cue times are source seconds."""

from dataclasses import dataclass
from pathlib import Path
import math
import subprocess
from .core import harmonic, camelot

NOTES = "C C# D D# E F F# G G# A A# B".split()
RATE = 44100


@dataclass(frozen=True)
class Plan:
    out_s: float
    in_s: float
    bars: int
    seconds: float
    speed: float
    shift: int


def best_shift(a, b):
    if not (camelot(a) and camelot(b)) or harmonic(a, b) >= 0.9:
        return 0
    root, mode = b.split()

    def merit(n):
        shifted = NOTES[(NOTES.index(root) + n) % 12] + " " + mode
        return harmonic(a, shifted) - 0.12 * abs(n)

    return max((0, -1, 1, -2, 2), key=merit)


def windows(t, length, outgoing):
    # Compare eight equally spaced local peak-envelope samples per phrase.
    valid = []
    anchors = t.beats[::16]
    for i in reversed(range(len(anchors))) if outgoing else range(len(anchors)):
        s = anchors[i]
        if s + length > t.seconds or (
            s < t.seconds * 0.5 if outgoing else s > t.seconds * 0.35
        ):
            continue
        levels = []
        for j in range(8):
            pos = int((s + length * (j + 0.5) / 8) * len(t.wave) / t.seconds)
            levels.append(max(t.wave[max(0, pos - 3) : pos + 4], default=0))
        if max(levels) > 0.001:
            edge = (t.seconds - s - length if outgoing else s) / t.seconds
            valid.append((s, levels, edge + 0.04 * (i % 2)))
            if len(valid) == 6:
                break
    return valid


def plan(a, b):
    if not a or not all(
        t.beats and t.wave and math.isfinite(t.bpm) and t.bpm > 0 for t in (a, b)
    ):
        return None
    speed = min((a.bpm / b.bpm * k for k in (0.5, 1, 2)), key=lambda v: abs(v - 1))
    if not 0.92 <= speed <= 1.08:
        return None
    for bars in (16, 8, 4, 2, 1):
        duration = bars * 240 / a.bpm
        tails = windows(a, duration, True)
        heads = windows(b, duration * speed, False)
        if tails and heads:

            def cost(pair):
                (_, x, p), (_, y, q) = pair
                return p + q + sum(abs(u - v) for u, v in zip(x, y)) / 8

            x, y = min(((x, y) for x in tails for y in heads), key=cost)
            return Plan(x[0], y[0], bars, duration, speed, best_shift(a.key, b.key))
    return None


def shortlist(a, ranked, limit=8):
    ready, fallback = [], []
    for b in ranked:
        (ready if plan(a, b) else fallback).append(b)
        if len(ready) == limit:
            break
    return (ready + fallback)[:limit]


def segment(path, start, duration, speed=1.0, shift=0):
    import numpy as np

    pitch = round(RATE * 2 ** (shift / 12))
    filters = f"aresample={RATE},asetrate={pitch},aresample={RATE},atempo={speed*RATE/pitch:.9f}"
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-ss",
        str(start),
        "-t",
        str(duration * speed + 0.25),
        "-i",
        str(Path(path).resolve()),
        "-vn",
        "-ac",
        "2",
        "-af",
        filters,
        "-ar",
        str(RATE),
        "-f",
        "f32le",
        "pipe:1",
    ]
    r = subprocess.run(
        cmd,
        capture_output=True,
        timeout=90,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if r.returncode:
        raise ValueError(r.stderr.decode(errors="replace")[:300])
    audio = np.frombuffer(r.stdout, dtype="<f4").reshape(-1, 2)
    if not len(audio) or not np.isfinite(audio).all():
        raise ValueError("Invalid preview audio")
    return audio[: round(duration * RATE)]


def render(a, b, p):
    import numpy as np

    left = segment(a.path, p.out_s, p.seconds)
    right = segment(b.path, p.in_s, p.seconds, p.speed, p.shift)
    n = min(len(left), len(right))
    if n < 0.95 * p.seconds * RATE:
        raise ValueError("Incomplete transition")
    angle = np.linspace(0, np.pi / 2, n, dtype=np.float32)[:, None]
    mix = left[:n] * np.cos(angle) + right[:n] * np.sin(angle)
    mix /= max(1, float(np.max(np.abs(mix))) / 0.97)
    fade = np.linspace(0, 1, min(441, n // 2), dtype=np.float32)[:, None]
    mix[: len(fade)] *= fade
    mix[-len(fade) :] *= fade[::-1]
    return mix, RATE
