import tempfile
import unittest
from pathlib import Path

from app.core.cut import free_name


class CutTest(unittest.TestCase):
    def test_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = free_name("danse.mov", tmp)
            first.touch()
            self.assertEqual(first.name, "danse_cut.mp4")
            self.assertEqual(free_name("danse.mov", tmp), Path(tmp) / "danse_cut2.mp4")
