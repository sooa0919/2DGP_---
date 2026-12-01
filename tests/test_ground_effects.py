import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pico2d

from code.ground_effects import GrassField, KickUp, LandingDust
from code.illustrated_level import IllustratedLevel
from code.player import Player


def mock_image(*_):
    return Mock(w=24, h=18)


class GrassFieldTests(unittest.TestCase):
    def setUp(self):
        with patch('pico2d.load_image', side_effect=mock_image):
            self.grass = GrassField()

    def test_tufts_line_the_grassy_start_floor(self):
        start = sorted(t['x'] for t in self.grass.tufts if t['x'] < 300 and t['y'] < 100)
        self.assertGreater(len(start), 8)
        self.assertTrue(all(b - a < 40 for a, b in zip(start, start[1:])))

    def test_tufts_bend_away_from_the_character_and_spring_back(self):
        tuft = min((t for t in self.grass.tufts if t['y'] < 100), key=lambda t: abs(t['x'] - 150))
        player = SimpleNamespace(x=tuft['x'] - 12, bottom=tuft['y'], state='idle', facing=1)
        for _ in range(30):
            self.grass.update(1 / 60, player)
        self.assertLess(tuft['angle'], -.2)  # Character on the left: bends right.
        player.x = tuft['x'] + 12
        for _ in range(30):
            self.grass.update(1 / 60, player)
        self.assertGreater(tuft['angle'], .2)
        player.x = tuft['x'] + 400
        for _ in range(240):
            self.grass.update(1 / 60, player)
        self.assertAlmostEqual(tuft['angle'], 0, places=2)

    def test_character_far_above_leaves_grass_still(self):
        tuft = self.grass.tufts[0]
        player = SimpleNamespace(x=tuft['x'], bottom=tuft['y'] + 120, state='run', facing=1)
        self.grass.update(1 / 60, player)
        self.assertEqual(tuft['angle'], 0)

    def test_only_visible_tufts_are_drawn_rotated_about_their_root(self):
        tuft = self.grass.tufts[0]
        tuft['angle'] = .5
        self.grass.draw(0, 0)
        calls = [c for image in self.grass.gray_images for c in image.composite_draw.call_args_list]
        self.assertTrue(calls)
        self.assertLess(len(calls), len(self.grass.tufts))
        self.assertFalse(any(image.composite_draw.called for image in self.grass.images))


class LandingDustTests(unittest.TestCase):
    def setUp(self):
        self.level = IllustratedLevel()
        with patch('pico2d.load_image', side_effect=mock_image):
            self.player = Player(self.level)
            self.dust = LandingDust()
        self.player.enter_level(self.level)
        self.player.on_land = self.dust.spawn
        for _ in range(20):
            self.player.update(1 / 60)

    def test_landing_spawns_dust_on_both_sides_that_fades_away(self):
        self.assertEqual(self.dust.puffs, [])
        self.player.velocity_y = self.level.jump_speed
        self.player.grounded = False
        for _ in range(120):
            self.player.update(1 / 60)
            self.dust.update(1 / 60)
            if self.dust.puffs:
                break
        self.assertTrue(self.player.grounded)
        sides = {p['vx'] > 0 for p in self.dust.puffs}
        self.assertEqual(sides, {True, False})
        self.assertTrue(all(abs(p['y'] - self.player.bottom) < 4 for p in self.dust.puffs))
        for _ in range(60):
            self.dust.update(1 / 60)
        self.assertEqual(self.dust.puffs, [])

    def test_walking_does_not_raise_dust(self):
        self.player.keys.add(pico2d.SDLK_d)
        for _ in range(60):
            self.player.update(1 / 60)
        self.assertEqual(self.dust.puffs, [])



