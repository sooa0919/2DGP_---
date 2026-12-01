import unittest
from unittest.mock import Mock, patch

from PIL import Image

from code.player import Player
from code.settings import IMAGE_ROOT


class CharacterAssetTests(unittest.TestCase):
    def setUp(self):
        def load(path):
            with Image.open(path) as image:
                return Mock(w=image.width, h=image.height)
        with patch("pico2d.load_image", side_effect=load):
            self.player = Player()

    def test_updated_sheets_use_all_frames_in_both_color_states(self):
        for color in ('blue', 'green', 'yellow', None):
            self.player.color = color
            for state, count in (("idle", 16), ("run", 10)):
                with self.subTest(color=color, state=state):
                    self.player.state, self.player.frame = state, count - 1
                    self.player.draw(0)
                    image = self.player.current_images[state]
                    args = image.clip_composite_draw.call_args.args
                    self.assertEqual(args[:4], (1792, 0, 256, 256) if state == "idle"
                                     else (2304, 0, 256, 256))
                    self.player._animate(1 / self.player.ANIMATION_FPS[state],
                                         1 if state == "run" else 0)
                    self.assertAlmostEqual(self.player.frame, 0)

    def test_run_faces_movement_direction_with_and_without_blue(self):
        for has_blue in (True, False):
            self.player.has_blue = has_blue
            self.player.state = "run"
            for facing, flip in ((1, ""), (-1, "h")):
                self.player.facing = facing
                self.player.draw(0)
                self.assertEqual(self.player.current_images["run"].clip_composite_draw.call_args.args[5], flip)

    def test_supplied_gray_sheets_are_loaded_directly(self):
        with patch("pico2d.load_image", return_value=Mock(w=640, h=64)) as load:
            Player()
        paths = [call.args[0] for call in load.call_args_list]
        self.assertIn(str(IMAGE_ROOT / "character/vivid/run/run_gray.png"), paths)
        self.assertIn(str(IMAGE_ROOT / "character/vivid/jump/jump_gray.png"), paths)
        self.assertFalse(any('_grey.png' in path for path in paths))
        self.assertNotIn(str(IMAGE_ROOT / "background/grayscale/character/run.png"), paths)

    def test_jump_poses_follow_vertical_speed_without_looping(self):
        for has_blue in (True, False):
            self.player.has_blue = has_blue
            self.player.grounded = False
            for velocity, state, frame in ((500, 'jump', 0), (250, 'jump', 1),
                                           (50, 'jump', 2), (-50, 'fall', 2), (-250, 'fall', 3)):
                self.player.velocity_y = velocity
                for _ in range(12):
                    self.player._animate(0.1, 0)
                    self.assertEqual(self.player.state, state)
                    self.assertEqual(int(self.player.frame), frame)
                    self.player.draw(0)
                    args = self.player.current_images[state].clip_composite_draw.call_args.args
                    self.assertEqual(args[0], frame*256)
            self.player.grounded = True
            self.player._animate(0.1, 0)
            self.assertEqual(self.player.state, "idle")
            self.player._animate(0.1, 1)
            self.assertEqual(self.player.state, "run")

    def test_frame_crops_sizes_and_foot_alignment_match_all_four_supplied_colors(self):
        for color in ('blue', 'green', 'yellow', 'gray'):
            self.player.color = None if color == 'gray' else color
            for state, count, size in (('idle', 16, 86), ('run', 10, 86), ('jump', 4, 86)):
                self.player.state = state
                with Image.open(IMAGE_ROOT / f'character/{state}/{state}_{color}.png') as sheet:
                    for frame in range(count):
                        with self.subTest(color=color, state=state, frame=frame):
                            self.player.frame = frame
                            self.player.draw(0)
                            args = self.player.current_images[state].clip_composite_draw.call_args.args
                            self.assertEqual(args[-2:], (size, size))
                            columns = sheet.width//256
                            row, column = divmod(frame, columns)
                            self.assertEqual(args[:4], (column*256, sheet.height-(row+1)*256, 256, 256))
                            alpha = sheet.crop((column*256, row*256, (column+1)*256, (row+1)*256)).getchannel('A')
                            bottom_row = alpha.point(lambda a: 255 if a >= 128 else 0).getbbox()[3]
                            visible_bottom = args[7]-size/2 + (256-bottom_row)*size/256
                            self.assertAlmostEqual(visible_bottom, self.player.bottom, delta=.5)

    def test_illustrated_character_textures_use_smooth_sampling(self):
        with patch('code.player.load_smooth_image', return_value=Mock(w=2048, h=512)) as load:
            Player()
        self.assertEqual(load.call_count, 22)  # 4 colorings + 3 mixes, 3 states each, and wake-up.


class VividCharacterTests(unittest.TestCase):
    def test_vivid_sheets_keep_layout_and_alpha_but_are_more_saturated(self):
        import numpy as np
        from PIL import Image
        from code.settings import IMAGE_ROOT
        for state in ('idle', 'run', 'jump'):
            for color in ('gray', 'blue', 'green', 'yellow'):
                name = f'{state}/{state}_{color}.png'
                with Image.open(IMAGE_ROOT / 'character' / name) as a, \
                        Image.open(IMAGE_ROOT / 'character/vivid' / name) as b:
                    a, b = np.asarray(a.convert('RGBA')).astype(int), np.asarray(b.convert('RGBA')).astype(int)
                self.assertEqual(a.shape, b.shape)
                self.assertTrue(np.array_equal(a[..., 3], b[..., 3]))
                solid = a[..., 3] == 255
                spread = lambda img: (img[..., :3].max(axis=2) - img[..., :3].min(axis=2))[solid].mean()
                if color != 'gray':
                    self.assertGreater(spread(b), spread(a) * 1.2, name)
