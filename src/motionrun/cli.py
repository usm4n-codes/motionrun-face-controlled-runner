"""Parse options and configure HTTP startup before importing the renderer."""
import argparse

def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="MotionRun with face and keyboard controls")
    parser.add_argument("--input", choices=("hybrid", "face", "keyboard"), default="hybrid")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true", help="Print the URL without opening a second game tab")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    from .startup import configure_vpython
    configure_vpython(open_browser=not args.no_browser)
    from .game import main as run_game
    run_game(args)
