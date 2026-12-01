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
    WATER_FRAME_TIME = .09

    def __init__(self, level=None):  # Not StageArt's: none of stage one's chunks.
        self.level = level
        self.colored = False
        self.time = 0.0
        folder = IMAGE_ROOT / 'background/tutorial'
        stage1 = IMAGE_ROOT / 'background/stage1'
        count = math.ceil(T.WIDTH / self.CHUNK_WIDTH)
        self.chunks = [pico2d.load_image(str(folder / f'terrain_{i}_gray.png')) for i in range(count)]
        self.color_chunks = [pico2d.load_image(str(folder / f'terrain_{i}.png')) for i in range(count)]

        def pair(path, name):
            return {False: load_smooth_image(str(path / f'{name}_gray.png')),
                    True: load_smooth_image(str(path / f'{name}.png'))}

        self.leaf = pair(stage1, 'leaf_0')
        self.lamp = pair(stage1, 'lamp_upper')
        self.gate = pair(folder, 'gate')
        self.gate_glow = load_smooth_image(str(folder / 'gate_glow.png'))
        self.ice_wall = load_smooth_image(str(folder / 'ice_wall.png'))
        self.pool_ice = load_smooth_image(str(folder / 'pool_ice.png'))
        self.wall_flow = [load_smooth_image(str(folder / f'wall_flow_{f}.png')) for f in range(6)]
        self.pool_water = [load_smooth_image(str(folder / f'pool_water_{f}.png')) for f in range(6)]
        self.light_on = load_smooth_image(str(folder / 'light_on.png'))
        self.light_off = load_smooth_image(str(folder / 'light_off.png'))
        self.sprout = {True: [load_smooth_image(str(folder / f'sprout_green_{i}.png')) for i in range(5)],
                       False: [load_smooth_image(str(stage1 / f'blue_sprout_{i}_gray.png')) for i in range(5)]}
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
        pass  # The painted forest behind is enough here.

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
        for slab in level.light_slabs:
            image = self.light_on if level.lamp.active else self.light_off
            pad = 18
            self.place(image, (slab.left - pad, slab.bottom - pad, slab.right + pad, slab.top + pad),
                       camera_x, camera_y)
        self.place(self.gate[self.colored], T.GATE, camera_x, camera_y)
        self.gate_glow.opacify(.75 + .2 * math.sin(self.time * 2.2))
        self.place(self.gate_glow, T.GATE, camera_x, camera_y)
        self.gate_glow.opacify(1.0)
        for source in level.color_sources:
            if getattr(source, 'sprite_name', None) != 'sprout':
                continue
            frames = self.sprout[source.active]
            image = frames[source.frame if source.active else 0]
            w, h = 72, 84  # As DiamondRenderer places stage one's sprout.
            center_y = source.y + 3 + 45 - h / 2
            if self.visible(source.x - w / 2, source.x + w / 2, camera_x):
                image.draw(source.x - camera_x, center_y - camera_y, w, h)
        self.draw_vines(camera_x, camera_y)

    def draw_water(self, camera_x, camera_y):
        level = self.level
        frame = int(level.water_time / self.WATER_FRAME_TIME) % 6
        wall, pool = level.ice_wall, level.pool
        box = (wall.left, wall.bottom, wall.right, wall.top)
        self.place(self.wall_flow[frame] if wall.has_blue else self.ice_wall, box, camera_x, camera_y)
        box = (pool.left, pool.bottom, pool.right, pool.top)
        self.place(self.pool_water[frame] if pool.has_blue else self.pool_ice, box, camera_x, camera_y)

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
        wall, pool = level.ice_wall, level.pool
        if not wall.has_blue:
            hints.append(('blue', (wall.left + wall.right) / 2, wall.bottom, wall.bottom + 60, 20, 100))
        if pool.has_blue:
            hints.append(('blue', (pool.left + pool.right) / 2, pool.top - 20, pool.top, pool.right - pool.left - 60, 110))
        lamp = level.lamp
        if not lamp.active:
            hints.append(('yellow', (lamp.left + lamp.right) / 2, lamp.bottom, (lamp.bottom + lamp.top) / 2, 20, 90))
        return hints

    @staticmethod
    def stored_color(source):
        return getattr(source, 'stored_color', 'blue' if getattr(source, 'has_blue', False) else None)
