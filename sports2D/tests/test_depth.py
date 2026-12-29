import unittest

import numpy as np

from app.core import bag, depth

PINHOLE = {"width": 64, "height": 48, "intrinsic": [50, 50, 32, 24], "distortion": [0] * 8}
CALIB = {"color": PINHOLE, "depth": PINHOLE,
         "depth_to_color": {"rotation": [1, 0, 0, 0, 1, 0, 0, 0, 1], "translation": [0, 0, 0]}}


class DepthTest(unittest.TestCase):
    def test_align_and_sample(self):
        image = np.full((48, 64), 3000, np.uint16)
        image[20:30, 28:36] = 2000  # un membre devant le fond
        aligned = depth.align(image, depth.rays(PINHOLE), CALIB, scale=1)
        self.assertEqual(depth.sample(aligned, 32, 25), 2000)
        self.assertEqual(depth.sample(aligned, 10, 10), 3000)
        self.assertTrue(np.isnan(depth.sample(np.full((48, 64), np.inf), 10, 10)))

    def test_implausible_measure_is_rejected(self):
        at = lambda x, y: np.tile([x, y, 0.0], (6, 1))
        points = {"RShoulder": at(-0.2, 1.5), "LShoulder": at(0.2, 1.5), "RElbow": at(-0.5, 1.5),
                  "LElbow": at(0.2, 1.3), "RWrist": at(-0.8, 1.5), "LWrist": at(0.2, 1.1)}
        distances = {name: np.full(6, 2.5) for name in points}
        distances["RWrist"] = np.full(6, 4.0)  # le mur, à côté du poignet
        z, share = depth.apply(points, distances)
        self.assertEqual(float(z["RWrist"][0]), 0.0)
        self.assertLess(share, 1)

    def test_infrared_is_not_depth(self):
        self.assertTrue(bag.INFRARED.search("/cam/sensor_1/frameType_1"))
        self.assertFalse(bag.INFRARED.search("/cam/sensor_3/frameType_3"))
        self.assertFalse(bag.INFRARED.search("/device_0/sensor_0/Depth_0/image/data"))


if __name__ == "__main__":
    unittest.main()
