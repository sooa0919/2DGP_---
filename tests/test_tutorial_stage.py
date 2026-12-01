import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pico2d

from code.color_system import ColorSystem
from code.illustrated_level import IllustratedLevel
from code.player import Player
from code.tutorial import Tutorial
from code.tutorial_stage import TutorialStage, GROUND

FPS = 60


class TutorialStageTests(unittest.TestCase):
    def setUp(self):
        self.level = TutorialStage()
        with patch('pico2d.load_image', return_value=Mock(w=512, h=128)):
            self.player = Player(self.level)
        self.player.enter_level(self.level)
        self.colors = ColorSystem()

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
        for _ in range(900):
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

    def hop(self, x):
        self.key(pico2d.SDLK_d)
        self.tap(pico2d.SDLK_SPACE)
        for _ in range(60):
            self.tick()
            if self.player.x >= x:
                self.key(pico2d.SDLK_d, False)
        self.key(pico2d.SDLK_d, False)
        self.tick(20)

    def click(self, x, y):
        result = self.colors.interact_at(x, y, self.level, self.player)
        self.tick(5)
        return result

    def at(self, bottom):
        self.assertTrue(self.player.grounded)
        self.assertAlmostEqual(self.player.bottom, bottom, delta=2)

    def test_whole_route_teaches_each_section_and_reaches_the_way_out(self):
        level = self.level
        # 1. Controls: two steps up, onto the leaf mat, drop through it with S.
        self.walk(520, jump_when_blocked=True)
        self.at(230)
        self.walk(700)
        self.assertGreater(self.player.bottom, 200)
        self.tap(pico2d.SDLK_s)
        self.tick(60)
        self.at(GROUND)
        # 2. Blue: the pool freezes into a bridge when its blue is taken.
        self.walk(1330)
        self.assertTrue(self.click(1460, 50))
        self.assertFalse(level.pool.has_blue)
        self.walk(1760, jump_when_blocked=True)
        self.at(180)
        # 3. Switching: the lamp wants yellow; holding blue, press 3.
        self.walk(2150)
        self.assertFalse(self.click(2185, 240))
        self.assertEqual(self.colors.refusal[:2], ('needs', 'yellow'))
        self.colors.handle_event(SimpleNamespace(type=pico2d.SDL_KEYDOWN, key=pico2d.SDLK_3), level, self.player, 0)
        self.assertEqual(self.player.color, 'yellow')
        # 4. Yellow: the lamp lights the platforms over the pit.
        self.assertTrue(self.click(2185, 240))
        self.assertTrue(level.lamp.active)
        self.walk(2330)
        for x, top in ((2495, 225), (2645, 260), (2795, 295), (2900, 300)):
            self.hop(x)
            self.at(top)
        # 5. Green: take it from the sprout, grow the vine, climb to the way out.
        self.walk(2990)
        self.assertTrue(self.click(2990, 334))
        self.walk(3290)
        self.assertTrue(self.click(3365, 330))
        self.tick(80)
        for _ in range(4):
            self.tap(pico2d.SDLK_SPACE)
            self.key(pico2d.SDLK_d)
            self.tick(8)
            self.key(pico2d.SDLK_d, False)
            self.tick(45)
        self.at(520)
        self.walk(3860)
        self.assertTrue(level.complete)
        self.assertIs(level.next_level, IllustratedLevel)

    def test_falling_into_the_pool_or_the_light_pit_never_strands_the_player(self):
        # Into the liquid pool, then walk back up its sloping bank.
        self.player.x, self.player.y = 1550, 200
        self.player.grounded = False
        self.tick(60)
        self.at(24)
        self.walk(1300)
        self.at(GROUND)
        # Into the dark light pit, then up its step and back onto the ledge.
        self.player.x, self.player.y = 2600, 200
        self.player.grounded = False
        self.tick(60)
        self.at(24)
        self.walk(2200, jump_when_blocked=True)
        self.at(180)

    def test_far_side_of_each_pit_is_out_of_reach_without_its_color(self):
        # Straight from the pool's floor the ledge is too high.
        self.player.x, self.player.y = 1640, 24 + Player.DRAW_SIZE / 2
        self.walk(1760, jump_when_blocked=True)
        self.assertLess(self.player.x, 1700)
        # Without the lamp, the light platforms are not there.
        self.assertFalse(any(p in self.level.collision_platforms() for p in self.level.light_slabs))
        self.level.lamp.active = True
        for _ in range(60):
            self.level.update(.05, self.player)
        self.assertEqual(len(self.level.light_slabs), 3)
        self.assertTrue(all(p in self.level.collision_platforms() for p in self.level.light_slabs))

    def test_lit_lamp_raises_the_pillars_one_after_another_with_dust_and_sound(self):
        from code.tutorial_stage import LIGHT_PILLARS, PIT_FLOOR
        level = self.level
        self.player.x, self.player.y = 2180, 180 + Player.DRAW_SIZE / 2
        self.assertTrue(all(pillar.top < PIT_FLOOR + 30 for pillar in level.pillars))  # Waiting in the floor.
        level.lamp.active = True
        level.update(.2, self.player)
        self.assertEqual(level.moving, {'pillar'})
        self.assertTrue(level.dust_events)
        self.assertGreater(level.pillars[0].top, level.pillars[1].top)  # The first leads.
        for _ in range(60):
            level.update(.05, self.player)
        self.assertEqual([p.top for p in level.pillars], [top for _, top, _ in LIGHT_PILLARS])
        self.assertEqual(level.moving, set())
        # Taking the yellow back lowers them into the floor again.
        level.lamp.active = False
        for _ in range(60):
            level.update(.05, self.player)
        self.assertEqual(level.light_slabs, [])

    def test_a_rising_pillar_lifts_a_character_standing_on_it(self):
        level = self.level
        level.lamp.active = True
        for _ in range(12):
            level.update(.05, self.player)
        pillar = level.pillars[0]
        self.player.x = (pillar.left + pillar.right) / 2
        self.player.y = pillar.top + self.player.FOOT_OFFSET
        self.player.velocity_y = 0
        self.player.grounded = True
        level.update(.1, self.player)
        self.assertAlmostEqual(self.player.bottom, pillar.top)
        self.assertTrue(self.player.grounded)

    def test_reset_brings_back_the_liquid_pool_and_full_sources(self):
        self.level.pool.has_blue = False
        self.level.sprout.active = False
        self.level.lamp.active = True
        self.level.reset()
        self.assertTrue(self.level.pool.has_blue)
        self.assertTrue(self.level.sprout.active)
        self.assertFalse(self.level.lamp.active)

    def test_number_key_hint_appears_for_the_color_asked_for_and_goes_once_switched(self):
        with patch('pico2d.load_image', side_effect=lambda *_: Mock(w=64, h=64)):
            ui = Tutorial()
        ui.moved = ui.jumped = ui.fell = True
        self.player.x, self.player.y = 2160, 180 + Player.DRAW_SIZE / 2
        self.player.color = 'blue'
        self.assertFalse(self.click(2185, 240))
        ui.update(1 / FPS, self.level, self.player, self.colors)
        self.assertEqual(ui.switch_to, 'yellow')
        ui.draw(self.level, self.player, self.colors, 1800, 0)
        ui.number_keys['yellow'].draw.assert_called_once()
        self.player.color = 'yellow'
        ui.update(1 / FPS, self.level, self.player, self.colors)
        self.assertIsNone(ui.switch_to)


    def test_goals_tick_off_by_actions_not_by_position(self):
        level = self.level
        self.assertEqual(level.objective(), 'A·D로 걸어 보기')
        # Being moved to the far end does nothing on its own.
        self.player.x, self.player.y = 3600, 520 + Player.DRAW_SIZE / 2
        self.tick(5)
        self.assertEqual(level.goal_index, 0)
        self.player.enter_level(level)
        self.walk(200)
        self.assertEqual(level.objective(), '스페이스로 뛰어 계단 오르기')
        self.walk(520, jump_when_blocked=True)
        self.assertEqual(level.objective(), 'S를 눌러 잎 발판 아래로 내려가기')
        # A later goal's action done early does not skip ahead.
        level.pool.has_blue = False
        self.tick()
        self.assertEqual(level.goal_index, 2)
        self.walk(700)
        self.tap(pico2d.SDLK_s)
        self.tick(30)
        # The pool was already frozen, so that goal ticks off right after.
        self.assertEqual(level.objective(), '숫자키 3으로 보유 색을 노랑으로 전환하기')

    def test_the_old_ice_wall_and_blue_source_are_gone(self):
        self.assertEqual([w is self.level.pool for w in self.level.water], [True])
        self.assertEqual([s.color for s in self.level.color_sources], ['green'])
        self.assertNotIn('얼음벽에 파랑 부여하기', self.level.goals)

    def test_ground_is_one_soft_outline_walked_like_stage_one(self):
        # Spans with sloped tops, not boxes: the pool's bank is a slope you can walk.
        self.assertTrue(all(hasattr(p, 'surface_y') for p in self.level.platforms))
        bank = [p.surface_y(x) for x in range(1362, 1418, 4)
                for p in self.level._terrain_columns.get(x // 2 * 2, []) if p.top < 100]
        self.assertEqual(bank, sorted(bank, reverse=True))
        self.assertGreater(len(set(round(y) for y in bank)), 5)
        # The hanging earth is high enough to walk under.
        under = [p for p in self.level.platforms if 780 <= p.left <= 880 and p.bottom > GROUND]
        self.assertGreater(min(p.bottom for p in under), GROUND + Player.DRAW_SIZE)

    def test_route_ticks_every_goal_in_order(self):
        seen = []
        original = self.level.advance_goals

        def watch(player):
            original(player)
            if not seen or seen[-1] != self.level.goal_index:
                seen.append(self.level.goal_index)
        self.level.advance_goals = watch
        self.test_whole_route_teaches_each_section_and_reaches_the_way_out()
        # Only ever forward, and through to the end (two can finish in one frame).
        self.assertEqual(seen, sorted(seen))
        self.assertEqual(seen[-1], len(self.level.GOALS))
        self.assertGreaterEqual(len(seen), len(self.level.GOALS) - 2)

    def test_stage_names_for_the_banner(self):
        self.assertEqual((self.level.stage_number, self.level.name), (0, '숲의 입구'))
        with patch('pico2d.load_image', return_value=Mock(w=512, h=128)):
            stage_one = IllustratedLevel()
        self.assertEqual((stage_one.stage_number, stage_one.name), (1, '색의 숲'))
        self.assertTrue(stage_one.objective(self.player))


class FakeLoading:
    """Like LoadingScreen: asks for the level, and is done once it is ready."""
    def __init__(self):
        self.ready = False
        self.phase = 'done'

    needs_level = property(lambda self: not self.ready)
    done = property(lambda self: self.ready)

    def update(self, dt):
        pass

    def draw(self):
        pass


class StageSequenceTests(unittest.TestCase):
    def test_new_game_wakes_up_in_the_tutorial_then_clearing_it_loads_stage_one(self):
        import main as game
        tutorial_level = SimpleNamespace(width=4000, height=720, is_tutorial=True, complete=False,
                                         next_level=None)
        stage_one = SimpleNamespace(width=4096, height=1008, is_tutorial=False, complete=False)
        tutorial_level.next_level = Mock(return_value=stage_one)
        players = [Mock(respawn_pending=False, waking_up=False, color=None),
                   Mock(respawn_pending=False, waking_up=False, color=None)]
        hints = Mock(return_value=Mock(paused=False))
        wipes = []
        frame = 0

        def events():
            nonlocal frame
            frame += 1
            if frame == 1:  # Any click on the title starts a new game.
                return [SimpleNamespace(type=pico2d.SDL_MOUSEBUTTONDOWN, button=1, x=10, y=10)]
            if frame == 4:
                tutorial_level.complete = True
            if frame >= 9:
                return [SimpleNamespace(type=pico2d.SDL_QUIT)]
            return []

        with patch.multiple(game, configure_fullscreen=Mock(), clear_canvas=Mock(),
                            GameCursor=Mock(return_value=Mock(position=None)), MusicManager=Mock(),
                            RespawnFade=Mock(return_value=Mock(active=False)),
                            TitleScreen=Mock(return_value=Mock(handle_event=Mock(return_value='new'))),
                            LoadingScreen=FakeLoading,
                            StageWipe=Mock(side_effect=lambda: wipes.append(FakeLoading()) or wipes[-1]),
                            Level=Mock(return_value=tutorial_level), Player=Mock(side_effect=players),
                            Background=Mock(), ColorHUD=Mock(), Tutorial=hints,
                            SettingsButton=Mock(return_value=Mock(clicked=Mock(return_value=False), hover=False)),
                            Camera=Mock(return_value=Mock(x=0, y=0, view_position=Mock(return_value=(0, 0)))),
                            ColorSystem=Mock()), \
             patch.multiple(pico2d, open_canvas=Mock(), close_canvas=Mock(), update_canvas=Mock(),
                            delay=Mock(), get_events=events):
            game.main()
        tutorial_level.next_level.assert_called_once_with()
        players[0].start_wake_up.assert_called_once()
        players[1].start_wake_up.assert_not_called()
        self.assertEqual(hints.call_count, 1)  # Key hints only in the tutorial.
        self.assertEqual(len(wipes), 1)  # A wipe, not the loading screen, between stages.


if __name__ == '__main__':
    unittest.main()
