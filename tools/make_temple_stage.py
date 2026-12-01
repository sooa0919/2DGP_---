"""Art for the temple (code/temple_stage.py), in the game's inked, painted style.

Writes image/background/temple/:
* terrain_<i>.png / _gray: the temple's stone, laid in courses of worn
  blocks, moss on the ledges and tendrils hanging from the ceilings,
  in 1024px wide chunks.
* backwall_<i>.png / _gray: the halls behind: darker masonry, columns and
  arches, a great medallion of the three colors behind the altar, banners,
  urns and rubble.
* sun_crystal, brazier, brazier_lit, flame, mixer, altar, seal, pedestal_<color>
  (each with a _gray copy where it has one): the devices.
* relic_beam_<color>.png: the light standing over a relic.
* pillar_<i>.png, pool_<f>.png, pool_gray.png, vine_stem.png: as in the tutorial.
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from code import temple_stage as T  # noqa: E402
from tools import make_tutorial_stage as TS  # noqa: E402
from tools import make_vines  # noqa: E402
from tools.color_adjust import saturate  # noqa: E402

OUT = ROOT / 'image/background/temple'
CHUNK = 1024
SS = 2
INK = (43, 41, 34)
STONE_TOP = (204, 190, 158)
STONE = (172, 156, 128)
STONE_DEEP = (112, 100, 84)
MORTAR = (92, 80, 64)
WALL = (128, 120, 108)
WALL_DEEP = (74, 70, 66)
MOSS, MOSS_LIGHT, MOSS_DARK = (120, 156, 76), (164, 194, 104), (78, 106, 50)
GOLD, GOLD_LIGHT, GOLD_DARK = (226, 178, 70), (255, 230, 150), (160, 112, 36)
ORB = {'blue': ((92, 186, 255), (190, 232, 255), (40, 112, 190)),
       'green': ((120, 210, 100), (205, 245, 170), (58, 140, 62)),
       'yellow': ((255, 208, 80), (255, 240, 180), (205, 140, 30))}

gray, paint, outline = TS.gray, TS.paint, TS.outline


def save_pair(image, name):
    image.save(OUT / f'{name}.png')
    gray(image).save(OUT / f'{name}_gray.png')


def save_chunks(canvas, name):
    for i in range(math.ceil(T.WIDTH / CHUNK)):
        part = canvas.crop((i * CHUNK, 0, min(T.WIDTH, (i + 1) * CHUNK), T.HEIGHT))
        save_pair(part, f'{name}_{i}')


def world_mask(polygons):
    m = Image.new('L', (T.WIDTH * SS, T.HEIGHT * SS), 0)
    d = ImageDraw.Draw(m)
    for poly in polygons:
        d.polygon([(x * SS, (T.HEIGHT - y) * SS) for x, y in poly], fill=255)
    return m


def runs(inside):
    """Per pixel, distance (in px) to air going up, down, left and right."""
    def down(a):
        out = np.zeros(a.shape, np.float32)
        run = np.zeros(a.shape[1], np.float32)
        for y in range(a.shape[0]):
            run = np.where(a[y], run + 1, 0)
            out[y] = run
        return out
    up = down(inside)  # Rows below the top surface.
    below = down(inside[::-1])[::-1]
    left = down(inside.T).T
    right = down(inside.T[::-1])[::-1].T
    return up, below, left, right


def warp(image, amp, scale, seed):
    """Nudge every pixel by a smooth random offset (up to `amp` px), so
    straight lines waver a little, like a hand-drawn line."""
    a = np.asarray(image)
    H, W = a.shape[:2]
    rng = np.random.default_rng(seed)
    gw, gh = max(2, int(W / scale) + 2), max(2, int(H / scale) + 2)

    def field():
        f = Image.fromarray(rng.uniform(-1, 1, (gh, gw)).astype(np.float32), 'F')
        return np.asarray(f.resize((W, H), Image.BICUBIC), np.float32) * amp
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32)
    sx = np.clip(np.rint(xs + field()), 0, W - 1).astype(np.int32)
    sy = np.clip(np.rint(ys + field()), 0, H - 1).astype(np.int32)
    del xs, ys
    return Image.fromarray(a[sy, sx], image.mode)


def soft_mask(mask_img, seed):
    """The solid stone's outline, wavering and with its corners worn round."""
    m = warp(mask_img, 3 * SS, 70 * SS, seed)
    return m.filter(ImageFilter.GaussianBlur(4 * SS)).point(lambda v: 255 if v > 127 else 0)


def hand_blocks(size, rng, course, short, long, base, spread, mortar):
    """Courses of stones drawn one by one: each a little rounded, a little
    uneven in size and tone, lit along its top and shaded along its foot,
    some with a few strokes of hatching or a chipped corner."""
    W, H = size
    image = Image.new('RGB', size, mortar)
    d = ImageDraw.Draw(image)
    gap = 1.6 * SS
    y = -rng.uniform(0, course) * SS
    while y < H:
        h = course * rng.uniform(.85, 1.15) * SS
        x = -rng.uniform(0, long) * SS
        while x < W:
            w = rng.uniform(short, long) * SS
            k = rng.uniform(-1, 1)
            fill = tuple(int(max(0, min(255, c + k * spread))) for c in base)
            box = [x + gap, y + gap + rng.uniform(-1, 1) * SS, x + w - gap, y + h - gap + rng.uniform(-1, 1) * SS]
            d.rounded_rectangle(box, radius=rng.uniform(3, 8) * SS, fill=fill)
            light = tuple(min(255, c + 22) for c in fill)
            dark = tuple(max(0, c - 26) for c in fill)
            d.line([(box[0] + 4 * SS, box[1] + 1.5 * SS), (box[2] - 5 * SS, box[1] + 1.5 * SS)], fill=light, width=SS)
            d.line([(box[0] + 5 * SS, box[3] - 1.5 * SS), (box[2] - 4 * SS, box[3] - 1.5 * SS)], fill=dark, width=SS)
            if rng.random() < .1:  # Now and then a few strokes of hatching.
                hx, hy = rng.uniform(box[0], box[2] - 20 * SS), rng.uniform(box[1] + 6 * SS, box[3] - 6 * SS)
                for j in range(rng.randint(2, 4)):
                    d.line([(hx + j * 4 * SS, hy + j * SS), (hx + j * 4 * SS + 9 * SS, hy + j * SS - 3 * SS)],
                           fill=dark, width=SS)
            if rng.random() < .2:  # A chipped corner.
                cx, cy = (box[0], box[1]) if rng.random() < .5 else (box[2], box[3])
                r = rng.uniform(3, 6) * SS
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=mortar)
            x += w
        y += h
    return warp(image, 2 * SS, 26 * SS, rng.randrange(1 << 30))


