import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from code.blockout import ForestBlockout
from code.illustrated_level import IllustratedLevel
from code.player import Player
from tools import preview_levels as renderer
from tools.preview_tutorial import rectangle


class WaterRevealTests(unittest.TestCase):
    def test_character_is_revealed_only_while_immersed(self):
        with patch('pico2d.load_image', return_value=Mock(w=1024, h=1008)):
            bg = ForestBlockout(IllustratedLevel())
        player = SimpleNamespace(in_water=True, draw=Mock(), color=None, x=347, bottom=274, top=337)
        with patch('pico2d.draw_rectangle'):
            bg.draw_overlay(250, player, 100)
            player.draw.assert_called_once_with(250, 100, opacity=.65)
            player.draw.reset_mock()
            player.in_water = False
            bg.draw_overlay(250, player, 100)
            player.draw.assert_not_called()

    def test_only_the_actual_character_silhouette_changes_water_pixels(self):
        original_canvas = renderer.canvas
        try:
            with patch('pico2d.load_image', side_effect=renderer.Sprite), \
                    patch('pico2d.draw_rectangle', side_effect=rectangle):
                level = IllustratedLevel()
                bg = ForestBlockout(level)
                player = Player(level)
                player.enter_level(level)
                level.water[0].has_blue = True
                player.x, player.y = 347, 310
                self.assertTrue(player.in_water)
                sheet = player.current_images[player.state]
                original_image = sheet.image
                sheet.image = original_image.copy()
                sheet.image.putalpha(sheet.image.getchannel('A').point(lambda a: 255 if a else 0))
                renderer.canvas = Image.new('RGBA', (1152, 648))
                player.draw(0)
                silhouette = np.array(renderer.canvas.getchannel('A')) > 0
                sheet.image = original_image

                def render(character):
                    renderer.canvas = Image.new('RGB', (1152, 648))
                    bg.draw(0)
                    if character is not None:
                        character.draw(0)
                    bg.draw_overlay(0, character)
                    return np.array(renderer.canvas)

                with patch.object(bg.lighting, 'draw'), patch.object(bg.leaves, 'draw_foreground'):
                    opaque_water = render(None)
                    revealed = render(player)
                changed = np.any(opaque_water != revealed, axis=2)
                self.assertTrue((changed & silhouette).any())
                self.assertFalse((changed & ~silhouette).any())
                self.assertEqual(sheet.opacity, 1)
        finally:
            renderer.canvas = original_canvas
