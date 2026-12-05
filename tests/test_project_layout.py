"""Regression checks for launchers and the relocated camera worker."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from motionrun.face_camera import FaceCamera
from motionrun.face_controller import MODEL_PATH as PREVIEW_MODEL
from motionrun.model_setup import MODEL_PATH as SETUP_MODEL
from motionrun.paths import MODEL_PATH


ROOT = Path(__file__).resolve().parents[1]


class ProjectLayoutTests(unittest.TestCase):
    def test_game_launcher_help_from_another_working_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run(
                [sys.executable, str(ROOT / "motion_run.py"), "--help"],
                cwd=folder, capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--no-browser", result.stdout)
        self.assertNotIn("Starting MotionRun", result.stdout)
        self.assertNotIn("vpython", result.stderr)

    def test_camera_worker_module_can_start_without_importing_renderer(self):
        # Exercise the exact module invocation and cwd used by FaceCamera.
        result = subprocess.run(
            [sys.executable, "-u", "-m", "motionrun.face_camera", "--help"],
            cwd=ROOT / "src", capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--generation", result.stdout)
        self.assertNotIn("vpython", result.stderr)

    def test_setup_preview_and_worker_share_model_location(self):
        self.assertEqual(FaceCamera().model_path, MODEL_PATH)
        self.assertEqual(PREVIEW_MODEL, MODEL_PATH)
        self.assertEqual(SETUP_MODEL, MODEL_PATH)
        self.assertTrue(MODEL_PATH.is_absolute())


if __name__ == "__main__":
    unittest.main()
