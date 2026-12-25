import tempfile
import unittest
from pathlib import Path

from app.core import placement


class PlacementTest(unittest.TestCase):
    tracks = [[(2, 1), (3, 1)], [(5, 1), (5, 2)]]

    def apply(self, mode, separate=False):
        deltas = placement.shifts(self.tracks, mode, separate)
        return [[(p[0] + d[0], p[1] + d[1]) for p, d in zip(t, ds)] for t, ds in zip(self.tracks, deltas)]

    def test_modes(self):
        self.assertEqual(self.apply("reelle"), self.tracks)
        self.assertEqual(self.apply("origine"), [[(0, 0), (1, 0)], [(3, 0), (3, 1)]])
        self.assertEqual(self.apply("place"), [[(0, 0), (0, 0)], [(3, 0), (3, 0)]])
        self.assertEqual(self.apply("place", True), [[(0, 0), (0, 0)], [(0, 0), (0, 0)]])

    def test_ground(self):
        heights = [0.30 - 0.001 * i for i in range(200)]  # dérive lente (profondeur)
        for i in range(90, 110):
            heights[i] += 0.4  # saut
        feet = [h + d for h, d in zip(heights, placement.ground_lifts(heights, 18))]
        self.assertLess(max(map(abs, feet[:70] + feet[130:])), 0.01)
        self.assertGreater(feet[100], 0.35)

    def test_start_and_offset(self):
        with tempfile.TemporaryDirectory() as tmp:
            bvh = Path(tmp) / "a_m_person01.bvh"
            self.assertIsNone(placement.start_time(bvh))
            (Path(tmp) / "a_m_person01_ik.mot").write_text("x\nendheader\ntime\ta\n3.0\t1\n")
            self.assertEqual(placement.start_time(bvh), 3.0)
        self.assertEqual(placement.frame_offset(3.0, 1.0, 30000 / 1001), 61)
        self.assertEqual(placement.frame_offset(0.0, 0.0, 25), 0)
