import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image
import pico2d

from code.illustrated_level import IllustratedLevel
from code.player import Player
from code.settings import IMAGE_ROOT


class StagePlatformAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.level = IllustratedLevel()
        with patch('pico2d.load_image', return_value=Mock(w=512, h=128)):
            self.player = Player(self.level)
        self.player.enter_level(self.level)

    def test_leaf_surfaces_touch_visible_upper_rope_and_keep_thin_one_way_depth(self):
        for leaf in self.level.leaves:
            with Image.open(IMAGE_ROOT / f'background/stage1/leaf_{leaf.sprite_index}.png') as image:
                alpha = np.array(image.getchannel('A'))
            spans = leaf.base_platforms()  # Against the art, before any raise.
            self.assertGreater(len(spans), 60)
            for p in spans:
                x = int((p.left+p.right)/2)
                row = int(leaf.top-p.center_top)
                self.assertGreater(alpha[row, x-int(leaf.left)], 0)
                self.assertTrue(p.one_way)
                self.assertEqual(p.center_top-p.bottom, 8)
                self.assertEqual(p.drop_group, f'leaf_{leaf.sprite_index}')

    def test_leaf_contour_walk_and_drop_ignore_the_entire_same_leaf(self):
        for leaf in self.level.leaves:
            self.player.enter_level(self.level)
            spans = leaf.platforms()
            start = leaf.left+40
            floor = next(p.surface_y(start) for p in spans if p.left <= start < p.right)
            self.player.x, self.player.y = start, floor+self.player.FOOT_OFFSET
            self.player.keys = {pico2d.SDLK_d}
            for _ in range(42):
                self.player.update(1/120)
                self.assertTrue(self.player.grounded, (leaf.name, self.player.x))
            self.player.keys.clear()
            self.player.drop_through()
            self.assertEqual(set(self.player.ignored_platforms), set(spans))
            original_floor = self.player.bottom
            self.player.keys = {pico2d.SDLK_d}
            self.player.update(.2)
            self.assertLess(self.player.bottom, original_floor-15)

    def test_black_abyss_does_not_catch_falling_player_but_stones_remain_solid(self):
        for x in (960, 1120, 1160, 1320, 1340):
            self.player.enter_level(self.level)
            self.player.x, self.player.y = x, 200+self.player.FOOT_OFFSET
            self.player.grounded = False
            self.player.update(1.5)
            self.assertTrue(self.player.respawn_pending, x)
            self.assertLess(self.player.top, -96)
            self.assertFalse(any(p.left <= x < p.right and p.center_top < 160 for p in self.level.platforms))
        for x, floor in ((1040, 236), (1250, 236), (1470, 310)):
            self.player.enter_level(self.level)
            self.player.x, self.player.y = x, 400+self.player.FOOT_OFFSET
            self.player.grounded = False
            self.player.update(1)
            self.assertFalse(self.player.respawn_pending)
            self.assertTrue(self.player.grounded)
            self.assertAlmostEqual(self.player.bottom, floor, delta=6)
