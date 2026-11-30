import unittest
from unittest.mock import Mock, patch

from PIL import Image
import pico2d

from code.player import Player


class JumpAnimationTests(unittest.TestCase):
    def player(self):
        def load(path):
            with Image.open(path) as image:
                return Mock(w=image.width, h=image.height)
        with patch('pico2d.load_image', side_effect=load):
            return Player()

    def test_actual_jump_poses_advance_once_through_the_arc_at_different_frame_rates(self):
        for fps in (30, 60, 120):
            player = self.player()
            player.grounded = False
            player.velocity_y = player.JUMP_SPEED
            player.y = 300
            phases = []
            for _ in range(fps):
                player.update(1/fps)
                if player.grounded:
                    break
                pose = int(player.frame)
                if not phases or phases[-1] != pose:
                    phases.append(pose)
            self.assertEqual(phases, [0, 1, 2, 3])

    def test_state_changes_keep_the_same_source_scale_and_physical_bounds(self):
        player = self.player()
        bounds = player.left, player.bottom, player.right, player.top
        for state in ('idle', 'run', 'jump', 'fall', 'wake_up'):
            player.state, player.frame = state, 0
            player.draw(0)
            args = player.current_images[state].clip_composite_draw.call_args.args
            self.assertEqual(args[-2:], (86, 86))
            self.assertEqual((player.left, player.bottom, player.right, player.top), bounds)
