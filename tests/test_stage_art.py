import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageChops, ImageOps

from code.stage_art import StageArt
from tools import preview_levels as renderer
import numpy as np


ROOT = Path(__file__).resolve().parent.parent


class StageArtTests(unittest.TestCase):
    def test_right_cliff_stays_gray_outside_the_cyan_source(self):
        folder = ROOT / 'image/background/stage1'
        with Image.open(folder / 'stage_3_source.png') as image:
            pixels = np.array(image)
        colorful = ((pixels[:, :, 0] != pixels[:, :, 1]) |
                    (pixels[:, :, 1] != pixels[:, :, 2])) & (pixels[:, :, 3] > 0)
        self.assertTrue(colorful.any())
        selected = pixels[colorful].astype(int)
        self.assertTrue((selected[:, 1] > selected[:, 0] + 10).all())
        self.assertTrue((selected[:, 2] > selected[:, 0] + 10).all())
        y, x = np.nonzero(colorful)
        self.assertTrue(((x >= 3850-3072) & (x < 3935-3072) & (y >= 515) & (y < 610)).all())

    def test_water_overlay_is_hidden_by_tiles_without_changing_tile_alpha(self):
        import json
        folder = ROOT / 'image/background/stage1'
        layout = json.loads((folder / 'layout.json').read_text(encoding='utf-8'))
        with Image.open(ROOT / 'image/background/tile/tile.png') as source:
            terrain_alpha = source.convert('RGBA').resize((4096, 1008), Image.Resampling.LANCZOS).getchannel('A')
        for name in ('pool',):
            left, bottom, right, top = layout[name]
            bounds = (left, 1008-top, right, 1008-bottom)
            with Image.open(ROOT / 'image/background/tile/water_tile.png') as source:
                alpha = source.convert('RGBA').resize((4096, 1008), Image.Resampling.LANCZOS).crop(bounds).getchannel('A')
            expected = ImageChops.multiply(alpha, ImageOps.invert(terrain_alpha.crop(bounds)))
            with Image.open(folder / f'{name}.png') as overlay:
                self.assertTrue(np.array_equal(np.array(overlay.getchannel('A')), np.array(expected)))

    def test_static_background_contains_no_baked_waterfall_frames(self):
        with Image.open(ROOT / 'image/background/stage1/stage_0.png') as chunk:
            # Mid-air waterfall section below the cliff: the falling water is
            # a separate animated layer, never part of the terrain chunk.
            self.assertEqual(chunk.crop((360, 400, 460, 900)).getchannel('A').getextrema(), (0, 0))

    def test_waterfall_frames_share_bounds_and_loop_with_motion(self):
        import json
        from code.illustrated_level import WATERFALL_FRAMES
        folder = ROOT / 'image/background/stage1'
        layout = json.loads((folder / 'layout.json').read_text(encoding='utf-8'))
        self.assertFalse(any(name.startswith('water') and not name.startswith('waterfall')
                             for name in layout))
        bounds = {tuple(layout[f'waterfall_{i}']) for i in range(WATERFALL_FRAMES)}
        self.assertEqual(len(bounds), 1)
        frames = []
        for i in range(WATERFALL_FRAMES):
            with Image.open(folder / f'waterfall_{i}.png') as image:
                frames.append(np.array(image.convert('RGBA')).astype(int))
        # Every frame moves, and the last frame leads smoothly into the first.
        for a, b in zip(frames, frames[1:] + frames[:1]):
            self.assertGreater(np.abs(a - b).mean(), .5)
        with Image.open(folder / 'waterfall_0_gray.png') as gray:
            pixels = np.array(gray)
        opaque = pixels[:, :, 3] > 0
        self.assertTrue((pixels[:, :, 0][opaque] == pixels[:, :, 2][opaque]).all())

    def test_background_chunks_are_gray_and_keep_transparency(self):
        for i in range(4):
            with Image.open(ROOT / f'image/background/stage1/stage_{i}.png') as chunk:
                self.assertEqual(chunk.size, (1024, 1008))
                pixels = np.array(chunk)
                opaque = pixels[:, :, 3] > 0
                self.assertTrue(opaque.any())
                self.assertTrue((pixels[:, :, 0][opaque] == pixels[:, :, 1][opaque]).all())
                self.assertTrue((pixels[:, :, 1][opaque] == pixels[:, :, 2][opaque]).all())
                self.assertTrue((pixels[:, :, 3] == 0).any())

    def test_terrain_is_an_exact_grayscale_copy_of_tile_with_original_alpha(self):
        from tools.prepare_stage import grayscale
        with Image.open(ROOT / 'image/background/tile/tile.png') as source:
            expected = grayscale(source.convert('RGBA').resize((4096, 1008), Image.Resampling.LANCZOS))
        actual = Image.new('RGBA', expected.size)
        for i in range(4):
            with Image.open(ROOT / f'image/background/stage1/stage_{i}.png') as chunk:
                actual.paste(chunk, (i * 1024, 0))
        self.assertTrue(np.array_equal(np.array(actual), np.array(expected)))
        with Image.open(ROOT / 'image/background/stage1/stage_3_source.png') as colored:
            self.assertTrue(np.array_equal(np.array(colored.getchannel('A')),
                                           np.array(actual.crop((3072, 0, 4096, 1008)).getchannel('A'))))

    def test_scrolled_view_has_no_seams_or_vertical_offset(self):
        original_canvas = renderer.canvas
        try:
            with patch('pico2d.load_image', side_effect=renderer.Sprite):
                art = StageArt()
            expected_world = Image.new('RGB', (4096, 1008), (32, 40, 48))
            for i, sprite in enumerate(art.objects):
                expected_world.paste(sprite.image, (i * 1024, 0), sprite.image)
            for name in ('waterfall_0', 'pool', 'leaf_0', 'leaf_1', 'leaf_2', 'leaf_3',
                         'lamp_upper', 'door', 'lamp_door', 'ropes', 'elevator', 'lamp_elevator'):
                left, bottom, right, top = art.layout[name]
                sprite = art.sprites[name].image
                expected_world.paste(sprite, (left, 1008-top), sprite)
            chunks = art.chunks[:3] + [art.source_chunk]
            for i, sprite in enumerate(chunks):
                expected_world.paste(sprite.image, (i * 1024, 0), sprite.image)
            for camera_x, camera_y in ((0, 0), (1000, 200), (2944, 360)):
                renderer.canvas = Image.new('RGB', (1152, 648), (32, 40, 48))
                art.draw(camera_x, camera_y)
                expected = expected_world.crop((camera_x, 1008-camera_y-648,
                                                camera_x+1152, 1008-camera_y))
                delta = np.abs(np.array(renderer.canvas).astype(float) - np.array(expected).astype(float))
                self.assertLess(delta.mean(), .2)
        finally:
            renderer.canvas = original_canvas


if __name__ == '__main__':
    unittest.main()


class ColorHintTests(unittest.TestCase):
    def setUp(self):
        from code.illustrated_level import IllustratedLevel
        self.level = IllustratedLevel()
        with patch('pico2d.load_image', side_effect=renderer.Sprite):
            self.art = StageArt(self.level)

    def colors(self):
        return sorted(hint[0] for hint in self.art.color_hints())

    def test_every_color_object_sparks_in_its_own_color(self):
        # Four sources (one green), two frozen waters, two unlit yellow switches.
        self.assertEqual(self.colors(), ['blue'] * 4 + ['green'] + ['yellow'] * 3)
        self.assertTrue(all(color in self.art.motes for color in self.colors()))

    def test_filled_receivers_stop_sparking_but_sources_keep_offering(self):
        self.level.upper_lamp.active = True
        for water in self.level.water:
            water.has_blue = True
        self.level.color_sources[0].has_blue = False
        self.assertEqual(self.colors(), ['blue', 'blue', 'green', 'yellow', 'yellow'])
