from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

from code.blockout import ForestBlockout
from code.gameplay_leaves import GameplayLeaves
from code.illustrated_level import IllustratedLevel


ROOT = Path(__file__).resolve().parent.parent


class GameplayLeavesTests(unittest.TestCase):
    def setUp(self):
        with patch('pico2d.load_image', side_effect=lambda path: Mock(w=288, h=56)):
            self.leaves = GameplayLeaves()

    def test_small_leaves_cover_both_depths_and_wrap_outside_the_view(self):
        self.assertEqual((len(self.leaves.back), len(self.leaves.front)), (35, 18))
        for foreground, particles in ((False, self.leaves.back), (True, self.leaves.front)):
            for time, camera_x, camera_y in ((0, 0, 0), (10, 1500, 200), (300, 2944, 360)):
                for leaf in particles:
                    x, y, angle, width, height = self.leaves.pose(leaf, time, camera_x, camera_y, foreground)
                    self.assertTrue(-48 <= x < 1200)
                    self.assertTrue(-48 <= y < 696)
                    self.assertGreater(width, 0)
                    self.assertLessEqual(width, 22)
                    self.assertLessEqual(height, 17)

    def test_motion_is_independent_of_frame_rate_and_draw_does_not_advance_it(self):
        self.leaves.colored = True
        leaf = self.leaves.front[0]
        poses = []
        for fps in (30, 60, 120):
            time = sum(1 / fps for _ in range(fps * 2))
            poses.append(self.leaves.pose(leaf, time, 500, 100, True))
        for pose in poses[1:]:
            for a, b in zip(pose, poses[0]):
                self.assertAlmostEqual(a, b)
        self.leaves.draw_foreground(0, 0, 2)
        first = self.leaves.front_image.clip_composite_draw.call_args_list.copy()
        self.leaves.front_image.clip_composite_draw.reset_mock()
        self.leaves.draw_foreground(0, 0, 2)
        self.assertEqual(first, self.leaves.front_image.clip_composite_draw.call_args_list)

    def test_gray_mode_uses_gray_leaves_in_both_depths(self):
        leaves = self.leaves
        leaves.draw_background(0, 0, 1)
        leaves.draw_foreground(0, 0, 1)
        self.assertTrue(leaves.gray_image.clip_composite_draw.called)
        leaves.back_image.clip_composite_draw.assert_not_called()
        leaves.front_image.clip_composite_draw.assert_not_called()
        leaves.colored = True
        leaves.draw_background(0, 0, 1)
        leaves.draw_foreground(0, 0, 1)
        self.assertTrue(leaves.back_image.clip_composite_draw.called)
        self.assertTrue(leaves.front_image.clip_composite_draw.called)
        with Image.open(ROOT / 'image/effects/gameplay_leaves_gray.png') as image:
            pixels = np.array(image)
        self.assertTrue((pixels[:, :, 0] == pixels[:, :, 1]).all())
        self.assertTrue((pixels[:, :, 1] == pixels[:, :, 2]).all())

    def test_background_is_less_saturated_with_same_transparency(self):
        with Image.open(ROOT / 'image/effects/gameplay_leaves.png') as front_image, \
                Image.open(ROOT / 'image/effects/gameplay_leaves_back.png') as back_image:
            front, back = np.array(front_image), np.array(back_image)
        self.assertEqual(front.shape, (56, 288, 4))
        self.assertTrue(np.array_equal(front[:, :, 3], back[:, :, 3]))
        opaque = front[:, :, 3] > 128
        front_chroma = front[:, :, :3].max(axis=2).astype(float) - front[:, :, :3].min(axis=2)
        back_chroma = back[:, :, :3].max(axis=2).astype(float) - back[:, :, :3].min(axis=2)
        self.assertLess(back_chroma[opaque].mean(), front_chroma[opaque].mean() * .7)

    def test_background_leaves_are_behind_objects_and_front_leaves_follow_lighting(self):
        with patch('pico2d.load_image', side_effect=lambda path: Mock(w=1024, h=1008)):
            bg = ForestBlockout(IllustratedLevel())
        trace = Mock()
        with patch.object(bg.leaves, 'draw_background') as back, \
                patch.object(bg.stage, 'draw_objects') as objects, \
                patch.object(bg.lighting, 'draw') as lighting, \
                patch.object(bg.leaves, 'draw_foreground') as front, \
                patch('pico2d.draw_rectangle'):
            for name, mock in (('back', back), ('objects', objects), ('lighting', lighting), ('front', front)):
                trace.attach_mock(mock, name)
            bg.draw(0, 0)
            bg.draw_overlay(0, None, 0)
        names = [call[0] for call in trace.mock_calls]
        self.assertLess(names.index('back'), names.index('objects'))
        self.assertLess(names.index('lighting'), names.index('front'))
        self.assertEqual(names[-1], 'front')
