"""Compatibility launcher; implementation lives in src/motionrun."""
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from motionrun.face_controller import main
    main()
