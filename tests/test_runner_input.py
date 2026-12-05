import math
import unittest
import numpy as np

from motionrun.face_controller import HeadPoseTracker
from motionrun.input_router import CameraReadiness, FaceSample, GestureGate, InputRouter
from motionrun.logic import Runner


class GestureTests(unittest.TestCase):
    def test_neutral_required_at_start_and_between_actions(self):
        gate = GestureGate()
        self.assertIsNone(gate.update("LEFT", 0))
        self.assertIsNone(gate.update("LEFT", 1))
        gate.update("NEUTRAL", 2)
        gate.update("NEUTRAL", 2.1)
        gate.update("LEFT", 2.2)
        self.assertEqual(gate.update("LEFT", 2.3), "LEFT")
        self.assertIsNone(gate.update("LEFT", 3))
        self.assertIsNone(gate.update("RIGHT", 4))
        self.assertIsNone(gate.update("RIGHT", 5))
        gate.update("NEUTRAL", 6)
        gate.update("NEUTRAL", 6.1)
        gate.update("RIGHT", 6.2)
        self.assertEqual(gate.update("RIGHT", 6.3), "RIGHT")

    def test_short_direction_jitter_does_not_fire(self):
        gate = GestureGate()
        gate.update("NEUTRAL", 0)
        gate.update("NEUTRAL", 0.1)
        for index in range(20):
            self.assertIsNone(gate.update("LEFT" if index % 2 else "UP", 0.2 + index * 0.02))

    def test_no_face_resets_armed_gesture(self):
        gate = GestureGate()
        gate.update("NEUTRAL", 0)
        gate.update("NEUTRAL", 0.1)
        gate.update("NO FACE", 0.2)
        gate.update("UP", 0.3)
        self.assertIsNone(gate.update("UP", 0.5))


