"""Camera-only subprocess and a bounded latest-observation mailbox."""
from dataclasses import asdict
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time

from .input_router import FaceSample
from .paths import MODEL_PATH


class FaceCamera:
    def __init__(self, camera_index=0, model_path=None):
        self.camera_index = camera_index
        self.model_path = Path(model_path) if model_path else MODEL_PATH
        self.generation = 0
        self.sensitivity = 1.0
        self.process = None
        self.sample = None
        self.reader = None
        self.lock = threading.Lock()

    def _store(self, sample):
        with self.lock:
            self.sample = sample

    def start(self):
        self.close()
        self.generation += 1
        self._store(FaceSample(time.monotonic(), 0, "STARTING", self.generation, "Starting camera..."))
        if not self.model_path.is_file():
            self._store(FaceSample(time.monotonic(), 0, "ERROR", self.generation,
                                   "Missing face_landmarker.task. Run setup_face.py; keyboard works."))
            return
        try:
            self.process = subprocess.Popen(
                [sys.executable, "-u", "-m", "motionrun.face_camera", "--worker",
                 "--camera", str(self.camera_index), "--model", str(self.model_path.resolve()),
                 "--generation", str(self.generation), "--sensitivity", str(self.sensitivity)],
                cwd=str(Path(__file__).resolve().parents[1]),
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace",
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except OSError as exc:
            self._store(FaceSample(time.monotonic(), 0, "ERROR", self.generation, str(exc)))
            return
        self.reader = threading.Thread(target=self._read, args=(self.process, self.generation), daemon=True)
        self.reader.start()

    def _read(self, process, generation):
        try:
            for line in process.stdout:
                try:
                    sample = FaceSample(**json.loads(line))
                except (ValueError, TypeError):
                    continue  # Native libraries occasionally log to stdout.
                if generation <= sample.generation == self.generation:
                    self._store(sample)
        finally:
            process.stdout.close()
            if process is self.process:
                with self.lock:
                    if self.sample is None or self.sample.direction != "ERROR":
                        self.sample = FaceSample(time.monotonic(), 0, "ERROR", self.generation,
                                                 "Camera stopped. Press C to retry; keyboard available.")

    def poll(self):
        with self.lock:
            return self.sample

    def configure(self, sensitivity=None):
        if sensitivity is not None:
            self.sensitivity = round(max(0.5, min(2.0, sensitivity)), 1)
        self.generation += 1
        self._store(FaceSample(time.monotonic(), 0, "CALIBRATING", self.generation,
                               "Look comfortably straight and hold still"))
        if self.process and self.process.poll() is None:
            self._send({"generation": self.generation, "sensitivity": self.sensitivity})
        else:
            self.start()

    def _send(self, command):
        try:
            self.process.stdin.write(json.dumps(command) + "\n")
            self.process.stdin.flush()
        except (OSError, ValueError):
            pass

    def close(self):
        process = self.process
        if process is None:
            return
        if process.poll() is None:
            self._send({"stop": True})
            try:
                process.wait(timeout=0.75)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=2)
        if process.stdin:
            try:
                process.stdin.close()
            except OSError:
                pass
        if self.reader:
            self.reader.join(timeout=0.5)
        self.process = self.reader = None


def camera_worker(args):
    sequence = 0
    generation = args.generation

    def emit(direction, captured=None, message="", yaw=0.0, pitch=0.0):
        nonlocal sequence
        sequence += 1
        sample = FaceSample(time.monotonic() if captured is None else captured,
                            sequence, direction, generation, message, float(yaw), float(pitch))
        print(json.dumps(asdict(sample), allow_nan=False), flush=True)

    commands = queue.Queue(maxsize=1)

    def read_commands():
        for line in sys.stdin:
            try:
                command = json.loads(line)
            except ValueError:
                continue
            try:
                commands.get_nowait()
            except queue.Empty:
                pass
            commands.put_nowait(command)
        try:
            commands.get_nowait()
        except queue.Empty:
            pass
        commands.put_nowait({"stop": True})

    cap = None
    try:
        emit("STARTING", message="Importing OpenCV...")
        import cv2
        emit("STARTING", message="Importing MediaPipe (TensorFlow doc helpers disabled)...")
        # TensorFlow is optional and only used by MediaPipe's documentation helpers.
        # Do not pay its initialization cost in the camera subprocess.
        sys.modules["tensorflow"] = None
        import mediapipe as mp
        from .face_controller import (CAMERA_HEIGHT, CAMERA_WIDTH, HeadPoseTracker,
                                     create_detector_options)
        options = create_detector_options(mp)
        options.base_options.model_asset_path = args.model
        tracker = HeadPoseTracker(args.sensitivity)
        threading.Thread(target=read_commands, daemon=True).start()
        emit("STARTING", message="Opening camera...")
        cap = cv2.VideoCapture(args.camera)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
        cap.set(cv2.CAP_PROP_FPS, 30)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if not cap.isOpened():
            raise RuntimeError("Cannot open camera. Close other camera apps; keyboard available.")
        timestamp = -1
        emit("STARTING", message="Loading face model...")
        with mp.tasks.vision.FaceLandmarker.create_from_options(options) as detector:
            while True:
                try:
                    command = commands.get_nowait()
                except queue.Empty:
                    command = None
                if command:
                    if command.get("stop"):
                        break
                    generation = command["generation"]
                    tracker.sensitivity = command["sensitivity"]
                    tracker.reset()
                read_started = time.monotonic()
                success, frame = cap.read()
                captured = time.monotonic()
                if not success:
                    raise RuntimeError("Cannot read camera. Press C to retry; keyboard available.")
                timestamp = max(int(captured * 1000), timestamp + 1)
                image = mp.Image(image_format=mp.ImageFormat.SRGB,
                                 data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                result = detector.detect_for_video(image, timestamp)
                matrices = result.facial_transformation_matrixes
                direction, angles = tracker.update(matrices[0] if matrices else None, captured)
                message = (f"Look straight; hold still: {len(tracker.calibration.samples)}/30"
                           if direction == "CALIBRATING" else "")
                message += f" capture {(captured-read_started)*1000:.0f}ms inference {(time.monotonic()-captured)*1000:.0f}ms"
                emit(direction, captured, message, *angles)
    except Exception as exc:
        emit("ERROR", message=f"{exc}. Install requirements/face.txt / run setup_face.py; keyboard available.")
    finally:
        if cap is not None:
            cap.release()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true", required=True)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--model", required=True)
    parser.add_argument("--generation", type=int, default=0)
    parser.add_argument("--sensitivity", type=float, default=1.0)
    camera_worker(parser.parse_args())
