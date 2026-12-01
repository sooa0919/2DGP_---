import unittest
from unittest.mock import Mock, patch

import pico2d

from code.audio import MusicManager
from code.illustrated_level import IllustratedLevel
from code.player import Player


class FootstepTests(unittest.TestCase):
    def setUp(self):
        self.level = IllustratedLevel()
        # Ten 256px run frames, as in the real sheets.
        with patch('pico2d.load_image', return_value=Mock(w=2560, h=256)):
            self.player = Player(self.level)
        self.player.enter_level(self.level)
        self.steps = []
        self.player.on_footstep = lambda: self.steps.append(round(self.player.x))
        self.tick(.3)
        self.steps.clear()

    def tick(self, duration):
        for _ in range(round(duration * 60)):
            self.player.update(1 / 60)

    def test_walking_plays_four_quick_steps_per_run_cycle(self):
        self.player.keys.add(pico2d.SDLK_d)
        # Flat ground before the frozen waterfall: ten frames at 10 fps with
        # four step points give a step every quarter second.
        self.tick(1.1)
        self.assertEqual(len(self.steps), 4)
        self.assertEqual(self.steps, sorted(self.steps))

    def test_standing_still_and_pushing_a_wall_are_silent(self):
        self.tick(1)
        self.assertEqual(self.steps, [])
        self.player.keys.add(pico2d.SDLK_a)
        self.player.x = self.player.HALF_WIDTH  # Against the world's left edge.
        self.tick(1.5)
        self.assertEqual(self.steps, [])

    def test_landing_from_a_jump_plays_one_step(self):
        self.player.velocity_y = 500
        self.player.grounded = False
        self.tick(1.2)
        self.assertTrue(self.player.grounded)
        self.assertEqual(len(self.steps), 1)

    def test_jump_plays_once_when_leaving_the_ground(self):
        jumps = []
        self.player.on_jump = lambda: jumps.append(self.player.velocity_y)
        press = Mock(type=pico2d.SDL_KEYDOWN, key=pico2d.SDLK_SPACE)
        self.player.handle_event(press)
        self.player.handle_event(press)  # Held key does not repeat the jump.
        self.assertEqual(len(jumps), 1)
        self.assertGreater(jumps[0], 0)
        self.player.handle_event(Mock(type=pico2d.SDL_KEYUP, key=pico2d.SDLK_SPACE))
        self.player.handle_event(press)  # Mid-air: no second jump or sound.
        self.assertEqual(len(jumps), 1)

    def test_jump_sound_layers_push_off_and_whoosh(self):
        sounds = [Mock() for _ in range(5)]
        with patch('pico2d.load_wav', side_effect=sounds):
            music = MusicManager()
            music.play_jump()
        self.assertTrue(any(s.play.called for s in sounds[:4]))
        sounds[4].play.assert_called_once()

    def test_music_manager_rotates_footstep_takes_at_effect_volume(self):
        sounds = [Mock() for _ in range(4)]
        with patch('pico2d.load_wav', side_effect=sounds):
            music = MusicManager()
            music.set_effects_volume(50)
            played = []
            for _ in range(8):
                music.play_footstep()
                played.append(music.last_footstep)
        self.assertTrue(all(a != b for a, b in zip(played, played[1:])))
        sounds[played[0]].set_volume.assert_called_with(round(50 * MusicManager.FOOTSTEP_GAIN * 128 / 100))



class FootingTests(unittest.TestCase):
    """Steps sound only on grass, and low in water."""

    def stand(self, level, x, bottom):
        with patch('pico2d.load_image', return_value=Mock(w=2560, h=256)):
            player = Player(level)
        player.enter_level(level)
        player.x, player.y = x, bottom + player.FOOT_OFFSET
        return player

    def test_tutorial_footing_is_grass_on_the_ground_water_in_the_pool_none_on_the_leaf(self):
        from code.tutorial_stage import TutorialStage, GROUND
        level = TutorialStage()
        self.assertEqual(level.footing(self.stand(level, 200, GROUND)), 'grass')
        self.assertEqual(level.footing(self.stand(level, 1500, 24)), 'water')
        leaf = next(p for p in level.leaf_spans if p.left <= 660 < p.right)
        self.assertIsNone(level.footing(self.stand(level, 660, leaf.surface_y(660))))

    def test_stage_one_branch_is_not_grass(self):
        level = IllustratedLevel()
        span = next(p for p in level.platforms if p.left == 2756 and 560 < p.center_top < 600)
        self.assertEqual(level.footing(self.stand(level, 2757, span.surface_y(2757))), 'hard')
        ground = next(p for p in level.platforms if p.left == 1002 and 200 < p.center_top < 260)
        self.assertEqual(level.footing(self.stand(level, 1003, ground.surface_y(1003))), 'grass')

    def test_steps_in_water_are_reported_too(self):
        from code.tutorial_stage import TutorialStage
        level = TutorialStage()
        player = self.stand(level, 1450, 24)
        steps = []
        player.on_footstep = lambda: steps.append(level.footing(player))
        player.keys.add(pico2d.SDLK_d)
        for _ in range(90):
            player.update(1 / 60)
        self.assertTrue(steps)
        self.assertTrue(all(s == 'water' for s in steps))

    def test_music_plays_grass_or_water_takes_and_stays_silent_elsewhere(self):
        sounds = [Mock() for _ in range(7)]
        with patch('pico2d.load_wav', side_effect=sounds) as load:
            music = MusicManager()
            music.play_footstep('hard')
            music.play_footstep(None)
            load.assert_not_called()
            music.play_footstep('water')
            self.assertTrue(all('water' in str(call.args[0]) for call in load.call_args_list))
            self.assertTrue(any(s.play.called for s in sounds[:3]))
            music.play_footstep('grass')
            self.assertTrue(all('steps' in str(call.args[0]) for call in load.call_args_list))


if __name__ == '__main__':
    unittest.main()
