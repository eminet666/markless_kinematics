import unittest

from app.core import identity


class IdentityTest(unittest.TestCase):
    def test_swap_merge_cut(self):
        people = {"00": {0: [1], 1: [1], 2: [2]}, "01": {0: [2], 1: [2]}, "02": {5: [9]}}
        identity.apply(people, ("echanger", "00", "01", 2))
        self.assertEqual(people["01"], {0: [2], 1: [2], 2: [2]})
        identity.apply(people, ("fusionner", "00", "02"))
        self.assertEqual(sorted(people["00"]), [0, 1, 5])
        self.assertEqual(identity.fill(people["00"])[3], [5.0])
        identity.apply(people, ("couper", "00", 0, 1))
        self.assertEqual(people["00"], {5: [9]})
