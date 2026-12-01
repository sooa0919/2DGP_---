"""Draw the tutorial stage (art from tools/make_tutorial_stage.py).

Shares stage one's vine, sprout-light and spark drawing by extending
StageArt, and reuses its leaf mat and lamp sprites.
"""
import json
import math

import pico2d

from .display import load_smooth_image
from .settings import IMAGE_ROOT, SCREEN_WIDTH, SCREEN_HEIGHT
from .stage_art import StageArt
from . import tutorial_stage as T


class TutorialArt(StageArt):
    WIDTH, HEIGHT = T.WIDTH, T.HEIGHT
    CHUNK_WIDTH = 1024
    WATER_FRAME_TIME = .1
    POOL_FRAMES = 12
    POOL_MARGIN = 3  # The pool image reaches this far above the surface (its ink line).

    def __init__(self, level=None):  # Not StageArt's: none of stage one's chunks.
        self.level = level
        self.colored = False
        self.time = 0.0
        folder = IMAGE_ROOT / 'background/tutorial'
        stage1 = IMAGE_ROOT / 'background/stage1'
        count = math.ceil(T.WIDTH / self.CHUNK_WIDTH)
        self.chunks = [pico2d.load_image(str(folder / f'terrain_{i}_gray.png')) for i in range(count)]
        self.color_chunks = [pico2d.load_image(str(folder / f'terrain_{i}.png')) for i in range(count)]
        # Stage one's trees, grass, rocks and stumps, set on this ground.
        self.props = [pico2d.load_image(str(folder / f'props_{i}_gray.png')) for i in range(count)]
        self.color_props = [pico2d.load_image(str(folder / f'props_{i}.png')) for i in range(count)]

        def pair(path, name):
            return {False: load_smooth_image(str(path / f'{name}_gray.png')),
                    True: load_smooth_image(str(path / f'{name}.png'))}

        self.leaf = pair(stage1, 'leaf_0')
        self.lamp = pair(stage1, 'lamp_upper')
        self.gate = pair(folder, 'gate')
        self.gate_glow = load_smooth_image(str(folder / 'gate_glow.png'))
        # The pool in its groove: looping while blue, still and gray without it.
        self.pool_frames = [load_smooth_image(str(folder / f'pool_{f}.png')) for f in range(self.POOL_FRAMES)]
        self.pool_gray = load_smooth_image(str(folder / 'pool_gray.png'))
        # Mossy stone pillars that rise in the light pit, their gems lit by yellow.
        self.pillars = [pair(folder, f'pillar_{i}') for i in range(len(T.LIGHT_PILLARS))]
        self.pillar_gem = load_smooth_image(str(folder / 'pillar_gem.png'))
        self.pillar_glow = load_smooth_image(str(folder / 'pillar_glow.png'))
        self.sprout = self.load_sprouts()
        # Vine pieces shared with stage one; only the stem is this stage's.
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

    @staticmethod
    def visible(left, right, camera_x):
        return right > camera_x and left < camera_x + SCREEN_WIDTH

    def place(self, image, box, camera_x, camera_y):
        left, bottom, right, top = box
        if self.visible(left, right, camera_x):
            image.draw((left + right) / 2 - camera_x, (bottom + top) / 2 - camera_y, right - left, top - bottom)

    def draw(self, camera_x, camera_y=0):
        self.draw_devices(camera_x, camera_y)
        self.draw_terrain(camera_x, camera_y)

    def draw_objects(self, camera_x, camera_y=0):
        self.draw_chunks(self.color_props if self.colored else self.props, camera_x, camera_y)

    def draw_terrain(self, camera_x, camera_y=0):
        self.draw_chunks(self.color_chunks if self.colored else self.chunks, camera_x, camera_y)

    def draw_chunks(self, chunks, camera_x, camera_y):
        camera_x, camera_y = round(camera_x), round(camera_y)
        bottom, top = max(0, camera_y), min(self.HEIGHT, camera_y + SCREEN_HEIGHT)
        if top <= bottom:
            return
        for index, image in enumerate(chunks):
            origin = index * self.CHUNK_WIDTH
            left = max(origin, camera_x)
            right = min(origin + image.w, camera_x + SCREEN_WIDTH)
            if right > left:
                image.clip_draw(left - origin, bottom, right - left, top - bottom,
                                (left + right) / 2 - camera_x, (bottom + top) / 2 - camera_y,
                                right - left, top - bottom)

    def draw_devices(self, camera_x, camera_y, include_water=True):
        level = self.level
        if include_water:
            self.draw_water(camera_x, camera_y)
        dx, dy = T.LEAF_SHIFT
        l, b, r, t = T.LEAF_ART
        self.place(self.leaf[self.colored], (l + dx, b + dy, r + dx, t + dy), camera_x, camera_y)
        self.place(self.lamp[level.lamp.active or self.colored], T.LAMP, camera_x, camera_y)
        self.draw_pillars(camera_x, camera_y)
        self.place(self.gate[self.colored], T.GATE, camera_x, camera_y)
        self.gate_glow.opacify(.75 + .2 * math.sin(self.time * 2.2))
        self.place(self.gate_glow, T.GATE, camera_x, camera_y)
        self.gate_glow.opacify(1.0)
        self.draw_sprouts(camera_x, camera_y)
        self.draw_vines(camera_x, camera_y)

    PILLAR_PAD, PILLAR_H = 10, 300  # As drawn by tools/make_tutorial_stage.py.
    GEM_Y = 17

    def draw_pillars(self, camera_x, camera_y):
        """Behind the terrain, so the pit floor hides each pillar's foot."""
        level = self.level
        pad = self.PILLAR_PAD
        for pillar, images in zip(level.pillars, self.pillars):
            top = pillar.top
            self.place(images[self.colored], (pillar.left - pad, top - self.PILLAR_H, pillar.right + pad, top + pad),
                       camera_x, camera_y)
            lit = max(0.0, min(1.0, pillar.progress * 1.5)) if level.lamp.active else pillar.progress
            if lit <= 0:
                continue
            gx, gy = (pillar.left + pillar.right) / 2, top - self.GEM_Y
            pulse = .8 + .2 * math.sin(self.time * 2.6 + pillar.left * .01)
            self.pillar_glow.opacify(lit * pulse)
            size = 170 * (.85 + .15 * pulse)
            self.place(self.pillar_glow, (gx - size / 2, gy - size / 2, gx + size / 2, gy + size / 2), camera_x, camera_y)
            self.pillar_glow.opacify(1.0)
            self.pillar_gem.opacify(lit)
            self.place(self.pillar_gem, (gx - 14, gy - 14, gx + 14, gy + 14), camera_x, camera_y)
            self.pillar_gem.opacify(1.0)

    def draw_water(self, camera_x, camera_y):
        level = self.level
        pool = level.pool
        frame = int(level.water_time / self.WATER_FRAME_TIME) % self.POOL_FRAMES
        box = (pool.left, pool.bottom, pool.right, pool.top + self.POOL_MARGIN)
        self.place(self.pool_frames[frame] if pool.has_blue else self.pool_gray, box, camera_x, camera_y)

    def draw_lift_vines(self, camera_x, camera_y):
        pass

    def color_hints(self):
        """Sources offer their color; anything else sparks while it waits for one."""
        level = self.level
        hints = []
        for source in level.color_sources:
            color = getattr(source, 'required_color', 'blue')
            if self.stored_color(source) is not None:
                hints.append((color, source.x, source.bottom, source.y, 0, 80))
        pool = level.pool
        if pool.has_blue:
            hints.append(('blue', (pool.left + pool.right) / 2, pool.top - 20, pool.top, pool.right - pool.left - 60, 110))
        lamp = level.lamp
        if not lamp.active:
            hints.append(('yellow', (lamp.left + lamp.right) / 2, lamp.bottom, (lamp.bottom + lamp.top) / 2, 20, 90))
        return hints

    @staticmethod
    def stored_color(source):
        return getattr(source, 'stored_color', 'blue' if getattr(source, 'has_blue', False) else None)
