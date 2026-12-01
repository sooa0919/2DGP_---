"""Illustrated climbing vines for stage one, replacing the temporary bars.

Each vine gets a full-grown stem (two strands twisting around each other,
with tendrils, thin side runners and many small leaves), drawn to its exact
height; its upper reach turns a warm, sunlit yellow. Leaf pads mark
the one-way platforms, and a curled bud is the dormant sprout and the
growing tip. Every image has a gray copy for the colorless world.
"""
from pathlib import Path
import json
import math
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
FOLDER = ROOT / 'image/background/stage1'
from tools.color_adjust import saturate  # noqa: E402
SS = 3

INK = (34, 38, 30)
LEAF = (143, 170, 90)
LEAF_LIGHT = (184, 204, 122)
LEAF_DARK = (104, 132, 66)
STEM = (122, 150, 74)
STEM_DARK = (88, 112, 54)

STEM_WIDTH = 120  # Image width around the vine's centre.
BELOW = 24  # The stem starts this far below the vine's bottom, inside the ground.
PAD = (104, 38)  # Leaf pad image size; its top edge is PAD_TOP above...
PAD_SURFACE = 10  # ...the platform surface sits this many px below the pad image top.
BUD = (34, 42)
BUD_BIG = (52, 64)  # The dormant sprout, larger so it reads as an object.

# Lift vines are brighter, so they read apart from the climbing vine and
# the stage's own foliage, even as gray (a lighter gray).
LIFT_STEM = (170, 212, 92)
LIFT_LIGHT = (222, 242, 150)
LIFT_DARK = (124, 166, 64)
LIFT_DEEP = (100, 140, 52)
LIFT_WIDTH = 90
CROWN = (120, 52)  # The cradle of leaves under the carried mat...
CROWN_JOIN = 34  # ...whose stem joint sits this many px above the image bottom.


def new(size):
    return Image.new('RGBA', (size[0] * SS, size[1] * SS), (0, 0, 0, 0))


def mask(size):
    return Image.new('L', (size[0] * SS, size[1] * SS), 0)


