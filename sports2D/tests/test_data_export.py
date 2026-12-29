import csv
import json
import tempfile
import unittest
from pathlib import Path

from app.core import data_export

BVH = """HIERARCHY
ROOT pelvis
{
 OFFSET 2 1 -3
 CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation
 JOINT toes_r
 {
  OFFSET 0 -1 0
  CHANNELS 3 Zrotation Xrotation Yrotation
  End Site
  {
   OFFSET 0 0 0
  }
 }
}
MOTION
Frames: 3
Frame Time: 0.033333
2 1 -3 0 0 0 0 0 0
2 1 -3 0 0 0 0 0 0
3 1.5 -3 90 0 0 0 0 0
"""


class DataExportTest(unittest.TestCase):
    def test_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "v_m_person00.bvh").write_text(BVH)
            (folder / "v_m_person00_ik.mot").write_text(
                "x\nendheader\ntime\tknee\tpelvis_tx\n0.0\t10\t9\n0.033333\t20\t9\n")
            (folder / "v_m_person00.trc").write_text(
                "Frame#\tTime\tHip\t\t\t\n\t\tX1\tY1\tZ1\n1\t0.0\t2\t1\t-3\n")  # 2e image absente
            job = {"people": [{"name": "A", "bvh": str(folder / "v_m_person00.bvh"), "offset": 0, "clip_start": 0}],
                   "out": tmp, "stem": "v", "formats": ["csv", "json"], "separate": False,
                   "placement": "origine", "ground": False, "fps": 30}
            written, warnings = data_export.write(job, folder)
            self.assertEqual((len(written), warnings), (4, []))
            person = json.loads((folder / "v.json").read_text(encoding="utf-8"))["personnes"][0]
            self.assertEqual(person["squelette"]["valeurs"][0], [[0, 1, 0], [0, 0, 0]])
            self.assertEqual(person["squelette"]["valeurs"][1], [[1, 1.5, 0], [2, 1.5, 0]])  # rotation de 90°
            self.assertEqual(person["marqueurs"]["valeurs"], [[[0, 1, 0]], [[None, None, None]]])
            self.assertEqual(person["angles"]["noms"], ["knee"])
            with (folder / "v_A_marqueurs.csv").open() as file:
                self.assertEqual(list(csv.reader(file))[2][3:], ["", "", ""])


if __name__ == "__main__":
    unittest.main()
