import unittest
from unittest.mock import Mock, patch

from code.color_bloom import ColorBloom, color_spots
from code.illustrated_level import IllustratedLevel
from code.tutorial_stage import TutorialStage


def mock_image(*_):
    return Mock(w=300, h=300)


class ColorBloomTests(unittest.TestCase):
    def test_every_spot_has_its_patch(self):
        for level in (IllustratedLevel(), TutorialStage()):
            with patch('pico2d.load_image', side_effect=mock_image):
                bloom = ColorBloom(level)
            self.assertEqual(set(bloom.patches), {spot.key for spot in color_spots(level)})

    def test_color_spreads_in_when_given_and_drains_when_taken(self):
        level = TutorialStage()
        with patch('pico2d.load_image', side_effect=mock_image):
            bloom = ColorBloom(level)
        # Things that start with color show it at once; the unlit lamp does not.
        self.assertEqual(bloom.strength['pool'], 1.0)
        self.assertEqual(bloom.strength['sprout'], 1.0)
        self.assertEqual(bloom.strength['lamp'], 0.0)
        level.lamp.active = True
        bloom.update(bloom.FADE_TIME / 2)
        self.assertAlmostEqual(bloom.strength['lamp'], .5)
        bloom.update(bloom.FADE_TIME)
        self.assertEqual(bloom.strength['lamp'], 1.0)
        level.pool.has_blue = False
        bloom.update(bloom.FADE_TIME * 2)
        self.assertEqual(bloom.strength['pool'], 0.0)

    def test_only_colored_spots_on_screen_are_drawn(self):
        level = TutorialStage()
        with patch('pico2d.load_image', side_effect=mock_image):
            bloom = ColorBloom(level)
        bloom.draw('terrain', 1100, 0)  # The pool is on screen and blue.
        self.assertTrue(bloom.patches['pool'][1].draw.called)
        self.assertFalse(bloom.patches['lamp'][1].draw.called)  # Unlit.
        self.assertFalse(bloom.patches['sprout'][1].draw.called)  # Off screen.


if __name__ == '__main__':
    unittest.main()
