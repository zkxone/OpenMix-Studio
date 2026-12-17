from dataclasses import dataclass
import math


@dataclass
class Track:
    path: str
    bpm: float
    key: str
    seconds: float
    rms_dbfs: float
    lufs: float | None = None
    peak_dbfs: float | None = None
    beats: tuple = ()
    wave: tuple = ()
    phrases: tuple = ()
    cues: tuple = ()


def camelot(key):
    for mode, notes, letter in (
        ("minor", "G# D# A# F C G D A E B F# C#", "A"),
        ("major", "B F# C# G# D# A# F C G D A E", "B"),
    ):
        for i, note in enumerate(notes.split(), 1):
            if key == f"{note} {mode}":
                return f"{i}{letter}"
    return ""


def harmonic(a, b):
    x, y = camelot(a), camelot(b)
    if not x or not y:
        return 0
    if x == y:
        return 1
    d = abs(int(x[:-1]) - int(y[:-1]))
    return 0.9 if d == 0 or (x[-1] == y[-1] and d in (1, 11)) else 0.15


def compatibility(a, b):
    if not all(math.isfinite(t.bpm) and t.bpm > 0 for t in (a, b)):
        return 0.0
    delta = min(abs(math.log2(a.bpm / b.bpm) - n) for n in (-1, 0, 1))
    tempo = max(0, 1 - delta / 0.15)
    x, y = (t.lufs for t in (a, b))
    if x is None or y is None:
        x, y = a.rms_dbfs, b.rms_dbfs
    energy = max(0, 1 - abs(x - y) / 15)
    score = 40 * tempo + 30 * harmonic(a.key, b.key) + 20 * energy
    if len(a.phrases) < 2 or len(b.phrases) < 2:
        return round(score / 0.9, 1)
    # Compare tail and intro in beats, including partial last phrases.
    tail = (a.seconds - a.phrases[-1]) * a.bpm / 60
    intro = (b.phrases[1] - b.phrases[0]) * b.bpm / 60
    return round(score + 10 * max(0, 1 - abs(tail - intro) / max(1, intro)), 1)


def candidates(track, others):
    return sorted(
        (t for t in others if t is not track), key=lambda t: -compatibility(track, t)
    )


def order_tracks(tracks):
    remaining = sorted(tracks, key=lambda t: t.bpm if t.bpm > 0 else math.inf)
    result = []
    while remaining:
        i = (
            max(
                range(len(remaining)),
                key=lambda j: compatibility(result[-1], remaining[j]),
            )
            if result
            else 0
        )
        result.append(remaining.pop(i))
    return result


def analyze(path):
    from .dsp import analyze_file

    return analyze_file(path)
