import re
import unittest
from pathlib import Path

from app.ui import tooltip

UI = Path(tooltip.__file__).parent


class TooltipTest(unittest.TestCase):
    def test_every_key_used_in_the_interface_exists(self):
        code = "".join(p.read_text(encoding="utf-8") for p in UI.glob("*.py"))
        for key in re.findall(r'tooltip\.add\("(\w+)"[,)]', code):
            self.assertIn(key, tooltip.TEXTS)

    def test_texts_stay_short(self):
        for key, text in tooltip.TEXTS.items():
            self.assertLessEqual(len(text), 130, key)


if __name__ == "__main__":
    unittest.main()
