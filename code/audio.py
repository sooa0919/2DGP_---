"""One looping BGM at a time, shared by the title and tutorial."""
import pico2d

from .settings import ROOT


class MusicManager:
    GAINS = {'title': 1.0, 'tutorial': 0.25, 'temple': 0.3}
    CLICK_PATH = ROOT / 'sound/sound/ui_sound/UI_Click_Soft_Wood_V02.wav'
    # Soft grass steps and low steps through water (tools/make_step_sounds.py);
    # several takes avoid a mechanical repeat. Other footing is silent.
    FOOTSTEP_PATHS = [ROOT / f'sound/sound/steps/grass_{i}.wav' for i in range(1, 5)]
    WATER_STEP_PATHS = [ROOT / f'sound/sound/steps/water_{i}.wav' for i in range(1, 4)]
    FOOTSTEP_GAIN = .55
    WATER_STEP_GAIN = .6
    STONE_STEP_PATHS = [ROOT / f'sound/sound/steps/stone_{i}.wav' for i in range(1, 5)]
    STONE_STEP_GAIN = .6
    # A soft rush of air as the cape lifts, over a push-off from the grass.
    JUMP_PATH = ROOT / 'sound/sound/ui_sound/400 Sounds Pack/Other/whoosh_1.wav'
    JUMP_GAIN = .3
    # Short sparkles pitched above the BGM's 150-1200 Hz band so they stay
    # audible (tools/make_color_sounds.py): rising into a ting when color is
    # drawn in, a ting scattering outward when it is given or switched.
    COLOR_SOUNDS = {'take': ROOT / 'sound/sound/color/color_take.wav',
                    'give': ROOT / 'sound/sound/color/color_give.wav'}
    # A deep woody stretch over pushed earth while a vine grows, and the same
    # sound reversed while it withers (tools/make_machine_sounds.py).
    VINE_SOUNDS = {(kind, grow): ROOT / f'sound/sound/vine/{kind}_{"grow" if grow else "wither"}.wav'
                   for kind in ('vine', 'lift') for grow in (True, False)}
    VINE_GAIN = .55
    # Stone grinding for the door and the tutorial's pillars, a steady gear
    # rattle for the elevator: looped while the machine moves, then a stop
    # thud when it settles (tools/make_machine_sounds.py).
    MACHINE_GAINS = {'door': 1.0, 'elevator': .75, 'pillar': .85}
    MACHINE_SOUNDS = {(name, part): ROOT / f'sound/sound/machines/{name}_{part}.wav'
                      for name in MACHINE_GAINS for part in ('loop', 'stop')}
    # Loops whose loudness the level sets each frame, such as a waterfall
    # heard louder as the character comes near.
    AMBIENCE_SOUNDS = {'waterfall': ROOT / 'sound/sound/machines/waterfall_loop.wav'}
    AMBIENCE_GAINS = {'waterfall': .7}
    MACHINE_FADE_MS = 150
    COLOR_KINDS = {'extract': 'take', 'reclaim': 'take',
                   'deposit': 'give', 'give': 'give', 'switch': 'give'}
    COLOR_GAIN = .45
    TRACKS = {
        'title': ROOT / 'sound/sound/title_bgm/placidplace-fantasy-lucid-forestpart-two-49992.mp3',
        'tutorial': ROOT / 'sound/sound/bgm/stage_1.mp3',
        'temple': ROOT / 'sound/sound/bgm/stage_4.ogg',
    }

    def __init__(self):
        self.tracks = {}
        self.current = None
        self.volume = 80
        self.effects_volume = 80
        self.master_volume = 100  # Scales the BGM and every effect.
        self.click_sound = None
        self.click_loaded = False
        self.footsteps = None
        self.water_steps = None
        self.stone_steps = None
        self.last_footstep = -1
        self.jump_sound = None
        self.jump_loaded = False
        self.color_sounds = {}
        self.machine_sounds = {}
        self.machine_channels = {}  # Machine name -> mixer channel of its running loop.
        self.ambience_sounds = {}
        self.ambience_channels = {}
        self.ambience_levels = {}

    @property
    def effects_level(self):
        return self.effects_volume * self.master_volume / 100

    @property
    def music_level(self):
        return self.volume * self.master_volume / 100

    def set_master_volume(self, value):
        value = max(0, min(100, value))
        if self.master_volume == value:
            return
        self.master_volume = value
        self.set_effects_volume(self.effects_volume)
        track = self.tracks.get(self.current)
        if track is not None:
            track.set_volume(round(self.music_level * self.GAINS[self.current] * 128 / 100))

    def set_effects_volume(self, value):
        self.effects_volume = max(0, min(100, value))
        if self.click_sound is not None:
            self.click_sound.set_volume(round(self.effects_level * 128 / 100))
        for name in self.machine_channels:  # Running loops follow the slider.
            loop = self.machine_sounds.get((name, 'loop'))
            if loop is not None:
                loop.set_volume(round(self.effects_level * self.MACHINE_GAINS[name] * 128 / 100))
        for name in self.ambience_channels:
            self._apply_ambience(name)

    def play_click(self, volume=None):
        if volume is not None:
            self.set_effects_volume(volume)
        if not self.click_loaded:
            self.click_loaded = True
            try:
                self.click_sound = pico2d.load_wav(str(self.CLICK_PATH))
            except OSError:
                return
        if self.click_sound is not None:
            self.click_sound.set_volume(round(self.effects_level * 128 / 100))
            self.click_sound.play()

    def _load_takes(self, paths):
        takes = []
        for path in paths:
            try:
                takes.append(pico2d.load_wav(str(path)))
            except OSError:
                pass
        return takes

    def play_footstep(self, footing='grass'):
        """A step on `footing`: 'grass', 'stone' or 'water' make a sound, nothing else does."""
        if footing == 'water':
            if self.water_steps is None:
                self.water_steps = self._load_takes(self.WATER_STEP_PATHS)
            takes, gain = self.water_steps, self.WATER_STEP_GAIN
        elif footing == 'stone':
            if self.stone_steps is None:
                self.stone_steps = self._load_takes(self.STONE_STEP_PATHS)
            takes, gain = self.stone_steps, self.STONE_STEP_GAIN
        elif footing == 'grass':
            if self.footsteps is None:
                self.footsteps = self._load_takes(self.FOOTSTEP_PATHS)
            takes, gain = self.footsteps, self.FOOTSTEP_GAIN
        else:
            return
        if not takes:
            return
        import random
        choices = [i for i in range(len(takes)) if i != self.last_footstep] or [0]
        self.last_footstep = random.choice(choices)
        sound = takes[self.last_footstep]
        sound.set_volume(round(self.effects_level * gain * 128 / 100))
        sound.play()

    def play_jump(self, footing='grass'):
        self.play_footstep(footing)
        if not self.jump_loaded:
            self.jump_loaded = True
            try:
                self.jump_sound = pico2d.load_wav(str(self.JUMP_PATH))
            except OSError:
                return
        if self.jump_sound is not None:
            self.jump_sound.set_volume(round(self.effects_level * self.JUMP_GAIN * 128 / 100))
            self.jump_sound.play()

    def play_vine(self, growing, lift=False):
        key = ('lift' if lift else 'vine', growing)
        if key not in self.color_sounds:
            try:
                self.color_sounds[key] = pico2d.load_wav(str(self.VINE_SOUNDS[key]))
            except OSError:
                self.color_sounds[key] = None
        sound = self.color_sounds[key]
        if sound is not None:
            sound.set_volume(round(self.effects_level * self.VINE_GAIN * (1 if growing else .7) * 128 / 100))
            sound.play()

    def _machine_sound(self, key):
        if key not in self.machine_sounds:
            try:
                self.machine_sounds[key] = pico2d.load_wav(str(self.MACHINE_SOUNDS[key]))
            except OSError:
                self.machine_sounds[key] = None
        return self.machine_sounds[key]

    def update_machines(self, moving):
        """Loop each moving machine's sound; a machine that stops fades out and thuds."""
        moving = set(moving)
        for name in tuple(self.machine_channels):
            if name not in moving:
                pico2d.Mix_FadeOutChannel(self.machine_channels.pop(name), self.MACHINE_FADE_MS)
                stop = self._machine_sound((name, 'stop'))
                if stop is not None:
                    stop.set_volume(round(self.effects_level * self.MACHINE_GAINS[name] * 128 / 100))
                    stop.play()
        for name in moving:
            if name in self.machine_channels or name not in self.MACHINE_GAINS:
                continue
            loop = self._machine_sound((name, 'loop'))
            if loop is not None:
                loop.set_volume(round(self.effects_level * self.MACHINE_GAINS[name] * 128 / 100))
                channel = pico2d.Mix_PlayChannel(-1, loop.wav, -1)
                if channel is not None and channel >= 0:
                    self.machine_channels[name] = channel

    def stop_machines(self):
        """Silence every machine and ambience loop at once, without a stop sound."""
        for channel in list(self.machine_channels.values()) + list(self.ambience_channels.values()):
            pico2d.Mix_HaltChannel(channel)
        self.machine_channels.clear()
        self.ambience_channels.clear()

    def _apply_ambience(self, name):
        sound = self.ambience_sounds.get(name)
        if sound is not None:
            level = self.ambience_levels.get(name, 0.0)
            sound.set_volume(round(self.effects_level * self.AMBIENCE_GAINS[name] * level * 128 / 100))

    def update_ambience(self, levels):
        """Keep each ambience loop playing at its loudness (0..1); 0 or absent stops it."""
        levels = {name: value for name, value in dict(levels).items() if value > 0 and name in self.AMBIENCE_GAINS}
        for name in tuple(self.ambience_channels):
            if name not in levels:
                pico2d.Mix_FadeOutChannel(self.ambience_channels.pop(name), 400)
        for name, value in levels.items():
            self.ambience_levels[name] = min(1.0, value)
            if name not in self.ambience_sounds:
                try:
                    self.ambience_sounds[name] = pico2d.load_wav(str(self.AMBIENCE_SOUNDS[name]))
                except OSError:
                    self.ambience_sounds[name] = None
            sound = self.ambience_sounds[name]
            if sound is None:
                continue
            self._apply_ambience(name)
            if name not in self.ambience_channels:
                channel = pico2d.Mix_PlayChannel(-1, sound.wav, -1)
                if channel is not None and channel >= 0:
                    self.ambience_channels[name] = channel

    def play_color(self, kind):
        name = self.COLOR_KINDS.get(kind)
        if name is None:
            return
        if name not in self.color_sounds:
            try:
                self.color_sounds[name] = pico2d.load_wav(str(self.COLOR_SOUNDS[name]))
            except OSError:
                self.color_sounds[name] = None
        sound = self.color_sounds[name]
        if sound is not None:
            sound.set_volume(round(self.effects_level * self.COLOR_GAIN * 128 / 100))
            sound.play()

    def play(self, scene):
        if scene == self.current:
            return
        if scene not in self.tracks:
            try:
                self.tracks[scene] = pico2d.load_music(str(self.TRACKS[scene]))
            except OSError:
                # A computer without an audio device can still run the game.
                self.tracks[scene] = None
        if self.current is not None and self.tracks[self.current] is not None:
            self.tracks[self.current].stop()
        self.current = scene
        track = self.tracks[scene]
        if track is not None:
            track.set_volume(round(self.music_level * self.GAINS[scene] * 128 / 100))
            track.repeat_play()

    def set_volume(self, value):
        value = max(0, min(100, value))
        if self.volume == value:
            return
        self.volume = value
        track = self.tracks.get(self.current)
        if track is not None:
            track.set_volume(round(self.music_level * self.GAINS[self.current] * 128 / 100))

    def close(self):
        if (self.click_sound is not None or self.footsteps or self.water_steps or self.stone_steps
                or self.jump_sound is not None
                or any(self.color_sounds.values()) or any(self.machine_sounds.values()) or any(self.ambience_sounds.values())):
            pico2d.Mix_HaltChannel(-1)
            self.click_sound = None
            self.footsteps = None
            self.water_steps = None
            self.stone_steps = None
            self.jump_sound = None
            self.color_sounds = {}
            self.machine_sounds = {}
            self.machine_channels = {}
            self.ambience_sounds = {}
            self.ambience_channels = {}
        track = self.tracks.get(self.current)
        if track is not None:
            track.stop()
        self.current = None
        self.tracks.clear()
