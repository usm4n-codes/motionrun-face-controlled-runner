"""Model location shared by setup, preview, and the camera subprocess."""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = Path(os.environ.get("MOTIONRUN_MODEL_PATH",
                                PROJECT_ROOT / "assets" / "models" / "face_landmarker.task")).expanduser().resolve()
