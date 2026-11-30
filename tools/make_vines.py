"""Illustrated climbing vines for stage one, replacing the temporary bars.

Each vine gets a full-grown stem (two strands twisting around each other,
with tendrils and small leaves), drawn to its exact height. Leaf pads mark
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


def draw_leaf(image, size, base, tip, width, curl=0.0, vein=True):
    m = mask(size)
    ImageDraw.Draw(m).polygon([(x * SS, y * SS) for x, y in leaf_shape(base, tip, width, curl)], fill=255)
    inked(image, m)
    if vein:
        (bx, by), (tx, ty) = base, tip
        ImageDraw.Draw(image).line([(bx * SS + (tx - bx) * SS * .1, by * SS + (ty - by) * SS * .1),
                                    (bx * SS + (tx - bx) * SS * .8, by * SS + (ty - by) * SS * .8)],
                                   fill=LEAF_DARK + (255,), width=SS)


def strand(points, width, size):
    m = mask(size)
    ImageDraw.Draw(m).line([(x * SS, y * SS) for x, y in points], fill=255,
                           width=round(width * SS), joint='curve')
    return m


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
    return image.resize(size, Image.Resampling.LANCZOS)


def make_pad():
    """Two broad leaves spreading from the stem: the climbable surface."""
    image = new(PAD)
    cx, base_y = PAD[0] / 2, PAD_SURFACE + 14
    draw_leaf(image, PAD, (cx - 3, base_y), (4, PAD_SURFACE + 2), 9, curl=-3)
    draw_leaf(image, PAD, (cx + 3, base_y), (PAD[0] - 4, PAD_SURFACE + 1), 9, curl=3)
    draw_leaf(image, PAD, (cx, base_y + 2), (cx + 12, PAD_SURFACE - 6), 5, curl=2)
    return image.resize(PAD, Image.Resampling.LANCZOS)


def make_bud():
    """A small curled sprout: the dormant vine, and the tip while growing."""
    image = new(BUD)
    cx, bottom = BUD[0] / 2, BUD[1]
    stem = [(cx, bottom), (cx - 1, bottom - 10), (cx + 2, bottom - 20), (cx + 6, bottom - 27)]
    m = strand(stem, 4.5, BUD)
    # The curled head.
    head = mask(BUD)
    ImageDraw.Draw(head).ellipse([(cx + 1) * SS, (bottom - 36) * SS, (cx + 12) * SS, (bottom - 25) * SS], fill=255)
    inked(image, ImageChops.lighter(m, head), STEM, LEAF_LIGHT, STEM_DARK, depth=1.2)
    draw = ImageDraw.Draw(image)
    draw.arc([(cx + 4) * SS, (bottom - 33) * SS, (cx + 9.5) * SS, (bottom - 27.5) * SS], 120, 420,
             fill=INK + (255,), width=round(1.2 * SS))
    draw_leaf(image, BUD, (cx - 1, bottom - 9), (cx - 13, bottom - 17), 4.5, curl=-1.5)
    draw_leaf(image, BUD, (cx + 1, bottom - 14), (cx + 13, bottom - 20), 4, curl=1.5)
    return image.resize(BUD, Image.Resampling.LANCZOS)


def save(image, name):
    image.save(FOLDER / f'{name}.png')
    gray = ImageOps.grayscale(image).convert('RGBA')
    gray.putalpha(image.getchannel('A'))
    gray.save(FOLDER / f'{name}_gray.png')


def main():
    from code.illustrated_level import IllustratedLevel
    level = IllustratedLevel()
    for i, vine in enumerate(level.vines):
        save(make_stem(round(vine.top - vine.bottom), seed=i + 3), f'vine_stem_{i}')
    save(make_pad(), 'vine_pad')
    save(make_bud(), 'vine_bud')
    (FOLDER / 'vine_art.json').write_text(json.dumps({
        'stem_width': STEM_WIDTH, 'below': BELOW, 'pad': PAD, 'pad_surface': PAD_SURFACE, 'bud': BUD,
    }), encoding='utf-8')


if __name__ == '__main__':
    main()