class RouterTests(unittest.TestCase):
    def setUp(self):
        self.game = Runner(seed=7)
        self.cues = []
        self.router = InputRouter(self.game, self.cues.append)
        self.router.set_mode("HYBRID", 0)
        self.sequence = 0

    def feed(self, direction, timestamp, now=None, generation=0):
        self.sequence += 1
        self.router.update(FaceSample(timestamp, self.sequence, direction, generation),
                           timestamp if now is None else now)

    def gesture(self, action, start=0):
        self.feed("NEUTRAL", start)
        self.feed("NEUTRAL", start + 0.1)
        self.feed(action, start + 0.15)
        self.feed(action, start + 0.25)

    def test_face_actions_reach_game_and_sound(self):
        for action, attribute, expected in [("LEFT", "lane", -1), ("RIGHT", "lane", 1),
                                            ("UP", "vy", 10), ("DOWN", "slide_left", 0.85)]:
            with self.subTest(action=action):
                self.setUp()
                self.gesture(action)
                self.assertEqual(getattr(self.game, attribute), expected)
                if action in ("UP", "DOWN"):
                    self.assertEqual(self.cues, ["jump" if action == "UP" else "slide"])

    def test_holding_face_does_not_walk_across_multiple_lanes(self):
        self.gesture("LEFT")
        for index in range(100):
            self.feed("LEFT", 0.3 + index / 30)
        self.assertEqual(self.game.lane, -1)
        self.assertFalse(self.router.gate.armed)

    def test_keyboard_wins_and_pending_face_is_discarded(self):
        self.feed("NEUTRAL", 0)
        self.feed("NEUTRAL", 0.1)
        self.feed("LEFT", 0.15)
        self.router.keyboard("RIGHT", 0.2)
        for timestamp in (0.25, 0.35, 0.5, 0.6):
            self.feed("LEFT", timestamp)
        self.assertEqual(self.game.lane, 1)
        self.gesture("LEFT", 0.7)
        self.assertEqual(self.game.lane, 0)

    def test_keyboard_only_ignores_face(self):
        self.router.set_mode("KEYBOARD", 0)
        self.gesture("LEFT")
        self.assertEqual(self.game.lane, 0)
        self.router.keyboard("LEFT", 1)
        self.assertEqual(self.game.lane, -1)

    def test_same_frame_cannot_be_reused_to_satisfy_dwell(self):
        self.feed("NEUTRAL", 0)
        self.feed("NEUTRAL", 0.1)
        sample = FaceSample(0.15, 3, "LEFT")
        for now in (0.15, 0.2, 0.25):
            self.router.update(sample, now)
        self.assertEqual(self.game.lane, 0)

    def test_capture_gap_disarms_pending_gesture(self):
        self.feed("NEUTRAL", 0)
        self.feed("NEUTRAL", 0.1)
        self.feed("LEFT", 0.15)
        self.feed("LEFT", 0.5)
        self.feed("LEFT", 0.6)
        self.assertEqual(self.game.lane, 0)
        self.gesture("LEFT", 0.7)
        self.assertEqual(self.game.lane, -1)

    def test_stale_future_nan_and_old_generation_do_not_move(self):
        for sample in [FaceSample(0, 1, "LEFT"), FaceSample(2, 2, "LEFT"),
                       FaceSample(math.nan, 3, "LEFT"), FaceSample(1, 4, "LEFT", 9)]:
            self.router.update(sample, 1)
        self.assertEqual(self.game.lane, 0)
        self.assertFalse(self.router.gate.armed)

    def test_pause_and_reset_drop_gestures(self):
        self.feed("NEUTRAL", 0)
        self.feed("NEUTRAL", 0.1)
        self.feed("LEFT", 0.15)
        self.game.command("PAUSE")
        self.feed("LEFT", 0.25)
        self.game.command("PAUSE")
        self.router.reset(0.3)
        self.feed("LEFT", 0.4)
        self.feed("LEFT", 0.5)
        self.assertEqual(self.game.lane, 0)

    def test_tracking_loss_keeps_both_modes_running_with_keyboard_backup(self):
        self.router.update(None, 1)
        self.assertFalse(self.game.paused)
        self.router.set_mode("FACE", 1)
        self.router.update(None, 1.6)
        self.assertFalse(self.game.paused)
        self.feed("NEUTRAL", 1.7)
        self.assertFalse(self.game.paused)
        self.router.keyboard("LEFT", 1.9)
        self.assertEqual(self.game.lane, -1)

    def test_tracking_recovery_requires_fresh_neutral(self):
        self.feed("NEUTRAL", 0)
        self.feed("NEUTRAL", 0.1)
        self.feed("NO FACE", 0.15)
        self.feed("LEFT", 0.2)
        self.feed("LEFT", 0.3)
        self.assertEqual(self.game.lane, 0)
        self.gesture("LEFT", 0.4)
        self.assertEqual(self.game.lane, -1)

    def test_face_mode_loss_does_not_pause_start_screen(self):
        self.router.set_mode("FACE", 0)
        self.router.update(None, 1, enabled=False)
        self.assertFalse(self.game.paused)

    def test_model_pose_to_game_commands_at_different_frame_rates(self):
        for fps in (15, 30, 60):
            for yaw, pitch, attribute, expected in [(-18, 0, "lane", -1), (18, 0, "lane", 1),
                                                    (0, 18, "vy", 10), (0, -18, "slide_left", 0.85)]:
                with self.subTest(fps=fps, yaw=yaw, pitch=pitch):
                    self.setUp()
                    tracker = HeadPoseTracker()
                    for i in range(4 * fps):
                        t = i / fps
                        matrix = np.eye(4)
                        if t >= 3:
                            y, p = np.radians([yaw, pitch])
                            matrix[0, 2] = -np.sin(y) * np.cos(p)
                            matrix[1, 2] = np.sin(p)
                            matrix[2, 2] = np.cos(y) * np.cos(p)
                        direction, _ = tracker.update(matrix, t)
                        self.feed(direction, t)
                    self.assertEqual(getattr(self.game, attribute), expected)


