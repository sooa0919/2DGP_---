"""Draw the supplied stage composition at its original relative coordinates."""
import math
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
        self.time = 0.0  # Set by the owner each frame; drives the dormant-sprout pulse.
        self.vine_mote = pico2d.load_image(str(folder / 'vine_mote.png'))
        self.sprout = self.load_sprouts()
        # The same spark in each color, for everything that gives or takes one.
        self.motes = {'green': self.vine_mote}
        for color in ('blue', 'yellow'):
            self.motes[color] = pico2d.load_image(str(folder / f'vine_mote_{color}.png'))
        self.vine_art = json.loads((folder / 'vine_art.json').read_text(encoding='utf-8'))
        count = len(getattr(level, 'vines', []))
        lifts = len(getattr(level, 'lift_vines', []))
        self.vine_images = {suffix: {
            'stems': [pico2d.load_image(str(folder / f'vine_stem_{i}{suffix}.png')) for i in range(count)],
            'pad': pico2d.load_image(str(folder / f'vine_pad{suffix}.png')),
            'bud': pico2d.load_image(str(folder / f'vine_bud{suffix}.png')),
            'bud_big': pico2d.load_image(str(folder / f'vine_bud_big{suffix}.png')),
            'lift_stems': [pico2d.load_image(str(folder / f'lift_stem_{i}{suffix}.png')) for i in range(lifts)],
            'crown': pico2d.load_image(str(folder / f'lift_crown{suffix}.png')),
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
        self.draw_lift_vines(camera_x, camera_y)
        for i, leaf in enumerate(level.leaves):
            self.sprite(f'leaf_{i}', camera_x, camera_y, gray=not self.colored, offset=leaf.offset)
        self.draw_vines(camera_x, camera_y)
        for source in level.color_sources:
            if getattr(source, 'sprite_name', None) not in (None, 'source_ceiling', 'sprout'):
                self.sprite(source.sprite_name, camera_x, camera_y, gray=not source.active)
        self.draw_sprouts(camera_x, camera_y)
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

    @staticmethod
    def load_sprouts():
        """Green sprout frames (tools/make_tutorial_stage.py); gray once taken."""
        from .display import load_smooth_image
        green = IMAGE_ROOT / 'background/tutorial'
        stage1 = IMAGE_ROOT / 'background/stage1'
        return {True: [load_smooth_image(str(green / f'sprout_green_{i}.png')) for i in range(5)],
                False: [load_smooth_image(str(stage1 / f'blue_sprout_{i}_gray.png')) for i in range(5)]}

    def draw_sprouts(self, camera_x, camera_y):
        """ColorSprout sources, placed like DiamondRenderer places stage one's."""
        for source in getattr(self.level, 'color_sources', []):
            if getattr(source, 'sprite_name', None) != 'sprout':
                continue
            w, h = 72, 84
            if source.x + w / 2 < camera_x or source.x - w / 2 > camera_x + SCREEN_WIDTH:
                continue
            image = self.sprout[source.active][source.frame if source.active else 0]
            image.draw(source.x - camera_x, source.y + 3 + 45 - h / 2 - camera_y, w, h)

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
                continue  # Drawn by draw_dormant_vines, above the forest shade.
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

    def draw_dormant_vines(self, camera_x, camera_y):
        """Dormant sprouts sit above the forest shade so they read as objects."""
        if self.level is None:
            return
        self.draw_color_hints(camera_x, camera_y)
        for index, vine in enumerate(getattr(self.level, 'vines', [])):
            cx = (vine.left + vine.stem_right) / 2
            if vine.growth > 0 or cx + 80 < camera_x or cx - 80 > camera_x + SCREEN_WIDTH:
                continue
            self.draw_dormant('bud_big', cx - camera_x, vine.bottom - camera_y, index)
        # Lift vines wait as the same small sprout as the climbing vine.
        for index, vine in enumerate(getattr(self.level, 'lift_vines', [])):
            cx = (vine.left + vine.right) / 2
            if vine.growth > 0 or cx + 80 < camera_x or cx - 80 > camera_x + SCREEN_WIDTH:
                continue
            self.draw_dormant('bud_big', cx - camera_x, vine.bottom - camera_y, index + 7)

    def draw_dormant(self, name, x, ground_y, seed):
        """A gray sprout over a soft green light, with rising sparks: it wants green."""
        w, h = self.vine_art['bud_big']
        gray = self.vine_images['_gray' if not self.colored else ''][name]
        # A soft light behind it (not a second copy of the sprout).
        self.draw_glow('green', x, ground_y + h * .55, seed)
        gray.draw(x, ground_y - 2 + h / 2, w, h)
        self.draw_sparks('green', x, ground_y, seed)

    def draw_glow(self, color, x, y, seed, size=70):
        pulse = .5 + .5 * math.sin(self.time * 2.6 + seed * 1.3)
        glow = size * (1 + .2 * pulse)
        mote = self.motes[color]
        mote.opacify(.18 + .17 * pulse)
        mote.draw(x, y, glow, glow)
        mote.opacify(1.0)

    def draw_sparks(self, color, x, ground_y, seed, spread=0, count=4):
        """Sparks drift up and fade, staggered."""
        mote = self.motes[color]
        for k in range(count):
            t = (self.time * .5 + k / count + seed * .17) % 1
            lane = (k - (count - 1) / 2) * (7 + spread / max(1, count - 1))
            mx = x + math.sin(t * 6.3 + k * 2.1 + seed) * 14 + lane
            mote.opacify(math.sin(math.pi * t))
            size = 12 + 6 * (1 - t)
            mote.draw(mx, ground_y + 20 + t * 80, size, size)
        mote.opacify(1.0)

    def color_hints(self):
        """(color, x, ground y, glow y, spread, glow size) for each object that can
        give or take a color, other than the vines (they show it on their sprout).

        Color sources always offer their color; everything else shows the color
        it is waiting for while it is empty.
        """
        level = self.level
        if level is None:
            return []
        hints = []
        for source in getattr(level, 'color_sources', []):
            color = getattr(source, 'required_color', 'blue')
            x, bottom = (source.left + source.right) / 2, source.bottom
            glow_y, size = (source.bottom + source.top) / 2, 80
            if getattr(source, 'sprite_name', None) == 'source_ceiling':
                x, glow_y = 3878, 443  # The luminous orb, rather than its hanging stem.
                bottom = glow_y - 40
            hints.append((color, x, bottom, glow_y, 0, size))
        for water in getattr(level, 'water', []):
            if getattr(water, 'has_blue', False):
                continue
            x = (water.left + water.right) / 2
            if getattr(water, 'is_waterfall', False):
                # The basin at the foot of the frozen fall.
                hints.append(('blue', (water.left + 463) / 2, 54, 90, 90, 120))
            else:
                hints.append(('blue', x, water.top - 20, water.top, water.right - water.left - 40, 110))
        for device in getattr(level, 'devices', []):
            if device in getattr(level, 'vines', []) or device in getattr(level, 'lift_vines', []):
                continue
            if device.active:
                continue
            x = (device.left + device.right) / 2
            hints.append((device.required_color, x, device.bottom, (device.bottom + device.top) / 2, 20, 90))
        return hints

    def draw_color_hints(self, camera_x, camera_y):
        for seed, (color, x, ground_y, glow_y, spread, size) in enumerate(self.color_hints()):
            if x + 120 + spread < camera_x or x - 120 - spread > camera_x + SCREEN_WIDTH:
                continue
            x -= camera_x
            self.draw_glow(color, x, glow_y - camera_y, seed + 3, size)
            self.draw_sparks(color, x, ground_y - camera_y, seed + 3, spread, 4 if spread < 60 else 6)

    def draw_lift_vines(self, camera_x, camera_y):
        """Bright vines under the leaf mats: a braid that carries a cradle of leaves."""
        art = self.vine_art
        crown_w, crown_h = art['crown']
        for index, vine in enumerate(getattr(self.level, 'lift_vines', [])):
            cx = (vine.left + vine.right) / 2
            if cx + 80 < camera_x or cx - 80 > camera_x + SCREEN_WIDTH:
                continue
            images = self.vine_images['' if vine.active or self.colored else '_gray']
            x = cx - camera_x
            if vine.growth <= 0:
                continue  # A sprout, drawn by draw_dormant_vines above the shade.
            reach = vine.reach
            self.draw_lift_stem(images['lift_stems'][index], x, vine, camera_y)
            # The cradle opens as the stem rises and holds the mat from below.
            scale = self.pop((reach - vine.bottom) / 60)
            if scale > 0:
                y = reach + (crown_h / 2 - art['crown_join']) * scale
                images['crown'].draw(x, y - camera_y, crown_w * scale, crown_h * scale)

    def draw_lift_stem(self, stem, x, vine, camera_y):
        below = self.vine_art['below']
        shown = min(stem.h, round(below + vine.reach - vine.bottom))
        stem.clip_draw(0, 0, stem.w, shown, x, vine.bottom - below + shown / 2 - camera_y, stem.w, shown)
