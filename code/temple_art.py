"""Draw the temple (art from tools/make_temple_stage.py).

Like TutorialArt it extends StageArt for the vine, sprout and spark drawing.
The temple has its own back wall instead of the forest behind, and while the
world gets its color back (level.restored) every layer fades from gray into
color.

Relic pedestals are always drawn in color, gold-trimmed and under a column
of light, with their orb in a turning golden ring, so they stand apart from
the ordinary sources; the altar shows the same three signs.
"""
import json
import math

import pico2d

from .colors import BASE, file_key, parts
from .display import load_smooth_image
from .settings import IMAGE_ROOT, SCREEN_HEIGHT, SCREEN_WIDTH
from .stage_art import StageArt
from . import temple_stage as T


class TempleArt(StageArt):
    WIDTH, HEIGHT = T.WIDTH, T.HEIGHT
    CHUNK_WIDTH = 1024
    covers_backdrop = True  # No forest behind: the back wall fills the view.
    POOL_FRAMES = 12
    WATER_FRAME_TIME = .1
    POOL_MARGIN = 3
    PILLAR_PAD, PILLAR_H, GEM_Y = 10, 460, 17
    MIXER_CUPS = ((24, 112), (116, 112))  # In the mixer image (140x150), from its bottom left.
    MIXER_BOWL = (70, 104)
    ALTAR_SOCKETS = {'blue': (44, 72), 'green': (90, 72), 'yellow': (136, 72)}  # Altar image (180x190).

    def __init__(self, level=None):
        self.level = level
        self.colored = False
        self.time = 0.0
        folder = IMAGE_ROOT / 'background/temple'
        stage1 = IMAGE_ROOT / 'background/stage1'
        tutorial = IMAGE_ROOT / 'background/tutorial'
        ui = IMAGE_ROOT / 'ui/illustrated'
        count = math.ceil(T.WIDTH / self.CHUNK_WIDTH)

        def chunks(name):
            return {False: [pico2d.load_image(str(folder / f'{name}_{i}_gray.png')) for i in range(count)],
                    True: [pico2d.load_image(str(folder / f'{name}_{i}.png')) for i in range(count)]}

        def pair(name, path=folder):
            return {False: load_smooth_image(str(path / f'{name}_gray.png')),
                    True: load_smooth_image(str(path / f'{name}.png'))}

        self.terrain = chunks('terrain')
        self.backwall = chunks('backwall')
        self.sun_crystal = pair('sun_crystal')
        self.fountain = pair('fountain')
        self.lily_stalk = pair('lily_stalk')
        self.lily_pad = pair('lily_pad')
        self.bloom_bud = pair('bloom_bud')
        self.bloom_flower = pair('bloom_flower')
        self.bloom_stem = pair('bloom_stem')
        self.brazier = pair('brazier')
        self.brazier_lit = load_smooth_image(str(folder / 'brazier_lit.png'))
        self.flame = load_smooth_image(str(folder / 'flame.png'))
        self.mixer = pair('mixer')
        self.altar = pair('altar')
        self.seal = load_smooth_image(str(folder / 'seal.png'))
        self.pedestals = {c: load_smooth_image(str(folder / f'pedestal_{c}.png')) for c in BASE}
        self.beams = {c: load_smooth_image(str(folder / f'relic_beam_{c}.png')) for c in BASE}
        self.orbs = {c: load_smooth_image(str(ui / f'hud_orb_{file_key(c)}.png'))
                     for c in BASE + ('blue+green', 'blue+yellow', 'green+yellow')}
        self.relic_ring = load_smooth_image(str(ui / 'hud_relic_ring.png'))
        self.burst = load_smooth_image(str(IMAGE_ROOT / 'effects/forest_glow_white.png'))
        self.pillars = [pair(f'pillar_{i}') for i in range(len(T.PILLARS))]
        self.pillar_gem = load_smooth_image(str(tutorial / 'pillar_gem.png'))
        self.pillar_glow = load_smooth_image(str(tutorial / 'pillar_glow.png'))
        self.pool_frames = [load_smooth_image(str(folder / f'pool_{f}.png')) for f in range(self.POOL_FRAMES)]
        self.pool_gray = load_smooth_image(str(folder / 'pool_gray.png'))
        self.sprout = self.load_sprouts()
        self.vine_mote = pico2d.load_image(str(stage1 / 'vine_mote.png'))
        self.motes = {'green': self.vine_mote}
        for color in ('blue', 'yellow'):
            self.motes[color] = pico2d.load_image(str(stage1 / f'vine_mote_{color}.png'))
        self.vine_art = json.loads((stage1 / 'vine_art.json').read_text(encoding='utf-8'))
        self.vine_images = {suffix: {
            'stems': [pico2d.load_image(str(folder / f'vine_stem{suffix}.png'))],
            'pad': pico2d.load_image(str(stage1 / f'vine_pad{suffix}.png')),
            'bud': pico2d.load_image(str(stage1 / f'vine_bud{suffix}.png')),
            'bud_big': pico2d.load_image(str(stage1 / f'vine_bud_big{suffix}.png')),
        } for suffix in ('', '_gray')}

    # --- helpers -------------------------------------------------------------
    @property
    def restored(self):
        return getattr(self.level, 'restored', 0.0) if self.level is not None else 0.0

    @property
    def vivid(self):
        """Devices are drawn in color from halfway through the color's return."""
        return self.colored or self.restored >= .5

    @staticmethod
    def visible(left, right, camera_x):
        return right > camera_x and left < camera_x + SCREEN_WIDTH

    def place(self, image, box, camera_x, camera_y, opacity=1.0):
        left, bottom, right, top = box
        if not self.visible(left, right, camera_x) or opacity <= 0:
            return
        if opacity < 1:
            image.opacify(opacity)
        image.draw((left + right) / 2 - camera_x, (bottom + top) / 2 - camera_y, right - left, top - bottom)
        if opacity < 1:
            image.opacify(1.0)

    def sized(self, image, x, y, w, h, camera_x, camera_y, opacity=1.0):
        self.place(image, (x - w / 2, y - h / 2, x + w / 2, y + h / 2), camera_x, camera_y, opacity)

    def draw_chunks(self, chunks, camera_x, camera_y, opacity=1.0):
        camera_x, camera_y = round(camera_x), round(camera_y)
        bottom, top = max(0, camera_y), min(self.HEIGHT, camera_y + SCREEN_HEIGHT)
        if top <= bottom:
            return
        for index, image in enumerate(chunks):
            origin = index * self.CHUNK_WIDTH
            left = max(origin, camera_x)
            right = min(origin + image.w, camera_x + SCREEN_WIDTH)
            if right > left:
                if opacity < 1:
                    image.opacify(opacity)
                image.clip_draw(left - origin, bottom, right - left, top - bottom,
                                (left + right) / 2 - camera_x, (bottom + top) / 2 - camera_y,
                                right - left, top - bottom)
                if opacity < 1:
                    image.opacify(1.0)

    def draw_layer(self, layer, camera_x, camera_y):
        """Gray, with color fading in over it as the world's color returns."""
        if self.colored:
            self.draw_chunks(layer[True], camera_x, camera_y)
            return
        self.draw_chunks(layer[False], camera_x, camera_y)
        if self.restored > 0:
            self.draw_chunks(layer[True], camera_x, camera_y, self.restored)

    # --- layers --------------------------------------------------------------
    def draw(self, camera_x, camera_y=0):
        self.draw_objects(camera_x, camera_y)
        self.draw_devices(camera_x, camera_y)
        self.draw_terrain(camera_x, camera_y)

    def draw_objects(self, camera_x, camera_y=0):
        self.draw_layer(self.backwall, camera_x, camera_y)

    def draw_terrain(self, camera_x, camera_y=0):
        self.draw_layer(self.terrain, camera_x, camera_y)

    def draw_devices(self, camera_x, camera_y, include_water=True):
        level = self.level
        if include_water:
            self.draw_water(camera_x, camera_y)
        vivid = self.vivid
        for source in level.color_sources:  # Crystals and the fountain (sprouts are drawn below).
            images = {'sun_crystal': self.sun_crystal, 'fountain': self.fountain}.get(
                getattr(source, 'sprite_name', None))
            if images is not None:
                self.place(images[source.active or vivid], (source.left, source.bottom, source.right, source.top),
                           camera_x, camera_y)
        self.draw_lily(camera_x, camera_y)
        self.draw_bloom(camera_x, camera_y)
        self.draw_brazier(camera_x, camera_y)
        self.draw_pillars(camera_x, camera_y)
        self.draw_mixer(camera_x, camera_y)
        self.draw_altar(camera_x, camera_y)
        self.draw_relics(camera_x, camera_y)
        seal = level.seal
        self.place(self.seal, (seal.left, seal.bottom + seal.offset, seal.right, seal.top + seal.offset),
                   camera_x, camera_y)
        self.draw_sprouts(camera_x, camera_y)
        self.draw_vines(camera_x, camera_y)

    def draw_brazier(self, camera_x, camera_y):
        lamp = self.level.lamp
        if not lamp.active:
            self.place(self.brazier[self.vivid], T.BRAZIER, camera_x, camera_y)
            return
        self.place(self.brazier_lit, T.BRAZIER, camera_x, camera_y)
        cx = (lamp.left + lamp.right) / 2
        flicker = 1 + .06 * math.sin(self.time * 13) + .04 * math.sin(self.time * 7.3 + 1)
        w, h = 80 * (1 + .03 * math.sin(self.time * 9)), 110 * flicker
        self.place(self.flame, (cx - w / 2, lamp.bottom + 62, cx + w / 2, lamp.bottom + 62 + h), camera_x, camera_y)

    def draw_pillars(self, camera_x, camera_y):
        level = self.level
        pad = self.PILLAR_PAD
        for pillar, images in zip(level.pillars, self.pillars):
            top = pillar.top
            self.place(images[self.vivid], (pillar.left - pad, top - self.PILLAR_H, pillar.right + pad, top + pad),
                       camera_x, camera_y)
            lit = max(0.0, min(1.0, pillar.progress * 1.5)) if level.lamp.active else pillar.progress
            if lit <= 0:
                continue
            gx, gy = (pillar.left + pillar.right) / 2, top - self.GEM_Y
            pulse = .8 + .2 * math.sin(self.time * 2.6 + pillar.left * .01)
            size = 170 * (.85 + .15 * pulse)
            self.sized(self.pillar_glow, gx, gy, size, size, camera_x, camera_y, lit * pulse)
            self.sized(self.pillar_gem, gx, gy, 28, 28, camera_x, camera_y, lit)

    def draw_mixer(self, camera_x, camera_y):
        for mixer in self.level.mixers:
            if self.visible(mixer.left - 90, mixer.right + 90, camera_x):
                self.draw_one_mixer(mixer, camera_x, camera_y)

    def draw_one_mixer(self, mixer, camera_x, camera_y):
        cx = (mixer.left + mixer.right) / 2
        # So it is seen from afar: a soft light of all three colors on the
        # floor and the wall behind, and three motes circling over the bowl.
        pulse = .5 + .5 * math.sin(self.time * 1.6 + cx * .01)
        for k, color in enumerate(BASE):
            a = self.time * .9 + k * 2 * math.pi / 3
            self.draw_glow(color, cx + math.cos(a) * 34 - camera_x, mixer.bottom + 90 - camera_y, k + 20,
                           210 + 40 * pulse)
        self.place(self.mixer[bool(mixer.slots) or self.vivid], (mixer.left, mixer.bottom, mixer.right, mixer.top),
                   camera_x, camera_y)
        if not mixer.blended:
            for k, color in enumerate(BASE):
                a = self.time * 1.4 + k * 2 * math.pi / 3
                x = cx + math.cos(a) * 30
                y = mixer.bottom + self.MIXER_BOWL[1] + 46 + math.sin(a) * 9
                mote = self.motes[color]
                mote.opacify(.75 + .25 * math.sin(a))
                mote.draw(x - camera_x, y - camera_y, 28, 28)
                mote.opacify(1.0)
        bob = 2 * math.sin(self.time * 2.2)
        if mixer.blended:
            # The two colors swirl together in the bowl.
            age = mixer.mixed_age or 0.0
            grow = min(1.0, age / .4)
            x, y = mixer.left + self.MIXER_BOWL[0], mixer.bottom + self.MIXER_BOWL[1] + 8 + bob
            self.sized(self.orbs[mixer.stored_color], x, y, 40 * grow, 40 * grow, camera_x, camera_y)
            for k, color in enumerate(mixer.slots):  # Each cup's color flowing into the bowl.
                cx, cy = self.MIXER_CUPS[k]
                t = max(0.0, 1 - age / .4)
                if t > 0:
                    sx = mixer.left + cx + (self.MIXER_BOWL[0] - cx) * (1 - t)
                    self.sized(self.orbs[color], sx, mixer.bottom + cy + 6, 24, 24, camera_x, camera_y, t)
        else:
            for (cx, cy), color in zip(self.MIXER_CUPS, mixer.slots):  # Each color in its own cup.
                self.sized(self.orbs[color], mixer.left + cx, mixer.bottom + cy + 6 + bob, 24, 24,
                           camera_x, camera_y)

    def draw_lily(self, camera_x, camera_y):
        lily = self.level.lily
        on = lily.active or self.vivid
        self.place(self.lily_stalk[on], (lily.left, lily.bottom, lily.right, lily.top), camera_x, camera_y)
        pad = self.lily_pad[on]
        for k in range(lily.count):
            grow = lily.pad_growth(k)
            if grow <= 0:
                continue
            scale = self.pop(grow)
            x = lily.span[0] + (k + .5) * lily.PAD
            bob = 2 * math.sin(self.time * 1.7 + k)
            w, h = 96 * scale, 34 * scale
            self.place(pad, (x - w / 2, lily.deck - 22 + bob, x + w / 2, lily.deck - 22 + h + bob), camera_x, camera_y)

    def draw_bloom(self, camera_x, camera_y):
        bloom = self.level.bloom
        lift = bloom.lift
        on = bloom.active or self.vivid
        cx = (bloom.left + bloom.right) / 2
        if lift.top > lift.low + 2:  # The stem stretches under the rising flower.
            self.place(self.bloom_stem[on], (cx - 20, bloom.bottom, cx + 20, lift.top - 20), camera_x, camera_y)
        opened = bloom.open
        if opened < 1:
            self.place(self.bloom_bud[on], (bloom.left, bloom.bottom, bloom.right, bloom.top), camera_x, camera_y,
                       1 - opened)
        if opened > 0:
            w, h = 160 * self.pop(opened), 64 * self.pop(opened)
            self.place(self.bloom_flower[on], (cx - w / 2, lift.top - 34, cx + w / 2, lift.top - 34 + h),
                       camera_x, camera_y)

    def draw_altar(self, camera_x, camera_y):
        altar = self.level.altar
        self.place(self.altar[altar.complete or self.vivid], T.ALTAR, camera_x, camera_y)
        for color, (sx, sy) in self.ALTAR_SOCKETS.items():
            x, y = altar.left + sx, altar.bottom + sy
            if altar.filled[color]:
                age = altar.fill_age[color] or 0.0
                pop = self.pop(age / .35)
                self.draw_glow(color, x - camera_x, y - camera_y, 11, 90)
                self.sized(self.orbs[color], x, y, 36 * pop, 36 * pop, camera_x, camera_y)
                # A beam rises from each filled socket.
                beam = self.beams[color]
                self.place(beam, (x - 18, y, x + 18, y + 260), camera_x, camera_y, .35 + .1 * math.sin(self.time * 2))

    def draw_relics(self, camera_x, camera_y):
        for color, pedestal in self.level.relics.items():
            box = T.RELICS[color]
            cx = (box[0] + box[2]) / 2
            if not self.visible(cx - 80, cx + 80, camera_x):
                continue
            pulse = .5 + .5 * math.sin(self.time * 1.8 + cx * .01)
            # Always in color and lit: these colors are the only ones the altar takes.
            self.place(self.beams[color], (cx - 60, box[1] + 20, cx + 60, box[1] + 440), camera_x, camera_y,
                       (.55 + .15 * pulse) if pedestal.active else .15)
            self.place(self.pedestals[color], box, camera_x, camera_y)
            if pedestal.active:
                y = box[1] + 112 + 4 * math.sin(self.time * 2 + cx)
                self.draw_glow(color, cx - camera_x, y - camera_y, 5, 100)
                self.sized(self.orbs[color], cx, y, 36, 36, camera_x, camera_y)
                ring = self.relic_ring
                x, yy = cx - camera_x, y - camera_y
                ring.rotate_draw(self.time * .5, x, yy, 54, 54)

    def draw_player_marks(self, player, camera_x, camera_y):
        """Carrying a relic's color: a small golden ring turns over the head and
        sparks of that color rise around the character."""
        relic = getattr(player, 'relic', None)
        if relic is None or relic not in self.motes:
            return
        x, top = player.x - camera_x, player.top - camera_y
        bob = 2 * math.sin(self.time * 3)
        self.relic_ring.opacify(.95)
        self.relic_ring.rotate_draw(self.time * .9, x, top + 22 + bob, 30, 30)
        self.relic_ring.opacify(1.0)
        self.sized(self.orbs[relic], x + camera_x, top + 22 + bob + camera_y, 14, 14, camera_x, camera_y)
        self.draw_sparks(relic, x, player.bottom - camera_y - 10, 9, 30, 3)

    def draw_finale(self, camera_x, camera_y):
        """The world's color returning: rings of light rolling out from the altar,
        and motes of the three colors rising everywhere."""
        level = self.level
        t = level.finale_time
        if t is None:
            return
        x, y = level.altar.center[0] - camera_x, level.altar.center[1] - camera_y
        for k in range(3):  # Three rings, one after another.
            age = t - T.RESTORE_DELAY + .2 - k * .7
            if not 0 < age < 3.2:
                continue
            size = 120 + 1500 * (age / 3.2) ** .8
            self.burst.opacify(.85 * (1 - age / 3.2) ** 1.5)
            self.burst.draw(x, y, size, size * .8)
        self.burst.opacify(1.0)
        rise = max(0.0, min(1.0, (t - T.RESTORE_DELAY) / 1.0))
        fade = max(0.0, min(1.0, (T.RESTORE_DELAY + T.RESTORE_TIME + T.END_HOLD - t) / 1.5))
        if rise <= 0 or fade <= 0:
            return
        for k in range(36):
            color = BASE[k % 3]
            phase = (self.time * (.12 + .03 * (k % 5)) + k * .137) % 1
            mx = (k * 197.3) % SCREEN_WIDTH + math.sin(self.time * .8 + k) * 22
            my = -20 + phase * (SCREEN_HEIGHT + 40)
            mote = self.motes[color]
            mote.opacify(rise * fade * math.sin(math.pi * phase) * .9)
            size = 14 + (k % 4) * 4
            mote.draw(mx, my, size, size)
            mote.opacify(1.0)

    def draw_water(self, camera_x, camera_y):
        level = self.level
        pool = level.pool
        frame = int(level.water_time / self.WATER_FRAME_TIME) % self.POOL_FRAMES
        box = (pool.left, pool.bottom, pool.right, pool.top + self.POOL_MARGIN)
        self.place(self.pool_frames[frame] if pool.has_blue else self.pool_gray, box, camera_x, camera_y)

    def draw_lift_vines(self, camera_x, camera_y):
        pass

    def color_hints(self):
        """Sparks for what offers a color and what waits for one (relics glow on their own)."""
        level = self.level
        hints = []
        for source in level.color_sources:
            if source.stored_color is not None:
                hints.append((source.stored_color, source.x if hasattr(source, 'x') else (source.left + source.right) / 2,
                              source.bottom, (source.bottom + source.top) / 2, 0, 80))
        pool = level.pool
        if pool.has_blue:
            hints.append(('blue', (pool.left + pool.right) / 2, pool.top - 20, pool.top, pool.right - pool.left - 80, 110))
        lamp = level.lamp
        if not lamp.active:
            hints.append(('yellow', (lamp.left + lamp.right) / 2, lamp.bottom, (lamp.bottom + lamp.top) / 2, 20, 90))
        # Devices waiting for a mix show both its colors.
        for device, (rise, glow) in ((level.seal, (60, 140)), (level.lily, (20, 70)), (level.bloom, (20, 70))):
            if device.active:
                continue
            for k, color in enumerate(parts(device.required_color)):
                hints.append((color, (device.left + device.right) / 2 + (k * 2 - 1) * 14, device.bottom + rise,
                              device.bottom + glow, 0, 70))
        return hints
