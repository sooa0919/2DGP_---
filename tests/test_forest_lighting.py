import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import numpy as np
from PIL import Image

from code.forest_lighting import ForestLighting
from code.illustrated_level import IllustratedLevel


class ForestLightingTests(unittest.TestCase):
    def setUp(self):
        self.level = IllustratedLevel()
        with patch('pico2d.load_image', side_effect=lambda path: Mock()):
            self.lighting = ForestLighting()

    def test_sunlight_moves_with_time_and_does_not_advance_during_draw(self):
        light = self.lighting
        light.draw(self.level, 2944, 200, 0)
        first = light.sunray.draw.call_args_list.copy()
        light.sunray.draw.reset_mock()
        light.draw(self.level, 2944, 200, 0)
        self.assertEqual(first, light.sunray.draw.call_args_list)
        light.sunray.draw.reset_mock()
        light.draw(self.level, 2944, 200, 2)
        self.assertNotEqual(first, light.sunray.draw.call_args_list)
        self.assertEqual(light.sunray.opacify.call_args.args, (1,))

    def test_only_stored_colors_emit_colored_light(self):
        for source in self.level.color_sources:
            if hasattr(source, 'active'):
                source.active = False
            else:
                source.has_blue = False
        self.level.upper_lamp.active = True
        self.level.elevator_switch.active = True
        self.level.vines[0].active = True
        with patch.object(self.lighting, 'glow') as glow:
            self.lighting.draw(self.level, 0, 0, 1)
        colors = [call.args[2] for call in glow.call_args_list]
        self.assertEqual(colors.count('yellow'), 2)
        self.assertEqual(colors.count('green'), 1)
        self.assertNotIn('blue', colors)

    def test_shade_covers_viewport_without_changing_gameplay(self):
        platforms = self.level.collision_platforms()
        self.lighting.draw(self.level, 0, 0, 3)
        self.lighting.shade.draw.assert_called_once_with(576, 324, 1152, 648)
        self.assertTrue(any(image.clip_draw.called for image in self.lighting.object_shadows))
        self.assertEqual(self.level.collision_platforms(), platforms)
        self.assertFalse(self.level.upper_lamp.active)
        self.assertTrue(all(not water.has_blue for water in self.level.water))
        self.assertEqual(self.level.elevator.offset, 0)

    def test_object_shadows_are_clipped_to_actual_terrain(self):
        root = Path(__file__).resolve().parent.parent
        alpha = Image.new('L', (4096, 1008))
        for i in range(4):
            with Image.open(root / f'image/effects/forest_object_shadow_{i}.png') as image:
                alpha.paste(image.getchannel('A'), (i*1024, 0))
        with Image.open(root / 'image/background/tile/tile.png') as image:
            terrain = image.convert('RGBA').resize((4096, 1008), Image.Resampling.LANCZOS).getchannel('A')
        shadow, receiver = np.array(alpha), np.array(terrain)
        self.assertGreater((shadow > 0).sum(), 10000)
        self.assertFalse(((shadow > 0) & (receiver == 0)).any())
        self.assertTrue((shadow <= receiver).all())

    def test_world_shadow_projection_follows_camera_without_screen_space_drift(self):
        self.lighting.draw_object_shadows(300, 100)
        call = self.lighting.object_shadows[0].clip_draw.call_args
        self.assertEqual(call.args, (300, 100, 724, 648, 362, 324, 724, 648))
