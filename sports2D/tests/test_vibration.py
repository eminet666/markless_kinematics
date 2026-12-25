import unittest

import numpy as np

from app.core import vibration


class VibrationTest(unittest.TestCase):
    def test_noise_is_measured_not_motion(self):
        t = np.linspace(0, 4, 120)
        still = np.tile([0.0, 1.0, 0.0], (120, 1))
        moving = still + np.outer(np.where(t > 2, np.sin(3 * t), 0), [0.3, 0, 0])
        noise = np.random.default_rng(0).normal(0, 0.002, (120, 3))
        clean, shaky = vibration.measure(moving)[0], vibration.measure(moving + noise)[0]
        self.assertLess(clean, 0.5)
        self.assertGreater(shaky, 2)
        self.assertEqual(vibration.measure(still[:5]), (None, None))
