
import numpy as np
import time

from pathlib import Path
from collections import deque

# ==========================================
# 1. CONFIGURATION
# ==========================================

MODEL_PATH = Path(__file__).with_name("face_landmarker.task")

YAW_THRESHOLD = 8.0
PITCH_THRESHOLD = 10.0

# Weight of the newest sample: higher values respond faster.
SMOOTHING = 0.75
RELEASE_THRESHOLD = 5.0
CALIBRATION_FRAMES = 30
CALIBRATION_SETTLE_SECONDS = 0.6
CALIBRATION_SPREAD = 4.0
VERTICAL_DOMINANCE = 1.25
AXIS_SWITCH_DOMINANCE = 1.5

YAW_SIGN = -1
PITCH_SIGN = 1

CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480

PRINT_OUTPUTS = False


# ==========================================
# 2. LOAD THE AI MODEL
# ==========================================

def create_detector_options(mp):
    return mp.tasks.vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_faces=1,
        min_face_detection_confidence=0.5,
        min_face_presence_confidence=0.5,
        min_tracking_confidence=0.5,
        output_face_blendshapes=False,
        output_facial_transformation_matrixes=True
    )


# ==========================================
# 3. CALCULATE HEAD ANGLES
# ==========================================

def get_head_angles(matrix):

    yaw = YAW_SIGN * np.degrees(
        np.arctan2(matrix[0, 2], matrix[2, 2])
    )

    pitch = PITCH_SIGN * np.degrees(
        np.arctan2(
            matrix[1, 2],
            np.hypot(matrix[0, 2], matrix[2, 2])
        )
    )

    return np.array([yaw, pitch])


# ==========================================
# 4. DETECT DIRECTION
# ==========================================

def detect_direction(yaw, pitch, previous, sensitivity=1.0):
    if not np.all(np.isfinite([yaw, pitch, sensitivity])) or sensitivity <= 0:
        return "NEUTRAL"
    horizontal = abs(yaw) / (YAW_THRESHOLD * sensitivity)
    vertical = abs(pitch) / (PITCH_THRESHOLD * sensitivity)
    # Allow deliberate axis changes without requiring a stop at center.
    if previous in ("LEFT", "RIGHT") and vertical >= 1 and vertical >= horizontal * AXIS_SWITCH_DOMINANCE:
        return "UP" if pitch > 0 else "DOWN"
    if previous in ("UP", "DOWN") and horizontal >= 1 and horizontal >= vertical * AXIS_SWITCH_DOMINANCE:
        return "RIGHT" if yaw > 0 else "LEFT"
    # Keep the active axis until the player returns toward center. This
    # prevents a right turn from becoming UP halfway through the movement.
    release = RELEASE_THRESHOLD * sensitivity
    if previous == "LEFT" and yaw < -release:
        return "LEFT"
    if previous == "RIGHT" and yaw > release:
        return "RIGHT"
    if previous == "UP" and pitch > release:
        return "UP"
    if previous == "DOWN" and pitch < -release:
        return "DOWN"

    horizontal = abs(yaw) / (YAW_THRESHOLD * sensitivity)
    vertical = abs(pitch) / (PITCH_THRESHOLD * sensitivity)
    # Vertical commands need a clear lead over incidental horizontal motion.
    if vertical >= 1 and vertical >= horizontal * VERTICAL_DOMINANCE:
        return "UP" if pitch > 0 else "DOWN"
    if horizontal >= 1:
        return "RIGHT" if yaw > 0 else "LEFT"
    return "NEUTRAL"


def smooth_angles(relative, previous, elapsed):
    """Keep the same response time across different camera frame rates."""
    alpha = 1 - (1 - SMOOTHING) ** (max(0.0, elapsed) * 30.0)
    return alpha * relative + (1 - alpha) * previous


def relative_angles(angles, neutral):
    return (angles - neutral + 180.0) % 360.0 - 180.0


class NeutralCalibration:
    """Collect a recent, steady window after giving the player time to settle."""

    def __init__(self):
        self.samples = deque(maxlen=CALIBRATION_FRAMES)
        self.started = None
        self.moving = False

    def add(self, angles, now):
        if self.started is None:
            self.started = now
        if now - self.started < CALIBRATION_SETTLE_SECONDS:
            return None
        self.samples.append(angles.copy())
        if len(self.samples) < CALIBRATION_FRAMES:
            return None
        samples = np.asarray(self.samples)
        spread = np.percentile(samples, 90, axis=0) - np.percentile(samples, 10, axis=0)
        self.moving = bool(np.any(spread > CALIBRATION_SPREAD))
        if self.moving:
            return None
        return np.median(samples, axis=0)


class HeadPoseTracker:
    """Reusable processing built from the standalone controller's pose primitives."""

    def __init__(self, sensitivity=1.0):
        self.sensitivity = sensitivity
        self.reset()

    def reset(self):
        self.neutral = None
        self.calibration = NeutralCalibration()
        self.smoothed = np.zeros(2)
        self.last_time = None
        self.direction = "CALIBRATING"

    def update(self, matrix, now):
        angles = get_head_angles(matrix) if matrix is not None else None
        if angles is None or not np.all(np.isfinite(angles)):
            self.direction = "NO FACE"
            self.smoothed = np.zeros(2)
            self.last_time = None
            if self.neutral is None:
                self.calibration = NeutralCalibration()
        elif self.neutral is None:
            self.direction = "CALIBRATING"
            self.neutral = self.calibration.add(angles, now)
            if self.neutral is not None:
                self.direction = "NEUTRAL"
                self.last_time = now
        else:
            elapsed = now - self.last_time if self.last_time is not None else 1 / 30
            self.smoothed = smooth_angles(relative_angles(angles, self.neutral), self.smoothed, elapsed)
            self.last_time = now
            self.direction = detect_direction(*self.smoothed, self.direction, self.sensitivity)
        return self.direction, self.smoothed.copy()


