import tempfile
import unittest
from pathlib import Path

from app.core import names
from app.core.export import find_bvh


class ExportTest(unittest.TestCase):
    def test_bvh_and_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("a_m_person01.bvh", "a_m_person00.bvh", "a_m_person00_filt.bvh"):
                (folder / name).write_text("x")
            self.assertEqual(list(find_bvh(folder)), ["00", "01"])
            names.write(folder, {"00": " Éric ", "01": ""})
            self.assertEqual(names.read(folder), {"00": "Éric"})
