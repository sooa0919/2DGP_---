"""Grass that sways around the character and dust kicked up on landing."""
import json
import math
import random

import pico2d

from .display import load_smooth_image
from .settings import IMAGE_ROOT, SCREEN_WIDTH, SCREEN_HEIGHT


class GrassField:
    """Tufts along the grassy floors; each is a damped spring around its root."""
    STIFFNESS = 90.0
    DAMPING = 9.0
    MAX_BEND = .8  # Radians.
    REACH = 32.0  # Horizontal distance at which the character touches a tuft.
    FOOT_BAND = 16.0  # Vertical tolerance between feet and a tuft's root.
    SINK = 3  # Roots sit slightly inside the illustrated grass edge.

    def __init__(self, path=None):
        path = path or IMAGE_ROOT / 'background/stage1/grass_tufts.json'
        self.tufts = json.loads(path.read_text(encoding='utf-8'))
        for tuft in self.tufts:
            tuft['angle'] = 0.0
            tuft['speed'] = 0.0
        variants = range(max((t['variant'] for t in self.tufts), default=0) + 1)
        self.images = [load_smooth_image(str(IMAGE_ROOT / f'effects/grass_tuft_{i}.png')) for i in variants]
        self.gray_images = [load_smooth_image(str(IMAGE_ROOT / f'effects/grass_tuft_{i}_gray.png'))
                            for i in variants]
        self.time = 0.0

    def target(self, tuft, player):
        if player is None:
            return 0.0
        dx = tuft['x'] - player.x
        if abs(dx) >= self.REACH or not -4 <= player.bottom - tuft['y'] <= self.FOOT_BAND:
            return 0.0
        moving = getattr(player, 'state', '') == 'run'
        motion = getattr(player, 'facing', 0) if moving else 0
        # Blades part away from the body and are swept along its motion.
        direction = max(-1.0, min(1.0, dx / 14 + .6 * motion))
        push = 1 - abs(dx) / self.REACH
        return -direction * push * self.MAX_BEND  # Negative: bend to the right.

    def update(self, dt, player=None):
        dt = min(max(dt, 0), .05)
        self.time += dt
        for tuft in self.tufts:
            goal = self.target(tuft, player)
            if not goal and abs(tuft['angle']) < 1e-3 and abs(tuft['speed']) < 1e-3:
                tuft['angle'] = tuft['speed'] = 0.0
                continue
            accel = self.STIFFNESS * (goal - tuft['angle']) - self.DAMPING * tuft['speed']
            tuft['speed'] += accel * dt
            tuft['angle'] += tuft['speed'] * dt
            tuft['angle'] = max(-1.2, min(1.2, tuft['angle']))

    def draw(self, camera_x, camera_y=0, colored=False, near=None):
        images = self.images if colored else self.gray_images
        for tuft in self.tufts:
            if near is not None and not (abs(tuft['x'] - near[0]) < 48 and abs(tuft['y'] - near[1]) < 48):
                continue
            if not (camera_x - 40 < tuft['x'] < camera_x + SCREEN_WIDTH + 40
                    and camera_y - 40 < tuft['y'] < camera_y + SCREEN_HEIGHT + 40):
                continue
            image = images[tuft['variant']]
            w, h = image.w * tuft['scale'], image.h * tuft['scale']
            # A faint breeze keeps idle grass from looking frozen.
            angle = tuft['angle'] + .05 * math.sin(self.time * 1.7 + tuft['x'] * .05)
            base_x, base_y = tuft['x'], tuft['y'] - self.SINK
            # Rotate about the root: place the centre half a height along the blade.
            cx = base_x - math.sin(angle) * h / 2
            cy = base_y + math.cos(angle) * h / 2
            image.composite_draw(angle, 'h' if tuft['flip'] else '',
                                 cx - camera_x, cy - camera_y, w, h)


