"""Grass tufts that sway around the character, and a landing dust puff.

Grass in the stage illustration is baked into the terrain, so small inked
tufts are placed along every grassy, walkable surface instead. Their color
is sampled from the stage grass so they read as part of it.
"""
from pathlib import Path
import json
import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
EFFECTS = ROOT / 'image/effects'
STAGE = ROOT / 'image/background/stage1'
HEIGHT = 1008
SS = 4

INK = (38, 40, 30)
GRASS = (166, 180, 104)
GRASS_LIGHT = (196, 206, 128)
GRASS_DARK = (128, 148, 78)
DUST = (234, 228, 212)
DUST_SHADE = (204, 196, 178)

TUFT_SIZE = (24, 18)
TUFT_VARIANTS = 3
SPACING = (16, 26)


def grayscale(image):
    gray = ImageOps.grayscale(image).convert('RGBA')
    gray.putalpha(image.getchannel('A'))
    return gray


def save_pair(image, name):
    image.save(EFFECTS / f'{name}.png')
    grayscale(image).save(EFFECTS / f'{name}_gray.png')


def ring(mask, width):
    return ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(width * 2 + 1)), mask)


def paint(image, color, mask, alpha=255):
    layer = Image.new('RGBA', image.size, color + (0,))
    layer.putalpha(mask.point(lambda v: v * alpha // 255))
    image.alpha_composite(layer)


def blade(base_x, lean, height, width):
    """A tapered, slightly curved blade rooted at the bottom edge."""
    w, h = TUFT_SIZE[0] * SS, TUFT_SIZE[1] * SS
    bottom = h + SS
    points_left, points_right = [], []
    for i in range(9):
        t = i / 8
        x = base_x + lean * t * t
        y = bottom - height * t
        half = width / 2 * (1 - t) ** .8
        points_left.append(((x - half) * 1, y))
        points_right.append(((x + half) * 1, y))
    return points_left + points_right[::-1]


def make_tuft(seed):
    rng = random.Random(seed)
    w, h = TUFT_SIZE[0] * SS, TUFT_SIZE[1] * SS
    image = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    count = rng.randint(4, 6)
    for i in range(count):
        mask = Image.new('L', (w, h), 0)
        u = (i + .5) / count
        base_x = w * (.3 + .4 * u) + rng.uniform(-1, 1) * SS
        lean = (u - .5) * w * rng.uniform(.6, 1.0) + rng.uniform(-2, 2) * SS
        height = h * rng.uniform(.6, .95)
        ImageDraw.Draw(mask).polygon(blade(base_x, lean, height, rng.uniform(2.6, 3.6) * SS), fill=255)
        layer = Image.new('RGBA', (w, h), (0, 0, 0, 0))
        paint(layer, rng.choice((GRASS, GRASS, GRASS_DARK)), mask)
        lit = ImageChops.subtract(mask, ImageChops.offset(mask, SS, 0))
        paint(layer, GRASS_LIGHT, lit, 200)
        paint(layer, INK, ring(mask, SS // 2), 210)
        image.alpha_composite(layer)
    return image.resize(TUFT_SIZE, Image.Resampling.LANCZOS)


def make_dust():
    size = 48 * SS
    mask = Image.new('L', (size, size), 0)
    draw = ImageDraw.Draw(mask)
    for x, y, r in ((.36, .58, .26), (.6, .5, .3), (.5, .68, .26), (.72, .66, .2)):
        draw.ellipse(((x - r) * size, (y - r) * size, (x + r) * size, (y + r) * size), fill=255)
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    paint(image, DUST, mask)
    shade = ImageChops.subtract(mask, ImageChops.offset(mask, 0, -5 * SS))
    paint(image, DUST_SHADE, shade.filter(ImageFilter.GaussianBlur(SS)), 220)
    # A broken ink contour on the upper side only, like the stage art.
    contour = ring(mask, SS // 2)
    ImageDraw.Draw(contour).rectangle((0, size * .62, size, size), fill=0)
    paint(image, INK, contour, 150)
    return image.resize((48, 48), Image.Resampling.LANCZOS)


def grassy_surfaces():
    """Walkable surface tops whose illustration is grass, as {x: [tops]}."""
    terrain = np.concatenate([np.array(Image.open(STAGE / f'stage_color_{i}.png').convert('RGBA'))
                              for i in range(4)], axis=1).astype(int)
    rows = json.loads((STAGE / 'terrain_collision.json').read_text(encoding='utf-8'))
    tops = {}
    for left, bottom, right, top in rows:
        tops.setdefault(left, []).append(top)
    result = {}
    for left, column in tops.items():
        for top in column:
            y = HEIGHT - top
            if y + 8 >= HEIGHT or y < 0:
                continue
            pixels = terrain[y + 2:y + 8, left + 1]
            # Stage grass ranges from olive to pale yellow-green: green at
            # least matches red and clearly exceeds blue.
            green = ((pixels[:, 1] >= pixels[:, 0] + 3) & (pixels[:, 1] > pixels[:, 2] + 30)
                     & (pixels[:, 3] > 200))
            if green.sum() < 3:
                continue
            # Skip steep sides; tufts belong on floors and gentle slopes.
            near = [t for x in (left - 6, left + 6) for t in tops.get(x, ()) if abs(t - top) <= 14]
            if len(near) < 2:
                continue
            result.setdefault(left, []).append(top)
    return result


def place_tufts(surfaces):
    rng = random.Random(42)
    tufts = []
    for left in sorted(surfaces):
        for top in surfaces[left]:
            # Keep a minimum gap along each surface.
            if any(abs(t['x'] - left) < SPACING[0] and abs(t['y'] - top) < 12 for t in tufts[-40:]):
                continue
            if rng.random() < .55:
                continue
            tufts.append({'x': left + 1, 'y': top, 'variant': rng.randrange(TUFT_VARIANTS),
                          'scale': round(rng.uniform(.85, 1.15), 2), 'flip': rng.random() < .5})
    return tufts


def main():
    EFFECTS.mkdir(exist_ok=True)
    for i in range(TUFT_VARIANTS):
        save_pair(make_tuft(100 + i), f'grass_tuft_{i}')
    save_pair(make_dust(), 'dust_puff')
    tufts = place_tufts(grassy_surfaces())
    (STAGE / 'grass_tufts.json').write_text(json.dumps(tufts), encoding='utf-8')
    print(len(tufts), 'grass tufts')


if __name__ == '__main__':
    main()
