import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pico2d

from code.color_system import ColorSystem
from code.colors import mix
from code.player import Player
from code.temple_stage import TempleStage, FLOOR, FAR_LEDGE, PILLARS, WEST_GALLERY, EAST_GALLERY, TERRACE, CHASM

FPS = 60


class TempleTests(unittest.TestCase):
    def setUp(self):
        self.level = TempleStage()
        with patch('pico2d.load_image', return_value=Mock(w=512, h=128)):
            self.player = Player(self.level)
        self.player.enter_level(self.level)
        self.colors = ColorSystem()

    # --- moving like a player -------------------------------------------------
    def tick(self, frames=1):
        for _ in range(frames):
            self.player.update(1 / FPS)
            self.level.update(1 / FPS, self.player)

    def key(self, key, down=True):
        self.player.handle_event(SimpleNamespace(type=pico2d.SDL_KEYDOWN if down else pico2d.SDL_KEYUP, key=key))

    def tap(self, key):
        self.key(key)
        self.key(key, False)

    def walk(self, x, jump_when_blocked=False):
        k = pico2d.SDLK_d if x > self.player.x else pico2d.SDLK_a
        self.key(k)
        last, stuck = self.player.x, 0
        for _ in range(1500):
            self.tick()
            if (self.player.x >= x) if k == pico2d.SDLK_d else (self.player.x <= x):
                break
            stuck = stuck + 1 if abs(self.player.x - last) < .2 and self.player.grounded else 0
            if stuck > 3 and jump_when_blocked:
                self.tap(pico2d.SDLK_SPACE)
                stuck = 0
            last = self.player.x
        self.key(k, False)
        self.tick(30)

    def jump_over_to(self, x):
        """Jump straight up, then steer to `x` from the top of the jump."""
        self.tap(pico2d.SDLK_SPACE)
        for _ in range(40):
            self.tick()
            if self.player.velocity_y <= 0:
                break
        k = pico2d.SDLK_d if x > self.player.x else pico2d.SDLK_a
        self.key(k)
        for _ in range(120):
            self.tick()
            if (self.player.x >= x) if k == pico2d.SDLK_d else (self.player.x <= x):
                break
        self.key(k, False)
        self.tick(60)

    def hop(self, x):
        """Run and jump toward `x`, letting go of the key once over it."""
        k = pico2d.SDLK_d if x > self.player.x else pico2d.SDLK_a
        self.key(k)
        self.tap(pico2d.SDLK_SPACE)
        for _ in range(90):
            self.tick()
            if (self.player.x >= x) if k == pico2d.SDLK_d else (self.player.x <= x):
                self.key(k, False)
        self.key(k, False)
        self.tick(30)

    def climb(self, top):
        for _ in range(12):
            if self.player.bottom >= top - 2:
                break
            self.tap(pico2d.SDLK_SPACE)
            self.tick(70)

    def click(self, thing, dy=0):
        if hasattr(thing, 'center'):
            x, y = thing.center
        else:
            x, y = (thing.left + thing.right) / 2, (thing.bottom + thing.top) / 2
        result = self.colors.interact_at(x, y + dy, self.level, self.player)
        self.tick(5)
        return result

    def switch(self, key):
        self.colors.handle_event(SimpleNamespace(type=pico2d.SDL_KEYDOWN, key=key), self.level, self.player, 0)

    def on(self, bottom):
        self.assertTrue(self.player.grounded)
        self.assertAlmostEqual(self.player.bottom, bottom, delta=2)

    # --- the whole stage ------------------------------------------------------
    def test_the_temple_can_be_cleared_by_carrying_the_three_relics_to_the_altar(self):
        level, player = self.level, self.player
        self.on(FLOOR)
        # Yellow from the sun crystal lights the brazier: the pillars rise.
        self.walk(400)
        self.assertTrue(self.click(level.sun_crystal))
        self.assertEqual(player.color, 'yellow')
        self.walk(1980, jump_when_blocked=True)
        self.assertTrue(self.click(level.lamp))
        self.tick(150)
        self.assertEqual(len(level.light_slabs), 3)

        # Green from the sprout grows the vine up to the west gallery.
        self.walk(800, jump_when_blocked=True)
        self.assertTrue(self.click(self.level.sprout))
        self.walk(1220)
        vine = level.vines[0]
        self.assertTrue(self.colors.interact_at(1220, FLOOR + 30, level, player))
        self.tick(90)
        self.climb(WEST_GALLERY[3])
        self.on(WEST_GALLERY[3])
        self.walk(330)
        relic = level.relics['green']
        self.assertTrue(self.click(relic))
        self.assertEqual((player.color, player.relic), ('green', 'green'))
        # A relic's color cannot be switched...
        self.switch(pico2d.SDLK_1)
        self.assertEqual(player.color, 'green')
        self.assertEqual(self.colors.refusal[0], 'relic')
        # ...and only the altar takes it.
        self.walk(1700, jump_when_blocked=True)
        self.on(140)
        self.assertTrue(self.click(level.altar))
        self.assertEqual(level.altar.count, 1)

        # The crypt pool's blue: taking it freezes the pool.
        self.walk(2570, jump_when_blocked=True)
        self.assertTrue(self.colors.interact_at(2660, 50, level, player))
        self.assertEqual(player.color, 'blue')
        self.assertTrue(level.pool.solid)
        # Blue into the mixer, then the vine's green back, switched to yellow.
        self.walk(1360, jump_when_blocked=True)
        self.assertTrue(self.click(level.mixer))
        self.walk(1220)
        self.assertTrue(self.colors.interact_at(1220, FLOOR + 30, level, player))
        self.assertFalse(vine.active)
        self.switch(pico2d.SDLK_3)
        self.walk(1360)
        self.assertTrue(self.click(level.mixer))
        self.assertTrue(self.click(level.mixer))
        self.assertEqual(player.color, mix('blue', 'yellow'))

        # Up the pillars to the east gallery, and through the seal.
        self.walk((PILLARS[0][0] + PILLARS[0][2]) / 2, jump_when_blocked=True)
        self.jump_over_to((PILLARS[0][0] + PILLARS[0][2]) / 2)
        self.on(PILLARS[0][1])
        for left, top, right in PILLARS[1:]:
            self.hop((left + right) / 2)
            self.on(top)
        self.walk(PILLARS[-1][2] - 8)
        self.jump_over_to(EAST_GALLERY[0] + 60)
        self.on(EAST_GALLERY[3])
        self.walk(2680)
        self.assertTrue(self.click(level.seal, dy=-100))
        self.assertIsNone(player.color)
        self.tick(150)
        self.assertIsNone(level.seal.platform())
        self.walk(3200)
        self.assertTrue(self.click(level.relics['yellow']))
        self.assertEqual(player.relic, 'yellow')
        # Back down and to the altar.
        self.walk(2400)
        self.walk(1700, jump_when_blocked=True)
        self.assertTrue(self.click(level.altar))

        # Across the frozen pool to the far ledge: blue and green make the lily bridge.
        self.walk(2990, jump_when_blocked=True)
        self.on(FAR_LEDGE[1])
        far_mixer, garden_mixer = level.mixers[1], level.mixers[2]
        self.assertTrue(self.click(level.fountain))
        self.walk(3220)
        self.assertTrue(self.click(far_mixer))
        self.walk(3110)
        self.assertTrue(self.click(level.far_sprout))
        self.walk(3220)
        self.assertTrue(self.click(far_mixer))
        self.assertTrue(self.click(far_mixer))
        self.assertEqual(player.color, 'blue+green')
        self.walk(3400)
        self.assertTrue(self.click(level.lily))
        self.tick(120)
        self.walk(4030)
        self.on(FAR_LEDGE[1])
        # Green and yellow from the garden open the bloom, which rises to the terrace.
        self.assertTrue(self.click(level.garden_crystal))
        self.walk(4300)
        self.assertTrue(self.click(garden_mixer))
        self.walk(4170)
        self.assertTrue(self.click(level.garden_sprout))
        self.walk(4300)
        self.assertTrue(self.click(garden_mixer))
        self.assertTrue(self.click(garden_mixer))
        self.assertEqual(player.color, 'green+yellow')
        self.walk(4560)
        self.assertTrue(self.click(level.bloom))
        self.tick(5 * FPS)
        self.on(TERRACE[3])
        self.walk(4940)
        self.assertTrue(self.click(level.relics['blue']))
        self.assertEqual(player.relic, 'blue')
        # Back over the lily pads and the ice to the altar.
        self.walk(1700, jump_when_blocked=True)
        self.assertTrue(self.click(level.altar))
        self.assertTrue(level.altar.complete)
        for _ in range(12 * FPS):
            self.tick()
            if level.complete:
                break
        self.assertEqual(level.restored, 1.0)
        self.assertTrue(level.complete)

    # --- the rules ------------------------------------------------------------
    def test_ordinary_colors_and_mixes_are_refused_by_the_altar(self):
        level, player = self.level, self.player
        player.x, player.y = level.altar.center[0], 140 + player.FOOT_OFFSET
        for color in ('green', mix('blue', 'green')):
            player.color = color
            self.assertFalse(self.click(level.altar))
            self.assertEqual(self.colors.refusal[0], 'relic_only')
        self.assertEqual(level.altar.count, 0)

    def test_a_relic_color_only_returns_to_its_own_pedestal_or_the_altar(self):
        level, player = self.level, self.player
        relic = level.relics['blue']
        player.x, player.y = relic.center[0], relic.bottom + player.FOOT_OFFSET
        self.assertTrue(self.click(relic))
        self.assertEqual(player.relic, 'blue')
        player.x, player.y = level.mixer.center[0], FLOOR + player.FOOT_OFFSET
        self.assertFalse(self.click(level.mixer))  # Not into the mixer.
        self.assertEqual(self.colors.refusal[0], 'relic')
        player.x, player.y = relic.center[0], relic.bottom + player.FOOT_OFFSET
        self.assertTrue(self.click(relic))  # Home again.
        self.assertTrue(relic.active)
        # A plain blue is not the relic's.
        relic.active = False
        player.color = 'blue'
        self.assertFalse(self.click(relic))

    def test_the_mixer_takes_two_different_colors_and_gives_one_mix(self):
        mixer, player = self.level.mixer, self.player
        player.x, player.y = mixer.center[0], FLOOR + player.FOOT_OFFSET
        player.color = 'yellow'
        self.assertTrue(self.click(mixer))
        player.color = 'yellow'
        self.assertFalse(self.click(mixer))  # The same color twice makes nothing new.
        player.color = 'green'
        self.assertTrue(self.click(mixer))
        player.color = 'blue'
        self.assertFalse(self.click(mixer))  # Two at most.
        player.color = None
        self.assertTrue(self.click(mixer))
        self.assertEqual(player.color, 'green+yellow')
        self.assertEqual(mixer.slots, [])
        # A mix cannot be switched away into one color...
        player.color = 'green+yellow'
        self.switch(pico2d.SDLK_1)
        self.assertEqual(player.color, 'green+yellow')
        self.assertEqual(self.colors.refusal[0], 'mixed')
        # ...but put back into the empty mixer it comes apart, one color at a time.
        self.assertTrue(self.click(mixer))
        self.assertEqual(mixer.slots, ['green', 'yellow'])
        self.assertTrue(self.click(mixer))
        self.assertEqual(player.color, 'yellow')
        player.color = None
        self.assertTrue(self.click(mixer))
        self.assertEqual(player.color, 'green')
        player.color = None
        # A single color comes back as it went in.
        player.color = 'blue'
        self.click(mixer)
        self.click(mixer)
        self.assertEqual(player.color, 'blue')

    def test_falling_into_the_chasm_returns_to_firm_ground_without_a_reset(self):
        level, player = self.level, self.player
        level.pool.has_blue = False  # Some progress that must survive the fall.
        player.x, player.y = 3300, FAR_LEDGE[1] + player.FOOT_OFFSET
        self.tick(5)
        self.walk(CHASM[0] + 120)
        self.tick(90)
        self.assertTrue(player.respawn_pending)
        level.soft_respawn(player)
        self.assertLess(player.x, CHASM[0])
        self.assertAlmostEqual(player.bottom, FAR_LEDGE[1], delta=2)
        self.assertFalse(level.pool.has_blue)

    def test_footsteps_sound_like_stone_except_on_vine_leaves_and_in_water(self):
        level, player = self.level, self.player
        self.assertEqual(level.footing(player), 'stone')  # The entrance floor.
        vine = level.vines[0]
        vine.active, vine.growth = True, 1.0
        leaf = vine.leaves()[1]
        player.x, player.y = (leaf.left + leaf.right) / 2, leaf.top + player.FOOT_OFFSET
        player.grounded = True
        self.assertIsNone(level.footing(player))
        player.x, player.y = 2750, 20 + player.FOOT_OFFSET  # In the crypt pool.
        self.assertEqual(level.footing(player), 'water')

    def test_far_ledge_and_galleries_are_out_of_reach_without_their_colors(self):
        level, player = self.level, self.player
        # From the liquid pool's bed the far ledge is too high.
        player.x, player.y = 2850, 6 + player.FOOT_OFFSET
        self.tick(10)
        self.walk(3000, jump_when_blocked=True)
        self.assertLess(player.x, FAR_LEDGE[0])
        # Without the brazier the pillars stay in the floor.
        self.assertEqual(level.light_slabs, [])
        # The sealed door blocks the east gallery.
        player.x, player.y = 2600, EAST_GALLERY[3] + player.FOOT_OFFSET
        self.tick(10)
        self.walk(3000, jump_when_blocked=True)
        self.assertLess(player.x, level.seal.left)


if __name__ == '__main__':
    unittest.main()
