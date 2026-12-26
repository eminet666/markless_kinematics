import unittest

import numpy as np

from app.core import orientation


class OrientationTest(unittest.TestCase):
    names = ["Nose", "Neck", "RShoulder", "LShoulder", "RHip", "LHip", "RBigToe", "LBigToe", "RHeel", "LHeel"]

    def test_full_turn(self):
        angle = np.linspace(0, 2 * np.pi, 240)
        points = np.zeros((240, len(self.names), 3))
        for i, name in enumerate(self.names):
            side = 1 if name.startswith("R") else -1 if name.startswith("L") else 0
            front = 0.2 if name == "Nose" or name.endswith("Toe") else 0
            points[:, i, 0] = -side * 0.2 * np.cos(angle) + front * np.sin(angle)
        found = orientation.apply(self.names, points)
        depth = found[:, 2, 2] - found[:, 3, 2]  # épaule droite - gauche
        self.assertLess(np.abs(depth - 0.4 * np.sin(angle))[10:-10].max(), 0.08)
        with self.assertRaises(ValueError):
            orientation.apply(self.names, found)
