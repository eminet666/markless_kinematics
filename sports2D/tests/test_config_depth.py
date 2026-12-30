import tempfile
import unittest
from pathlib import Path

from app.core.config import build_config


class DepthConfigTest(unittest.TestCase):
    def test_depth_forces_3d_only_when_files_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "essai_rgb.mp4"
            options = {"ik": False, "augmentation": False, "use_depth": True}
            cfg = build_config(video, "1 seule personne", **options)
            self.assertFalse(cfg["kinematics"]["do_augmentation"])
            self.assertNotIn("use_depth", cfg["post-processing"])
            (Path(tmp) / "depth").mkdir()
            for name in ("essai_depth_mm.npz", "essai_calib.json"):
                (Path(tmp) / "depth" / name).touch()
            cfg = build_config(video, "1 seule personne", **options)
            self.assertTrue(cfg["kinematics"]["do_augmentation"])
            self.assertTrue(cfg["post-processing"]["use_depth"])


if __name__ == "__main__":
    unittest.main()
