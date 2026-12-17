import sys
import os


def main():
    if len(sys.argv) > 1 and sys.argv[1] != "--smoke":
        from .cli import main as cli

        return cli()
    from .gui import run

    return run()


if __name__ == "__main__":
    main()