class WaterRippleTests(unittest.TestCase):
    def setUp(self):
        from code.tutorial_stage import TutorialStage, POOL_LEVEL
        from code.player import Player
        from code.ground_effects import WaterRipples
        self.level, self.surface = TutorialStage(), POOL_LEVEL
        with patch('pico2d.load_image', side_effect=lambda *_: Mock(w=64, h=64)):
            self.player = Player(self.level)
            self.ripples = WaterRipples()
        self.player.enter_level(self.level)

    def wade(self, x):
        self.player.x, self.player.y = x, 24 + self.player.FOOT_OFFSET

    def test_rings_spread_on_the_surface_where_the_character_wades(self):
        self.wade(1500)
        self.assertTrue(self.player.in_water)
        self.ripples.update(1 / 60, self.player, self.level)
        self.assertEqual(len(self.ripples.rings), 1)  # Stepping in.
        ring = self.ripples.rings[0]
        self.assertEqual((ring['x'], ring['y']), (1500, self.surface))
        for i in range(30):  # Moving: one ring per stride, following along.
            self.player.x += 3
            self.ripples.update(1 / 60, self.player, self.level)
        xs = [r['x'] for r in self.ripples.rings]
        self.assertGreaterEqual(len(xs), 3)
        self.assertEqual(xs, sorted(xs))

    def test_no_rings_out_of_the_water_or_on_still_gray_water(self):
        self.wade(900)
        self.ripples.update(1 / 60, self.player, self.level)
        self.assertEqual(self.ripples.rings, [])
        self.level.pool.has_blue = False
        self.wade(1500)
        self.ripples.update(1 / 60, self.player, self.level)
        self.assertEqual(self.ripples.rings, [])

    def test_rings_grow_fade_and_go(self):
        self.wade(1500)
        self.ripples.update(1 / 60, self.player, self.level)
        self.ripples.draw(0, 0)
        first = self.ripples.image.draw.call_args.args[2]
        self.wade(900)
        self.ripples.update(.5, self.player, self.level)
        self.ripples.draw(0, 0)
        self.assertGreater(self.ripples.image.draw.call_args.args[2], first)
        self.ripples.update(1, self.player, self.level)
        self.assertEqual(self.ripples.rings, [])


class KickUpTests(unittest.TestCase):
    def setUp(self):
        with patch('pico2d.load_image', side_effect=mock_image):
            self.kick = KickUp()

    def test_grass_throws_blades_back_and_up_and_hard_ground_only_dust(self):
        self.kick.spawn(100, 50, -1, 'grass')
        blades = [p for p in self.kick.particles if p['kind'] != 'dust']
        self.assertTrue(blades)
        self.assertTrue(all(p['vx'] < 0 and p['vy'] > 0 for p in blades))  # Behind a character running right.
        self.kick.particles.clear()
        self.kick.spawn(100, 50, 1, 'hard')
        self.assertTrue(self.kick.particles)
        self.assertTrue(all(p['kind'] == 'dust' for p in self.kick.particles))
        self.kick.particles.clear()
        for footing in ('water', None):
            self.kick.spawn(100, 50, 1, footing)
        self.assertEqual(self.kick.particles, [])

    def test_jump_bursts_dust_to_both_sides(self):
        self.kick.spawn_jump(100, 50, 'hard')
        dust = self.kick.particles
        self.assertTrue(any(p['vx'] < 0 for p in dust) and any(p['vx'] > 0 for p in dust))
        self.assertTrue(all(p['kind'] == 'dust' for p in dust))
        self.kick.particles.clear()
        self.kick.spawn_jump(100, 50, 'grass', back=-1)
        self.assertTrue(any(p['kind'] != 'dust' for p in self.kick.particles))
        self.kick.particles.clear()
        self.kick.spawn_jump(100, 50, 'water')
        self.assertEqual(self.kick.particles, [])

    def test_blades_settle_on_the_ground_and_everything_fades_away(self):
        self.kick.spawn(100, 50, -1, 'grass')
        for _ in range(20):
            self.kick.update(.03)
            self.assertTrue(all(p['y'] >= 50 for p in self.kick.particles if p['kind'] != 'dust'))
        for _ in range(40):
            self.kick.update(.03)
        self.assertEqual(self.kick.particles, [])


if __name__ == '__main__':
    unittest.main()
