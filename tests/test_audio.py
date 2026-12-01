import unittest
from unittest.mock import Mock, patch

from code.audio import MusicManager


class MusicTests(unittest.TestCase):
    def test_click_sound_loads_once_uses_effects_volume_and_leaves_bgm_alone(self):
        bgm, click = Mock(), Mock()
        with patch('pico2d.load_music', return_value=bgm), \
             patch('pico2d.load_wav', return_value=click) as load, \
             patch('pico2d.Mix_HaltChannel') as halt:
            music = MusicManager()
            music.play('title')
            music.play_click()
            click.set_volume.assert_called_with(102)
            music.set_effects_volume(0)
            music.play_click()
            click.set_volume.assert_called_with(0)
            music.play_click(50)
            click.set_volume.assert_called_with(64)
            self.assertEqual(click.play.call_count, 3)
            load.assert_called_once_with(str(music.CLICK_PATH))
            bgm.repeat_play.assert_called_once()
            bgm.set_volume.assert_called_once_with(102)
            music.close()
            halt.assert_called_once_with(-1)

    def test_scene_changes_loop_correct_tracks_without_restarting_on_repeat(self):
        title, stage = Mock(), Mock()
        with patch('pico2d.load_music', side_effect=[title, stage]) as load:
            music = MusicManager()
            music.play('title')
            music.play('title')
            title.repeat_play.assert_called_once()
            title.set_volume.assert_called_with(102)
            music.play('tutorial')
            title.stop.assert_called_once()
            stage.repeat_play.assert_called_once()
            stage.set_volume.assert_called_with(26)
            music.play('title')
            stage.stop.assert_called_once()
            self.assertEqual(title.repeat_play.call_count, 2)
            self.assertEqual([call.args[0] for call in load.call_args_list],
                             [str(music.TRACKS['title']), str(music.TRACKS['tutorial'])])
            music.close()
        self.assertEqual(music.tracks, {})
        self.assertIsNone(music.current)

    def test_volume_is_applied_live_and_preserved_across_scenes(self):
        title, stage = Mock(), Mock()
        with patch('pico2d.load_music', side_effect=[title, stage]):
            music = MusicManager()
            music.play('title')
            music.set_volume(50)
            title.set_volume.assert_called_with(64)
            music.set_volume(0)
            title.set_volume.assert_called_with(0)
            music.play('tutorial')
            stage.set_volume.assert_called_with(0)
            music.set_volume(80)
            stage.set_volume.assert_called_with(26)
            music.set_volume(120)
            stage.set_volume.assert_called_with(32)
            stage.repeat_play.assert_called_once()

    def test_missing_audio_device_does_not_interrupt_game_or_retry_each_frame(self):
        with patch('pico2d.load_music', side_effect=OSError) as load:
            music = MusicManager()
            music.play('title')
            music.play('title')
            music.play('tutorial')
            music.play('title')
            music.set_volume(0)
            music.close()
        self.assertEqual(load.call_count, 2)


class MachineSoundTests(unittest.TestCase):
    def test_loop_runs_while_moving_then_fades_and_thuds_once(self):
        sounds = {}

        def load(path):
            return sounds.setdefault(path, Mock(wav=path))

        with patch('pico2d.load_wav', side_effect=load),              patch('pico2d.Mix_PlayChannel', return_value=4) as play,              patch('pico2d.Mix_FadeOutChannel') as fade,              patch('pico2d.Mix_HaltChannel'):
            music = MusicManager()
            loop = str(music.MACHINE_SOUNDS[('door', 'loop')])
            stop = str(music.MACHINE_SOUNDS[('door', 'stop')])
            music.update_machines({'door'})
            music.update_machines({'door'})
            play.assert_called_once_with(-1, loop, -1)  # Looping, started once.
            music.update_machines(set())
            fade.assert_called_once_with(4, music.MACHINE_FADE_MS)
            sounds[stop].play.assert_called_once()
            music.update_machines(set())
            sounds[stop].play.assert_called_once()

    def test_pause_silences_loops_without_a_stop_sound(self):
        sounds = {}
        with patch('pico2d.load_wav', side_effect=lambda p: sounds.setdefault(p, Mock(wav=p))),              patch('pico2d.Mix_PlayChannel', return_value=2),              patch('pico2d.Mix_HaltChannel') as halt:
            music = MusicManager()
            music.update_machines({'elevator'})
            music.stop_machines()
            halt.assert_called_once_with(2)
            self.assertNotIn(str(music.MACHINE_SOUNDS[('elevator', 'stop')]), sounds)  # Never played.
            self.assertEqual(music.machine_channels, {})

    def test_ambience_loops_at_the_level_given_and_fades_when_gone(self):
        sound = Mock(wav='fall')
        with patch('pico2d.load_wav', return_value=sound),              patch('pico2d.Mix_PlayChannel', return_value=5) as play,              patch('pico2d.Mix_FadeOutChannel') as fade:
            music = MusicManager()
            music.update_ambience({'waterfall': 1.0})
            music.update_ambience({'waterfall': .5})
            play.assert_called_once_with(-1, 'fall', -1)
            sound.set_volume.assert_called_with(round(80 * music.AMBIENCE_GAINS['waterfall'] * .5 * 128 / 100))
            music.update_ambience({})
            fade.assert_called_once_with(5, 400)
