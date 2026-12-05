from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

from motionrun.face_camera import FaceCamera


class CameraBridgeTests(unittest.TestCase):
    def wait_for(self, predicate):
        until = time.monotonic() + 4
        while time.monotonic() < until:
            if predicate():
                return
            time.sleep(0.01)
        self.fail("Camera bridge did not respond")

    def test_missing_model_falls_back_without_launching_camera(self):
        with tempfile.TemporaryDirectory() as folder:
            camera = FaceCamera(model_path=Path(folder) / "missing.task")
            camera.start()
            self.assertIsNone(camera.process)
            self.assertEqual(camera.poll().direction, "ERROR")
            self.assertIn("keyboard", camera.poll().message)
            camera.close()

    def test_real_subprocess_latest_mailbox_recalibration_and_shutdown(self):
        # Replace only camera hardware with a tiny protocol fixture. Exercise
        # real process creation, stdout reader, stdin settings, and termination.
        fixture = '''import json, sys, time
generation = int(sys.argv[sys.argv.index('--generation') + 1])
def emit(seq, direction, generation):
    print(json.dumps(dict(timestamp=time.monotonic(), sequence=seq,
        direction=direction, generation=generation)), flush=True)
for i in range(200):
    emit(i + 1, 'NEUTRAL', generation)
for line in sys.stdin:
    command = json.loads(line)
    if command.get('stop'): break
    emit(201, 'CALIBRATING', command['generation'])
'''
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "protocol_worker.py"
            script.write_text(fixture)
            model = Path(folder) / "model.task"
            model.touch()
            camera = FaceCamera(model_path=model)
            popen = subprocess.Popen

            def launch(argv, **kwargs):
                argv[2:4] = [str(script)]
                return popen(argv, **kwargs)

            with patch("motionrun.face_camera.subprocess.Popen", side_effect=launch):
                camera.start()
            process = camera.process
            try:
                self.wait_for(lambda: camera.poll().sequence == 200)
                self.assertEqual(camera.poll().direction, "NEUTRAL")
                camera.configure(0.7)
                self.wait_for(lambda: camera.poll().sequence == 201)
                self.assertEqual(camera.poll().generation, camera.generation)
                self.assertEqual(camera.poll().direction, "CALIBRATING")
                self.assertEqual(camera.sensitivity, 0.7)
            finally:
                camera.close()
            self.assertIsNotNone(process.poll())
            self.assertIsNone(camera.process)


if __name__ == "__main__":
    unittest.main()
