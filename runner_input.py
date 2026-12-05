"""Deterministic input arbitration; no camera, browser, or VPython dependency."""
from dataclasses import dataclass
import math

MOVEMENTS = frozenset(("LEFT", "RIGHT", "UP", "DOWN"))
MODES = ("KEYBOARD", "HYBRID", "FACE")
MAX_AGE = 0.15


@dataclass(frozen=True, slots=True)
class FaceSample:
    timestamp: float
    sequence: int
    direction: str
    generation: int = 0
    message: str = ""
    yaw: float = 0.0
    pitch: float = 0.0


class GestureGate:
    """A neutral return arms exactly one stable gesture, using capture times."""

    def __init__(self, dwell=0.08, neutral_time=0.1):
        self.dwell, self.neutral_time = dwell, neutral_time
        self.reset()

    def reset(self):
        self.armed = False
        self.candidate = None
        self.since = None

    def update(self, direction, timestamp):
        if direction not in MOVEMENTS and direction != "NEUTRAL":
            self.reset()
            return None
        if direction != self.candidate:
            self.candidate, self.since = direction, timestamp
        duration = timestamp - self.since
        if direction == "NEUTRAL":
            if duration >= self.neutral_time - 1e-9:
                self.armed = True
        elif self.armed and duration >= self.dwell - 1e-9:
            self.armed = False
            return direction
        return None


class InputRouter:
    def __init__(self, game, feedback=lambda cue: None):
        self.game, self.feedback = game, feedback
        self.reason = "initializing"
        self.last_action = "none"
        self.mode = "KEYBOARD"
        self.gate = GestureGate()
        self.last_keyboard = -math.inf
        self.generation = 0
        self.reset(0.0)

    def reset(self, now):
        self.gate.reset()
        self.not_before = now
        self.last_sequence = -1
        self.last_timestamp = -math.inf
        self.missing_since = now
        self.tracking = False
        self.status = "Look straight to arm face controls"

    def set_mode(self, mode, now, generation=0):
        if mode not in MODES:
            raise ValueError(mode)
        self.mode, self.generation = mode, generation
        self.reset(now)

    def dispatch(self, action):
        before = self.game.vy, self.game.slide_left
        before_state = (self.game.lane, self.game.vy, self.game.slide_left, self.game.paused)
        self.game.command(action)
        after_state = (self.game.lane, self.game.vy, self.game.slide_left, self.game.paused)
        self.last_action = f"{action}: {'applied' if before_state != after_state else 'ignored by game (boundary / airborne / paused)'}"
        print(f"[input] Runner.command({action}) {before_state} -> {after_state}", flush=True)
        if self.game.vy > before[0]:
            self.feedback("jump")
        elif self.game.slide_left > before[1]:
            self.feedback("slide")

    def keyboard(self, action, now):
        self.last_keyboard = now
        self.reset(now)
        self.dispatch(action)

    def update(self, sample, now, enabled=True):
        if self.mode == "KEYBOARD":
            self.reason = "keyboard mode"
            self.status = "Keyboard controls"
            return
        valid = (sample is not None and sample.generation == self.generation
                 and math.isfinite(sample.timestamp) and self.not_before <= sample.timestamp <= now
                 and now - sample.timestamp <= MAX_AGE
                 and sample.direction in MOVEMENTS | {"NEUTRAL"})
        self.reason = (
            "no observation" if sample is None else
            "generation mismatch" if sample.generation != self.generation else
            "invalid timestamp" if not math.isfinite(sample.timestamp) else
            "before reset barrier" if sample.timestamp < self.not_before else
            "future timestamp" if sample.timestamp > now else
            "stale observation (>150ms)" if now - sample.timestamp > MAX_AGE else
            sample.direction if sample.direction not in MOVEMENTS | {"NEUTRAL"} else "fresh")
        self.tracking = valid
        if not valid:
            self.gate.reset()
            self.status = (sample.message or sample.direction) if sample else "Waiting for camera"
            if sample and sample.direction in MOVEMENTS | {"NEUTRAL"}:
                self.status = "Camera data is stale; keyboard available"
            if self.missing_since is None:
                self.missing_since = now
            self.status += " | face input unavailable; game continues, keyboard available"
            return
        self.missing_since = None
        self.status = (f"{sample.direction}  yaw {sample.yaw:.0f} / pitch {sample.pitch:.0f}"
                       + ("" if self.gate.armed else " | return to center between gestures"))
        if not enabled or self.game.paused or not self.game.alive or now - self.last_keyboard < 0.25:
            self.reason = "waiting to start / paused / game over / keyboard priority"
            self.gate.reset()
            return
        if sample.sequence <= self.last_sequence or sample.timestamp <= self.last_timestamp:
            self.reason = "waiting for next observation"
            return
        if sample.timestamp - self.last_timestamp > MAX_AGE:
            self.gate.reset()  # A gap is not evidence that a pose stayed steady.
        self.last_sequence, self.last_timestamp = sample.sequence, sample.timestamp
        action = self.gate.update(sample.direction, sample.timestamp)
        self.reason = ("action dispatched" if action else "armed; gesture dwell" if self.gate.armed
                       else "neutral dwell / return to center")
        if action:
            self.dispatch(action)


class CameraReadiness:
    """Startup gate only. Once ready, tracking health belongs to InputRouter.

    Only an explicit begin() (camera start/retry/recalibration) clears readiness.
    A delayed frame or lost face during play must never restart the startup timer.
    """
    def __init__(self, timeout=20.0):
        self.timeout = timeout
        self.begin(0.0)

    def begin(self, now):
        self.started = now
        self.state = "WAITING"
        self.neutral_since = None
        self.last_sequence = -1
        self.last_neutral_timestamp = None
        self.message = "Starting camera"

    def update(self, sample, now, generation):
        if self.state == "READY":
            return True
        if self.state == "ERROR":
            return False
        valid = (sample is not None and sample.generation == generation
                 and math.isfinite(sample.timestamp) and 0 <= now-sample.timestamp <= MAX_AGE)
        if valid and sample.direction == "ERROR":
            self.state, self.message = "ERROR", sample.message
            return False
        if valid and sample.direction == "NEUTRAL":
            if sample.sequence > self.last_sequence:
                self.last_sequence = sample.sequence
                if (self.last_neutral_timestamp is None
                        or not 0 < sample.timestamp-self.last_neutral_timestamp <= MAX_AGE):
                    self.neutral_since = sample.timestamp
                self.last_neutral_timestamp = sample.timestamp
                if sample.timestamp-self.neutral_since >= 0.1-1e-9:
                    self.state, self.message = "READY", "Tracking ready. SPACE to start"
                    return True
        else:
            self.neutral_since = None
            self.last_neutral_timestamp = None
        self.state = "WAITING"
        self.message = sample.message or sample.direction if sample else "Waiting for worker"
        if now-self.started >= self.timeout:
            self.state = "ERROR"
            self.message = f"Camera readiness timed out ({self.timeout:g}s). C retry; K keyboard only. Close other camera apps."
        return False
