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
            if rng.random() < .3:  # A few strokes of hatching.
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
    for _ in range(len(xs) // 40):  # Cracks.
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
        col = Image.new('L', image.size, 0)
        cd = ImageDraw.Draw(col)
        cd.rectangle([*P(x - 30, 1150), *P(x + 30, floor)], fill=255)
        cd.rectangle([*P(x - 42, floor + 30), *P(x + 42, floor)], fill=255)  # Base.
        for top in (640, 760, 900, 1120):
            cd.rectangle([*P(x - 44, top + 18), *P(x + 44, top)], fill=255)  # Capitals.
        paint(image, (150, 142, 128), col)
        for k in (-16, -6, 6, 16):  # Fluting.
            d.line([P(x + k, 1140), P(x + k, floor + 32)], fill=(118, 110, 98, 255), width=SS)
        paint(image, (178, 170, 154), ImageChops.subtract(col, ImageChops.offset(col, 3 * SS, 0)), 200)
        paint(image, INK, outline(col, SS), 200)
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
                     (2550, (90, 130, 70)), (3230, (150, 60, 50))):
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
    # Urns and rubble along the floor.
    for x in (250, 640, 1050, 1460, 1990, 2380, 3300):
        urn = Image.new('L', image.size, 0)
        ud = ImageDraw.Draw(urn)
        h = rng.uniform(46, 64)
        ud.ellipse([*P(x - 22, floor + h * .8), *P(x + 22, floor + 6)], fill=255)
        ud.rectangle([*P(x - 10, floor + h), *P(x + 10, floor + h * .7)], fill=255)
        ud.rectangle([*P(x - 14, floor + h + 4), *P(x + 14, floor + h - 2)], fill=255)
        paint(image, (166, 116, 80), urn)
        paint(image, (196, 150, 108), ImageChops.subtract(urn, ImageChops.offset(urn, 4 * SS, 0)), 220)
        d.line([P(x - 20, floor + h * .45), P(x + 20, floor + h * .45)], fill=(120, 80, 54, 255), width=2 * SS)
        paint(image, INK, outline(urn, SS))
        for _ in range(3):
            rx, rr = x + rng.uniform(30, 70) * rng.choice((-1, 1)), rng.uniform(6, 12)
            d.ellipse([*P(rx - rr, floor + rr * 1.2), *P(rx + rr, floor)], fill=(150, 140, 122, 255), outline=INK + (200,))
    image = warp(image, 2.5 * SS, 60 * SS, 31)  # Columns and arches waver a little, drawn by hand.
    return image.resize((T.WIDTH, T.HEIGHT), Image.LANCZOS)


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
    return warp(image, 1.3 * s, 16 * s, w * 7 + h).resize((w, h), Image.LANCZOS)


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
    """A font with a cup on each side for a color, and a bowl between them where they meet."""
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
    pillars()
    left, bottom, right, top = T.VINE
    stem = saturate(make_vines.make_stem(round(top - bottom), seed=41))
    save_pair(stem, 'vine_stem')


if __name__ == '__main__':
    main()
