import unittest
from unittest.mock import Mock, patch

from code.settings import SCREEN_WIDTH
from code.stage_wipe import StageWipe


class StageWipeTests(unittest.TestCase):
    def setUp(self):
        with patch('pico2d.load_image', side_effect=lambda *_: Mock()):
            self.wipe = StageWipe()

    def test_dark_sweeps_in_from_the_right_then_light_returns_from_the_right_too(self):
        wipe = self.wipe
        edges = []
        for _ in range(7):
            edges.append(wipe.dark_span())
            wipe.update(wipe.OUT / 7)
        # Out: dark on the right, its left edge moving from off the right to the left.
        self.assertEqual(edges[0][1] - edges[0][0], 0)
        self.assertTrue(all(right == SCREEN_WIDTH for _, right in edges))
        lefts = [left for left, _ in edges]
        self.assertEqual(lefts, sorted(lefts, reverse=True))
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
            edges.append(wipe.dark_span())
            wipe.update(wipe.IN / 7)
        # In: the right side lights first; the dark stays on the left and shrinks.
        self.assertEqual(edges[0], (0.0, SCREEN_WIDTH))
        self.assertTrue(all(left == 0 for left, _ in edges))
        rights = [right for _, right in edges]
        self.assertEqual(rights, sorted(rights, reverse=True))
        self.assertLess(rights[-1], SCREEN_WIDTH / 2)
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
