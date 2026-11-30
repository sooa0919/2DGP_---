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


if __name__ == '__main__':
    unittest.main()