# ==========================================
# 5. START WEBCAM
# ==========================================

def main():
    import cv2
    import mediapipe as mp

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(f"Place the MediaPipe face_landmarker.task model at {MODEL_PATH}")
    options = create_detector_options(mp)

    cap = cv2.VideoCapture(0)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, 30)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    if not cap.isOpened():
        print("ERROR: Cannot open webcam.")
        cap.release()
        return

    tracker = HeadPoseTracker()
    sensitivity = 1.0

    direction = "NEUTRAL"

    timestamps = deque()
    last_timestamp = -1

    print("MotionRun Face Controller Started")
    print("Look straight for calibration.")
    print("C = Recalibrate | Q = Quit")

    try:
        with mp.tasks.vision.FaceLandmarker.create_from_options(
            options
        ) as detector:

            while True:

                success, frame = cap.read()

                if not success:
                    print("ERROR: Cannot read webcam.")
                    break

                # Convert image for MediaPipe
                rgb = cv2.cvtColor(
                    frame, cv2.COLOR_BGR2RGB
                )

                mp_image = mp.Image(
                    image_format=mp.ImageFormat.SRGB,
                    data=rgb
                )

                timestamp = max(
                    time.monotonic_ns() // 1000000,
                    last_timestamp + 1
                )
                last_timestamp = timestamp

                # Run AI inference
                start = time.perf_counter()

                result = detector.detect_for_video(
                    mp_image, timestamp
                )

                inference_ms = (
                    time.perf_counter() - start
                ) * 1000

                matrices = result.facial_transformation_matrixes
                direction, smoothed = tracker.update(
                    matrices[0] if matrices else None, time.perf_counter()
                )
                yaw, pitch = smoothed
                neutral, calibration = tracker.neutral, tracker.calibration

                # ==================================
                # 7. CALCULATE OUTPUT RATE
                # ==================================

                now = time.perf_counter()
                timestamps.append(now)

                while timestamps and now - timestamps[0] > 1:
                    timestamps.popleft()

                fps = ((len(timestamps) - 1) / (timestamps[-1] - timestamps[0])
                       if len(timestamps) > 1 else 0.0)

                # ==================================
                # 8. OUTPUT FOR THE FUTURE GAME
                # ==================================

                game_output = {
                    "direction": direction,
                    "yaw": round(float(yaw), 2),
                    "pitch": round(float(pitch), 2),
                    "outputs_per_sec": round(fps, 1),
                    "inference_ms": round(inference_ms, 2)
                }

                if PRINT_OUTPUTS:
                    print(game_output)

                # ==================================
                # 9. DISPLAY WEBCAM
                # ==================================

                frame = cv2.flip(frame, 1)

                if direction == "NO FACE":
                    color = (0, 0, 255)
                elif direction == "CALIBRATING":
                    color = (0, 200, 255)
                else:
                    color = (0, 255, 0)

                cv2.rectangle(
                    frame,
                    (0, 0),
                    (frame.shape[1], 155),
                    (25, 25, 25),
                    -1
                )

                cv2.putText(
                    frame, direction,
                    (20, 45),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1.2, color, 3
                )

                cv2.putText(
                    frame,
                    f"Yaw: {yaw:.1f} | Pitch: {pitch:.1f}",
                    (20, 80),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65, (255, 255, 255), 1
                )

                cv2.putText(
                    frame,
                    f"Processing/sec: {fps:.1f}",
                    (20, 110),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65, (0, 255, 255), 2
                )

                cv2.putText(
                    frame,
                    f"Inference: {inference_ms:.1f} ms",
                    (20, 140),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65, (255, 255, 255), 1
                )

                height, width = frame.shape[:2]
                cv2.rectangle(frame, (0, height - 92), (width, height), (25, 25, 25), -1)
                if neutral is None:
                    status = ("Hold still; look comfortably straight" if calibration.moving
                              else f"Look straight; hold still: {len(calibration.samples)}/{CALIBRATION_FRAMES}")
                else:
                    status = f"Thresholds: yaw {YAW_THRESHOLD * sensitivity:.1f} / pitch {PITCH_THRESHOLD * sensitivity:.1f} deg"
                for index, text in enumerate((status, "C: recalibrate | Q: quit", "+: more sensitive | -: less sensitive")):
                    cv2.putText(frame, text, (12, height - 67 + index * 25),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

                cv2.imshow(
                    "MotionRun - AI Face Controller",
                    frame
                )

                key = cv2.waitKey(1) & 0xFF

                if key in (ord("c"), ord("C")):
                    tracker.reset()
                    direction = "CALIBRATING"
                    print("Recalibrating. Look straight.")

                elif key in (ord("+"), ord("="), ord("-"), ord("_")):
                    step = -0.1 if key in (ord("+"), ord("=")) else 0.1
                    sensitivity = round(float(np.clip(sensitivity + step, 0.5, 2.0)), 1)
                    tracker.sensitivity = sensitivity
                    tracker.direction = "NEUTRAL"

                elif key in (ord("q"), ord("Q")):
                    break

    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
