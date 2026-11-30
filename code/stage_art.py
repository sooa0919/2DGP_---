"""Draw the supplied stage composition at its original relative coordinates."""
import pico2d
import json

from .settings import IMAGE_ROOT, SCREEN_WIDTH, SCREEN_HEIGHT
from .illustrated_level import WATERFALL_FRAMES, WATERFALL_FRAME_TIME


class StageArt:
    WIDTH, HEIGHT = 4096, 1008
    CHUNK_WIDTH = 1024

    def __init__(self, level=None):
        self.level = level
        self.colored = False
        folder = IMAGE_ROOT / 'background/stage1'
        self.chunks = [pico2d.load_image(str(folder / f'stage_{i}.png'))
                       for i in range(4)]
        self.objects = [pico2d.load_image(str(folder / f'objects_{i}.png'))
                        for i in range(4)]
        self.source_chunk = pico2d.load_image(str(folder / 'stage_3_source.png'))
        self.color_chunks = [pico2d.load_image(str(folder / f'stage_color_{i}.png')) for i in range(4)]
        self.color_objects = [pico2d.load_image(str(folder / f'objects_color_{i}.png')) for i in range(4)]
        self.empty_source_chunk = pico2d.load_image(str(folder / 'stage_color_3_empty.png'))
        self.layout = json.loads((folder / 'layout.json').read_text(encoding='utf-8'))
        self.sprites = {name + suffix: pico2d.load_image(str(folder / f'{name}{suffix}.png'))
                        for name in self.layout for suffix in ('', '_gray')}
        self.sprites['door_on'] = pico2d.load_image(str(folder / 'door_on.png'))
        self.layout['door_on'] = self.layout['door']
        # Illustrated vines (tools/make_vines.py): a stem per vine, leaf pads, bud.
        self.vine_art = json.loads((folder / 'vine_art.json').read_text(encoding='utf-8'))
        count = len(getattr(level, 'vines', []))
        self.vine_images = {suffix: {
            'stems': [pico2d.load_image(str(folder / f'vine_stem_{i}{suffix}.png')) for i in range(count)],
            'pad': pico2d.load_image(str(folder / f'vine_pad{suffix}.png')),
            'bud': pico2d.load_image(str(folder / f'vine_bud{suffix}.png')),
        } for suffix in ('', '_gray')}

    def sprite(self, name, camera_x, camera_y, gray=False, offset=0, trim_bottom=None, opacity=1.0, trim_top=None):
        left, bottom, right, top = self.layout[name]
        bottom += offset
        top += offset
        visible_bottom = max(bottom, camera_y, trim_bottom if trim_bottom is not None else bottom)
        visible_top = min(top, camera_y + SCREEN_HEIGHT, trim_top if trim_top is not None else top)
        visible_left = max(left, camera_x)
        visible_right = min(right, camera_x + SCREEN_WIDTH)
        if visible_right <= visible_left or visible_top <= visible_bottom:
            return
        image = self.sprites[name + ('_gray' if gray else '')]
        image.opacify(opacity)
        image.clip_draw(round(visible_left - left), round(visible_bottom - bottom),
                        round(visible_right - visible_left), round(visible_top - visible_bottom),
                        (visible_left + visible_right) / 2 - camera_x,
                        (visible_bottom + visible_top) / 2 - camera_y,
                        visible_right - visible_left, visible_top - visible_bottom)
        image.opacify(1.0)

    def draw(self, camera_x, camera_y=0):
        camera_x, camera_y = round(camera_x), round(camera_y)
        self.draw_objects(camera_x, camera_y)
        self.draw_devices(camera_x, camera_y)
        self.draw_terrain(camera_x, camera_y)

    def draw_objects(self, camera_x, camera_y=0):
        self.draw_chunks(self.color_objects if self.colored else self.objects, camera_x, camera_y)

    def draw_terrain(self, camera_x, camera_y=0):
        chunks = (self.color_chunks if self.colored else self.chunks).copy()
        source_active = self.level is None or any(getattr(source, 'sprite_name', None) == 'source_ceiling'
                                                 and source.active for source in self.level.color_sources)
        if not self.colored and source_active:
            chunks[3] = self.source_chunk
        elif self.colored and not source_active:
            chunks[3] = self.empty_source_chunk
        self.draw_chunks(chunks, camera_x, camera_y)

    def draw_chunks(self, chunks, camera_x, camera_y):
        # Share rounded edges between chunks to avoid seams on scroll.
        camera_x, camera_y = round(camera_x), round(camera_y)
        bottom = max(0, camera_y)
        top = min(self.HEIGHT, camera_y + SCREEN_HEIGHT)
        if top <= bottom:
            return
        for index, image in enumerate(chunks):
            origin = index * self.CHUNK_WIDTH
            left = max(origin, camera_x)
            right = min(origin + self.CHUNK_WIDTH, camera_x + SCREEN_WIDTH)
            if right > left:
                image.clip_draw(left - origin, bottom, right - left, top - bottom,
                                (left + right) / 2 - camera_x,
                                (bottom + top) / 2 - camera_y,
                                right - left, top - bottom)

    def draw_devices(self, camera_x, camera_y, include_water=True):
        level = self.level
        if level is None:
            for name in ('waterfall_0', 'pool', 'leaf_0', 'leaf_1', 'leaf_2', 'leaf_3',
                         'lamp_upper', 'door', 'lamp_door', 'ropes', 'elevator', 'lamp_elevator'):
                self.sprite(name, camera_x, camera_y)
            return
        if include_water:
            self.draw_water(camera_x, camera_y)
        for i, leaf in enumerate(level.leaves):
            self.sprite(f'leaf_{i}', camera_x, camera_y, gray=not self.colored)
        self.draw_vines(camera_x, camera_y)
        for source in level.color_sources:
            if getattr(source, 'sprite_name', None) and source.sprite_name != 'source_ceiling':
                self.sprite(source.sprite_name, camera_x, camera_y, gray=not source.active)
        for name, switch in (('lamp_upper', level.upper_lamp),
                             ('lamp_elevator', level.elevator_switch)):
            self.sprite(name, camera_x, camera_y, gray=not switch.active)
        if level.door_motion.platform(level.door) is not None:
            name = 'door_on' if level.door_switch.active else 'door'
            self.sprite(name, camera_x, camera_y, gray=not level.door_switch.active, offset=level.door_motion.offset,
                        trim_top=level.door.top)
        self.sprite('ropes', camera_x, camera_y, gray=not level.elevator_switch.active,
                    offset=level.elevator.offset)
        self.sprite('elevator', camera_x, camera_y, gray=not level.elevator_switch.active,
                    offset=level.elevator.offset)

    def draw_water(self, camera_x, camera_y):
        fall, pool = self.level.water
        # Gray water is frozen on its first frame; blue water loops seamlessly.
        frame = (int((fall.animation_time + 1e-9) / WATERFALL_FRAME_TIME) % WATERFALL_FRAMES
                 if fall.has_blue else 0)
        self.sprite(f'waterfall_{frame}', camera_x, camera_y, gray=not fall.has_blue,
                    opacity=1.0)
        self.sprite('pool', camera_x, camera_y, gray=not pool.has_blue,
                    opacity=1.0)

    @staticmethod
    def pop(t):
        """Ease-out with a small overshoot, so leaves spring open."""
        t = max(0.0, min(1.0, t))
        c = 1.6
        return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2

    def draw_vines(self, camera_x, camera_y):
        art = self.vine_art
        pad_w, pad_h = art['pad']
        bud_w, bud_h = art['bud']
        for index, vine in enumerate(self.level.vines):
            cx = (vine.left + vine.stem_right) / 2
            if cx + 80 < camera_x or cx - 80 > camera_x + SCREEN_WIDTH:
                continue
            # Green while it holds color; withering (or dormant) vines are gray.
            images = self.vine_images['' if vine.active or self.colored else '_gray']
            x = cx - camera_x
            if vine.growth <= 0:
                images['bud'].draw(x, vine.bottom - 1 + bud_h / 2 - camera_y, bud_w, bud_h)
                continue
            reach = vine.reach
            stem = images['stems'][index]
            shown = min(stem.h, round(art['below'] + reach - vine.bottom))
            stem.clip_draw(0, 0, stem.w, shown, x,
                           vine.bottom - art['below'] + shown / 2 - camera_y, stem.w, shown)
            for k, leaf in enumerate(vine.leaves()):
                scale = self.pop((reach - leaf.top + 8) / 40)
                if scale <= 0:
                    continue
                w, h = pad_w * scale, pad_h * scale
                # Scale around the joint where the leaves meet the stem.
                joint_y = leaf.top - 14
                y = joint_y + (art['pad_surface'] + 14 - pad_h / 2) * scale
                images['pad'].composite_draw(0, 'h' if k % 2 else '', x, y - camera_y, w, h)
            if vine.growth < 1:
                # The curled tip leads the growth.
                tip = images['bud']
                tip.opacify(min(1.0, (1 - vine.growth) * 4))
                tip.draw(x + 3, reach - 8 + bud_h / 2 - camera_y, bud_w, bud_h)
                tip.opacify(1.0)
