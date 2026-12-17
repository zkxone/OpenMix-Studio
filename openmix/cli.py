from .timeline import export, FORMATS
import argparse, sys
from pathlib import Path
from .core import analyze, order_tracks


def main():
    p = argparse.ArgumentParser(description="OpenMix offline audio analysis")
    p.add_argument("folder", type=Path)
    p.add_argument("-o", "--output", type=Path, default=Path("timeline.csv"))
    args = p.parse_args()
    tracks = []
    if not args.folder.is_dir():
        p.error("Input must be a directory")
    for f in sorted(args.folder.iterdir()):
        if f.suffix.lower() in FORMATS:
            try:
                tracks.append(analyze(f))
                print("Analyzed:", f.name)
            except Exception as e:
                print(f"{f.name}: {e}", file=sys.stderr)
    if not tracks:
        p.error("No audio successfully analyzed")
    export(order_tracks(tracks), args.output)
    print("Saved:", args.output)


if __name__ == "__main__":
    main()
