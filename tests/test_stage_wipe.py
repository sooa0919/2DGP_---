import unittest
from unittest.mock import Mock, patch

from code.settings import SCREEN_WIDTH
from code.stage_wipe import StageWipe


class StageWipeTests(unittest.TestCase):
    def setUp(self):
        with patch('pico2d.load_image', side_effect=lambda *_: Mock()):
            self.wipe = StageWipe()

    def test_dark_sweeps_in_from_the_right_then_light_returns_from_the_left(self):
        wipe = self.wipe
        edges = []
        for _ in range(7):
            edges.append(wipe.dark_from())
            wipe.update(wipe.OUT / 7)
        # Out: the dark's left edge moves from off the right to off the left.
        self.assertGreater(edges[0], SCREEN_WIDTH)
        self.assertEqual(edges, sorted(edges, reverse=True))
        wipe.update(wipe.OUT)
        self.assertEqual(wipe.phase, 'loading')
        self.assertFalse(wipe.needs_level)  # Not until a fully dark frame is shown.
        wipe.draw()
        self.assertTrue(wipe.needs_level)
        wipe.ready = True
        wipe.update(wipe.HOLD)
        self.assertEqual(wipe.phase, 'in')
        edges = []
        for _ in range(7):
            edges.append(wipe.dark_from())
            wipe.update(wipe.IN / 7)
        # In: the left side lights first, the dark retreats to the right.
        self.assertLess(edges[0], 0)
        self.assertEqual(edges, sorted(edges))
        wipe.update(wipe.IN)
        self.assertTrue(wipe.done)

    def test_waits_in_the_dark_until_the_next_stage_is_ready(self):
        wipe = self.wipe
        wipe.update(wipe.OUT)
        wipe.draw()
        wipe.update(5)
        self.assertEqual(wipe.phase, 'loading')
        wipe.ready = True
        wipe.update(0)
        self.assertEqual(wipe.phase, 'in')


if __name__ == '__main__':
    unittest.main()
