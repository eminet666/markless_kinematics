import unittest

import numpy as np
import pandas as pd
from scipy import signal

from app.core import adaptive


def butterworth(config, fps, col):
    b, a = signal.butter(2, int(config["filtering"]["butterworth"]["cut_off_frequency"]) / (fps / 2))
    return pd.Series(signal.filtfilt(b, a, col), index=col.index)


class AdaptiveTest(unittest.TestCase):
    def test_still_and_moving(self):
        t = np.arange(0, 12, 1 / 30)
        true = 500 + np.where((t > 4) & (t < 8), 200 * np.sin(2 * np.pi * (t - 4)), 0.0)
        noisy = pd.Series(true + np.random.default_rng(1).normal(0, 3, len(t)))
        config = {"filtering": {"butterworth": {"cut_off_frequency": 6}}}
        smooth = adaptive.wrap(butterworth)(config, 30, noisy)
        rest, move = (t > 0.5) & (t < 3.5), (t > 4.3) & (t < 7.7)
        self.assertLess(np.std(smooth[rest] - 500), 0.6 * np.std(butterworth(config, 30, noisy)[rest] - 500))
        self.assertLess(np.sqrt(np.mean((smooth[move] - true[move]) ** 2)), 2.0)
