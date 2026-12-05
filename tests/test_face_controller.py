import unittest

import numpy as np

from motionrun.face_controller import (
    HeadPoseTracker, NeutralCalibration, detect_direction, get_head_angles,
    relative_angles, smooth_angles,
)


class DirectionTests(unittest.TestCase):
    def test_cardinal_directions(self):
        for yaw, pitch, expected in [(0, 0, "NEUTRAL"), (-12, 0, "LEFT"),
                                     (12, 0, "RIGHT"), (0, 15, "UP"), (0, -15, "DOWN")]:
            with self.subTest(expected=expected):
                self.assertEqual(detect_direction(yaw, pitch, "NEUTRAL"), expected)

    def test_incidental_pitch_preserves_turn(self):
        self.assertEqual(detect_direction(12, 12, "RIGHT"), "RIGHT")

    def test_deliberate_axis_changes(self):
        self.assertEqual(detect_direction(6, 18, "RIGHT"), "UP")
        self.assertEqual(detect_direction(-18, 6, "UP"), "LEFT")

    def test_release_and_jitter(self):
        direction = "RIGHT"
        for yaw in (7.9, 8.1, 6, 5.1):
            direction = detect_direction(yaw, 0, direction)
            self.assertEqual(direction, "RIGHT")
        self.assertEqual(detect_direction(4.9, 0, direction), "NEUTRAL")

    def test_fast_reversal(self):
        self.assertEqual(detect_direction(-12, 0, "RIGHT"), "LEFT")

    def test_sensitivity(self):
        self.assertEqual(detect_direction(5, 0, "NEUTRAL", 0.5), "RIGHT")
        self.assertEqual(detect_direction(5, 0, "NEUTRAL", 2), "NEUTRAL")

    def test_invalid_input_is_neutral(self):
        for args in [(np.nan, 0, 1), (0, np.inf, 1), (0, 0, 0)]:
            self.assertEqual(detect_direction(args[0], args[1], "RIGHT", args[2]), "NEUTRAL")


class PoseTests(unittest.TestCase):
    def test_tracker_calibrates_classifies_and_recovers_from_lost_face(self):
        tracker = HeadPoseTracker()
        for i in range(60):
            tracker.update(np.eye(4), i / 30)
        self.assertEqual(tracker.direction, "NEUTRAL")
        turn = np.eye(4)
        angle = np.radians(-18)
        turn[0, 2], turn[2, 2] = np.sin(angle), np.cos(angle)
        direction, angles = tracker.update(turn, 2.1)
        self.assertEqual(direction, "RIGHT")
        self.assertGreater(angles[0], 8)
        tracker.update(None, 2.2)
        self.assertEqual(tracker.direction, "NO FACE")
        self.assertEqual(tracker.update(np.eye(4), 2.3)[0], "NEUTRAL")
        tracker.reset()
        self.assertIsNone(tracker.neutral)
        self.assertEqual(tracker.direction, "CALIBRATING")

    def test_identity_pose(self):
        np.testing.assert_allclose(get_head_angles(np.eye(4)), [0, 0])

    def test_angle_boundary(self):
        np.testing.assert_allclose(relative_angles(np.array([-179, 179]), np.array([179, -179])), [2, -2])

    def test_response_is_frame_rate_independent(self):
        results = []
        for fps in (15, 30, 60):
            pose = np.zeros(2)
            for _ in range(fps // 5):
                pose = smooth_angles(np.array([12., 0]), pose, 1 / fps)
            results.append(pose)
        np.testing.assert_allclose(results, np.tile(results[0], (3, 1)))
        self.assertGreater(results[0][0], 11.9)

    def test_calibration_settles_then_accepts_steady_pose(self):
        calibration = NeutralCalibration()
        self.assertIsNone(calibration.add(np.array([2., 3.]), 0))
        self.assertIsNone(calibration.add(np.array([2., 3.]), 0.3))
        result = None
        for i in range(30):
            result = calibration.add(np.array([2., 3.]), 0.7 + i / 30)
        np.testing.assert_allclose(result, [2, 3])

    def test_calibration_rejects_movement_and_recovers(self):
        calibration = NeutralCalibration()
        calibration.add(np.zeros(2), 0)
        for i in range(30):
            result = calibration.add(np.array([float(i), 0]), 1 + i / 30)
        self.assertIsNone(result)
        self.assertTrue(calibration.moving)
        for i in range(30):
            result = calibration.add(np.array([2., 3.]), 2 + i / 30)
        np.testing.assert_allclose(result, [2, 3])


if __name__ == "__main__":
    unittest.main()
