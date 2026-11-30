import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image
import pico2d

from code.illustrated_level import IllustratedLevel
from code.player import Player
from code.settings import IMAGE_ROOT


class WakeUpTests(unittest.TestCase):
    def setUp(self):
        def load(path):
            with Image.open(path) as image:
                return Mock(w=image.width, h=image.height)
        with patch('pico2d.load_image', side_effect=load):
            self.player = Player(IllustratedLevel())
        self.player.enter_level(self.player.level)

    def test_five_frames_play_once_then_return_to_idle_without_moving(self):
        player = self.player
        position = player.x, player.y
        player.keys.add(pico2d.SDLK_d)
        player.start_wake_up()
        for i, duration in enumerate(player.wake_info['durations']):
            self.assertTrue(player.waking_up)
            self.assertEqual(int(player.frame), i)
            player.handle_event(SimpleNamespace(type=pico2d.SDL_KEYDOWN, key=pico2d.SDLK_SPACE))
            player.handle_event(SimpleNamespace(type=pico2d.SDL_KEYDOWN, key=pico2d.SDLK_d))
            player.draw(0)
            args = player.current_images['wake_up'].clip_composite_draw.call_args.args
            self.assertEqual(args[:4], (i*256, 0, 256, 256))
            self.assertEqual(args[-2:], (86, 86))
            player.update(duration)
            self.assertEqual((player.x, player.y), position)
        self.assertFalse(player.waking_up)
        self.assertEqual(player.state, 'idle')
        self.assertFalse(player.keys)
        player.handle_event(SimpleNamespace(type=pico2d.SDL_KEYDOWN, key=pico2d.SDLK_d))
        player.update(.1)
        self.assertGreater(player.x, position[0])
        self.assertEqual(player.state, 'run')

    def test_restarting_wake_and_large_delta_do_not_loop_or_keep_old_inputs(self):
        player = self.player
        for _ in range(2):
            player.start_wake_up()
            self.assertEqual(player.frame, 0)
            player.update(.3)
            self.assertEqual(player.frame, 1)
            player.update(10)
            self.assertFalse(player.waking_up)
            self.assertEqual((player.state, player.frame), ('idle', 0))

    def test_visual_enlargement_preserves_gameplay_bounds_and_wake_feet(self):
        player = self.player
        bounds = player.left, player.bottom, player.right, player.top
        self.assertEqual(player.FOOT_OFFSET, 36)
        self.assertEqual(player.HALF_WIDTH, 29.25)
        player.start_wake_up()
        with Image.open(IMAGE_ROOT / 'character/wake_up.png') as sheet:
            for i in range(5):
                player.frame = i
                player.draw(0)
                args = player.current_images['wake_up'].clip_composite_draw.call_args.args
                alpha = sheet.crop((i*256, 0, (i+1)*256, 256)).getchannel('A')
                foot = alpha.point(lambda a: 255 if a >= 128 else 0).getbbox()[3]
                self.assertAlmostEqual(args[7]-86/2+(256-foot)*86/256, player.bottom, delta=1)
                self.assertEqual((player.left, player.bottom, player.right, player.top), bounds)
