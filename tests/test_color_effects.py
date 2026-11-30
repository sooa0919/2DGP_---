import unittest
from types import SimpleNamespace as Event
from unittest.mock import Mock, patch

import pico2d

import main
from code.audio import MusicManager
from code.color_effects import ColorEffects
from code.color_system import ColorSystem
from code.illustrated_level import IllustratedLevel
from code.player import Player


class ColorChangeEventTests(unittest.TestCase):
    def setUp(self):
        self.level = IllustratedLevel()
        with patch('pico2d.load_image', return_value=Mock(w=512, h=128)):
            self.player = Player(self.level)
        self.player.enter_level(self.level)
        self.colors = ColorSystem()
        self.changes = []
        self.colors.on_change = lambda *args: self.changes.append(args)
        self.source = self.level.color_sources[0]

    def key(self, key):
        self.colors.handle_event(Event(type=pico2d.SDL_KEYDOWN, key=key), self.level, self.player, 0)

    def test_extracting_reports_kind_color_and_clicked_point(self):
        self.player.x, self.player.y = self.source.x - 40, self.source.y
        self.assertTrue(self.colors.interact_at(self.source.x, self.source.y, self.level, self.player))
        self.assertEqual(self.changes, [('extract', 'blue', (self.source.x, self.source.y))])
        self.colors.interact_at(self.source.x, self.source.y, self.level, self.player)
        self.assertEqual(self.changes[-1], ('deposit', 'blue', (self.source.x, self.source.y)))

    def test_number_keys_report_a_switch_only_when_the_color_changes(self):
        self.key(pico2d.SDLK_2)  # No color held yet: nothing happens.
        self.assertEqual(self.changes, [])
        self.player.color = 'blue'
        self.key(pico2d.SDLK_1)  # Already blue.
        self.assertEqual(self.changes, [])
        self.key(pico2d.SDLK_3)
        self.key(pico2d.SDLK_2)
        self.assertEqual(self.changes, [('switch', 'yellow', None), ('switch', 'green', None)])
        self.assertEqual(self.player.color, 'green')


class ColorEffectsTests(unittest.TestCase):
    def setUp(self):
        with patch('pico2d.load_image', side_effect=lambda *_: Mock(w=32, h=32)):
            self.effects = ColorEffects()

    def test_motes_travel_to_a_moving_target_then_burst_there(self):
        target = [300.0, 100.0]
        self.effects.transfer('blue', (0, 0), lambda: tuple(target))
        self.assertEqual(len(self.effects.motes), ColorEffects.MOTES)
        self.effects.update(ColorEffects.TRAVEL * .5)
        target[0] = 360.0
        first = self.effects.motes[0]
        self.effects.update(ColorEffects.TRAVEL * .5 - 1e-6)
        x, y = self.effects.mote_position(first)
        self.assertAlmostEqual(x, 360, delta=8)  # Lands on the moved target.
        self.effects.update(.01)
        self.assertEqual(len(self.effects.bursts), 1)
        self.effects.update(ColorEffects.STAGGER + ColorEffects.BURST_LIFE)
        self.assertFalse(self.effects.active)

    def test_burst_draws_ring_glow_and_sparks_in_its_color(self):
        self.effects.burst('green', (50, 60))
        self.effects.update(.1)
        self.effects.draw(0, 0)
        self.assertTrue(self.effects.images['ring']['green'].draw.called)
        self.assertEqual(self.effects.images['spark']['green'].composite_draw.call_count, 10)
        self.assertFalse(self.effects.images['ring']['blue'].draw.called)

    def test_unknown_colors_are_ignored(self):
        self.effects.transfer(None, (0, 0), (1, 1))
        self.effects.burst('red', (0, 0))
        self.assertFalse(self.effects.active)


class ColorFeedbackTests(unittest.TestCase):
    def test_kinds_route_to_sound_and_matching_effect_direction(self):
        music = Mock()
        background = Mock()
        player = Mock(x=10, bottom=0, top=40)
        changed = main.color_feedback(music, background, player)
        changed('extract', 'blue', (200, 50))
        start, end = background.color_effects.transfer.call_args.args[1:]
        self.assertEqual(start, (200, 50))
        self.assertEqual(end(), (10, 20))  # Toward the character's body.
        changed('give', 'green', (300, 50))
        start, end = background.color_effects.transfer.call_args.args[1:]
        self.assertEqual((start(), end), ((10, 20), (300, 50)))
        changed('switch', 'yellow', None)
        color, at = background.color_effects.burst.call_args.args
        self.assertEqual((color, at()), ('yellow', (10, 20)))
        self.assertEqual([c.args[0] for c in music.play_color.call_args_list], ['extract', 'give', 'switch'])

    def test_take_and_give_sounds_follow_effect_volume(self):
        sounds = {'color_take': Mock(), 'color_give': Mock()}
        with patch('pico2d.load_wav', side_effect=lambda path: sounds[path.split('\\')[-1].split('/')[-1][:-4]]):
            music = MusicManager()
            music.set_effects_volume(40)
            music.play_color('extract')
            music.play_color('switch')
            music.play_color('reclaim')
        self.assertEqual(sounds['color_take'].play.call_count, 2)
        self.assertEqual(sounds['color_give'].play.call_count, 1)
        sounds['color_take'].set_volume.assert_called_with(round(40 * MusicManager.COLOR_GAIN * 128 / 100))


    def test_color_cues_are_short_and_stay_above_the_bgm_band(self):
        import wave
        import numpy as np
        for path in MusicManager.COLOR_SOUNDS.values():
            with wave.open(str(path)) as cue:
                self.assertLessEqual(cue.getnframes() / cue.getframerate(), .6)
                data = np.frombuffer(cue.readframes(cue.getnframes()), dtype='<i2').astype(float)
                rate = cue.getframerate()
            power = np.abs(np.fft.rfft(data.reshape(-1, 2).mean(axis=1))) ** 2
            freqs = np.fft.rfftfreq(len(data) // 2, 1 / rate)
            # The stage BGM sits almost entirely in 150-1200 Hz.
            self.assertLess(power[freqs < 1200].sum() / power.sum(), .05)


if __name__ == '__main__':
    unittest.main()
