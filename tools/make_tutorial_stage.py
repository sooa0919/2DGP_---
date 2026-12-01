"""Art for the tutorial stage, in stage one's inked, cel-shaded style.

Writes image/background/tutorial/:
* terrain_<i>.png / terrain_<i>_gray.png: grassy earth along code/tutorial_stage.py's
  rounded outline (and its hanging earth), in 1024px wide chunks.
* props_<i>.png / props_<i>_gray.png: stage one's trees, grass, rocks and
  stumps, cut from its object layer and set on this ground.
* pool_<f>.png, pool_gray.png: the pool in its groove, like stage one's
  basin; looping while blue, still and gray without it.
* pillar_<i>.png / pillar_<i>_gray.png, pillar_gem.png, pillar_glow.png: the
  mossy stone pillars that rise in the light pit, and their lit gem.
* sprout_green_<f>.png: stage one's blue sprout, with a green orb.
* gate.png, gate_gray.png, gate_glow.png: the exit arch and its light.
* vine_stem.png / vine_stem_gray.png: the climbing vine at this stage's height.
* grass_tufts.json: swaying tufts along the grass.
Stage one's leaf mat and lamp sprites are reused as they are.
"""
import colorsys
import json
import math
import random
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from code import tutorial_stage as T  # noqa: E402
from tools import make_vines  # noqa: E402
from tools.color_adjust import saturate  # noqa: E402

OUT = ROOT / 'image/background/tutorial'
STAGE1 = ROOT / 'image/background/stage1'
CHUNK = 1024
SS = 2  # Supersampling for smooth ink lines.

INK = (43, 41, 34)
GRASS = (152, 172, 94)
GRASS_LIGHT = (180, 197, 113)
GRASS_SHADE = (100, 112, 62)
EARTH_TOP = (128, 110, 88)
EARTH_DEEP = (72, 61, 48)
HATCH = (60, 50, 40)


def gray(image):
    g = ImageOps.grayscale(image).convert('RGBA')
    g.putalpha(image.getchannel('A'))
    return g


def outline(mask, width):
    return ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(width * 2 + 1)), mask)


