from multiprocessing import freeze_support
import sys
import traceback
from pathlib import Path

if __name__ == "__main__":
    freeze_support()
    try:
        from openmix.__main__ import main

        main()
    except Exception:
        if "--smoke" in sys.argv:
            Path(sys.argv[3] + ".err").write_text(
                traceback.format_exc(), encoding="utf8"
            )
            sys.exit(1)
        raise
