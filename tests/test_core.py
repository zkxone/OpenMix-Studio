import unittest
from openmix.core import Track, compatibility, order_tracks


class CoreTests(unittest.TestCase):
    def test_identical(self):
        a = Track("a", 128, "A minor", 60, -12)
        self.assertEqual(compatibility(a, a), 100)

    def test_order(self):
        a = Track("a", 128, "A minor", 60, -12)
        b = Track("b", 130, "A minor", 60, -12)
        c = Track("c", 150, "C major", 60, -12)
        self.assertEqual(order_tracks([c, b, a]), [a, b, c])

    def test_empty(self):
        self.assertEqual(order_tracks([]), [])

    def test_zero(self):
        a = Track("a", 0, "Unknown", 1, -100)
        self.assertEqual(compatibility(a, a), 0)
