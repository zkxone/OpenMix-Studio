from .transition import plan
import csv
import json
from pathlib import Path
from .core import camelot, compatibility

FORMATS = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".aiff", ".opus", ".wma"}


def timeline(tracks):
    start = 0.0
    previous = None
    for t in tracks:
        overlap = 0.0
        if previous and previous.bpm and t.bpm:
            overlap = min(
                480 / previous.bpm, 480 / t.bpm, previous.seconds / 2, t.seconds / 2
            )
        start -= overlap
        p = plan(previous, t)
        yield dict(
            mix_out_previous_s=p.out_s if p else None,
            mix_in_s=p.in_s if p else None,
            speed_pct=round((p.speed - 1) * 100, 4) if p else None,
            shift_st=p.shift if p else None,
            mix_bars=p.bars if p else None,
            track=t.path,
            start_s=round(start, 4),
            duration_s=t.seconds,
            overlap_s=round(overlap, 4),
            bpm=t.bpm,
            key=t.key,
            camelot=camelot(t.key),
            rms_dbfs=t.rms_dbfs,
            lufs=t.lufs,
            peak_dbfs=t.peak_dbfs,
            score=compatibility(previous, t) if previous else None,
            beats_s=t.beats,
            phrases_s=t.phrases,
            cues_s=t.cues,
        )
        start += t.seconds
        previous = t


def export(tracks, path):
    path = Path(path)
    rows = list(timeline(tracks))
    if not rows or path.suffix.lower() not in {".csv", ".json"}:
        raise ValueError("Expected tracks and a .csv or .json destination")
    if any(path.resolve() == Path(t.path).resolve() for t in tracks):
        raise ValueError("Source file protected")
    if path.suffix.lower() == ".json":
        path.write_text(
            json.dumps(rows, ensure_ascii=False, allow_nan=False, indent=2),
            encoding="utf8",
        )
    else:
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            for row in rows:
                writer.writerow(
                    {
                        k: json.dumps(v) if isinstance(v, tuple) else v
                        for k, v in row.items()
                    }
                )
