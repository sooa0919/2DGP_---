import unittest
from unittest.mock import Mock, patch

import pico2d

from code.color_system import ColorSystem
from code.illustrated_level import IllustratedLevel, WATERFALL_FRAMES, WATERFALL_FRAME_TIME
from code.player import Player
from code.stage_art import StageArt


class IllustratedStageTests(unittest.TestCase):
    def setUp(self):
        self.level = IllustratedLevel()
        with patch('pico2d.load_image', return_value=Mock(w=512, h=128)):
            self.player = Player(self.level)
        self.player.enter_level(self.level)
        self.colors = ColorSystem()

    def tick(self, duration):
        for _ in range(round(duration * 120)):
            self.player.update(1/120)
            self.level.update(1/120, self.player)

    def test_spawn_and_illustrated_terrain_support_the_player(self):
        self.tick(.3)
        self.assertTrue(self.player.grounded)
        self.assertAlmostEqual(self.player.bottom, 78, delta=2)
        # A former wall at x=960..1184 is now an actual gap between pillars.
        self.assertFalse(any(p.left < 970 < p.right and p.bottom < 200 < p.top
                             for p in self.level.platforms))
        for x, floor in ((830, 438), (1040, 236), (1250, 236), (1470, 310), (3900, 828)):
            self.player.x, self.player.y = x, floor + 60 + self.player.FOOT_OFFSET
            self.player.velocity_y = 0
            self.player.grounded = False
            self.tick(.6)
            self.assertTrue(self.player.grounded, x)
            self.assertAlmostEqual(self.player.bottom, floor, delta=6)

    def test_terrain_underside_blocks_upward_motion(self):
        self.player.x, self.player.y = 650, 330 + self.player.FOOT_OFFSET
        self.player.grounded = False
        self.player.velocity_y = 400
        self.tick(.2)
        self.assertLess(self.player.top, 396)
        self.assertLessEqual(self.player.velocity_y, 0)

    def test_blue_water_cycles_in_order_and_gray_water_stops(self):
        fall = self.level.water[0]
        self.level.update(.3, self.player)
        self.assertEqual(fall.animation_time, 0)
        with patch('pico2d.load_image', return_value=Mock(w=1024, h=1008)):
            art = StageArt(self.level)
        with patch.object(art, 'sprite') as draw, patch('pico2d.draw_rectangle'):
            art.draw_devices(0, 0)
            self.assertEqual(draw.call_args_list[0].args[0], 'waterfall_0')
            self.assertTrue(draw.call_args_list[0].kwargs['gray'])
            fall.has_blue = True
            frames = [f'waterfall_{i}' for i in range(WATERFALL_FRAMES)]
            for expected in frames + frames[:1]:
                draw.reset_mock()
                art.draw_devices(0, 0)
                self.assertEqual([c.args[0] for c in draw.call_args_list
                                  if c.args[0].startswith('water')], [expected])
                water_call = [c for c in draw.call_args_list if c.args[0].startswith('water')][-1]
                self.assertEqual(water_call.args[0], expected)
                self.level.update(WATERFALL_FRAME_TIME, self.player)
            fall.has_blue = False
            clock = fall.animation_time
            self.level.update(2, self.player)
            self.assertEqual(fall.animation_time, clock)
            art.draw_devices(0, 0)
            water_call = [c for c in draw.call_args_list if c.args[0].startswith('water')][-1]
            self.assertEqual(water_call.args[0], 'waterfall_0')
            self.assertTrue(water_call.kwargs['gray'])

    def test_water_shape_does_not_block_or_slow_empty_space(self):
        fall = self.level.water[0]
        self.assertFalse(fall.contains_point(200, 300))
        self.assertTrue(fall.contains_point(410, 300))
        self.assertTrue(fall.contains_point(400, 740))  # Cap over the cliff.
        self.assertTrue(fall.contains_point(420, 45))   # Level basin in the groove.
        self.assertTrue(fall.contains_point(530, 45))
        self.assertFalse(fall.contains_point(500, 64))  # Nothing above its surface.
        self.assertFalse(fall.contains_point(500, 300))
        self.player.x, self.player.y = 210, 300
        fall.has_blue = True
        self.assertFalse(self.player.in_water)
        self.player.x = 410
        self.assertTrue(self.player.in_water)
        fall.has_blue = False
        self.player.resolve_solid_water(fall)
        for _ in range(60):
            self.player.update(1/120)
        self.assertFalse(fall.overlaps(self.player.left, self.player.bottom, self.player.right, self.player.top))

    def test_pond_has_a_recessed_bottom_instead_of_a_hidden_surface_floor(self):
        pond = self.level.water[1]
        self.player.x, self.player.y = 2570, 130
        self.player.grounded = False
        self.tick(.6)
        self.assertGreaterEqual(self.player.bottom, 65)
        pond.has_blue = True
        self.tick(.6)
        self.assertAlmostEqual(self.player.bottom, 35, delta=2)

    def test_ceiling_sources_start_colored_and_support_extraction_and_reset(self):
        sources = [source for source in self.level.color_sources
                   if getattr(source, 'sprite_name', None) not in (None, 'sprout')]
        self.assertEqual(len(sources), 2)
        for source in sources:
            self.player.color = None
            self.player.x = (source.left + source.right) / 2
            self.player.y = (source.bottom + source.top) / 2
            self.assertEqual(source.stored_color, source.required_color)
            self.assertTrue(self.colors.interact_at(self.player.x, self.player.y, self.level, self.player))
            self.assertEqual(self.player.color, source.required_color)
            self.assertIsNone(source.stored_color)
            self.assertEqual(self.colors.last_transfer, (source.required_color, 'extract'))
        self.player.enter_level(self.level)
        self.assertTrue(all(source.active for source in sources))

    def test_water_keeps_original_opacity_and_draws_above_the_player(self):
        from code.blockout import ForestBlockout
        with patch('pico2d.load_image', return_value=Mock(w=1024, h=1008)):
            bg = ForestBlockout(self.level)
        self.level.water[0].has_blue = True
        with patch.object(bg.stage, 'sprite') as sprites, patch('pico2d.draw_rectangle'):
            bg.draw(0)
            self.assertFalse(any(c.args[0].startswith('water') for c in sprites.call_args_list))
            water_calls = len(sprites.call_args_list)
            bg.draw_overlay(0, self.player)
            self.assertGreater(len(sprites.call_args_list), water_calls)
            water = [c for c in sprites.call_args_list if c.args[0].startswith('water')][-1]
            self.assertEqual(water.kwargs['opacity'], 1.0)
            self.assertFalse(water.kwargs['gray'])
            self.level.water[0].has_blue = False
            bg.draw_overlay(0, self.player)
            water = [c for c in sprites.call_args_list if c.args[0].startswith('water')][-1]
            self.assertEqual(water.kwargs['opacity'], 1.0)
            self.assertTrue(water.kwargs['gray'])

    def test_horizontal_vines_are_always_one_way_platforms(self):
        leaf = self.level.leaves[0]
        platform = next(p for p in leaf.platforms() if p.left <= (leaf.left+leaf.right)/2 < p.right)
        self.assertIn(platform, self.level.collision_platforms())
        self.assertIn(platform, self.level.collision_platforms_near(leaf.left, leaf.right))
        self.assertNotIn(leaf, self.level.devices)
        self.player.x = (platform.left + platform.right) / 2
        self.player.y = platform.top - 60 + self.player.FOOT_OFFSET
        self.player.grounded = False
        self.player.velocity_y = self.player.JUMP_SPEED
        self.tick(.8)
        self.assertTrue(self.player.grounded)
        self.assertAlmostEqual(self.player.bottom, platform.surface_y(self.player.x))
        self.player.drop_through()
        self.tick(.7)
        self.assertLess(self.player.bottom, platform.bottom)
        self.assertTrue(self.player.grounded)

    def test_color_exchange_reaches_140_pixels_but_not_farther(self):
        source = self.level.color_sources[0]
        self.player.x, self.player.y = source.x - 130, source.y
        self.assertIs(self.colors.target_at(source.x, source.y, self.level, self.player), source)
        self.assertTrue(self.colors.interact_at(source.x, source.y, self.level, self.player))
        self.player.x = source.x - 141
        self.assertIsNone(self.colors.target_at(source.x, source.y, self.level, self.player))
        self.assertFalse(self.colors.interact_at(source.x, source.y, self.level, self.player))

    def test_first_two_low_vine_platforms_are_reachable_from_ground(self):
        for fps in (30, 60, 120):
            for leaf in self.level.leaves[:2]:
                with self.subTest(fps=fps, platform=leaf.name):
                    self.player.enter_level(self.level)
                    platform = next(p for p in leaf.platforms() if p.left <= (leaf.left+leaf.right)/2 < p.right)
                    self.player.x = (platform.left + platform.right) / 2
                    self.player.y = 110 + self.player.FOOT_OFFSET
                    self.player.grounded = False
                    for _ in range(fps // 2):
                        self.player.update(1 / fps)
                        self.level.update(1 / fps, self.player)
                    ground = self.player.bottom
                    self.assertTrue(self.player.grounded)
                    self.assertGreaterEqual(ground, 69)
                    self.assertLessEqual(ground, 75)
                    self.player.handle_event(type('Event', (), {
                        'type': pico2d.SDL_KEYDOWN, 'key': pico2d.SDLK_SPACE})())
                    for _ in range(fps):
                        self.player.update(1 / fps)
                        self.level.update(1 / fps, self.player)
                    self.assertTrue(self.player.grounded)
                    self.assertAlmostEqual(self.player.bottom, platform.surface_y(self.player.x))
                    self.player.drop_through()
                    for _ in range(fps):
                        self.player.update(1 / fps)
                        self.level.update(1 / fps, self.player)
                    self.assertTrue(self.player.grounded)
                    self.assertAlmostEqual(self.player.bottom, ground)

    def test_elevator_rope_and_platform_move_as_one_image(self):
        with patch('pico2d.load_image', return_value=Mock(w=1024, h=1008)):
            art = StageArt(self.level)
        self.level.elevator.top += 250
        with patch.object(art, 'sprite') as draw, patch('pico2d.draw_rectangle'):
            art.draw_devices(2944, 200)
            calls = {call.args[0]: call for call in draw.call_args_list}
            self.assertEqual(calls['ropes'].kwargs['offset'], 250)
            self.assertEqual(calls['elevator'].kwargs['offset'], 250)
            self.assertNotIn('trim_bottom', calls['ropes'].kwargs)

    def test_elevator_switch_raises_rider_and_reclaim_returns_it(self):
        lift = self.level.elevator
        switch = self.level.elevator_switch
        self.player.x, self.player.y = 3630, lift.top + self.player.FOOT_OFFSET
        self.player.grounded = True
        self.player.color = 'yellow'
        self.assertTrue(self.colors.interact_at(switch.left + 10, switch.top - 25, self.level, self.player))
        self.tick(6)
        self.assertEqual(lift.top, lift.high)
        self.assertAlmostEqual(self.player.bottom, lift.high)
        self.assertTrue(self.player.grounded)
        # Jump down to the adjacent device and reclaim its yellow color.
        self.player.x, self.player.y = switch.left + 20, switch.top
        self.assertTrue(self.colors.interact_at(switch.left + 10, switch.top - 25, self.level, self.player))
        self.assertEqual(self.player.color, 'yellow')
        self.player.x, self.player.y = 3520, lift.top + self.player.FOOT_OFFSET
        self.player.grounded = True
        self.tick(6)
        self.assertEqual(lift.top, lift.low)
        self.assertAlmostEqual(self.player.bottom, lift.low)
        self.player.enter_level(self.level)
        self.assertEqual(lift.top, lift.low)
        self.assertFalse(switch.active)

    def test_elevator_reverses_midway_and_does_not_carry_airborne_player(self):
        lift = self.level.elevator
        self.level.elevator_switch.active = True
        self.level.update(2, self.player)
        self.assertEqual(lift.top, lift.low + 260)
        y = self.player.y
        self.level.elevator_switch.active = False
        self.level.update(.5, self.player)
        self.assertEqual(lift.top, lift.low + 195)
        self.assertEqual(self.player.y, y)

    def test_moving_machines_are_reported_for_their_sounds(self):
        self.level.update(.1, self.player)
        self.assertEqual(self.level.moving, set())
        self.level.elevator_switch.active = True
        self.level.upper_lamp.active = True
        self.level.update(.1, self.player)
        self.assertEqual(self.level.moving, {'elevator'})  # The door waits for the camera pan.
        self.level.update(.6, self.player)
        self.assertEqual(self.level.moving, {'elevator', 'door'})
        self.level.update(10, self.player)
        self.level.update(.1, self.player)
        self.assertEqual(self.level.moving, set())

    def test_running_waterfall_is_heard_louder_up_close(self):
        fall = self.level.water[0]
        fall.has_blue = False
        self.assertEqual(self.level.ambience(self.player), {})
        fall.has_blue = True
        self.player.x, self.player.y = fall.right + 50, 100
        near = self.level.ambience(self.player)['waterfall']
        self.player.x = fall.right + 1000
        far = self.level.ambience(self.player)['waterfall']
        self.assertEqual(near, 1.0)
        self.assertLess(far, .2)

    def test_small_ground_contours_can_be_walked_without_invisible_walls(self):
        self.player.keys.add(pico2d.SDLK_d)
        self.tick(.7)
        self.assertGreater(self.player.x, 230)
        self.assertLess(self.player.x, 315)

    def test_slightly_higher_jump_and_green_vine_climbing_platforms(self):
        self.assertEqual(self.level.jump_speed, 650)
        vine = self.level.vines[0]
        self.player.x, self.player.y = 570, 78 + self.player.FOOT_OFFSET
        self.player.color = 'green'
        self.assertTrue(self.colors.interact_at(580, 120, self.level, self.player))
        self.assertTrue(vine.active)
        # The vine grows first; its leaves become solid as the stem passes them.
        self.assertFalse(any(p in self.level.collision_platforms() for p in vine.leaves()))
        self.level.update(vine.GROW_TIME, self.player)
        self.assertTrue(all(p in self.level.collision_platforms() for p in vine.leaves()))
        self.player.handle_event(type('Event', (), {
            'type': pico2d.SDL_KEYDOWN, 'key': pico2d.SDLK_SPACE})())
        highest = self.player.bottom
        for _ in range(120):
            self.tick(1/120)
            highest = max(highest, self.player.bottom)
        self.assertAlmostEqual(highest, 78 + 650**2/(2*self.player.GRAVITY), delta=1)
        self.assertTrue(self.player.grounded)
        self.assertAlmostEqual(self.player.bottom, vine.leaves()[0].top, delta=1)

    def test_vine_grows_bottom_up_and_withers_in_reverse(self):
        vine = self.level.vines[0]
        leaves = vine.leaves()
        vine.active = True
        solid = []
        for _ in range(9):
            self.level.update(vine.GROW_TIME / 9, self.player)
            solid.append(len(vine.grown_leaves()))
        self.assertEqual(solid, sorted(solid))  # Lower leaves appear first.
        self.assertEqual(solid[-1], len(leaves))
        self.assertLess(solid[2], len(leaves))
        vine.active = False
        withered = []
        for _ in range(9):
            self.level.update(vine.GROW_TIME / 9, self.player)
            withered.append(len(vine.grown_leaves()))
        self.assertEqual(withered, sorted(withered, reverse=True))  # Top leaves go first.
        self.assertEqual((vine.growth, withered[-1]), (0.0, 0))

    def test_dormant_vine_is_a_small_bud_and_growing_vine_draws_stem_and_leaves(self):
        with patch('pico2d.load_image', side_effect=lambda *_: Mock(w=120, h=400)):
            art = StageArt(self.level)
        gray, green = art.vine_images['_gray'], art.vine_images['']
        art.draw_vines(0, 0)
        gray['stems'][0].clip_draw.assert_not_called()
        # The dormant sprout is drawn above the shade over a soft light, with
        # no second copy of the sprout behind it.
        art.draw_dormant_vines(0, 0)
        gray['bud_big'].draw.assert_called_once()
        green['bud_big'].draw.assert_not_called()
        self.assertGreater(art.vine_mote.draw.call_count, 1)
        vine = self.level.vines[0]
        vine.active = True
        self.level.update(vine.GROW_TIME * .5, self.player)
        art.draw_vines(0, 0)
        shown_half = green['stems'][0].clip_draw.call_args.args[3]
        self.level.update(vine.GROW_TIME, self.player)
        art.draw_vines(0, 0)
        self.assertGreater(green['stems'][0].clip_draw.call_args.args[3], shown_half)
        self.assertEqual(green['pad'].composite_draw.call_count >= len(vine.leaves()), True)

    def test_elevator_destination_allows_exit_to_the_right_ledge(self):
        lift = self.level.elevator
        self.level.elevator_switch.active = True
        lift.top = lift.high
        self.player.x, self.player.y = 3580, lift.high + self.player.FOOT_OFFSET
        self.player.grounded = True
        self.player.keys.add(pico2d.SDLK_d)
        self.player.handle_event(type('Event', (), {
            'type': pico2d.SDL_KEYDOWN, 'key': pico2d.SDLK_SPACE})())
        self.tick(.65)
        self.player.keys.discard(pico2d.SDLK_SPACE)
        self.tick(1.15)
        self.player.keys.clear()
        self.tick(.2)
        self.assertGreater(self.player.x, 3900)
        self.assertTrue(self.player.grounded)
        self.assertAlmostEqual(self.player.bottom, 828, delta=3)


    def jump_from(self, x, bottom, key=None, fps=60):
        self.player.enter_level(self.level)
        self.player.x, self.player.y = x, bottom + self.player.FOOT_OFFSET
        self.player.grounded = False
        for _ in range(fps // 2):
            self.player.update(1 / fps)
            self.level.update(1 / fps, self.player)
        if key is not None:
            self.player.keys.add(key)
        self.player.handle_event(type('Event', (), {'type': pico2d.SDL_KEYDOWN, 'key': pico2d.SDLK_SPACE})())
        for _ in range(fps):
            self.player.update(1 / fps)
            self.level.update(1 / fps, self.player)
        self.player.keys.clear()
        return [i for i, leaf in enumerate(self.level.leaves)
                if any(p.left <= self.player.x < p.right and abs(self.player.bottom - p.surface_y(self.player.x)) < 1
                       for p in leaf.platforms())]

    def test_third_mat_is_too_high_from_the_ground_but_reached_from_the_second(self):
        leaf = self.level.leaves[2]
        self.assertEqual(leaf.offset, self.level.THIRD_MAT_RAISE)
        for fps in (30, 60, 120):
            with self.subTest(fps=fps):
                self.assertEqual(self.jump_from((leaf.left + leaf.right) / 2, 110, fps=fps), [])
                self.assertAlmostEqual(self.player.bottom, 74, delta=3)
                self.assertEqual(self.jump_from(1990, 220, pico2d.SDLK_d, fps), [2])

    def test_wall_mat_sits_lower_and_is_reached_from_the_raised_third_mat(self):
        wall = self.level.leaves[3]
        self.assertEqual(wall.offset, -self.level.WALL_MAT_DROP)
        third = self.level.leaves[2]
        lift = self.level.lift_vines[1].lift
        for fps in (30, 60, 120):
            with self.subTest(fps=fps):
                self.level.reset()
                third.rest += lift
                try:
                    self.level.reset()
                    x = 2290
                    span = next(p for p in third.platforms() if p.left <= x < p.right)
                    self.assertEqual(self.jump_from(x, span.surface_y(x), pico2d.SDLK_d, fps), [3])
                finally:
                    third.rest -= lift
                    self.level.reset()

    def test_green_sprout_waits_on_the_cliff_the_first_vine_climbs_to(self):
        sprout = next(s for s in self.level.color_sources if getattr(s, 'sprite_name', None) == 'sprout')
        vine = self.level.vines[0]
        self.assertEqual(sprout.required_color, 'green')
        # On the cliff top, to the right of where the vine arrives.
        cliff = [p for p in self.level.platforms if p.left <= sprout.x < p.right and 430 < p.top < 450]
        self.assertTrue(cliff)
        self.assertGreater(sprout.x, vine.stem_right)
        self.player.x, self.player.y = sprout.x - 40, cliff[0].top + self.player.FOOT_OFFSET
        self.player.color = None
        self.assertTrue(self.colors.interact_at(sprout.x, sprout.y, self.level, self.player))
        self.assertEqual(self.player.color, 'green')
        self.assertFalse(sprout.active)
        self.level.reset()
        self.assertTrue(sprout.active)

    def test_dormant_lift_vine_is_a_sprout_but_is_used_from_on_top_of_its_mat(self):
        for vine in self.level.lift_vines:
            leaf = vine.platform
            x = (vine.left + vine.right) / 2
            span = next(p for p in leaf.platforms() if p.left <= x < p.right)
            self.assertAlmostEqual(vine.reach, vine.bottom)  # Just the sprout.
            self.assertEqual(vine.top, vine.bottom + vine.BUD_HEIGHT)
            self.player.x, self.player.y = x + 30, span.surface_y(x + 30) + self.player.FOOT_OFFSET
            self.player.color = 'green'
            # The mat underfoot passes the green to its vine.
            self.assertIs(self.colors.target_at(x + 30, self.player.bottom - 10, self.level, self.player), vine)
            # Empty air above the mat does not.
            self.assertIsNone(self.colors.target_at(x, vine.mat_box()[3] + 40, self.level, self.player))

    def test_vines_report_growing_and_withering_for_their_sound(self):
        heard = []
        self.level.on_vine = lambda growing, lift: heard.append((growing, lift))
        self.level.vines[0].active = True
        self.level.lift_vines[1].active = True
        self.level.update(1 / 60, self.player)
        self.level.update(1 / 60, self.player)
        self.level.lift_vines[1].active = False
        self.level.update(1 / 60, self.player)
        self.assertEqual(heard, [(True, False), (True, True), (False, True)])

    def test_only_one_climbing_vine_remains(self):
        self.assertEqual([vine.name for vine in self.level.vines], ['덩굴 1'])

    def raise_leaf(self, index, rider=True):
        vine = self.level.lift_vines[index]
        leaf = vine.platform
        if rider:
            x = (vine.left + vine.right) / 2
            span = next(p for p in leaf.platforms() if p.left <= x < p.right)
            self.player.x, self.player.y = x, span.surface_y(x) + self.player.FOOT_OFFSET
            self.player.grounded = True
        else:
            self.player.x, self.player.y = vine.right + 40, vine.bottom + self.player.FOOT_OFFSET
        self.player.color = 'green'
        x = (vine.left + vine.right) / 2
        # A rider clicks the mat underfoot; from the ground, the sprout.
        y = self.player.bottom - 10 if rider else vine.bottom + 30
        self.assertTrue(self.colors.interact_at(x, y, self.level, self.player))
        return vine, leaf

    def test_lift_vine_carries_its_leaf_mat_and_rider_up(self):
        vine, leaf = self.raise_leaf(1)
        start = self.player.bottom
        self.assertTrue(vine.active)
        self.assertEqual(leaf.offset, leaf.rest)
        self.tick(vine.GROW_TIME + .2)
        self.assertEqual(leaf.offset, leaf.rest + vine.lift)
        self.assertTrue(self.player.grounded)
        self.assertAlmostEqual(self.player.bottom, start + vine.lift, delta=3)
        raised = [p for p in leaf.platforms()]
        self.assertTrue(all(p in self.level.collision_platforms() for p in raised))

    def test_raised_leaf_sinks_slowly_back_when_its_green_is_taken(self):
        vine, leaf = self.raise_leaf(0)
        self.tick(vine.GROW_TIME + .2)
        top = self.player.bottom
        # Riding up, the mat underfoot takes the green back.
        x = (vine.left + vine.right) / 2
        self.assertTrue(self.colors.interact_at(x, self.player.bottom - 10, self.level, self.player))
        self.assertFalse(vine.active)
        # It waits while the rider still stands on it, so the next jump is the same.
        self.tick(2.0)
        self.assertEqual(leaf.offset, leaf.rest + vine.lift)
        self.assertTrue(self.player.grounded)
        self.assertAlmostEqual(self.player.bottom, top, delta=1)
        # Once they are gone (fallen to the ground), it sinks, slower than it rose.
        self.player.x, self.player.y = vine.right + 60, vine.bottom + self.player.FOOT_OFFSET
        self.tick(vine.GROW_TIME)
        self.assertGreater(leaf.offset, leaf.rest)
        self.assertLess(leaf.offset, leaf.rest + vine.lift)
        self.tick(vine.WITHER_TIME - vine.GROW_TIME + .2)
        self.assertEqual(vine.growth, 0)
        self.assertEqual(leaf.offset, leaf.rest)
        self.level.reset()
        self.assertEqual(leaf.offset, 0)

    def test_lift_vine_is_bright_and_has_nothing_to_climb(self):
        vine, _ = self.raise_leaf(1, rider=False)
        self.tick(vine.GROW_TIME + .2)
        x = (vine.left + vine.right) / 2
        # Only the carried mat is solid above the stem; no climbing leaves.
        supports = [p for p in self.level.collision_platforms()
                    if p.one_way and p.left <= x < p.right and vine.bottom < p.top < vine.full_height - 40]
        self.assertEqual(supports, [])
        self.assertFalse(hasattr(vine, 'leaves'))

    def test_raised_mats_lead_up_to_the_hanging_leaves_under_the_branch(self):
        for vine in self.level.lift_vines:
            vine.active = True
        self.level._lift_leaves(5, None)
        low, high = (vine.platform for vine in self.level.lift_vines)
        top = lambda leaf: max(p.top for p in leaf.platforms())
        jump = self.level.jump_speed ** 2 / (2 * self.player.GRAVITY)
        self.assertLess(top(high) - top(low), jump - 20)
        upper = min(p.top for p in self.level.leaves[3].platforms())
        self.assertLess(upper - top(high), jump - 20)


if __name__ == '__main__':
    unittest.main()
