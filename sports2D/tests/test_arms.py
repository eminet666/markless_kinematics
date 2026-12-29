import unittest

import numpy as np

from app.core import arms

P = lambda *v: np.array(v, dtype=float)
BODY = P(0, 1, 0), P(-0.18, 1.5, 0), P(0.18, 1.5, 0)  # bassin, épaule gauche, épaule droite


class ArmsTest(unittest.TestCase):
    def test_free_arm_is_unchanged(self):
        fix = arms.correction(P(0.18, 1.5, 0), P(0.45, 1.5, 0), P(0.7, 1.5, 0), *BODY, 0)
        self.assertEqual(np.linalg.norm(fix), 0)

    def test_hand_is_pushed_out(self):
        shoulder, hand = P(0.18, 1.5, 0), P(0.02, 1.2, 0.03)
        fix = arms.correction(shoulder, P(0.25, 1.2, 0), hand, *BODY, 0)
        moved = shoulder + arms.matrix(fix) @ (hand - shoulder)
        self.assertGreater(np.hypot(*moved[[0, 2]]), np.hypot(*hand[[0, 2]]) + 0.05)

    def test_smooth_is_progressive(self):
        values = np.zeros((11, 3))
        values[5, 0] = 0.7
        found = arms.smooth(values)[:, 0]
        self.assertGreater(found[5], 0.6)
        self.assertLess(np.abs(np.diff(found)).max(), 0.15)


if __name__ == "__main__":
    unittest.main()