def paint(image, color, mask, alpha=255):
    layer = Image.new('RGBA', image.size, color + (0,))
    layer.putalpha(mask.point(lambda v: v * alpha // 255))
    image.alpha_composite(layer)


def save_chunks(canvas, name):
    for i in range(math.ceil(T.WIDTH / CHUNK)):
        part = canvas.crop((i * CHUNK, 0, min(T.WIDTH, (i + 1) * CHUNK), T.HEIGHT))
        part.save(OUT / f'{name}_{i}.png')
        gray(part).save(OUT / f'{name}_{i}_gray.png')


# --- Terrain ---------------------------------------------------------------

def polygon_mask(points):
    m = Image.new('L', (T.WIDTH * SS, T.HEIGHT * SS), 0)
    ImageDraw.Draw(m).polygon([(x * SS, (T.HEIGHT - y) * SS) for x, y in points], fill=255)
    return m


def depth_from_air(inside):
    """Per pixel, how far down (in rows) the nearest air above it is."""
    depth = np.zeros(inside.shape, np.float32)
    run = np.zeros(inside.shape[1], np.float32)
    for y in range(inside.shape[0]):
        run = np.where(inside[y], run + 1, 0)
        depth[y] = run
    return depth


def earth(mask, depth, rng, slant):
    """Earth inside `mask`: lighter where it meets the air, darker deep in,
    with a soft grain, hatching in clusters and a few bedded stones."""
    H, W = depth.shape
    shade = np.clip(depth / (420.0 * SS), 0, 1)[..., None] * .62
    rgb = np.array(EARTH_TOP, float) * (1 - shade) + np.array(EARTH_DEEP, float) * shade
    grain = Image.effect_noise((W // 3 + 1, H // 3 + 1), 30).resize((W, H), Image.BILINEAR)
    rgb = rgb + (np.asarray(grain, float)[..., None] - 128) * .09
    image = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    image.paste(Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), 'RGB'), (0, 0), mask)
    draw = ImageDraw.Draw(image)
    ys, xs = np.nonzero(np.asarray(mask)[::8, ::8] > 0)
    count = len(xs) // 55
    for _ in range(count):
        i = rng.randrange(len(xs))
        cx, cy = xs[i] * 8, ys[i] * 8
        if depth[cy, cx] < 26 * SS:
            continue
        for k in range(rng.randint(3, 6)):
            x0, y0 = cx + k * 5 * SS, cy + k * 1.5 * SS
            length = rng.uniform(8, 16) * SS
            draw.line([(x0, y0), (x0 + length * .8, y0 - length * .35 * slant)], fill=HATCH + (115,), width=SS)
    for _ in range(count // 20):  # Only a scattering of stones.
        i = rng.randrange(len(xs))
        sx, sy = xs[i] * 8, ys[i] * 8
        if not 34 * SS < depth[sy, sx] < 380 * SS:
            continue
        rw, rh = rng.uniform(7, 14) * SS, rng.uniform(5, 9) * SS
        draw.ellipse([sx - rw, sy - rh, sx + rw, sy + rh], fill=(146, 130, 108, 255), outline=INK + (200,), width=SS)
        draw.arc([sx - rw * .7, sy - rh * .8, sx + rw * .5, sy + rh * .2], 190, 300,
                 fill=(184, 170, 146, 255), width=SS)
    clip = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    clip.paste(image, (0, 0), mask)
    return clip


def terrain():
    rng = random.Random(7)
    ground_pts, hanging_pts = T.terrain_polygons()
    ground, hanging = polygon_mask(ground_pts), polygon_mask(hanging_pts)
    inside = np.asarray(ground) > 0
    depth = depth_from_air(inside)
    canvas = earth(ground, depth, rng, 1)

    # Grass: a band under every surface open to the sky, with a wavy lower
    # edge, lit on top and shaded beneath. Steep faces stay bare earth.
    H, W = inside.shape
    surface = np.argmax(inside, axis=0)  # First solid row from the top, per column.
    cols = np.arange(W)
    thickness = (13 + 3 * np.sin(cols / (17.0 * SS)) + 2 * np.sin(cols / (5.3 * SS) + 1)) * SS
    rise = np.maximum(np.abs(surface - np.roll(surface, 6 * SS)), np.abs(surface - np.roll(surface, -6 * SS)))
    gentle = rise < 10 * SS
    # Soften where the grass gives way to a cliff.
    gentle = np.convolve(gentle.astype(float), np.ones(5 * SS) / (5 * SS), mode='same') > .5
    cap = inside & (depth < thickness[None, :]) & gentle[None, :]
    cap_img = Image.fromarray((cap * 255).astype(np.uint8), 'L').filter(ImageFilter.MedianFilter(5))
    paint(canvas, GRASS, cap_img)
    paint(canvas, GRASS_LIGHT, ImageChops.subtract(cap_img, ImageChops.offset(cap_img, 0, 4 * SS)), 230)
    paint(canvas, GRASS_SHADE, ImageChops.subtract(cap_img, ImageChops.offset(cap_img, 0, -3 * SS)), 220)
    paint(canvas, INK, ImageChops.subtract(cap_img.filter(ImageFilter.MaxFilter(3)), cap_img), 150)
    blades = Image.new('L', (W, H), 0)
    bd = ImageDraw.Draw(blades)
    pool = T.pool_polygon()
    under_water = (pool[0][0] - 6) * SS, (pool[-1][0] + 6) * SS
    x = rng.uniform(20, 60) * SS
    while x < W - 20 * SS:
        xi = int(x)
        top = surface[xi]
        if gentle[xi] and 0 < top < H - 4 and not under_water[0] <= x <= under_water[1]:
            h_blade = rng.uniform(6, 12) * SS
            lean = rng.choice((-1, 1)) * rng.uniform(3, 6) * SS
            bd.polygon([(x - 2.2 * SS, top + SS), (x + lean * .3, top - h_blade * .6), (x + lean, top - h_blade),
                        (x + lean * .2, top - h_blade * .45), (x + 1.8 * SS, top + SS)], fill=255)
        x += rng.uniform(40, 130) * SS
    paint(canvas, GRASS, blades)
    paint(canvas, INK, outline(blades, SS))
    paint(canvas, INK, outline(ImageChops.lighter(ground, blades), round(1.3 * SS)))

    # The hanging earth: lit from below where it is seen, roots at its tip.
    h_inside = np.asarray(hanging) > 0
    from_below = depth_from_air(h_inside[::-1])[::-1]
    hang = earth(hanging, from_below * .6 + 50 * SS, rng, -1)
    draw = ImageDraw.Draw(hang)
    for _ in range(14):
        x = rng.uniform(775, 885) * SS
        rows = np.nonzero(h_inside[:, int(x)])[0]
        if not len(rows):
            continue
        y0 = rows.max()
        length = rng.uniform(12, 34) * SS
        x1 = x + rng.uniform(-6, 6) * SS
        pts = [(x, y0 - SS), ((x + x1) / 2 + 4 * SS, y0 + length / 2), (x1, y0 + length)]
        draw.line(pts, fill=(96, 82, 64, 255), width=round(2.5 * SS), joint='curve')
        draw.line(pts, fill=INK + (200,), width=1)
    paint(hang, INK, outline(hanging, round(1.3 * SS)))
    canvas.alpha_composite(hang)
    save_chunks(saturate(canvas.resize((T.WIDTH, T.HEIGHT), Image.LANCZOS)), 'terrain')


def ground_tops(rows):
    """World height of the ground's top, per 2px column."""
    return {left: top for left, bottom, right, top in rows if bottom <= 0}


def grass_tufts(rows):
    rng = random.Random(11)
    pool = T.pool_polygon()
    avoid = [(pool[0][0] - 10, pool[-1][0] + 10), (T.VINE[0] - 10, T.VINE[2] + 10), (T.GATE[0], T.GATE[2])]
    tops = ground_tops(rows)
    tufts = []
    x = rng.uniform(4, 20)
    while x < T.WIDTH - 4:
        col = int(x // 2 * 2)
        here, left, right = tops.get(col), tops.get(col - 8), tops.get(col + 8)
        gentle = None not in (here, left, right) and abs(left - right) < 8
        if gentle and not any(a <= x <= b for a, b in avoid):
            tufts.append({'x': round(x), 'y': here + 4, 'variant': rng.randrange(3),
                          'scale': round(rng.uniform(.85, 1.1), 2), 'flip': rng.random() < .5})
        x += rng.uniform(14, 48)
    (OUT / 'grass_tufts.json').write_text(json.dumps(tufts), encoding='utf-8')


# --- Stage one's objects -----------------------------------------------------

# Boxes in stage one's 4096x1008 object layer (image rows from the top).
PROP_BOXES = {
    'grass_a': (40, 824, 196, 980), 'tree_small': (100, 664, 376, 940), 'grass_b': (716, 424, 872, 580),
    'rock_a': (824, 524, 908, 572), 'tree_big': (1564, 576, 1956, 944), 'rock_b': (1728, 896, 1812, 944),
    'stump_a': (2064, 908, 2164, 940), 'tree_small_b': (2172, 660, 2448, 936),
    'stump_b': (2684, 908, 2788, 940), 'grass_c': (3056, 796, 3216, 948),
    'tree_big_b': (3428, 572, 3808, 936), 'rock_c': (3560, 888, 3644, 936), 'grass_d': (3816, 796, 3976, 948),
}
# Where they stand here (object, centre x). They keep clear of anything clicked.
PLACES = (
    ('grass_a', 34), ('tree_small', 236), ('rock_a', 262), ('stump_a', 690), ('grass_b', 990), ('tree_big', 1140),
    ('rock_b', 1300), ('stump_b', 1790), ('tree_small_b', 1930), ('grass_d', 2300),
    ('rock_c', 2560), ('grass_c', 2650), ('grass_a', 2930), ('tree_big_b', 3170),
    ('rock_a', 3600), ('grass_b', 3690), ('grass_d', 3975),
)
SINK = 7  # Roots sit a little into the grass.


def label_pieces(alpha, f=4):
    """Connected pieces of the object layer, as a label image at full size."""
    small = alpha.reshape(alpha.shape[0] // f, f, alpha.shape[1] // f, f).any(axis=(1, 3))
    labels = np.zeros(small.shape, np.int32)
    n = 0
    for y, x in zip(*np.nonzero(small)):
        if labels[y, x]:
            continue
        n += 1
        labels[y, x] = n
        queue = deque([(y, x)])
        while queue:
            cy, cx = queue.popleft()
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = cy + dy, cx + dx
                    if (0 <= ny < small.shape[0] and 0 <= nx < small.shape[1]
                            and small[ny, nx] and not labels[ny, nx]):
                        labels[ny, nx] = n
                        queue.append((ny, nx))
    return np.kron(labels, np.ones((f, f), np.int32))


def props(rows):
    layers = {}
    for kind, name in (('color', 'objects_color'), ('gray', 'objects')):
        full = Image.new('RGBA', (4096, 1008))
        for i in range(4):
            full.alpha_composite(Image.open(STAGE1 / f'{name}_{i}.png').convert('RGBA'), (i * 1024, 0))
        layers[kind] = full
    labels = label_pieces(np.asarray(layers['color'])[..., 3] > 8)
    pieces = {}
    for prop, (l, t, r, b) in PROP_BOXES.items():
        inside = labels[t:b, l:r]
        ids, counts = np.unique(inside[inside > 0], return_counts=True)
        keep = inside == ids[np.argmax(counts)]  # Only this object, not a neighbour in its box.
        for kind, full in layers.items():
            piece = np.asarray(full.crop((l, t, r, b))).copy()
            piece[..., 3] = np.where(keep, piece[..., 3], 0)
            pieces[prop, kind] = Image.fromarray(piece, 'RGBA')
    tops = ground_tops(rows)
    for kind, suffix in (('color', ''), ('gray', '_gray')):
        canvas = Image.new('RGBA', (T.WIDTH, T.HEIGHT), (0, 0, 0, 0))
        for prop, x in PLACES:
            image = pieces[prop, kind]
            ground = tops[int(x // 2 * 2)]
            canvas.alpha_composite(image, (round(x - image.width / 2), round(T.HEIGHT - ground - image.height + SINK)))
        for i in range(math.ceil(T.WIDTH / CHUNK)):
            canvas.crop((i * CHUNK, 0, min(T.WIDTH, (i + 1) * CHUNK), T.HEIGHT)).save(OUT / f'props_{i}{suffix}.png')


# --- Devices -----------------------------------------------------------------

# Stage one's water palette (tools/make_waterfall.py).
WATER_INK = (34, 46, 62)
BODY = (182, 222, 239)
MID = (134, 186, 222)
DEEP = (86, 140, 198)
LIGHT = (226, 244, 251)
POOL_FRAMES = 12
POOL_MARGIN = 3  # Room above the surface for its inked line.


def pool_frame(frame):
    """The pool filling its groove, painted like stage one's basin: pale
    water, deeper toward the floor, an inked level surface and light
    ripple lines drifting across it (loops every POOL_FRAMES)."""
    poly = T.pool_polygon()
    left, right = min(x for x, _ in poly), max(x for x, _ in poly)
    bottom, top = min(y for _, y in poly), T.POOL_LEVEL + POOL_MARGIN
    w, h = round(right - left), round(top - bottom)
    S = 3

    def px(x, y):
        return (x - left) * S, (top - y) * S
    mask = Image.new('L', (w * S, h * S), 0)
    ImageDraw.Draw(mask).polygon([px(x, y) for x, y in poly], fill=255)
    layer = Image.new('RGBA', (w * S, h * S), (0, 0, 0, 0))
    paint(layer, BODY, mask, 235)
    for depth, color in ((14, MID), (32, DEEP)):
        band = Image.new('L', mask.size, 0)
        ImageDraw.Draw(band).rectangle((0, px(0, T.POOL_LEVEL - depth)[1], mask.width, mask.height), fill=100)
        paint(layer, color, ImageChops.multiply(mask, band))
    draw = ImageDraw.Draw(layer)
    rng = random.Random(5)
    for i in range(9):
        y = T.POOL_LEVEL - rng.uniform(4, 16)
        length = rng.uniform(10, 26)
        t = (frame / POOL_FRAMES + rng.random()) % 1
        x = left + 20 + t * (right - left - 60)
        alpha = round(230 * math.sin(math.pi * t))
        line = Image.new('L', mask.size, 0)
        ImageDraw.Draw(line).line((*px(x, y), *px(x + length, y)), fill=alpha, width=2 * S)
        paint(layer, LIGHT, ImageChops.multiply(line, mask))
    # The level surface, inked, and a fine line along the bed.
    draw.line((*px(left, T.POOL_LEVEL), *px(right, T.POOL_LEVEL)), fill=WATER_INK + (220,), width=round(1.5 * S))
    bed = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(3)))
    paint(layer, WATER_INK, bed, 120)
    return layer.resize((w, h), Image.LANCZOS)


PILLAR_W, PILLAR_H, PILLAR_PAD = 96, 300, 10  # The art reaches PAD past each side and the top.
GEM_Y = 17  # The gem's centre, below the pillar's top.
STONE = (150, 152, 140)
MOSS, MOSS_LIGHT, MOSS_SHADE = (118, 150, 74), (156, 184, 96), (78, 104, 52)


def stone_pillar(seed):
    """A mossy stone pillar: a chipped capstone with a gem socket, set on
    stacked blocks, moss on top dripping down its sides. Its foot is hidden
    in the pit floor."""
    rng = random.Random(seed)
    w, h, pad = PILLAR_W, PILLAR_H, PILLAR_PAD
    W, H = (w + 2 * pad) * SS, (h + pad) * SS
    image = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(image)

    def P(x, dy):  # x from the pillar's left, dy down from its top.
        return (pad + x) * SS, (pad + dy) * SS

    def shade(c, k):
        return tuple(max(0, min(255, int(v + k))) for v in c)

    def block(pts, k):
        d.polygon([P(*q) for q in pts], fill=shade(STONE, k) + (255,), outline=INK + (255,))
        d.line([P(*pts[0]), P(*pts[1])], fill=shade(STONE, k + 45) + (255,), width=SS)

    # Shaft: courses of blocks, darker further down.
    dy = 30
    while dy < h:
        bottom = min(h + 4, dy + rng.uniform(40, 60))
        k = -12 - 30 * dy / h
        if rng.random() < .55:
            cut = rng.uniform(32, 64)
            block([(6, dy), (cut, dy), (cut, bottom), (6, bottom)], k + rng.randint(-8, 6))
            block([(cut, dy), (w - 6, dy), (w - 6, bottom), (cut, bottom)], k + rng.randint(-8, 6))
        else:
            block([(6, dy), (w - 6, dy), (w - 6, bottom), (6, bottom)], k + rng.randint(-8, 6))
        for _ in range(2):  # A crack or two.
            cx, cy = rng.uniform(16, w - 16), rng.uniform(dy + 8, bottom - 8)
            d.line([P(cx, cy), P(cx + rng.uniform(-6, 6), cy + rng.uniform(6, 12))], fill=INK + (150,), width=SS)
        dy = bottom
    # Capstone: a little wider, with chipped corners.
    cap = [(-2, 4), (4, 0), (w - 5, 0), (w + 2, 5), (w + 1, 30), (-1, 30)]
    block(cap, 4)
    d.line([P(2, 26), P(w - 2, 26)], fill=shade(STONE, -40) + (200,), width=SS)
    # The gem's socket in the middle of the capstone, with a dull gem in it.
    gx = w / 2
    d.ellipse([*P(gx - 11, GEM_Y - 10), *P(gx + 11, GEM_Y + 10)], fill=shade(STONE, -55) + (255,), outline=INK + (255,))
    d.polygon([P(gx, GEM_Y - 8), P(gx + 7, GEM_Y), P(gx, GEM_Y + 8), P(gx - 7, GEM_Y)],
              fill=(168, 160, 122, 255), outline=INK + (255,))
    # Moss: a cushion along the top, dripping down the sides.
    moss = Image.new('L', (W, H), 0)
    md = ImageDraw.Draw(moss)
    x = -4
    while x < w + 4:
        r = rng.uniform(5, 9)
        md.ellipse([*P(x - r, -r * .7), *P(x + r, r * .9)], fill=255)
        x += r * 1.1
    for side in (0, w):
        for _ in range(rng.randint(2, 4)):
            length = rng.uniform(14, 46)
            x = side + rng.uniform(-3, 8) * (1 if side == 0 else -1)
            for t in range(0, int(length), 4):
                r = 4.5 * (1 - t / length) + 1.5
                md.ellipse([*P(x - r, t - r), *P(x + r, t + r)], fill=255)
    for _ in range(3):  # A few patches on the shaft.
        cx, cy = rng.choice((rng.uniform(6, 22), rng.uniform(w - 22, w - 6))), rng.uniform(40, 120)
        r = rng.uniform(4, 7)
        md.ellipse([*P(cx - r, cy - r * .7), *P(cx + r, cy + r * .7)], fill=255)
    # Keep the gem clear of moss.
    md.ellipse([*P(gx - 13, GEM_Y - 12), *P(gx + 13, GEM_Y + 12)], fill=0)
    paint(image, MOSS, moss)
    lit_moss = ImageChops.subtract(moss, ImageChops.offset(moss, 0, 3 * SS))
    paint(image, MOSS_LIGHT, lit_moss, 230)
    paint(image, MOSS_SHADE, ImageChops.subtract(moss, ImageChops.offset(moss, 0, -3 * SS)), 200)
    paint(image, INK, outline(moss, round(1.1 * SS)), 230)
    for _ in range(26):  # Speckled texture.
        cx, cy = rng.uniform(-2, w + 2), rng.uniform(-4, 6)
        d.point(P(cx, cy), fill=MOSS_SHADE + (255,))
    return image.resize((w + 2 * pad, h + pad), Image.LANCZOS)


def pillar_gem():
    """The gem lit yellow, and the light it casts."""
    s = 28
    W = s * SS
    gem = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(gem)
    c = W / 2

    def Q(x, y):
        return c + x * SS, c + y * SS

    d.polygon([Q(0, -9), Q(8, 0), Q(0, 9), Q(-8, 0)], fill=(255, 214, 92, 255), outline=INK + (255,))
    d.polygon([Q(0, -9), Q(8, 0), Q(0, 0)], fill=(255, 240, 170, 255))
    d.polygon([Q(0, 9), Q(-8, 0), Q(0, 0)], fill=(230, 170, 50, 255))
    d.line([Q(0, -9), Q(8, 0), Q(0, 9), Q(-8, 0), Q(0, -9)], fill=INK + (255,), width=SS)
    d.ellipse([*Q(-3.5, -5.5), *Q(-1, -3)], fill=(255, 255, 240, 255))
    gem = gem.resize((s, s), Image.LANCZOS)
    g = 150
    yy, xx = np.mgrid[0:g, 0:g]
    r = np.hypot(xx - g / 2, (yy - g / 2) * 1.25) / (g / 2)
    alpha = np.clip(np.clip(1 - r, 0, 1) ** 1.6 * 230 + np.clip(1 - r * 3.2, 0, 1) ** 1.2 * 120, 0, 255)
    glow = np.zeros((g, g, 4), np.uint8)
    glow[..., :3] = (255, 222, 110)
    glow[..., 3] = alpha.astype(np.uint8)
    return gem, Image.fromarray(glow, 'RGBA')


def pillars():
    for i in range(len(T.LIGHT_PILLARS)):
        image = stone_pillar(11 + i)
        image.save(OUT / f'pillar_{i}.png')
        gray(image).save(OUT / f'pillar_{i}_gray.png')
    gem, glow = pillar_gem()
    gem.save(OUT / 'pillar_gem.png')
    glow.save(OUT / 'pillar_glow.png')
    for name in ('light_on.png', 'light_off.png'):
        (OUT / name).unlink(missing_ok=True)


def green_sprouts():
    """Stage one's blue sprout with its orb turned green."""
    for i in range(5):
        src = Image.open(STAGE1 / f'blue_sprout_{i}.png').convert('RGBA')
        a = np.asarray(src).astype(float) / 255
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        out = a.copy()
        flat = out.reshape(-1, 4)
        for idx in np.flatnonzero(((b > r + .08) & (b > g - .02)).ravel()):
            h, s, v = colorsys.rgb_to_hsv(*flat[idx, :3])
            flat[idx, :3] = colorsys.hsv_to_rgb((h - .25) % 1, min(1, s * 1.05), v)
        Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8), 'RGBA').save(OUT / f'sprout_green_{i}.png')


def gate():
    """A stone arch with ivy and a keystone gem; its light is a separate image."""
    gl, gb, gr, gt = T.GATE
    w, h = gr - gl, gt - gb
    W, H = w * SS, h * SS
    rng = random.Random(3)
    image = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(image)
    stone = (178, 170, 154)
    pillar = 30
    inner_top = h - 72

    def P(x, y):
        return x * SS, (h - y) * SS

    def block(pts, shade=0):
        c = tuple(max(0, min(255, v + shade)) for v in stone)
        d.polygon([P(*p) for p in pts], fill=c + (255,), outline=INK + (255,))
        d.line([P(*pts[0]), P(*pts[1])], fill=(222, 216, 202, 255), width=SS)

    for side in (0, w - pillar):
        y = 0
        while y < inner_top:
            top = min(inner_top, y + rng.uniform(18, 26))
            block([(side, top), (side + pillar, top), (side + pillar, y), (side, y)], rng.randint(-12, 8))
            y = top
    cx, cy = w / 2, inner_top
    r_out, r_in = w / 2, w / 2 - pillar
    n = 7
    for k in range(n):
        a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
        pts = [(cx + math.cos(a0) * r_out, cy + math.sin(a0) * r_out * 1.05),
               (cx + math.cos(a1) * r_out, cy + math.sin(a1) * r_out * 1.05),
               (cx + math.cos(a1) * r_in, cy + math.sin(a1) * r_in),
               (cx + math.cos(a0) * r_in, cy + math.sin(a0) * r_in)]
        block(pts, rng.randint(-10, 10) + (12 if k == n // 2 else 0))
    gx, gy = cx, cy + (r_out + r_in) / 2 + 2
    d.polygon([P(gx, gy + 9), P(gx + 7, gy), P(gx, gy - 9), P(gx - 7, gy)], fill=(255, 214, 92, 255),
              outline=INK + (255,))
    for k in range(9):
        lx, ly = 4 + rng.uniform(-3, 10), inner_top + 20 - k * 13
        d.ellipse([*P(lx - 6, ly + 4), *P(lx + 6, ly - 4)], fill=GRASS + (255,), outline=INK + (255,))
    image = image.resize((w, h), Image.LANCZOS)
    image.save(OUT / 'gate.png')
    gray(image).save(OUT / 'gate_gray.png')
    glow = Image.new('L', (W, H), 0)
    gd = ImageDraw.Draw(glow)
    gd.rectangle([*P(pillar, inner_top), *P(w - pillar, 0)], fill=255)
    gd.ellipse([*P(cx - r_in, cy + r_in), *P(cx + r_in, cy - r_in)], fill=255)
    glow = glow.filter(ImageFilter.GaussianBlur(8 * SS))
    light = Image.new('RGBA', (W, H), (255, 236, 180, 0))
    light.putalpha(glow.point(lambda v: v * 210 // 255))
    light.resize((w, h), Image.LANCZOS).save(OUT / 'gate_glow.png')


def vine_stem():
    left, bottom, right, top = T.VINE
    image = saturate(make_vines.make_stem(round(top - bottom), seed=21))
    image.save(OUT / 'vine_stem.png')
    gray(image).save(OUT / 'vine_stem_gray.png')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = T.terrain_rows()
    terrain()
    props(rows)
    grass_tufts(rows)
    for f in range(POOL_FRAMES):
        frame = pool_frame(f)
        frame.save(OUT / f'pool_{f}.png')
        if f == 0:
            gray(frame).save(OUT / 'pool_gray.png')  # Still, and gray, without blue.
    pillars()
    green_sprouts()
    gate()
    vine_stem()


if __name__ == '__main__':
    main()
