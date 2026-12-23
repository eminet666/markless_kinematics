import tempfile
import unittest
from pathlib import Path

from app.core.review import analyse_folder


class ReviewTest(unittest.TestCase):
    def test_loss_jump_and_errors(self):
        rows = ["Frame#\tTime\tHip\t\t\tHead\t\t\t", "\t\tX1\tY1\tZ1\tX2\tY2\tZ2", ""]
        for i in range(40):
            x = 10 if 10 <= i < 20 else i + (200 if i >= 30 else 0)
            rows.append(f"{i}\t{i / 10}\t{x}\t300\t0\t{x}\t100\t0")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "a_px_person00.trc").write_text("\n".join(rows), encoding="utf-8")
            (folder / "a_m_person00.trc").write_text("\n".join(rows[:-5]), encoding="utf-8")
            (folder / "opensim_logs.txt").write_text(
                "".join(f"Frame {i} (t = 0): total, marker error: RMS = 0.02, max = 0.1\n"
                        for i in range(35)), encoding="utf-8")
            person = analyse_folder(folder)[0]
        self.assertEqual(len(person["losses"]), 1)
        self.assertEqual(person["jumps"], [3.0])
        self.assertEqual(person["median"], 0.02)
