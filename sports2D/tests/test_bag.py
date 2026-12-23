import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np
from rosbags.rosbag1 import Writer
from rosbags.typesys import Stores, get_typestore

from app.core.bag import extract


def message(encoding, data, step):
    return (struct.pack("<III", 0, 0, 0) + struct.pack("<I", 0) + struct.pack("<III", 48, 64, len(encoding))
            + encoding.encode() + struct.pack("<BII", 0, step, len(data)) + data)


class BagTest(unittest.TestCase):
    def test_extract(self):
        store = get_typestore(Stores.ROS1_NOETIC)
        with tempfile.TemporaryDirectory() as tmp:
            bag, data = Path(tmp) / "essai.bag", Path(tmp) / "data"
            with Writer(bag) as writer:
                rgb = writer.add_connection("/a", "sensor_msgs/msg/Image", typestore=store)
                depth = writer.add_connection("/b", "sensor_msgs/msg/Image", typestore=store)
                for i in range(5):
                    t = i * 33_000_000 + 1
                    writer.write(rgb, t, message("rgb8", bytes(64 * 48 * 3), 192))
                    writer.write(depth, t, message("16UC1", np.full((48, 64), 1000, np.uint16).tobytes(), 128))
            extract(bag, data)
            self.assertTrue((data / "essai_rgb.mp4").is_file())
            frames = np.load(data / "depth" / "essai_depth_mm.npz")["depth_mm"]
            self.assertEqual((frames.shape, int(frames[4, 0, 0])), ((5, 48, 64), 1000))