class CameraReadinessTests(unittest.TestCase):
    def prepared(self):
        gate = CameraReadiness()
        self.assertFalse(gate.update(FaceSample(1, 1, "NEUTRAL"), 1, 0))
        self.assertTrue(gate.update(FaceSample(1.11, 2, "NEUTRAL"), 1.11, 0))
        return gate

    def test_startup_requires_fresh_contiguous_neutral_observations(self):
        for samples in [
            [(1, 1, "LEFT", 0), (1.11, 2, "LEFT", 0)],
            [(1, 1, "NEUTRAL", 0), (1, 1, "NEUTRAL", 0)],
            [(1, 1, "NEUTRAL", 0), (2, 2, "NEUTRAL", 0)],
            [(1, 1, "NEUTRAL", 9), (1.11, 2, "NEUTRAL", 9)],
        ]:
            gate = CameraReadiness()
            for t, seq, direction, generation in samples:
                self.assertFalse(gate.update(FaceSample(t, seq, direction, generation), t, 0))
        gate = CameraReadiness()
        self.assertFalse(gate.update(FaceSample(1, 1, "NEUTRAL"), 1.16, 0))

    def test_ready_survives_tracking_loss_latency_and_worker_error_after_timeout(self):
        gate = self.prepared()
        for sample, now in [(FaceSample(21, 3, "LEFT"), 21),
                            (FaceSample(21, 3, "LEFT"), 21.16),
                            (FaceSample(22, 4, "NO FACE"), 22),
                            (FaceSample(23, 5, "ERROR", message="Camera disconnected"), 23),
                            (None, 60)]:
            self.assertTrue(gate.update(sample, now, 0))
            self.assertEqual(gate.state, "READY")

    def test_startup_timeout_is_bounded_and_explicit_retry_resets_it(self):
        gate = CameraReadiness(timeout=3)
        self.assertFalse(gate.update(None, 3, 0))
        self.assertEqual(gate.state, "ERROR")
        self.assertIn("3s", gate.message)
        self.assertFalse(gate.update(FaceSample(4, 1, "NEUTRAL"), 4, 0))
        gate.begin(10)
        self.assertFalse(gate.update(FaceSample(10, 2, "NEUTRAL"), 10, 0))
        self.assertTrue(gate.update(FaceSample(10.11, 3, "NEUTRAL"), 10.11, 0))
        gate.begin(11)  # Explicit recalibration must gate play again.
        self.assertEqual(gate.state, "WAITING")
        self.assertFalse(gate.update(FaceSample(11, 4, "LEFT"), 11, 0))

    def test_game_keeps_advancing_through_loss_then_accepts_rearmed_gesture(self):
        for mode in ("HYBRID", "FACE"):
            game = Runner(seed=7)
            router = InputRouter(game)
            router.set_mode(mode, 0)
            readiness = self.prepared()
            timeline = [(21, "NEUTRAL", 0), (21.11, "NEUTRAL", 0),
                        (21.15, "LEFT", 0), (21.25, "LEFT", 0),
                        (21.35, "LEFT", 0), (21.45, "LEFT", 0),
                        (22, "NO FACE", 0), (22.2, "RIGHT", .16),
                        (22.5, "RIGHT", 0), (22.6, "RIGHT", 0),
                        (22.7, "NEUTRAL", 0), (22.81, "NEUTRAL", 0),
                        (22.85, "RIGHT", 0), (22.95, "RIGHT", 0)]
            for seq, (t, direction, delay) in enumerate(timeline, 10):
                sample = FaceSample(t, seq, direction)
                usable = readiness.update(sample, t+delay, 0)
                if not usable:
                    game.paused = True  # Same startup policy as the game loop.
                router.update(sample, t+delay, enabled=usable)
                distance = game.distance
                game.step(.01)
                self.assertGreater(game.distance, distance)
                self.assertFalse(game.paused)
                if 21.25 <= t <= 22.81:
                    self.assertEqual(game.lane, -1)
            self.assertEqual(game.lane, 0)
            router.update(None, 24)
            router.keyboard("RIGHT", 24.1)
            self.assertEqual(game.lane, 1)


if __name__ == "__main__":
    unittest.main()
