import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pico2d

from code.camera import Camera
from code.color_system import ColorSystem
from code.illustrated_level import IllustratedLevel
from code.player import Player
from code.respawn import RespawnFade


class RespawnTests(unittest.TestCase):
    def setUp(self):
        with patch('pico2d.load_image', return_value=Mock(w=512, h=128)):
            self.level = IllustratedLevel()
            self.player = Player(self.level)
            self.player.enter_level(self.level)
            self.fade = RespawnFade()
        self.camera = Camera(1152, self.level.width, self.level.height)
        self.colors = ColorSystem()
        self.tutorial = Mock()

    def update(self, dt):
        self.fade.update(dt, self.level, self.player, self.camera, self.colors, self.tutorial)

    def fall(self):
        if self.player.waking_up:
            self.player.update(2)
        self.player.x, self.player.y = 2000, -200
        self.player.color = 'yellow'
        self.player.keys.add(pico2d.SDLK_d)
        self.level.elevator_switch.active = True
        self.player.update(.05)
        self.camera.snap_to(2000, 600)
        self.colors.notice = 'old notice'
        self.colors.left_down = True

    def test_fall_waits_for_a_presented_black_frame_before_reset_and_camera_snap(self):
        self.fall()
        fallen_position = self.player.x, self.player.y
        self.assertTrue(self.player.respawn_pending)
        self.player.update(2)
        self.assertEqual((self.player.x, self.player.y), fallen_position)
        self.update(0)
        self.assertTrue(self.fade.active)
        self.assertEqual(self.fade.opacity, 0)
        old_camera = self.camera.view_position()
        self.update(.225)
        self.assertAlmostEqual(self.fade.opacity, .5)
        self.assertEqual(self.camera.view_position(), old_camera)
        self.update(10)
        self.assertEqual(self.fade.phase, 'black')
        self.update(10)  # Updating alone cannot reset before a black frame is drawn.
        self.assertEqual((self.player.x, self.player.y), fallen_position)
        self.assertTrue(self.level.elevator_switch.active)
        self.fade.draw()
        self.fade.black.draw.assert_called_with(576, 324, 1152, 648)
        self.update(.01)
        self.assertEqual(self.fade.phase, 'in')
        self.assertEqual(self.fade.opacity, 1)
        self.assertEqual(self.player.x, self.level.spawn[0])
        self.assertFalse(self.player.respawn_pending)
        self.assertFalse(self.player.keys)
        self.assertIsNone(self.player.color)
        self.assertFalse(self.level.elevator_switch.active)
        self.assertEqual(self.camera.view_position(), (0, 0))
        self.assertEqual(self.colors.notice, '')
        self.assertFalse(self.colors.left_down)
        self.tutorial.reset.assert_called_once()
        self.update(.325)
        self.assertAlmostEqual(self.fade.opacity, .5)
        self.update(.325)
        self.assertFalse(self.fade.active)
        self.assertEqual(self.fade.opacity, 0)

    def test_no_transition_on_normal_ground_and_repeated_falls_restart_cleanly(self):
        self.update(2)
        self.assertFalse(self.fade.active)
        self.fade.draw()
        self.fade.black.draw.assert_not_called()
        for _ in range(2):
            self.fall()
            self.update(0)
            self.update(self.fade.FADE_OUT)
            self.assertFalse(self.fade.presented)
            self.fade.draw()
            self.update(0)
            self.update(self.fade.FADE_IN)
            self.assertFalse(self.fade.active)
        self.assertEqual(self.tutorial.reset.call_count, 2)

    def test_game_loop_blocks_clicks_and_movement_until_spawn_fade_finishes(self):
        import main as game
        self.level.is_tutorial = True  # The wake-up belongs to the tutorial stage.
        frame = 0
        phases = []

        def events():
            nonlocal frame
            frame += 1
            phases.append(self.fade.phase)
            if frame == 1:
                return [SimpleNamespace(type=pico2d.SDL_MOUSEBUTTONDOWN)]
            if frame == 35:
                self.player.x, self.player.y = 2000, -200
            if frame >= 100:
                return [SimpleNamespace(type=pico2d.SDL_QUIT)]
            if self.fade.active or self.player.waking_up:
                return [SimpleNamespace(type=pico2d.SDL_KEYDOWN, key=pico2d.SDLK_d),
                        SimpleNamespace(type=pico2d.SDL_MOUSEBUTTONDOWN, button=1, x=164, y=536)]
            return []

        times = iter(i*.05 for i in range(200))
        with patch.multiple(game, configure_fullscreen=Mock(), clear_canvas=Mock(), GameCursor=Mock(return_value=Mock(position=None)),
                            MusicManager=Mock(), CollisionDebug=Mock(),
                            TitleScreen=Mock(return_value=Mock(handle_event=Mock(return_value='new'))),
                            LoadingScreen=Mock(return_value=Mock(needs_level=True, phase='done', done=True)),
                            Level=Mock(return_value=self.level), Player=Mock(return_value=self.player),
                            Camera=Mock(return_value=self.camera), Background=Mock(), ColorHUD=Mock(), SettingsButton=Mock(return_value=Mock(clicked=Mock(return_value=False), hover=False)),
                            Tutorial=Mock(return_value=Mock(paused=False)),
                            ColorSystem=Mock(return_value=self.colors),
                            RespawnFade=Mock(return_value=self.fade), perf_counter=lambda: next(times)), \
                patch.multiple(pico2d, open_canvas=Mock(), close_canvas=Mock(),
                               get_events=events, update_canvas=Mock(), delay=Mock()), \
                patch.object(self.player, 'draw'), \
                patch.object(self.player, 'start_wake_up', wraps=self.player.start_wake_up) as wake, \
                patch.object(self.player, 'handle_event', wraps=self.player.handle_event) as movement, \
                patch.object(self.colors, 'handle_event', wraps=self.colors.handle_event) as clicks:
            game.main()
        self.assertIn('out', phases)
        self.assertIn('black', phases)
        self.assertIn('in', phases)
        self.assertFalse(self.fade.active)
        self.assertAlmostEqual(self.player.x, self.level.spawn[0])
        movement.assert_not_called()
        clicks.assert_not_called()
        self.assertEqual(wake.call_count, 2)  # Initial start and the fall respawn.


class StageOneRespawnTests(unittest.TestCase):
    def test_stage_one_respawns_standing_without_the_wake_up(self):
        with patch('pico2d.load_image', return_value=Mock(w=512, h=128)):
            level = IllustratedLevel()
            player = Player(level)
            fade = RespawnFade()
        player.enter_level(level)
        self.assertFalse(level.is_tutorial)
        camera, colors = Camera(1152, level.width, level.height), ColorSystem()
        player.respawn_pending = True
        fade.update(0, level, player, camera, colors)
        fade.update(fade.FADE_OUT, level, player, camera, colors)
        fade.draw()
        fade.update(0, level, player, camera, colors)
        self.assertEqual(fade.phase, 'in')
        self.assertFalse(player.waking_up)