def wash(H, W, seed, strength):
    """Soft blotches of lighter and darker paint, like a watercolor wash."""
    rng = np.random.default_rng(seed)
    low = Image.fromarray(rng.uniform(-1, 1, (H // (90 * SS) + 3, W // (90 * SS) + 3)).astype(np.float32), 'F')
    mid = Image.fromarray(rng.uniform(-1, 1, (H // (30 * SS) + 3, W // (30 * SS) + 3)).astype(np.float32), 'F')
    f = (np.asarray(low.resize((W, H), Image.BICUBIC), np.float32) * .7
         + np.asarray(mid.resize((W, H), Image.BICUBIC), np.float32) * .3)
    return 1 + f[..., None] * strength


def wobbly_ink(image, mask_img, width, seed):
    """An ink outline whose weight and darkness come and go along it."""
    line = outline(mask_img, width)
    H, W = line.size[1], line.size[0]
    rng = np.random.default_rng(seed)
    f = Image.fromarray(rng.uniform(.55, 1, (H // (24 * SS) + 3, W // (24 * SS) + 3)).astype(np.float32), 'F')
    weight = np.asarray(f.resize((W, H), Image.BICUBIC), np.float32)
    line = Image.fromarray((np.asarray(line, np.float32) * weight).astype(np.uint8), 'L')
    paint(image, INK, line)


def blend(a, b, t):
    t = np.clip(t, 0, 1)[..., None]
    return np.array(a, np.float32) * (1 - t) + np.array(b, np.float32) * t


def stone_layer(mask_img, rng):
    """The temple's walkable stone: courses of worn blocks, lit along their
    upper edges, moss on the ledges and tendrils under the ceilings."""
    mask_img = soft_mask(mask_img, 3)
    inside = np.asarray(mask_img) > 0
    H, W = inside.shape
    up, below, left, right = runs(inside)
    edge = np.minimum(np.minimum(up, below), np.minimum(left, right))
    blocks = hand_blocks((W, H), rng, 34, 54, 150, STONE, 12, MORTAR)
    rgb = np.asarray(blocks, np.float32)
    shade = np.asarray(Image.fromarray((np.clip(edge / (220 * SS), 0, 1) ** .7 * 255).astype(np.uint8))
                       .filter(ImageFilter.GaussianBlur(12 * SS)), np.float32)[..., None] / 255
    rgb = rgb * (1 - shade * .3)
    rgb *= wash(H, W, 5, .07)
    grain = np.asarray(Image.effect_noise((W // 3 + 1, H // 3 + 1), 28).resize((W, H), Image.BILINEAR), np.float32)
    rgb += (grain[..., None] - 128) * .06
    # A worn, lit rim along the tops and a soft shadow under the ledges.
    rim = np.asarray(Image.fromarray(((up < 5 * SS) * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(1.5 * SS)), np.float32)[..., None] / 255
    rgb = rgb * (1 - rim) + np.array(STONE_TOP, np.float32) * rim
    under = np.asarray(Image.fromarray(((below < 6 * SS) * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(3 * SS)), np.float32)[..., None] / 255
    rgb *= 1 - under * .3
    out = np.zeros((H, W, 4), np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[..., 3] = inside * 255
    image = Image.fromarray(out, 'RGBA')
    d = ImageDraw.Draw(image)
    ys, xs = np.nonzero(inside[::10, ::10])
    for _ in range(len(xs) // 260):  # A few cracks.
        i = rng.randrange(len(xs))
        x, y = xs[i] * 10, ys[i] * 10
        if edge[y, x] < 14 * SS:
            continue
        pts = [(x, y)]
        for _ in range(rng.randint(2, 4)):
            x, y = x + rng.uniform(-7, 7) * SS, y + rng.uniform(3, 9) * SS
            pts.append((x, y))
        d.line(pts, fill=INK + (130,), width=SS)
    # Moss along exposed ledges, thicker in patches.
    cols = np.arange(W)
    patch = (np.sin(cols / (37.0 * SS)) + np.sin(cols / (13.0 * SS) + 2) * .6 + 1.2) / 2.8
    depth = (3 + 9 * patch) * SS
    moss = inside & (up < depth[None, :]) & (up > 0)
    moss_img = Image.fromarray((moss * 255).astype(np.uint8), 'L').filter(ImageFilter.MedianFilter(5))
    moss_img = warp(moss_img, 3 * SS, 14 * SS, 8).filter(ImageFilter.GaussianBlur(1.2 * SS)).point(
        lambda v: 255 if v > 110 else 0)
    paint(image, MOSS, moss_img, 235)
    paint(image, MOSS_LIGHT, ImageChops.subtract(moss_img, ImageChops.offset(moss_img, 0, 3 * SS)), 230)
    paint(image, MOSS_DARK, ImageChops.subtract(moss_img, ImageChops.offset(moss_img, 0, -2 * SS)), 200)
    # Tendrils hanging from undersides.
    hang = Image.new('L', (W, H), 0)
    hd = ImageDraw.Draw(hang)
    undersides = np.nonzero(inside[:-1] & ~inside[1:])
    order = list(range(len(undersides[0])))
    rng.shuffle(order)
    count = 0
    for i in order:
        y, x = undersides[0][i], undersides[1][i]
        if count > len(order) // (90 * SS) or y >= H - 10:
            break
        if rng.random() > .25:
            continue
        count += 1
        length = rng.uniform(16, 70) * SS
        sway = rng.uniform(-8, 8) * SS
        pts = [(x + sway * math.sin(t / 6 * math.pi) * t / 6, y + length * t / 6) for t in range(7)]
        hd.line(pts, fill=255, width=round(1.8 * SS), joint='curve')
        for t in (2, 4, 6):
            px, py = pts[t]
            side = 1 if t % 4 else -1
            hd.ellipse([px + side * 1 * SS - 3 * SS, py - 2 * SS, px + side * 1 * SS + 3 * SS, py + 2 * SS], fill=255)
    paint(image, MOSS_DARK, hang)
    paint(image, INK, outline(hang, SS), 170)
    wobbly_ink(image, mask_img, round(1.5 * SS), 21)
    return image


def backwall(rng):
    """The halls behind everything."""
    W, H = T.WIDTH * SS, T.HEIGHT * SS
    blocks = np.asarray(hand_blocks((W, H), rng, 58, 90, 220, WALL, 8, tuple(int(c * .7) for c in WALL)),
                        np.float32)
    yy = np.arange(H, dtype=np.float32)[:, None, None] / H
    rgb = blocks * (.62 + .38 * yy)  # Darker toward the vaults.
    rgb *= wash(H, W, 9, .09)
    grain = np.asarray(Image.effect_noise((W // 4 + 1, H // 4 + 1), 24).resize((W, H), Image.BILINEAR), np.float32)
    rgb += (grain[..., None] - 128) * .05
    out = np.zeros((H, W, 4), np.uint8)
    out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
    out[..., 3] = 255
    image = Image.fromarray(out, 'RGBA')
    d = ImageDraw.Draw(image)

    def P(x, y):
        return x * SS, (T.HEIGHT - y) * SS

    floor = T.FLOOR
    # Arches between columns, then columns over them.
    columns = list(range(170, T.WIDTH, 340))
    for a, b in zip(columns, columns[1:]):
        cx = (a + b) / 2
        top = 760 if 1250 < cx < 2150 else 640
        r = (b - a) / 2 - 40
        arch = Image.new('L', image.size, 0)
        ad = ImageDraw.Draw(arch)
        ad.rectangle([*P(cx - r, top), *P(cx + r, floor)], fill=255)
        ad.ellipse([*P(cx - r, top + r), *P(cx + r, top - r)], fill=255)
        paint(image, (52, 50, 50), arch, 120)
        paint(image, INK, outline(arch, SS), 140)
        for k in range(9):  # Voussoirs round the arch.
            ang = math.pi * k / 8
            x0, y0 = cx + math.cos(ang) * r, top + math.sin(ang) * r
            x1, y1 = cx + math.cos(ang) * (r + 22), top + math.sin(ang) * (r + 22)
            d.line([P(x0, y0), P(x1, y1)], fill=INK + (120,), width=SS)
        d.arc([*P(cx - r - 22, top + r + 22), *P(cx + r + 22, top - r - 22)], 180, 360, fill=INK + (130,), width=SS)
    for x in columns:
        column(image, d, P, x, floor)
    # The great medallion of the three colors behind the altar.
    mx, my, mr = 1700, 640, 170
    disk = Image.new('L', image.size, 0)
    ImageDraw.Draw(disk).ellipse([*P(mx - mr, my + mr), *P(mx + mr, my - mr)], fill=255)
    paint(image, (170, 160, 140), disk)
    for r, w in ((mr - 10, 3), (mr - 34, 2), (60, 2)):
        d.ellipse([*P(mx - r, my + r), *P(mx + r, my - r)], outline=INK + (200,), width=w * SS)
    for k in range(24):
        ang = 2 * math.pi * k / 24
        d.line([P(mx + math.cos(ang) * (mr - 34), my + math.sin(ang) * (mr - 34)),
                P(mx + math.cos(ang) * (mr - 10), my + math.sin(ang) * (mr - 10))], fill=INK + (150,), width=SS)
    for k, color in enumerate(('green', 'yellow', 'blue')):
        ang = math.pi / 2 + 2 * math.pi * k / 3
        cx, cy = mx + math.cos(ang) * 98, my + math.sin(ang) * 98
        base, light, dark = ORB[color]
        gem = Image.new('L', image.size, 0)
        ImageDraw.Draw(gem).ellipse([*P(cx - 30, cy + 30), *P(cx + 30, cy - 30)], fill=255)
        paint(image, dark, gem)
        inner = Image.new('L', image.size, 0)
        ImageDraw.Draw(inner).ellipse([*P(cx - 24, cy + 26), *P(cx + 22, cy - 18)], fill=255)
        paint(image, base, inner)
        d.ellipse([*P(cx - 14, cy + 20), *P(cx - 4, cy + 12)], fill=light + (255,))
        paint(image, INK, outline(gem, SS))
        emblem(d, color, cx, cy, 15, P, INK + (170,))
    sun = Image.new('L', image.size, 0)
    ImageDraw.Draw(sun).ellipse([*P(mx - 40, my + 40), *P(mx + 40, my - 40)], fill=255)
    paint(image, (200, 190, 168), sun)
    paint(image, INK, outline(sun, SS))
    # Banners hanging from some capitals.
    for x, color in ((510, (150, 60, 50)), (850, (60, 90, 150)), (1530, (150, 60, 50)), (1870, (60, 90, 150)),
                     (2550, (90, 130, 70)), (3230, (150, 60, 50)), (4250, (90, 130, 70)), (4930, (60, 90, 150))):
        top = 760 if 1250 < x < 2150 else 640
        banner = Image.new('L', image.size, 0)
        length = rng.uniform(170, 240)
        pts = [P(x - 26, top), P(x + 26, top), P(x + 26, top - length), P(x + 8, top - length + 22),
               P(x - 4, top - length + 8), P(x - 26, top - length - 6)]
        ImageDraw.Draw(banner).polygon(pts, fill=255)
        paint(image, color, banner)
        paint(image, tuple(min(255, c + 50) for c in color), ImageChops.subtract(banner, ImageChops.offset(banner, 4 * SS, 0)), 180)
        d.rectangle([*P(x - 22, top - 20), *P(x + 22, top - 26)], fill=GOLD + (255,))
        emblem(d, ('blue', 'green', 'yellow')[int(x) % 3], x, top - 70, 12, P, GOLD + (255,))
        paint(image, INK, outline(banner, SS))
    props(image, d, P, rng)
    return image.resize((T.WIDTH, T.HEIGHT), Image.LANCZOS)


def poly(image, pts, fill, light=None, dark=None, ink=200):
    """A filled shape in world points, lit on its upper left, shaded on its lower right."""
    m = Image.new('L', image.size, 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    paint(image, fill, m)
    if light:
        paint(image, light, ImageChops.subtract(m, ImageChops.offset(m, 3 * SS, 3 * SS)), 170)
    if dark:
        paint(image, dark, ImageChops.subtract(m, ImageChops.offset(m, -3 * SS, -3 * SS)), 150)
    if ink:
        paint(image, INK, outline(m, SS), ink)
    return m


def oval(image, P, cx, cy, rx, ry, fill, light=None, dark=None, ink=200):
    pts = [P(cx + math.cos(a) * rx, cy + math.sin(a) * ry) for a in (i / 24 * 2 * math.pi for i in range(24))]
    return poly(image, pts, fill, light, dark, ink)


def column(image, d, P, x, floor):
    """A fluted column, straight and true, rounded by its shading, on a
    stepped base and under a capital at each vault height."""
    half = 30
    shaft = (150, 142, 128)
    for k in range(12):  # Cylinder shading: light on the left, falling off to the right.
        u = k / 11
        t = .5 + .5 * math.cos(math.pi * (u - .3) * 1.1)
        color = tuple(int(c * (.78 + .32 * t)) for c in shaft)
        x0 = x - half + 2 * half * k / 12
        d.rectangle([*P(x0, 1150), *P(x0 + 2 * half / 12 + .5, floor + 34)], fill=color + (255,))
    for k in (-20, -10, 0, 10, 20):  # Fluting.
        d.line([P(x + k, 1140), P(x + k, floor + 38)], fill=(112, 104, 92, 200), width=SS)
        d.line([P(x + k + 2, 1140), P(x + k + 2, floor + 38)], fill=(190, 182, 166, 120), width=SS)
    d.line([P(x - half, 1150), P(x - half, floor + 34)], fill=INK + (210,), width=SS)
    d.line([P(x + half, 1150), P(x + half, floor + 34)], fill=INK + (210,), width=SS)
    # Stepped base.
    for w, y0, y1 in ((46, floor, floor + 14), (40, floor + 14, floor + 24), (34, floor + 24, floor + 34)):
        d.rectangle([*P(x - w, y1), *P(x + w, y0)], fill=(162, 154, 138, 255), outline=INK + (210,), width=SS)
        d.line([P(x - w + 2, y1 - 2), P(x + w - 2, y1 - 2)], fill=(196, 188, 170, 255), width=SS)
    # A capital at each height a vault can spring from.
    for top in (640, 760, 900, 1120):
        d.rectangle([*P(x - 46, top + 20), *P(x + 46, top + 10)], fill=(168, 160, 144, 255), outline=INK + (210,), width=SS)
        d.polygon([P(x - 40, top + 10), P(x + 40, top + 10), P(x + half, top), P(x - half, top)],
                  fill=(156, 148, 132, 255), outline=INK + (210,))
        d.line([P(x - 44, top + 18), P(x + 44, top + 18)], fill=(200, 192, 174, 255), width=SS)
        for side in (-1, 1):  # Little scrolls at the corners.
            d.arc([*P(x + side * 40 - 6, top + 10), *P(x + side * 40 + 6, top - 2)], 0, 360, fill=INK + (190,),
                  width=SS)


def urn(image, d, P, x, base, h, body, band):
    oval(image, P, x, base + 2, 26, 5, (60, 54, 48), ink=0)  # Its shadow.
    light = tuple(min(255, c + 40) for c in body)
    dark = tuple(max(0, c - 40) for c in body)
    oval(image, P, x, base + h * .42, h * .4, h * .42, body, light, dark)
    poly(image, [P(x - h * .14, base + h * .78), P(x + h * .14, base + h * .78), P(x + h * .11, base + h * .95),
                 P(x - h * .11, base + h * .95)], body, light, dark)
    poly(image, [P(x - h * .2, base + h * .95), P(x + h * .2, base + h * .95), P(x + h * .2, base + h),
                 P(x - h * .2, base + h)], dark, ink=200)
    poly(image, [P(x - h * .18, base), P(x + h * .18, base), P(x + h * .14, base + h * .08),
                 P(x - h * .14, base + h * .08)], dark)
    for side in (-1, 1):  # Handles.
        d.arc([*P(x + side * h * .3 - 7, base + h * .86), *P(x + side * h * .3 + 7, base + h * .6)],
              90 if side > 0 else 270, 270 if side > 0 else 450, fill=INK + (220,), width=2 * SS)
    y = base + h * .45  # A painted band: a zigzag between two lines, and dots.
    w = h * .38
    d.line([P(x - w, y + 6), P(x + w, y + 6)], fill=band + (255,), width=SS)
    d.line([P(x - w, y - 6), P(x + w, y - 6)], fill=band + (255,), width=SS)
    pts = [P(x - w + 4 + k * 6, y + (4 if k % 2 else -4)) for k in range(int((2 * w - 8) / 6) + 1)]
    d.line(pts, fill=band + (255,), width=SS)
    for k in range(-2, 3):
        d.ellipse([*P(x + k * 8 - 1.5, y - 12), *P(x + k * 8 + 1.5, y - 15)], fill=band + (255,))
    d.arc([*P(x - h * .3, base + h * .78), *P(x - h * .05, base + h * .2)], 120, 200, fill=(255, 255, 240, 140), width=2 * SS)


def statue(image, d, P, x, base):
    """A robed guardian holding an orb to its chest, on a plinth."""
    stone, light, dark = (176, 168, 150), (206, 198, 180), (128, 120, 106)
    poly(image, [P(x - 34, base), P(x + 34, base), P(x + 34, base + 26), P(x - 34, base + 26)], stone, light, dark)
    d.line([P(x - 30, base + 20), P(x + 30, base + 20)], fill=GOLD + (255,), width=SS)
    poly(image, [P(x - 26, base + 26), P(x + 26, base + 26), P(x + 16, base + 120), P(x - 16, base + 120)], stone, light, dark)
    for k in (-14, -5, 5, 14):  # Folds of the robe.
        d.line([P(x + k, base + 30), P(x + k * .6, base + 110)], fill=dark + (255,), width=SS)
    poly(image, [P(x - 18, base + 120), P(x + 18, base + 120), P(x + 12, base + 138), P(x - 12, base + 138)], stone, light, dark)
    oval(image, P, x, base + 150, 13, 15, stone, light, dark)  # Hooded head.
    poly(image, [P(x - 15, base + 146), P(x, base + 170), P(x + 15, base + 146), P(x + 12, base + 160),
                 P(x - 12, base + 160)], dark, ink=180)
    oval(image, P, x, base + 92, 11, 11, (196, 188, 172), (230, 224, 208), dark)  # The orb.
    for side in (-1, 1):  # Hands round it.
        oval(image, P, x + side * 12, base + 88, 6, 5, stone, light, dark)


def lantern(image, d, P, x, ceiling, bottom):
    for y in range(int(bottom + 46), int(ceiling), 10):  # The chain.
        d.ellipse([*P(x - 3, y + 6), *P(x + 3, y)], outline=INK + (200,), width=SS)
    glow = Image.new('L', image.size, 0)
    ImageDraw.Draw(glow).ellipse([*P(x - 50, bottom + 70), *P(x + 50, bottom - 30)], fill=255)
    paint(image, (255, 220, 140), glow.filter(ImageFilter.GaussianBlur(18 * SS)), 110)
    poly(image, [P(x - 14, bottom + 8), P(x + 14, bottom + 8), P(x + 18, bottom + 34), P(x - 18, bottom + 34)],
         (255, 236, 170), (255, 250, 220), None)
    for k in (-8, 0, 8):  # Cage bars.
        d.line([P(x + k * .9, bottom + 8), P(x + k * 1.15, bottom + 34)], fill=GOLD_DARK + (255,), width=SS)
    poly(image, [P(x - 20, bottom + 34), P(x + 20, bottom + 34), P(x + 8, bottom + 46), P(x - 8, bottom + 46)], GOLD, GOLD_LIGHT, GOLD_DARK)
    poly(image, [P(x - 16, bottom), P(x + 16, bottom), P(x + 12, bottom + 8), P(x - 12, bottom + 8)], GOLD, GOLD_LIGHT, GOLD_DARK)
    poly(image, [P(x - 4, bottom - 10), P(x + 4, bottom - 10), P(x, bottom)], GOLD_DARK)


def tablet(image, d, P, x, base, color):
    """A carved stone tablet: lines of writing under a relic's sign."""
    stone, light, dark = (168, 160, 140), (200, 192, 172), (124, 116, 100)
    pts = [P(x - 30, base), P(x + 30, base), P(x + 30, base + 70)]
    pts += [P(x + math.cos(a) * 30, base + 70 + math.sin(a) * 20) for a in (k / 10 * math.pi for k in range(11))]
    pts += [P(x - 30, base + 70)]
    poly(image, pts, stone, light, dark)
    emblem(d, color, x, base + 74, 10, P, dark + (255,))
    for k in range(4):
        y = base + 54 - k * 11
        d.line([P(x - 20, y), P(x - 20 + (36 if k % 2 else 28), y)], fill=dark + (255,), width=SS)
        for j in range(3):
            d.line([P(x - 18 + j * 12, y + 3), P(x - 14 + j * 12, y + 3)], fill=dark + (200,), width=SS)


def rubble(image, d, P, x, base, rng):
    """A fallen column drum on its side, and stones round it."""
    stone, light, dark = (160, 152, 136), (196, 188, 170), (118, 110, 96)
    m = Image.new('L', image.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([*P(x - 38, base + 34), *P(x + 30, base)], radius=6 * SS, fill=255)
    paint(image, stone, m)
    paint(image, light, ImageChops.subtract(m, ImageChops.offset(m, 0, 3 * SS)), 170)
    paint(image, INK, outline(m, SS), 200)
    oval(image, P, x + 30, base + 17, 10, 17, light, ink=200)
    for k in (8, 17, 26):
        d.line([P(x - 34, base + k), P(x + 26, base + k)], fill=dark + (255,), width=SS)
    for _ in range(5):
        rx, rr = x + rng.uniform(-60, 50), rng.uniform(5, 10)
        oval(image, P, rx, base + rr * .7, rr, rr * .7, stone, light, dark)


def plant(image, d, P, x, base, rng):
    """A clay pot spilling over with broad leaves."""
    for _ in range(9):
        ang = rng.uniform(.35, math.pi - .35)
        length = rng.uniform(30, 52)
        tip = (x + math.cos(ang) * length, base + 34 + math.sin(ang) * length)
        root = (x + math.cos(ang) * 6, base + 36)
        normal = (-(tip[1] - root[1]), tip[0] - root[0])
        n = math.hypot(*normal) or 1
        w = rng.uniform(7, 10)
        mid = ((tip[0] + root[0]) / 2, (tip[1] + root[1]) / 2)
        pts = [P(*root), P(mid[0] + normal[0] / n * w, mid[1] + normal[1] / n * w), P(*tip),
               P(mid[0] - normal[0] / n * w, mid[1] - normal[1] / n * w)]
        poly(image, pts, MOSS, MOSS_LIGHT, MOSS_DARK, 210)
        d.line([P(*root), P(*tip)], fill=MOSS_DARK + (255,), width=SS)
    poly(image, [P(x - 20, base + 38), P(x + 20, base + 38), P(x + 14, base), P(x - 14, base)],
         (176, 112, 74), (206, 146, 102), (130, 80, 52))
    poly(image, [P(x - 23, base + 38), P(x + 23, base + 38), P(x + 23, base + 44), P(x - 23, base + 44)],
         (190, 124, 84), (220, 160, 116))


def candles(image, d, P, x, base):
    for k, (dx, h) in enumerate(((-12, 30), (0, 44), (12, 22))):
        cx = x + dx
        glow = Image.new('L', image.size, 0)
        ImageDraw.Draw(glow).ellipse([*P(cx - 16, base + h + 26), *P(cx + 16, base + h - 6)], fill=255)
        paint(image, (255, 220, 140), glow.filter(ImageFilter.GaussianBlur(6 * SS)), 150)
        poly(image, [P(cx - 5, base), P(cx + 5, base), P(cx + 5, base + h), P(cx - 5, base + h)],
             (240, 232, 210), (255, 252, 240), (200, 190, 168))
        d.line([P(cx + 3, base + h), P(cx + 3, base + h - 8)], fill=(250, 246, 232, 255), width=2 * SS)  # A drip.
        poly(image, [P(cx - 3, base + h + 2), P(cx + 3, base + h + 2), P(cx, base + h + 13)], (255, 204, 90), (255, 244, 200), ink=150)
    oval(image, P, x, base + 1, 24, 4, GOLD, GOLD_LIGHT, GOLD_DARK)


def niche(image, d, P, x, y):
    """An arched recess in the wall with a small vase in it."""
    pts = [P(x - 26, y), P(x + 26, y), P(x + 26, y + 50)]
    pts += [P(x + math.cos(a) * 26, y + 50 + math.sin(a) * 26) for a in (k / 10 * math.pi for k in range(11))]
    pts += [P(x - 26, y + 50)]
    poly(image, pts, (58, 54, 52), None, None, 200)
    d.line([P(x - 30, y - 2), P(x + 30, y - 2)], fill=(170, 160, 142, 255), width=3 * SS)
    urn(image, d, P, x, y, 40, (120, 140, 160), (230, 224, 200))


def chest(image, d, P, x, base):
    wood, light, dark = (140, 92, 56), (174, 122, 78), (100, 62, 36)
    poly(image, [P(x - 34, base), P(x + 34, base), P(x + 34, base + 34), P(x - 34, base + 34)], wood, light, dark)
    pts = [P(x - 34, base + 34)] + [P(x + math.cos(a) * 34, base + 34 + math.sin(a) * 14)
                                    for a in (k / 10 * math.pi for k in range(10, -1, -1))] + [P(x + 34, base + 34)]
    poly(image, pts, wood, light, dark)
    for k in (-22, 22):
        d.rectangle([*P(x + k - 4, base + 47), *P(x + k + 4, base)], fill=GOLD + (255,), outline=INK + (200,))
    d.rectangle([*P(x - 6, base + 38), *P(x + 6, base + 26)], fill=GOLD_LIGHT + (255,), outline=INK + (220,))


def cobweb(d, P, x, y, sx, sy):
    """Strands from a corner (sx, sy say which way the room opens)."""
    for k in range(5):
        a = k / 4 * math.pi / 2
        d.line([P(x, y), P(x + sx * math.cos(a) * 60, y + sy * math.sin(a) * 60)], fill=(220, 220, 214, 110), width=SS)
    for r in (18, 34, 50):
        pts = [P(x + sx * math.cos(k / 4 * math.pi / 2) * r, y + sy * math.sin(k / 4 * math.pi / 2) * r) for k in range(5)]
        d.line(pts, fill=(220, 220, 214, 100), width=SS)


def props(image, d, P, rng):
    """The temple's furnishings: urns, guardians, lanterns, tablets, plants,
    candles, a chest, rubble, niches and cobwebs, clear of the devices."""
    floor, gallery, ledge = T.FLOOR, T.WEST_GALLERY[3], T.FAR_LEDGE[1]
    warm, cool, sage = (176, 116, 80), (110, 136, 166), (132, 150, 110)
    for x, y in ((940, 300), (1320, 620), (2350, 300)):
        niche(image, d, P, x, y)
    for x, ceiling, bottom in ((700, 900, 760), (1360, 1120, 880), (2060, 1120, 880), (2900, 860, 720)):
        lantern(image, d, P, x, ceiling, bottom)
    statue(image, d, P, 72, floor)
    statue(image, d, P, 1958, floor)
    urn(image, d, P, 250, floor, 62, warm, (240, 220, 180))
    plant(image, d, P, 560, floor, rng)
    urn(image, d, P, 650, floor, 74, cool, (236, 226, 196))
    rubble(image, d, P, 990, floor, rng)
    tablet(image, d, P, 1090, floor, 'green')
    candles(image, d, P, 1478, floor)
    candles(image, d, P, 1916, floor)
    urn(image, d, P, 2140, floor, 50, sage, (236, 226, 196))
    urn(image, d, P, 2565, floor, 44, warm, (240, 220, 180))
    # The west gallery.
    plant(image, d, P, 140, gallery, rng)
    tablet(image, d, P, 520, gallery, 'green')
    urn(image, d, P, 700, gallery, 58, cool, (236, 226, 196))
    rubble(image, d, P, 900, gallery, rng)
    candles(image, d, P, 1040, gallery)
    # The east gallery and the sanctum behind the seal.
    urn(image, d, P, 2600, gallery, 52, sage, (236, 226, 196))
    plant(image, d, P, 2850, gallery, rng)
    tablet(image, d, P, 3000, gallery, 'yellow')
    candles(image, d, P, 3100, gallery)
    chest(image, d, P, 3320, gallery)
    # The far ledge in the crypt.
    rubble(image, d, P, 2990, ledge, rng)
    tablet(image, d, P, 3080, ledge, 'blue')
    plant(image, d, P, 3330, ledge, rng)
    # The garden wing: lush, with plants everywhere, lanterns and a guardian at the terrace.
    ground, terrace = T.GROUND, T.TERRACE[3]
    for x in (3930, 4120, 4470, 4700, 4820, 5080):
        plant(image, d, P, x, ground, rng)
    urn(image, d, P, 4460, ground, 56, sage, (236, 226, 196))
    statue(image, d, P, 5120, ground)
    for x in (4720, 5080):
        plant(image, d, P, x, terrace, rng)
    urn(image, d, P, 4800, terrace, 60, cool, (236, 226, 196))
    candles(image, d, P, 5030, terrace)
    tablet(image, d, P, 5130, terrace, 'blue')
    for x in (3700, 4200, 4900):
        lantern(image, d, P, x, 1000, 830)
    niche(image, d, P, 4300, 420)
    for x, y, sx, sy in ((30, 900, 1, -1), (1250, 1120, -1, -1), (1250, 1120, 1, -1), (2150, 860, 1, -1),
                         (3370, 860, -1, -1), (30, 520, 1, -1), (3370, 520, -1, -1), (T.WIDTH - 30, 1000, -1, -1),
                         (3440, 1000, 1, -1)):
        cobweb(d, P, x, y, sx, sy)
    # Ivy climbing the garden's walls and columns.
    for x in (3740, 4080, 4420, 4760, 5100):
        draw_ivy(image, d, P, x, ground, rng)


def draw_ivy(image, d, P, x, base, rng):
    y = base
    pts = []
    while y < base + rng.uniform(300, 520):
        pts.append(P(x + 10 * math.sin(y / 40), y))
        y += 8
    d.line(pts, fill=MOSS_DARK + (255,), width=2 * SS)
    for k in range(0, len(pts), 3):
        px, py = pts[k]
        side = 1 if k % 2 else -1
        leaf = [(px, py), (px + side * 14 * SS, py - 6 * SS), (px + side * 6 * SS, py + 6 * SS)]
        m = Image.new('L', image.size, 0)
        ImageDraw.Draw(m).polygon(leaf, fill=255)
        paint(image, MOSS, m)
        paint(image, INK, outline(m, max(1, SS // 2)), 160)


def emblem(d, color, cx, cy, r, P, fill):
    """A relic's sign: a droplet for blue, a sprout for green, a sun for yellow."""
    w = max(1, round(SS * r / 9))
    if color == 'blue':
        # A round body below, drawn up to a point.
        body = [P(cx + math.cos(a) * r * .6, cy - r * .3 + math.sin(a) * r * .6)
                for a in (math.radians(d0) for d0 in range(30, -211, -10))]
        d.line([P(cx, cy + r)] + body + [P(cx, cy + r)], fill=fill, width=w, joint="curve")
    elif color == 'green':
        d.line([P(cx, cy - r), P(cx, cy + r * .4)], fill=fill, width=w)
        for side in (-1, 1):
            d.line([P(cx, cy), P(cx + side * r * .8, cy + r * .5), P(cx + side * r * .2, cy + r * .35)], fill=fill, width=w)
        d.line([P(cx, cy + r * .4), P(cx + r * .3, cy + r * .9)], fill=fill, width=w)
    else:
        d.ellipse([*P(cx - r * .45, cy + r * .45), *P(cx + r * .45, cy - r * .45)], outline=fill, width=w)
        for k in range(8):
            a = k * math.pi / 4
            d.line([P(cx + math.cos(a) * r * .65, cy + math.sin(a) * r * .65),
                    P(cx + math.cos(a) * r, cy + math.sin(a) * r)], fill=fill, width=w)


# --- Devices -----------------------------------------------------------------

def canvas(w, h, s=3):
    image = Image.new('RGBA', (w * s, h * s), (0, 0, 0, 0))

    def P(x, y):  # x from the left, y up from the bottom.
        return x * s, (h - y) * s
    return image, ImageDraw.Draw(image), P, s


def shape(image, pts, fill, s, light=None, ink=True):
    m = Image.new('L', image.size, 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    paint(image, fill, m)
    if light:
        paint(image, light, ImageChops.subtract(m, ImageChops.offset(m, -2 * s, 2 * s)), 160)
    if ink:
        paint(image, INK, outline(m, max(1, s // 2 + 1)))
    return m


def finish(image, w, h):
    s = image.width / w
    return warp(image, .6 * s, 16 * s, w * 7 + h).resize((w, h), Image.LANCZOS)


def plinth(image, P, s, x0, x1, h, color=STONE):
    shape(image, [P(x0, 0), P(x1, 0), P(x1 - 4, h), P(x0 + 4, h)], color, s, STONE_TOP)
    shape(image, [P(x0 - 4, h), P(x1 + 4, h), P(x1 + 4, h + 8), P(x0 - 4, h + 8)], STONE_TOP, s)


def sun_crystal():
    w, h = 80, 110
    image, d, P, s = canvas(w, h)
    plinth(image, P, s, 12, 68, 22)
    rng = random.Random(4)
    for cx, top, half, lean in ((40, 104, 12, 0), (25, 78, 8, -10), (56, 84, 9, 9), (33, 62, 6, -16), (50, 64, 6, 14)):
        pts = [P(cx - half, 30), P(cx - half + lean * .4, top - 18), P(cx + lean, top), P(cx + half + lean * .4, top - 18),
               P(cx + half, 30)]
        m = shape(image, pts, (255, 214, 92), s, (255, 246, 200))
        d.line([P(cx + lean, top), P(cx, 30)], fill=(230, 168, 40, 255), width=s)
    # Small shards at the foot, facets and a carved band on the plinth.
    for cx, top, half in ((14, 44, 4), (66, 46, 4), (20, 38, 3), (60, 36, 3)):
        shape(image, [P(cx - half, 28), P(cx, top), P(cx + half, 28)], (255, 224, 120), s, (255, 248, 210))
    for cx, top in ((40, 104), (25, 78), (56, 84)):
        d.line([P(cx - 4, 34), P(cx - 1, top - 20)], fill=(255, 250, 225, 200), width=s)
    for k in range(5):
        d.line([P(18 + k * 11, 8), P(23 + k * 11, 15)], fill=GOLD_DARK + (255,), width=s)
        d.line([P(23 + k * 11, 15), P(28 + k * 11, 8)], fill=GOLD_DARK + (255,), width=s)
    return finish(image, w, h)


def brazier(lit):
    w, h = 100, 120
    image, d, P, s = canvas(w, h)
    shape(image, [P(30, 0), P(70, 0), P(62, 12), P(38, 12)], STONE, s, STONE_TOP)
    shape(image, [P(42, 12), P(58, 12), P(56, 52), P(44, 52)], STONE, s, STONE_TOP)
    bowl = [P(14, 76), P(86, 76), P(80, 60), P(66, 52), P(34, 52), P(20, 60)]
    shape(image, bowl, (150, 128, 96), s, (190, 166, 124))
    d.line([P(16, 72), P(84, 72)], fill=GOLD + (255,), width=2 * s)
    if lit:  # Coals glowing in the bowl.
        d.ellipse([*P(24, 84), *P(76, 72)], fill=(255, 196, 90, 255), outline=INK + (255,))
    else:
        d.ellipse([*P(24, 82), *P(76, 72)], fill=(90, 84, 76, 255), outline=INK + (255,))
    # Three legs, studs round the rim, and a scroll band on the bowl.
    for x0, x1 in ((34, 22), (66, 78)):
        d.line([P(x0, 18), P(x1, 2)], fill=INK + (255,), width=4 * s)
        d.line([P(x0, 18), P(x1, 2)], fill=(150, 128, 96, 255), width=2 * s)
    for k in range(7):
        x = 20 + k * 10
        d.ellipse([*P(x - 2, 76), *P(x + 2, 72)], fill=GOLD_LIGHT + (255,), outline=INK + (200,))
    for k in range(4):
        d.arc([*P(28 + k * 12, 68), *P(38 + k * 12, 58)], 0, 300, fill=GOLD_DARK + (255,), width=s)
    d.line([P(44, 40), P(56, 40)], fill=GOLD + (255,), width=2 * s)
    return finish(image, w, h)


def flame():
    """The brazier's flame, drawn over it while lit (flickering in code)."""
    w, h = 80, 110
    image, d, P, s = canvas(w, h)
    glow = Image.new('L', image.size, 0)
    ImageDraw.Draw(glow).ellipse([*P(4, 90), *P(76, 0)], fill=255)
    paint(image, (255, 210, 110), glow.filter(ImageFilter.GaussianBlur(10 * s)), 170)
    for scale, color in ((1.0, (255, 170, 60)), (.7, (255, 214, 92)), (.42, (255, 248, 210))):
        pts = []
        for j in range(21):
            a = j / 20 * math.pi
            r = 22 * scale
            pts.append(P(40 + math.cos(a + math.pi) * r * (1 - j / 40), 18 + math.sin(a) * r * .9))
        pts += [P(40 + 6 * scale, 18 + 70 * scale), P(40 - 2 * scale, 18 + 92 * scale)]
        shape(image, pts, color, s, ink=scale == 1.0)
    return finish(image, w, h)


def mixer():
    """A font with a cup on each side for a color, a bowl between them where
    they meet, and a sign of three overlapping circles above."""
    w, h = 140, 150
    image, d, P, s = canvas(w, h)
    shape(image, [P(40, 0), P(100, 0), P(92, 16), P(48, 16)], STONE, s, STONE_TOP)
    shape(image, [P(56, 16), P(84, 16), P(80, 70), P(60, 70)], STONE, s, STONE_TOP)
    for x in (24, 116):  # Arms up to the cups.
        d.line([P(70, 60), P(x, 92)], fill=INK + (255,), width=7 * s)
        d.line([P(70, 60), P(x, 92)], fill=STONE + (255,), width=5 * s)
        shape(image, [P(x - 20, 112), P(x + 20, 112), P(x + 12, 92), P(x - 12, 92)], (150, 128, 96), s, (190, 166, 124))
        d.ellipse([*P(x - 17, 116), *P(x + 17, 106)], fill=(64, 58, 52, 255), outline=INK + (255,))
        d.line([P(x - 19, 108), P(x + 19, 108)], fill=GOLD + (255,), width=s)
    bowl = [P(38, 98), P(102, 98), P(94, 78), P(80, 68), P(60, 68), P(46, 78)]
    shape(image, bowl, (150, 128, 96), s, (190, 166, 124))
    d.ellipse([*P(42, 104), *P(98, 92)], fill=(64, 58, 52, 255), outline=INK + (255,))
    d.line([P(40, 90), P(100, 90)], fill=GOLD + (255,), width=2 * s)
    for k in range(3):  # Swirl carved on the stem.
        d.arc([*P(60, 58 - k * 14), *P(80, 46 - k * 14)], 200, 340, fill=INK + (200,), width=s)
    # Gold studs round each cup, a band of runes round the bowl, a vine carved up the stem.
    for x in (24, 116):
        for k in range(5):
            a = math.pi * (k + .5) / 5
            d.ellipse([*P(x + math.cos(a + math.pi) * 18 - 1.5, 100 + 1.5), *P(x + math.cos(a + math.pi) * 18 + 1.5, 100 - 1.5)],
                      fill=GOLD_LIGHT + (255,))
    for k in range(6):
        x = 48 + k * 9
        d.line([P(x, 86), P(x + 3, 80), P(x + 6, 86)], fill=GOLD_DARK + (255,), width=s)
    for k, color in enumerate(('blue', 'green', 'yellow')):
        a = math.pi / 2 + 2 * math.pi * k / 3
        cx, cy = 70 + math.cos(a) * 6, 138 + math.sin(a) * 6
        d.ellipse([*P(cx - 9, cy + 9), *P(cx + 9, cy - 9)], outline=ORB[color][0] + (255,), width=2 * s)
    pts = [P(70 + 5 * math.sin(t / 3), 20 + t * 2.4) for t in range(20)]
    d.line(pts, fill=(108, 140, 70, 255), width=2 * s)
    for t in (4, 9, 14):
        x, y = 70 + 5 * math.sin(t / 3), 20 + t * 2.4
        side = 1 if t % 2 else -1
        shape(image, [P(x, y), P(x + side * 8, y + 4), P(x + side * 3, y + 8)], (120, 156, 76), s, (164, 194, 104))
    return finish(image, w, h)


def altar():
    """A stepped altar with three sockets in its face, each marked with a relic's sign."""
    w, h = 180, 190
    image, d, P, s = canvas(w, h)
    shape(image, [P(6, 0), P(174, 0), P(170, 24), P(10, 24)], STONE, s, STONE_TOP)
    shape(image, [P(18, 24), P(162, 24), P(158, 120), P(22, 120)], (186, 172, 142), s, STONE_TOP)
    shape(image, [P(8, 120), P(172, 120), P(166, 140), P(14, 140)], STONE_TOP, s)
    d.line([P(22, 112), P(158, 112)], fill=GOLD + (255,), width=2 * s)
    d.line([P(22, 32), P(158, 32)], fill=GOLD + (255,), width=2 * s)
    for k, color in enumerate(('blue', 'green', 'yellow')):
        cx = 44 + k * 46
        d.ellipse([*P(cx - 19, 91), *P(cx + 19, 53)], fill=(70, 62, 54, 255), outline=INK + (255,), width=s)
        d.ellipse([*P(cx - 22, 94), *P(cx + 22, 50)], outline=GOLD + (255,), width=2 * s)
        emblem(d, color, cx, 72, 11, P, (150, 136, 112, 255))
    # A crown of three small spires.
    for x, top in ((40, 168), (90, 188), (140, 168)):
        shape(image, [P(x - 10, 140), P(x + 10, 140), P(x, top)], STONE, s, STONE_TOP)
    # A cloth runner over the top, carved diamonds along the plinth, candles on its shoulders.
    cloth = [P(66, 140), P(114, 140), P(112, 98), P(104, 92), P(96, 98), P(90, 92), P(84, 98), P(76, 92), P(68, 98)]
    shape(image, cloth, (150, 56, 48), s, (190, 88, 74))
    d.line([P(68, 100), P(112, 100)], fill=GOLD + (255,), width=2 * s)
    emblem(d, 'yellow', 90, 122, 8, P, GOLD_LIGHT + (255,))
    for k in range(9):
        x = 26 + k * 16
        d.polygon([P(x, 16), P(x + 6, 10), P(x, 4), P(x - 6, 10)], outline=GOLD_DARK + (255,), fill=None)
    for x in (22, 158):
        shape(image, [P(x - 4, 140), P(x + 4, 140), P(x + 4, 160), P(x - 4, 160)], (240, 232, 210), s, (255, 252, 240))
        shape(image, [P(x - 3, 161), P(x + 3, 161), P(x, 171)], (255, 204, 90), s, (255, 244, 200))
    return finish(image, w, h)


def seal():
    """A stone door sealed with a two-color disc (blue and yellow)."""
    w, h = 50, 300
    image, d, P, s = canvas(w, h)
    shape(image, [P(2, 0), P(48, 0), P(48, h), P(2, h)], (160, 146, 120), s, STONE_TOP)
    for y in range(40, h, 52):
        d.line([P(4, y), P(46, y)], fill=MORTAR + (255,), width=s)
    cy = 140
    disc = Image.new('L', image.size, 0)
    ImageDraw.Draw(disc).ellipse([*P(4, cy + 21), *P(46, cy - 21)], fill=255)
    half = Image.new('L', image.size, 0)
    ImageDraw.Draw(half).polygon([P(0, cy - 30), P(50, cy + 30), P(50, cy - 40), P(0, cy - 40)], fill=255)
    paint(image, ORB['blue'][0], disc)
    paint(image, ORB['yellow'][0], ImageChops.multiply(disc, half))
    paint(image, (255, 255, 255), ImageChops.subtract(disc, ImageChops.offset(disc, -2 * s, 2 * s)), 120)
    paint(image, INK, outline(disc, s))
    d.ellipse([*P(1, cy + 25), *P(49, cy - 25)], outline=GOLD + (255,), width=2 * s)
    d.line([P(25, cy + 14), P(25, cy - 14)], fill=(255, 255, 255, 200), width=s)
    # A carved frame round the door, and runes above and below the seal.
    d.rectangle([*P(6, h - 6), *P(44, 6)], outline=(120, 108, 88, 255), width=2 * s)
    for y in (200, 230, 60, 90):
        for k in range(3):
            x = 14 + k * 11
            d.line([P(x, y), P(x + 4, y + 8), P(x + 8, y)], fill=GOLD_DARK + (255,), width=s)
    return finish(image, w, h)


def pedestal(color):
    """A relic's pedestal: gold-trimmed, its sign on the front plaque."""
    w, h = 90, 130
    image, d, P, s = canvas(w, h)
    shape(image, [P(8, 0), P(82, 0), P(78, 14), P(12, 14)], STONE, s, STONE_TOP)
    shape(image, [P(22, 14), P(68, 14), P(64, 62), P(26, 62)], (186, 172, 142), s, STONE_TOP)
    shape(image, [P(12, 62), P(78, 62), P(72, 76), P(18, 76)], STONE_TOP, s)
    d.line([P(12, 64), P(78, 64)], fill=GOLD + (255,), width=2 * s)
    d.line([P(8, 4), P(82, 4)], fill=GOLD + (255,), width=s)
    plaque = Image.new('L', image.size, 0)
    ImageDraw.Draw(plaque).ellipse([*P(31, 52), *P(59, 22)], fill=255)
    paint(image, GOLD, plaque)
    paint(image, GOLD_LIGHT, ImageChops.subtract(plaque, ImageChops.offset(plaque, -s, s)), 200)
    paint(image, INK, outline(plaque, s))
    emblem(d, color, 45, 37, 10, P, GOLD_DARK + (255,))
    # Two golden prongs that cradle the orb.
    for side in (-1, 1):
        d.line([P(45 + side * 22, 74), P(45 + side * 26, 96), P(45 + side * 18, 108)], fill=INK + (255,), width=5 * s)
        d.line([P(45 + side * 22, 74), P(45 + side * 26, 96), P(45 + side * 18, 108)], fill=GOLD + (255,), width=3 * s)
    # Fluting on the column, and a small gem at each prong's tip.
    for x in (32, 40, 50, 58):
        d.line([P(x, 18), P(x, 58)], fill=(150, 138, 112, 255), width=s)
    for side in (-1, 1):
        x, y = 45 + side * 18, 108
        d.polygon([P(x, y + 5), P(x + 3, y), P(x, y - 5), P(x - 3, y)], fill=ORB[color][0] + (255,), outline=INK + (255,))
    return finish(image, w, h)


def beam(color):
    """A tall soft column of light in the relic's color."""
    w, h = 120, 420
    base = ORB[color][1]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    across = np.clip(1 - np.abs(xx - w / 2) / (w / 2), 0, 1) ** 1.6
    up = np.clip(1 - (h - yy) / h, 0, 1) ** .6 * np.clip(yy / (h * .15), 0, 1)
    a = across * (1 - yy / h * 0) * up
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = base
    out[..., 3] = np.clip(a * 170, 0, 255).astype(np.uint8)
    return Image.fromarray(out[::-1].copy(), 'RGBA')


def pool_frames():
    poly = T.pool_polygon()
    left, right = min(x for x, _ in poly), max(x for x, _ in poly)
    margin = TS.POOL_MARGIN
    bottom, top = min(y for _, y in poly), T.POOL_LEVEL + margin
    w, h = round(right - left), round(top - bottom)
    S = 3

    def px(x, y):
        return (x - left) * S, (top - y) * S
    frames = []
    for frame in range(TS.POOL_FRAMES):
        mask = Image.new('L', (w * S, h * S), 0)
        ImageDraw.Draw(mask).polygon([px(x, y) for x, y in poly], fill=255)
        layer = Image.new('RGBA', mask.size, (0, 0, 0, 0))
        paint(layer, TS.BODY, mask, 235)
        for depth, color in ((14, TS.MID), (32, TS.DEEP)):
            band = Image.new('L', mask.size, 0)
            ImageDraw.Draw(band).rectangle((0, px(0, T.POOL_LEVEL - depth)[1], mask.width, mask.height), fill=100)
            paint(layer, color, ImageChops.multiply(mask, band))
        rng = random.Random(5)
        for i in range(8):
            y = T.POOL_LEVEL - rng.uniform(4, 16)
            length = rng.uniform(10, 26)
            t = (frame / TS.POOL_FRAMES + rng.random()) % 1
            x = left + 20 + t * (right - left - 60)
            line = Image.new('L', mask.size, 0)
            ImageDraw.Draw(line).line((*px(x, y), *px(x + length, y)), fill=round(230 * math.sin(math.pi * t)), width=2 * S)
            paint(layer, TS.LIGHT, ImageChops.multiply(line, mask))
        ImageDraw.Draw(layer).line((*px(left, T.POOL_LEVEL), *px(right, T.POOL_LEVEL)), fill=TS.WATER_INK + (220,),
                                   width=round(1.5 * S))
        frames.append(layer.resize((w, h), Image.LANCZOS))
    return frames


def fountain():
    """A stone basin with a spout in the wall behind it: the far ledge's blue."""
    w, h = 80, 105
    image, d, P, s = canvas(w, h)
    shape(image, [P(30, 0), P(50, 0), P(46, 30), P(34, 30)], STONE, s, STONE_TOP)
    bowl = [P(4, 56), P(76, 56), P(66, 34), P(54, 28), P(26, 28), P(14, 34)]
    shape(image, bowl, (176, 162, 136), s, (206, 192, 164))
    d.ellipse([*P(8, 62), *P(72, 50)], fill=(120, 200, 240, 255), outline=INK + (255,), width=s)
    d.ellipse([*P(20, 59), *P(44, 54)], fill=(220, 244, 255, 255))
    d.line([P(8, 50), P(72, 50)], fill=GOLD + (255,), width=2 * s)
    shape(image, [P(30, 80), P(50, 80), P(50, 100), P(30, 100)], STONE, s, STONE_TOP)  # The spout's head.
    d.ellipse([*P(35, 94), *P(45, 84)], fill=(60, 54, 48, 255), outline=INK + (255,))
    for k in range(3):  # Falling water.
        d.line([P(38 + k * 2, 86), P(37 + k * 3, 60)], fill=(170, 225, 250, 230), width=2 * s)
    emblem(d, 'blue', 40, 14, 7, P, GOLD_DARK + (255,))
    return finish(image, w, h)


def lily_stalk():
    """A thick lotus stalk rising at the chasm's edge, a closed bud on top."""
    w, h = 80, 120
    image, d, P, s = canvas(w, h)
    shape(image, [P(30, 0), P(50, 0), P(46, 80), P(34, 80)], (98, 150, 120), s, (140, 194, 158))
    for k in range(5):
        d.line([P(33 + k * 3, 4), P(36 + k * 2, 78)], fill=(70, 120, 92, 255), width=s)
    for side in (-1, 1):  # Two big leaves at its foot.
        shape(image, [P(40, 18), P(40 + side * 38, 26), P(40 + side * 30, 8)], (110, 170, 130), s, (156, 210, 170))
    bud = [P(40, 118), P(56, 96), P(52, 80), P(28, 80), P(24, 96)]
    shape(image, bud, (150, 196, 220), s, (206, 232, 246))
    for k in (-8, 0, 8):
        d.line([P(40 + k, 82), P(40 + k * .4, 112)], fill=(100, 150, 190, 255), width=s)
    return finish(image, w, h)


def lily_pad():
    """A broad lily pad seen from the side, a small flower on it."""
    w, h = 96, 34
    image, d, P, s = canvas(w, h)
    pad = [P(2, 14), P(10, 22), P(48, 26), P(86, 22), P(94, 14), P(86, 6), P(48, 2), P(10, 6)]
    shape(image, pad, (96, 168, 128), s, (150, 212, 168))
    d.line([P(48, 24), P(48, 4)], fill=(70, 130, 96, 255), width=s)
    for k in (-1, 1):
        d.line([P(48, 14), P(48 + k * 36, 20)], fill=(70, 130, 96, 255), width=s)
        d.line([P(48, 14), P(48 + k * 36, 8)], fill=(70, 130, 96, 255), width=s)
    for k in range(5):  # A small blue-white flower.
        a = math.pi * k / 4
        x, y = 62 + math.cos(a) * 6, 28 + math.sin(a) * 4
        shape(image, [P(62, 26), P(x - 2, y), P(x + 2, y + 2)], (210, 236, 250), s)
    return finish(image, w, h)


def bloom_bud():
    """A giant closed bud of green and gold, waiting for both."""
    w, h = 140, 115
    image, d, P, s = canvas(w, h)
    for side in (-1, 1):
        shape(image, [P(70, 6), P(70 + side * 66, 22), P(70 + side * 40, 2)], MOSS, s, MOSS_LIGHT)
    bud = [P(70, 112), P(102, 76), P(98, 40), P(84, 20), P(56, 20), P(42, 40), P(38, 76)]
    shape(image, bud, (140, 190, 90), s, (190, 222, 130))
    for k, color in ((-1, (226, 196, 90)), (1, (226, 196, 90))):  # Gold petal tips peeking out.
        shape(image, [P(70, 110), P(70 + k * 22, 80), P(70 + k * 6, 70)], color, s, (255, 236, 160))
    d.line([P(70, 22), P(70, 104)], fill=(98, 140, 60, 255), width=s)
    shape(image, [P(60, 0), P(80, 0), P(78, 22), P(62, 22)], (110, 150, 70), s, (150, 190, 100))
    return finish(image, w, h)


def bloom_flower():
    """The open flower the character rides: a wide cup of gold-green petals."""
    w, h = 160, 64
    image, d, P, s = canvas(w, h)
    for k in range(7):  # Back petals, then front ones.
        a = math.pi * (k + .5) / 7
        tip = (80 + math.cos(a) * 78, 20 + math.sin(a) * 42)
        shape(image, [P(80 - 12, 20), P(*tip), P(80 + 12, 20)], (236, 210, 96), s, (255, 240, 170))
    d.ellipse([*P(30, 34), *P(130, 10)], fill=(176, 206, 100, 255), outline=INK + (255,), width=s)
    for k in range(9):
        x = 40 + k * 10
        d.ellipse([*P(x - 3, 26), *P(x + 3, 20)], fill=(255, 224, 120, 255), outline=INK + (180,))
    for k in (-1, 1):
        shape(image, [P(80, 12), P(80 + k * 60, 8), P(80 + k * 20, 0)], MOSS, s, MOSS_LIGHT)
    return finish(image, w, h)


def bloom_stem():
    """A section of the flower's stem, stretched to its height in code."""
    w, h = 40, 120
    image, d, P, s = canvas(w, h)
    shape(image, [P(12, 0), P(28, 0), P(28, h), P(12, h)], (110, 160, 80), s, (160, 204, 120), ink=False)
    d.line([P(12, 0), P(12, h)], fill=INK + (255,), width=s)
    d.line([P(28, 0), P(28, h)], fill=INK + (255,), width=s)
    for y in (30, 90):
        shape(image, [P(28, y), P(38, y + 12), P(28, y + 8)], MOSS, s, MOSS_LIGHT)
    return image.resize((w, h), Image.LANCZOS)


def pillars():
    TS.PILLAR_H = 460  # Tall enough to reach from under the floor to the highest top.
    for i in range(len(T.PILLARS)):
        image = TS.stone_pillar(31 + i)
        save_pair(image, f'pillar_{i}')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(17)
    solid = world_mask(T.terrain_polygons())
    save_chunks(saturate(stone_layer(solid, rng).resize((T.WIDTH, T.HEIGHT), Image.LANCZOS)), 'terrain')
    save_chunks(saturate(backwall(rng)), 'backwall')
    save_pair(sun_crystal(), 'sun_crystal')
    save_pair(brazier(False), 'brazier')
    brazier(True).save(OUT / 'brazier_lit.png')
    flame().save(OUT / 'flame.png')
    save_pair(mixer(), 'mixer')
    save_pair(altar(), 'altar')
    save_pair(seal(), 'seal')
    for color in ORB:
        save_pair(pedestal(color), f'pedestal_{color}')
        beam(color).save(OUT / f'relic_beam_{color}.png')
    frames = pool_frames()
    for f, frame in enumerate(frames):
        frame.save(OUT / f'pool_{f}.png')
    gray(frames[0]).save(OUT / 'pool_gray.png')
    save_pair(fountain(), 'fountain')
    save_pair(lily_stalk(), 'lily_stalk')
    save_pair(lily_pad(), 'lily_pad')
    save_pair(bloom_bud(), 'bloom_bud')
    save_pair(bloom_flower(), 'bloom_flower')
    save_pair(bloom_stem(), 'bloom_stem')
    pillars()
    left, bottom, right, top = T.VINE
    stem = saturate(make_vines.make_stem(round(top - bottom), seed=41))
    save_pair(stem, 'vine_stem')


if __name__ == '__main__':
    main()
