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
        first = light.gray_sunray.draw.call_args_list.copy()
        light.gray_sunray.draw.reset_mock()
        light.draw(self.level, 2944, 200, 0)
        self.assertEqual(first, light.gray_sunray.draw.call_args_list)
        light.gray_sunray.draw.reset_mock()
        light.draw(self.level, 2944, 200, 2)
        self.assertNotEqual(first, light.gray_sunray.draw.call_args_list)
        self.assertEqual(light.gray_sunray.opacify.call_args.args, (1,))

    def test_sunlight_palette_switch_preserves_alpha_and_beam_motion(self):
        self.lighting.draw(self.level, 0, 0, 2, colored=False)
        self.lighting.sunray.draw.assert_not_called()
        gray_calls = self.lighting.gray_sunray.draw.call_args_list.copy()
        self.lighting.draw(self.level, 0, 0, 2, colored=True)
        self.assertEqual(gray_calls, self.lighting.sunray.draw.call_args_list)
        root = Path(__file__).resolve().parent.parent / 'image/effects'
        with Image.open(root / 'forest_sunray.png') as image:
            color = np.array(image)
        with Image.open(root / 'forest_sunray_gray.png') as image:
            gray = np.array(image)
        self.assertTrue(np.array_equal(gray[:, :, 0], gray[:, :, 1]))
        self.assertTrue(np.array_equal(gray[:, :, 1], gray[:, :, 2]))
        self.assertTrue(np.array_equal(color[:, :, 3], gray[:, :, 3]))

    def test_player_emission_follows_actual_color_position_and_camera(self):
        player = Mock(x=500, bottom=80, top=160)
        for color in (None, 'blue', 'green', 'yellow'):
            player.color = color
            with patch.object(self.lighting, 'glow') as glow:
                self.lighting.draw_player_glow(player, 100, 20, 0)
            self.assertEqual(glow.call_args_list[0].args, (500, 120, color or 'white', 180, .32, 100, 20))
            self.assertEqual(glow.call_args_list[1].args, (500, 120, color or 'white', 90, .16, 100, 20))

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

    def test_player_halo_changes_surroundings_without_washing_out_opaque_body(self):
        from code.blockout import ForestBlockout
        from code.player import Player
        from tools import preview_levels as renderer
        from tools.preview_tutorial import rectangle

        original = renderer.canvas
        try:
            with patch('pico2d.load_image', side_effect=renderer.Sprite), \
                    patch('pico2d.draw_rectangle', side_effect=rectangle):
                level = IllustratedLevel()
                bg = ForestBlockout(level)
                player = Player(level)
                player.enter_level(level)
                player.color = 'blue'
                renderer.canvas = Image.new('RGBA', (1152, 648))
                player.draw(0, 0)
                alpha = np.array(renderer.canvas.getchannel('A'))

                def render():
                    renderer.canvas = Image.new('RGB', (1152, 648))
                    bg.draw(0, 0, player=player)
                    player.draw(0, 0)
                    bg.draw_overlay(0, player, 0)
                    return np.array(renderer.canvas)

                halo = render()
                with patch.object(bg.lighting, 'draw_player_glow'):
                    baseline = render()
                changed = np.any(halo != baseline, axis=2)
                self.assertTrue((alpha == 255).any())
                self.assertFalse(changed[alpha == 255].any())
                self.assertTrue(changed[alpha == 0].any())
        finally:
            renderer.canvas = original