class LandingDust:
    """Soft puffs rolling out to both sides of the feet, then fading."""
    LIFETIME = .55

    def __init__(self):
        self.image = load_smooth_image(str(IMAGE_ROOT / 'effects/dust_puff.png'))
        self.gray_image = load_smooth_image(str(IMAGE_ROOT / 'effects/dust_puff_gray.png'))
        self.puffs = []
        self.random = random.Random()

    def spawn(self, x, y, strength=1.0):
        for side in (-1, 1):
            for i in range(3):
                self.puffs.append({
                    'x': x + side * (8 + i * 6), 'y': y + 1,
                    'vx': side * self.random.uniform(110, 210) * (1 - i * .15) * strength,
                    'vy': self.random.uniform(20, 55) * strength,
                    'size': self.random.uniform(16, 24) * (1 - i * .12),
                    'grow': self.random.uniform(34, 52),
                    'age': -i * .03,  # Outer puffs follow a moment later.
                    'life': self.LIFETIME * self.random.uniform(.8, 1.1),
                    'flip': self.random.random() < .5,
                })

    def update(self, dt):
        dt = max(dt, 0)
        for puff in self.puffs:
            puff['age'] += dt
            if puff['age'] <= 0:
                continue
            slow = math.exp(-4 * dt)
            puff['vx'] *= slow
            puff['vy'] *= slow
            puff['x'] += puff['vx'] * dt
            puff['y'] += puff['vy'] * dt
            puff['size'] += puff['grow'] * dt
        self.puffs = [p for p in self.puffs if p['age'] < p['life']]

    def draw(self, camera_x, camera_y=0, colored=False):
        image = self.image if colored else self.gray_image
        for puff in self.puffs:
            if puff['age'] <= 0:
                continue
            t = puff['age'] / puff['life']
            image.opacify(max(0.0, .85 * (1 - t) ** 1.5))
            size = puff['size']
            image.composite_draw(0, 'h' if puff['flip'] else '', puff['x'] - camera_x,
                                 puff['y'] + size * .3 - camera_y, size * 1.3, size)
        image.opacify(1.0)


def water_surface(pool, x, bottom, top):
    """Height of the surface of `pool` at x around a body from bottom to top,
    or None (no liquid surface there, e.g. inside a falling column)."""
    polygon = getattr(pool, 'polygon', None)
    if polygon is None:
        crossings = [pool.top] if pool.left <= x < pool.right else []
    else:
        crossings = [y1 + (y2 - y1) * (x - x1) / (x2 - x1)
                     for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1])
                     if min(x1, x2) <= x < max(x1, x2)]
    near = [y for y in crossings if bottom - 6 <= y <= top + 6]
    return max(near) if near else None


class WaterRipples:
    """Rings spreading on the surface around the character while it wades:
    a big one on entering, one per stride while moving, small ones at rest."""
    LIFETIME = .9
    MOVE_GAP = .2
    REST_GAP = .9

    def __init__(self):
        self.image = load_smooth_image(str(IMAGE_ROOT / 'ui/illustrated/ripple_neutral.png'))
        self.rings = []
        self.was_in = False
        self.wait = 0.0
        self.last_x = None

    def reset(self):
        self.rings = []
        self.was_in = False
        self.last_x = None

    def spawn(self, x, y, size):
        self.rings.append({'x': x, 'y': y, 'age': 0.0, 'size': size})

    def update(self, dt, player=None, level=None):
        dt = max(dt, 0)
        for ring in self.rings:
            ring['age'] += dt
        self.rings = [r for r in self.rings if r['age'] < self.LIFETIME]
        surface = None
        if player is not None and level is not None and getattr(player, 'in_water', False):
            for pool in getattr(level, 'water', ()):
                if pool.has_blue:
                    surface = water_surface(pool, player.x, player.bottom, player.top)
                    if surface is not None:
                        break
        if surface is None:
            self.was_in, self.last_x = False, None
            return
        moving = self.last_x is not None and abs(player.x - self.last_x) > .5
        self.last_x = player.x
        self.wait -= dt
        if not self.was_in:
            self.spawn(player.x, surface, 1.4)  # Stepping in.
            self.wait = self.MOVE_GAP
        elif self.wait <= 0:
            self.spawn(player.x, surface, 1.0 if moving else .6)
            self.wait = self.MOVE_GAP if moving else self.REST_GAP
        self.was_in = True

    def draw(self, camera_x, camera_y=0):
        image = self.image
        for ring in self.rings:
            t = ring['age'] / self.LIFETIME
            width = ring['size'] * (26 + 100 * (1 - (1 - t) ** 2))
            image.opacify(.75 * (1 - t) ** 1.4)
            # A flat ellipse: a ring seen from the side, lying on the water.
            image.draw(ring['x'] - camera_x, ring['y'] - camera_y, width, width * .22)
        image.opacify(1.0)
