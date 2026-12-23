import unittest

from app.core.config import build_config


class ConfigTest(unittest.TestCase):
    def test_values_are_explicit(self):
        cfg = build_config("a.mp4", "Danse (personnes qui se croisent)")
        self.assertEqual(cfg["pose"]["det_frequency"], 1)
        self.assertFalse(cfg["pose"]["blur_faces"])
        self.assertFalse(cfg["base"]["save_img"])
        self.assertGreater(len(cfg["base"]["visible_side"]), 3)

    def test_defaults_are_not_mutated(self):
        build_config("a.mp4", "Essai rapide", smoothing="Fort (3 Hz)")
        self.assertEqual(build_config("a.mp4", "1 seule personne")["base"]["nb_persons_to_detect"], 1)
        cfg = build_config("a.mp4", "1 seule personne")
        self.assertEqual(cfg["post-processing"]["butterworth"]["cut_off_frequency"], 6.0)