def paint(image, color, m, alpha=255):
    layer = Image.new('RGBA', image.size, color + (0,))
    layer.putalpha(m.point(lambda v: v * alpha // 255))
    image.alpha_composite(layer)


def ring(m, width=None):
    width = width or max(1, SS // 2)
    return ImageChops.subtract(m.filter(ImageFilter.MaxFilter(width * 2 + 1)), m)


def shifted(m, dx, dy):
    moved = Image.new('L', m.size, 0)
    moved.paste(m, (round(dx * SS), round(dy * SS)))
    return moved


def inked(image, m, base=LEAF, light=LEAF_LIGHT, dark=LEAF_DARK, depth=2.0):
    paint(image, base, m)
    paint(image, light, ImageChops.subtract(m, shifted(m, depth, depth)), 220)
    paint(image, dark, ImageChops.subtract(m, shifted(m, -depth, -depth)), 200)
    paint(image, INK, ring(m), 235)


def leaf_shape(base, tip, width, curl=0.0):
    (bx, by), (tx, ty) = base, tip
    dx, dy = tx - bx, ty - by
    length = math.hypot(dx, dy) or 1
    nx, ny = -dy / length, dx / length
    upper, lower = [], []
    for i in range(17):
        u = i / 16
        half = width * math.sin(math.pi * u) ** .8 * (1 - .25 * u)
        bow = curl * math.sin(math.pi * u)
        x, y = bx + dx * u + nx * bow, by + dy * u + ny * bow
        upper.append((x + nx * half, y + ny * half))
        lower.append((x - nx * half, y - ny * half))
    return upper + lower[::-1]


def draw_leaf(image, size, base, tip, width, curl=0.0, vein=True, palette=None):
    base_color, light, dark = palette or (LEAF, LEAF_LIGHT, LEAF_DARK)
    m = mask(size)
    ImageDraw.Draw(m).polygon([(x * SS, y * SS) for x, y in leaf_shape(base, tip, width, curl)], fill=255)
    inked(image, m, base_color, light, dark)
    if vein:
        (bx, by), (tx, ty) = base, tip
        ImageDraw.Draw(image).line([(bx * SS + (tx - bx) * SS * .1, by * SS + (ty - by) * SS * .1),
                                    (bx * SS + (tx - bx) * SS * .8, by * SS + (ty - by) * SS * .8)],
                                   fill=dark + (255,), width=SS)


def strand(points, width, size):
    m = mask(size)
    ImageDraw.Draw(m).line([(x * SS, y * SS) for x, y in points], fill=255,
                           width=round(width * SS), joint='curve')
    return m


SUN = (236, 214, 92)  # The warm light the vine's upper reach turns toward.


def sunlit(image, strength=.7, start=.12):
    """Blend the upper part toward a warm yellow, fading out lower down:
    the vine's young growth catching the light."""
    import numpy as np
    a = np.asarray(image, dtype=float).copy()
    h = a.shape[0]
    t = np.clip((1 - np.arange(h) / h - start) / (1 - start), 0, 1) ** 1.4 * strength
    t = t[:, None, None]
    rgb = a[..., :3]
    # Ink stays ink: only lighter pixels take the light.
    light = np.clip((rgb.mean(axis=2, keepdims=True) - 50) / 60, 0, 1)
    a[..., :3] = rgb * (1 - t * light) + np.array(SUN, float) * t * light
    return Image.fromarray(a.astype('uint8'), 'RGBA')


def runner(image, size, start, side, length, rng, palette=None, width=2.2):
    """A thin side runner off the stem: it arcs outward and up, ends in a
    curl and carries a few tiny leaves."""
    x0, y0 = start
    points = []
    steps = 14
    for j in range(steps + 1):
        u = j / steps
        points.append((x0 + side * length * u, y0 - length * .55 * u + length * .25 * math.sin(math.pi * u)))
    stem_color = (palette or (STEM, LEAF_LIGHT, STEM_DARK))[2]
    m = strand(points, width, size)
    # An open spiral at its tip, thinner than the runner.
    tx, ty = points[-1]
    px0, py0 = points[-2]
    heading = math.atan2(ty - py0, tx - px0)
    curl, x, y, ang = [(tx, ty)], tx, ty, heading
    for j in range(16):
        ang -= side * .32  # Turning upward and back toward the stem.
        step = 2.2 * (1 - j / 20)
        x, y = x + math.cos(ang) * step, y + math.sin(ang) * step
        curl.append((x, y))
    m = ImageChops.lighter(m, strand(curl, width * .7, size))
    paint(image, stem_color, m)
    paint(image, INK, ring(m), 200)
    for u in (.35, .7) if length > 22 else (.5,):
        px, py = points[int(u * steps)]
        lean = side if rng.random() < .6 else -side
        draw_leaf(image, size, (px, py), (px + lean * rng.uniform(7, 10), py - rng.uniform(5, 9)),
                  rng.uniform(2.4, 3.2), curl=lean, vein=False, palette=palette)


def make_stem(height, seed):
    """Full-grown stem; image bottom is BELOW px under the vine's bottom."""
    rng = random.Random(seed)
    size = (STEM_WIDTH, height + BELOW)
    image = new(size)
    cx = STEM_WIDTH / 2
    turns = height / 150
    for phase, width, base, dark in ((math.pi, 6, STEM_DARK, (66, 86, 40)), (0, 8, STEM, STEM_DARK)):
        points = []
        for i in range(0, size[1] + 1, 2):
            t = i / size[1]
            x = cx + 9 * math.sin(2 * math.pi * turns * t + phase) * (.6 + .4 * t)
            points.append((x, size[1] - i))
        m = strand(points, width, size)
        inked(image, m, base, LEAF_LIGHT, dark, depth=1.4)
    # Tendrils and small leaves between the platform heights.
    draw = ImageDraw.Draw(image)
    for k in range(int(height / 46)):
        y = size[1] - BELOW - 30 - k * 46 - rng.uniform(-6, 6)
        if y < 16:
            break
        side = 1 if k % 2 else -1
        x = cx + side * 6
        if k % 3 == 0:
            # A curling tendril.
            pts = [(x + side * (6 + 7 * math.cos(a)) , y - 10 * a / math.pi + 5 * math.sin(a))
                   for a in (j / 10 * 2.4 * math.pi for j in range(11))]
            draw.line([(px * SS, py * SS) for px, py in pts], fill=STEM_DARK + (255,),
                      width=round(1.6 * SS), joint='curve')
        else:
            draw_leaf(image, size, (x, y), (x + side * rng.uniform(15, 20), y - rng.uniform(6, 11)),
                      rng.uniform(4, 5.5), curl=side * 1.5)
    # Thin side runners winding off the stem, and more small leaves between.
    for k in range(int(height / 58)):
        y = size[1] - BELOW - 52 - k * 58 - rng.uniform(-10, 10)
        if y < 30:
            break
        side = -1 if k % 2 else 1
        runner(image, size, (cx + side * 4, y), side, rng.uniform(22, 38), rng)
    for k in range(int(height / 23)):
        y = size[1] - BELOW - 14 - k * 23 - rng.uniform(-5, 5)
        if y < 10:
            break
        side = rng.choice((-1, 1))
        x = cx + side * rng.uniform(3, 8)
        draw_leaf(image, size, (x, y), (x + side * rng.uniform(8, 12), y - rng.uniform(4, 8)),
                  rng.uniform(2.6, 3.6), curl=side, vein=False)
    image = image.resize(size, Image.Resampling.LANCZOS)
    return sunlit(image)


def make_pad():
    """Two broad leaves spreading from the stem: the climbable surface."""
    image = new(PAD)
    cx, base_y = PAD[0] / 2, PAD_SURFACE + 14
    draw_leaf(image, PAD, (cx - 3, base_y), (4, PAD_SURFACE + 2), 9, curl=-3)
    draw_leaf(image, PAD, (cx + 3, base_y), (PAD[0] - 4, PAD_SURFACE + 1), 9, curl=3)
    draw_leaf(image, PAD, (cx, base_y + 2), (cx + 12, PAD_SURFACE - 6), 5, curl=2)
    return image.resize(PAD, Image.Resampling.LANCZOS)


def make_bud(size=BUD, palette=None):
    """A small curled sprout: the dormant vine, and the tip while growing."""
    stem_color, light, dark = palette or (STEM, LEAF_LIGHT, STEM_DARK)
    leaves = (stem_color, light, dark) if palette else None
    image = new(size)
    k = size[1] / BUD[1]
    cx, bottom = size[0] / 2, size[1]
    stem = [(cx, bottom), (cx - k, bottom - 10 * k), (cx + 2 * k, bottom - 20 * k), (cx + 6 * k, bottom - 27 * k)]
    m = strand(stem, 4.5 * k, size)
    # The curled head.
    head = mask(size)
    ImageDraw.Draw(head).ellipse([(cx + k) * SS, (bottom - 36 * k) * SS, (cx + 12 * k) * SS,
                                  (bottom - 25 * k) * SS], fill=255)
    inked(image, ImageChops.lighter(m, head), stem_color, light, dark, depth=1.2 * k)
    draw = ImageDraw.Draw(image)
    draw.arc([(cx + 4 * k) * SS, (bottom - 33 * k) * SS, (cx + 9.5 * k) * SS, (bottom - 27.5 * k) * SS],
             120, 420, fill=INK + (255,), width=round(1.2 * k * SS))
    draw_leaf(image, size, (cx - k, bottom - 9 * k), (cx - 13 * k, bottom - 17 * k), 4.5 * k,
              curl=-1.5 * k, palette=leaves)
    draw_leaf(image, size, (cx + k, bottom - 14 * k), (cx + 13 * k, bottom - 20 * k), 4 * k,
              curl=1.5 * k, palette=leaves)
    return image.resize(size, Image.Resampling.LANCZOS)


LIFT_PALETTE = (LIFT_STEM, LIFT_LIGHT, LIFT_DARK)


def make_lift_stem(height, seed):
    """A thick, bright braid of three strands with small leaflets, nothing to climb."""
    rng = random.Random(seed)
    size = (LIFT_WIDTH, height + BELOW)
    image = new(size)
    cx = LIFT_WIDTH / 2
    turns = height / 110
    for phase, width, dark in ((2 * math.pi / 3, 7, LIFT_DEEP), (4 * math.pi / 3, 8, LIFT_DARK),
                               (0, 10, LIFT_DARK)):
        points = []
        for i in range(0, size[1] + 1, 2):
            t = i / size[1]
            x = cx + 7 * math.sin(2 * math.pi * turns * t + phase)
            points.append((x, size[1] - i))
        inked(image, strand(points, width, size), LIFT_STEM, LIFT_LIGHT, dark, depth=1.5)
    # Small round leaflets, well apart and too small to read as platforms.
    for k in range(int(height / 70)):
        y = size[1] - BELOW - 40 - k * 70 - rng.uniform(-8, 8)
        if y < 30:
            break
        side = 1 if k % 2 else -1
        draw_leaf(image, size, (cx + side * 7, y), (cx + side * rng.uniform(17, 21), y - rng.uniform(8, 12)),
                  rng.uniform(3.5, 4.5), curl=side * 1.2, palette=LIFT_PALETTE)
    # Short runners with tiny leaves, kept inside the narrow image.
    for k in range(int(height / 64)):
        y = size[1] - BELOW - 70 - k * 64 - rng.uniform(-8, 8)
        if y < 30:
            break
        side = 1 if k % 2 == 0 else -1
        runner(image, size, (cx + side * 6, y), side, rng.uniform(16, 24), rng, LIFT_PALETTE, width=2.4)
    image = image.resize(size, Image.Resampling.LANCZOS)
    return sunlit(image, strength=.6)


def make_crown():
    """Bright leaves cupping upward where the stem meets the carried mat."""
    image = new(CROWN)
    cx, join = CROWN[0] / 2, CROWN[1] - CROWN_JOIN
    for side in (-1, 1):
        draw_leaf(image, CROWN, (cx + side * 4, join + 6), (cx + side * 54, join - 12), 9,
                  curl=side * -3, palette=LIFT_PALETTE)
        draw_leaf(image, CROWN, (cx + side * 3, join + 4), (cx + side * 32, join - 26), 7.5,
                  curl=side * -2, palette=LIFT_PALETTE)
    m = strand([(cx, CROWN[1]), (cx, join - 4)], 11, CROWN)
    inked(image, m, LIFT_STEM, LIFT_LIGHT, LIFT_DARK, depth=1.5)
    return image.resize(CROWN, Image.Resampling.LANCZOS)


MOTE_COLORS = {'green': (200, 255, 120), 'blue': (140, 215, 255), 'yellow': (255, 236, 120)}


def make_mote(size=16, color='green'):
    """A soft spark that drifts up from anything waiting for (or offering) a color."""
    rgb = MOTE_COLORS[color]
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    c = (size - 1) / 2
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - c, y - c) / c
            a = min(1.0, 1.5 * max(0.0, 1 - d) ** 1.3)
            image.putpixel((x, y), (*rgb, round(255 * a)))
    return image


def save(image, name):
    image = saturate(image)
    image.save(FOLDER / f'{name}.png')
    gray = ImageOps.grayscale(image).convert('RGBA')
    gray.putalpha(image.getchannel('A'))
    gray.save(FOLDER / f'{name}_gray.png')


def main():
    from code.illustrated_level import IllustratedLevel
    level = IllustratedLevel()
    for old in FOLDER.glob('vine_stem_*.png'):
        old.unlink()
    for i, vine in enumerate(level.vines):
        save(make_stem(round(vine.top - vine.bottom), seed=i + 3), f'vine_stem_{i}')
    for i, vine in enumerate(level.lift_vines):
        save(make_lift_stem(round(vine.full_height - vine.bottom), seed=i + 11), f'lift_stem_{i}')
    save(make_pad(), 'vine_pad')
    save(make_bud(), 'vine_bud')
    save(make_bud(BUD_BIG), 'vine_bud_big')
    save(make_crown(), 'lift_crown')
    make_mote().save(FOLDER / 'vine_mote.png')
    for color in ('blue', 'yellow'):
        make_mote(color=color).save(FOLDER / f'vine_mote_{color}.png')
    (FOLDER / 'vine_art.json').write_text(json.dumps({
        'stem_width': STEM_WIDTH, 'below': BELOW, 'pad': PAD, 'pad_surface': PAD_SURFACE, 'bud': BUD,
        'bud_big': BUD_BIG, 'lift_width': LIFT_WIDTH, 'crown': CROWN, 'crown_join': CROWN_JOIN,
    }), encoding='utf-8')


if __name__ == '__main__':
    main()
