import tempfile
import unittest
from pathlib import Path

from app.core.summary import archive, compare, verdict


class SummaryTest(unittest.TestCase):
    def test_archive_keeps_files_and_compare_finds_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "a_Sports2D"
            folder.mkdir()
            (folder / "x.txt").write_text("x")
            old = archive(folder)
            self.assertFalse(folder.exists())
            self.assertTrue((old / "x.txt").is_file())
            folder.mkdir()
            self.assertIn("Archive ", compare(folder))

    def test_verdict(self):
        base = {"tracked": 100, "jumps": [], "share_bad": 0.0}
        self.assertEqual(verdict(base), "exploitable")
        self.assertEqual(verdict({**base, "share_bad": 0.3}), "à vérifier")
        self.assertEqual(verdict({**base, "tracked": 50}), "à refaire")
