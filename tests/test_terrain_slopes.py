import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image
import pico2d

from code.illustrated_level import IllustratedLevel
from code.player import Player
from code.stage_geometry import terrain_spans


ROOT = Path(__file__).resolve().parent.parent


class SlopeRoom:
    width, height = 600, 600
    spawn = (40, 40)
    water = []
    step_height = 10
    max_walk_slope = 1.25
    terrain_surface = IllustratedLevel.terrain_surface
    walk_terrain = IllustratedLevel.walk_terrain

    def __init__(self, rows):
        self.platforms = terrain_spans(rows)
        self._terrain_columns = {}
        for p in self.platforms:
            self._terrain_columns.setdefault(int(p.left), []).append(p)

    def reset(self):
        pass

    def collision_platforms(self):
        return self.platforms


class TerrainSlopeTests(unittest.TestCase):
    def player(self, level):
        with patch('pico2d.load_image', return_value=Mock(w=512, h=128)):
            player = Player(level)
        player.enter_level(level)
        return player

    def test_all_map_spans_match_solid_tile_pixels_at_their_centers(self):
        folder = ROOT / 'image/background/stage1'
        rows = json.loads((folder / 'terrain_collision.json').read_text())
        with Image.open(folder / 'terrain_collision_mask.png') as image:
            mask = np.array(image) > 0
        level = IllustratedLevel()
        self.assertEqual(len(rows), len(level.platforms))
        self.assertGreater(len(rows), 1500)
        for p, (left, bottom, right, top) in zip(level.platforms, rows):
            x = (left+right)//2
            self.assertEqual(p.surface_y(x), top)
            self.assertTrue(mask[1008-top:1008-bottom, x].all())
            if top < 1008:
                self.assertFalse(mask[1008-top-1, x])
            if bottom > 0:
                self.assertFalse(mask[1008-bottom, x])
        self.assertFalse(any(p.left <= 3878 < p.right and p.bottom < 443 < p.top for p in level.platforms))
        self.assertFalse(any(p.left <= 3900 < p.right and 400 < p.center_top < 520 for p in level.platforms))

    def test_continuous_surface_is_shared_across_neighboring_spans(self):
        rows = [[x, 0, x+2, 40+round(max(0, x-80)*.3)] for x in range(0, 500, 2)]
        spans = terrain_spans(rows)
        for a, b in zip(spans, spans[1:]):
            self.assertAlmostEqual(a.surface_y(a.right), b.surface_y(b.left))

    def test_walks_up_and_down_a_gentle_slope_without_airborne_frames(self):
        rows = [[x, 0, x+2, 40+round(max(0, min(x, 400)-80)*.3)] for x in range(0, 600, 2)]
        results = []
        for fps in (30, 60, 120):
            room = SlopeRoom(rows)
            player = self.player(room)
            player.keys.add(pico2d.SDLK_d)
            for _ in range(round(fps*1.5)):
                previous = player.bottom
                player.update(1/fps)
                self.assertTrue(player.grounded)
                self.assertEqual(player.velocity_y, 0)
                self.assertLessEqual(abs(player.bottom-previous), 4*120/fps)
            self.assertGreater(player.bottom, 130)
            results.append((player.x, player.bottom))
            player.keys = {pico2d.SDLK_a}
            for _ in range(round(fps*1.5)):
                player.update(1/fps)
                self.assertTrue(player.grounded)
            self.assertAlmostEqual(player.x, 40)
            self.assertAlmostEqual(player.bottom, 40)
        for x, y in results[1:]:
            self.assertAlmostEqual(x, results[0][0])
            self.assertAlmostEqual(y, results[0][1])

    def test_walls_and_gaps_do_not_turn_into_walkable_slopes(self):
        wall = SlopeRoom([[x, 0, x+2, 40 if x < 200 else 180] for x in range(0, 500, 2)])
        player = self.player(wall)
        player.keys.add(pico2d.SDLK_d)
        player.update(1)
        self.assertLessEqual(player.right, 200+.01)
        self.assertAlmostEqual(player.bottom, 40)
        gap = SlopeRoom([[x, 0, x+2, 40] for x in range(0, 500, 2) if not 180 <= x < 260])
        player = self.player(gap)
        player.keys.add(pico2d.SDLK_d)
        player.update(.7)
        self.assertFalse(player.grounded)
        self.assertLess(player.bottom, 40)

    def test_rising_ground_cannot_push_the_player_through_a_low_ceiling(self):
        rows = [[x, 0, x+2, 40+round(max(0, x-80)*.3)] for x in range(0, 600, 2)]
        rows += [[x, 150, x+2, 210] for x in range(150, 600, 2)]
        player = self.player(SlopeRoom(rows))
        player.keys.add(pico2d.SDLK_d)
        for _ in range(300):
            player.update(1/120)
            self.assertLessEqual(player.top, 150+.02)
        self.assertLess(player.x, 250)
        self.assertTrue(player.grounded)

    def test_actual_ground_and_switch_ledge_can_be_walked_in_both_directions(self):
        for start, end, ceiling in ((40, 260, 150), (1600, 2380, 150), (2700, 2840, 150),
                                    (2940, 3070, 700), (3680, 3930, 150), (650, 900, 500),
                                    (2580, 3070, 700), (2870, 3060, 900)):
            level = IllustratedLevel()
            player = self.player(level)
            surfaces = [p for p in level.platforms if p.left <= start < p.right and p.center_top < ceiling]
            floor = max(p.surface_y(start) for p in surfaces)
            player.x, player.y = start, floor+player.FOOT_OFFSET
            for target, key in ((end, pico2d.SDLK_d), (start, pico2d.SDLK_a)):
                player.keys = {key}
                for _ in range(1000):
                    if abs(player.x-target) <= 2:
                        break
                    player.update(1/120)
                    level.update(1/120, player)
                self.assertAlmostEqual(player.x, target, delta=2, msg=str((start, end)))
                self.assertTrue(player.grounded, (start, end))

    def test_rising_floor_cannot_push_player_through_a_low_ceiling(self):
        rows = [[x, 0, x+2, 40+round(max(0, x-80)*.3)] for x in range(0, 600, 2)]
        rows += [[x, 150, x+2, 220] for x in range(150, 600, 2)]
        room = SlopeRoom(rows)
        player = self.player(room)
        player.keys.add(pico2d.SDLK_d)
        player.update(2)
        self.assertLessEqual(player.top, 150+.01)
        self.assertLess(player.x, 260)
        self.assertTrue(player.grounded)

    def test_waterfall_basin_remains_enterable_and_can_be_jumped_out_of(self):
        level = IllustratedLevel()
        player = self.player(level)
        level.water[0].has_blue = True
        player.x, player.y = 440, 140
        player.grounded = False
        for _ in range(120):
            player.update(1/120)
        self.assertAlmostEqual(player.bottom, 0)
        self.assertTrue(player.grounded)
        player.handle_event(type('Event', (), {'type': pico2d.SDL_KEYDOWN, 'key': pico2d.SDLK_SPACE})())
        player.keys.add(pico2d.SDLK_d)
        for _ in range(160):
            if player.x >= 585:
                player.keys.clear()
            player.update(1/120)
        self.assertGreater(player.x, 550)
        self.assertTrue(player.grounded)
        self.assertAlmostEqual(player.bottom, 79, delta=4)

    def test_refreezing_basin_bounces_character_sideways_onto_the_bank(self):
        level = IllustratedLevel()
        player = self.player(level)
        water = level.water[0]
        water.has_blue = True
        player.x, player.y = 450, player.FOOT_OFFSET
        water.has_blue = False
        player.resolve_solid_water(water)
        heights = []
        for _ in range(120):
            player.update(1/120)
            heights.append(player.bottom)
        # It hops over the bank to the side instead of rising onto the ice.
        self.assertGreater(player.x, 538)
        self.assertGreaterEqual(player.bottom, 70)
        self.assertLess(max(heights), 79 + player.BOUNCE_HEIGHT + 10)
        self.assertTrue(player.grounded)
        self.assertFalse(water.overlaps(player.left, player.bottom, player.right, player.top))

    def test_refreezing_pond_bounces_character_out_through_the_nearer_side(self):
        level = IllustratedLevel()
        player = self.player(level)
        pond = level.water[1]
        pond.has_blue = True
        for start, side in ((2520, -1), (2640, 1)):
            player.x, player.y = start, 35 + player.FOOT_OFFSET
            pond.has_blue = False
            player.resolve_solid_water(pond)
            for _ in range(120):
                player.update(1/120)
            self.assertEqual(side, 1 if player.x > start else -1)
            self.assertFalse(pond.overlaps(player.left, player.bottom, player.right, player.top))
            self.assertTrue(player.grounded)
            pond.has_blue = True
