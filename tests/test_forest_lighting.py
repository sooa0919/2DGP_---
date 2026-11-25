import unittest
from unittest.mock import Mock, patch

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
        self.lighting.canopy.draw.assert_called_once()
        self.assertEqual(self.level.collision_platforms(), platforms)
        self.assertFalse(self.level.upper_lamp.active)
        self.assertTrue(all(not water.has_blue for water in self.level.water))
        self.assertEqual(self.level.elevator.offset, 0)
