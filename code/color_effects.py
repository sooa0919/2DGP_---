"""Visual feedback when color moves between the character and the world.

* transfer: glowing motes stream along arcs from where the color leaves to
  where it arrives, then burst there.
* burst: an expanding ring with sparkles flying out; also used alone when
  the character switches color with the 1-3 keys.
Endpoints may be callables so a burst stays on a moving character.
"""
import math
import random

from .display import load_smooth_image
from .settings import IMAGE_ROOT

COLORS = ('blue', 'green', 'yellow')


def point(target):
    return target() if callable(target) else target


class ColorEffects:
    TRAVEL = .42  # Seconds for one mote to cross from start to end.
    MOTES = 14
    STAGGER = .22  # Last mote leaves this long after the first.
    BURST_LIFE = .55

    def __init__(self):
        folder = IMAGE_ROOT / 'effects'
        self.images = {kind: {c: load_smooth_image(str(folder / f'color_{kind}_{c}.png')) for c in COLORS}
                       for kind in ('mote', 'spark', 'ring')}
        self.motes = []
        self.bursts = []
        self.pending = []  # Bursts waiting for their motes to arrive.
        self.random = random.Random()

    def transfer(self, color, start, end):
        if color not in COLORS:
            return
        for i in range(self.MOTES):
            self.motes.append({
                'color': color, 'start': start, 'end': end,
                'age': -self.STAGGER * i / (self.MOTES - 1),
                # Each mote bows out to its own side of the straight path.
                'bow': self.random.uniform(-20, 75),
                'wobble': self.random.uniform(0, math.tau),
                'size': self.random.uniform(18, 30),
            })
        self.pending.append({'color': color, 'at': end, 'delay': self.TRAVEL})

    def burst(self, color, at):
        if color not in COLORS:
            return
        sparks = []
        for i in range(10):
            angle = math.tau * i / 10 + self.random.uniform(-.25, .25)
            speed = self.random.uniform(90, 170)
            sparks.append({'angle': angle, 'speed': speed, 'distance': 0.0,
                           'spin': self.random.uniform(-4, 4), 'size': self.random.uniform(14, 22)})
        self.bursts.append({'color': color, 'at': at, 'age': 0.0, 'sparks': sparks})

    @property
    def active(self):
        return bool(self.motes or self.bursts or self.pending)

    def update(self, dt):
        dt = max(0.0, dt)
        for mote in self.motes:
            mote['age'] += dt
        self.motes = [m for m in self.motes if m['age'] < self.TRAVEL]
        for wait in self.pending:
            wait['delay'] -= dt
            if wait['delay'] <= 0:
                self.burst(wait['color'], wait['at'])
        self.pending = [w for w in self.pending if w['delay'] > 0]
        for burst in self.bursts:
            burst['age'] += dt
            for spark in burst['sparks']:
                spark['distance'] += spark['speed'] * dt
                spark['speed'] *= math.exp(-4.5 * dt)
        self.bursts = [b for b in self.bursts if b['age'] < self.BURST_LIFE]

    def mote_position(self, mote):
        t = max(0.0, mote['age']) / self.TRAVEL
        ease = t * t * (3 - 2 * t)
        (x0, y0), (x1, y1) = point(mote['start']), point(mote['end'])
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length, dx / length
        if ny < 0:  # Bow toward the sky, never into the ground.
            nx, ny = -nx, -ny
        # Quadratic arc, lifted upward a little, with a gentle shimmer.
        bow = mote['bow'] * math.sin(math.pi * ease)
        lift = 30 * math.sin(math.pi * ease)
        shimmer = 4 * math.sin(mote['wobble'] + t * 14)
        return (x0 + dx * ease + nx * (bow + shimmer), y0 + dy * ease + ny * (bow + shimmer) + lift)

    def draw(self, camera_x, camera_y=0):
        for mote in self.motes:
            if mote['age'] <= 0:
                continue
            t = mote['age'] / self.TRAVEL
            x, y = self.mote_position(mote)
            image = self.images['mote'][mote['color']]
            image.opacify(min(1.0, 4 * t) * (1 - t * t * .6))
            size = mote['size'] * (1.15 - .4 * t)
            image.draw(x - camera_x, y - camera_y, size, size)
            image.opacify(1.0)
        for burst in self.bursts:
            t = burst['age'] / self.BURST_LIFE
            x, y = point(burst['at'])
            ring = self.images['ring'][burst['color']]
            ring.opacify(.9 * (1 - t) ** 1.4)
            size = 30 + 130 * (1 - (1 - t) ** 3)
            ring.draw(x - camera_x, y - camera_y, size, size)
            ring.opacify(1.0)
            glow = self.images['mote'][burst['color']]
            glow.opacify(.8 * (1 - t) ** 2)
            glow.draw(x - camera_x, y - camera_y, 120 * (.6 + t * .6), 120 * (.6 + t * .6))
            glow.opacify(1.0)
            spark_image = self.images['spark'][burst['color']]
            spark_image.opacify(max(0.0, 1 - t ** 1.5))
            for spark in burst['sparks']:
                sx = x + math.cos(spark['angle']) * (14 + spark['distance'])
                sy = y + math.sin(spark['angle']) * (14 + spark['distance'])
                size = spark['size'] * (1 - .5 * t)
                spark_image.composite_draw(spark['spin'] * burst['age'], '', sx - camera_x,
                                           sy - camera_y, size, size)
            spark_image.opacify(1.0)
