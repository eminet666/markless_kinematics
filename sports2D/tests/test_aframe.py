import tempfile
import unittest
from pathlib import Path

from app.core import aframe


class AframeTest(unittest.TestCase):
    def test_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(aframe.write(tmp, "v"))
            (Path(tmp) / "v.glb").write_bytes(b"glTF")
            text = aframe.write(tmp, "a&b").read_text(encoding="utf-8")  # « & » : à échapper, valide sous Windows
            self.assertIn('["Z2xURg=="]', text)
            self.assertIn("a&amp;b", text)
            self.assertNotIn("__MODELS__", text)


if __name__ == "__main__":
    unittest.main()
