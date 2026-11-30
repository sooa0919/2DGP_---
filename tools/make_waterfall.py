"""Draw the stage-one waterfall as seamless looping frames.

The shape follows previews/water_preview.png: water spills over the left
cliff, falls as a straight column and foams into the basin below it. Every
moving detail repeats exactly after WATERFALL_FRAMES, so the loop never pops.
"""
from pathlib import Path
import json
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / 'image/background/stage1'

FRAMES = 12
# Sprite bounds in stage coordinates (left, bottom, right, top; y points up).
BOUNDS = (288, 0, 544, 772)
SS = 3  # Supersampling factor for smooth, illustration-like edges.

INK = (34, 46, 62)
BODY = (182, 222, 239)
MID = (134, 186, 222)
DEEP = (86, 140, 198)
LIGHT = (226, 244, 251)
FOAM = (247, 252, 255)

# Outline of the whole body of water, clockwise from the cap on the ledge.
CAP_TOP = [(304, 727), (313, 737), (333, 745), (360, 750), (396, 750),
           (429, 744), (452, 731), (465, 712), (467, 692)]
# The basin fills the groove in the tile with a level surface. Below that
# surface it follows the groove's measured walls and floor exactly, so the
# tile's own inked rim stays visible around the water.
POOL_LEVEL = 54
RIGHT_EDGE = [(464, 660), (463, 420), (463, 160), (463, 90), (463, POOL_LEVEL)]
POOL = [(538.6, POOL_LEVEL), (538, 53), (537, 48), (536, 46), (535, 43),
        (534, 40), (532, 38), (530, 37), (527, 36), (525, 34), (524, 33),
        (522, 29), (520, 24), (518, 19), (516, 16), (512, 11), (508, 10),
        (504, 8), (500, 6), (496, 5), (480, 4), (452, 3), (420, 4), (380, 3),
        (356, 2), (352, 4), (348, 6), (344, 7), (340, 9), (336, 14),
        (332, 19), (328, 22), (326, 25), (325, 30), (324, 33), (323, 37),
        (322, 39), (320, 40), (318, 42), (317, 43), (316.5, POOL_LEVEL)]
LEFT_EDGE = [(357, POOL_LEVEL), (357, 90), (357, 420), (357, 650), (358, 716)]
CAP_BOTTOM = [(345, 718), (325, 721), (306, 724)]
# Smooth the cap and column; keep the basin's measured points as they are.
UPPER = LEFT_EDGE + CAP_BOTTOM + CAP_TOP + RIGHT_EDGE

COLUMN_LEFT, COLUMN_RIGHT = 357, 464
COLUMN_TOP, COLUMN_BOTTOM = 712, POOL_LEVEL
STRAND_PERIOD = 192  # Vertical repeat of the falling strands.


def to_px(x, y):
    left, _, _, top = BOUNDS
    return ((x - left) * SS, (top - y) * SS)


def smooth(points, closed=True, samples=8):
    """Catmull-Rom curve through points, as stage coordinates."""
    result = []
    count = len(points)
    last = count if closed else count - 1
    for i in range(last):
        p0 = points[(i - 1) % count] if closed or i else points[0]
        p1, p2 = points[i], points[(i + 1) % count]
        p3 = points[(i + 2) % count] if closed or i + 2 < count else points[-1]
        for step in range(samples):
            t = step / samples
            t2, t3 = t * t, t * t * t
            result.append(tuple(.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2
                                      + (-a + 3 * b - 3 * c + d) * t3)
                                for a, b, c, d in zip(p0, p1, p2, p3)))
    if not closed:
        result.append(points[-1])
    return result


def px_polygon(points):
    return [to_px(x, y) for x, y in points]


def ink_ring(mask, width):
    """Outline pixels just outside a mask, like the stage's inked contours."""
    grown = mask.filter(ImageFilter.MaxFilter(width * 2 + 1))
    return ImageChops.subtract(grown, mask)


def paste_color(image, color, mask):
    image.paste(Image.new('RGBA', image.size, color + (255,)), (0, 0), mask)


def strands():
    rng = random.Random(20261201)
    result = []
    for _ in range(30):
        result.append(dict(
            x=rng.uniform(COLUMN_LEFT + 6, COLUMN_RIGHT - 6),
            y=rng.uniform(0, STRAND_PERIOD),
            width=rng.uniform(2, 6.5),
            length=rng.uniform(60, 170),
            color=rng.choice((MID, MID, DEEP, LIGHT, LIGHT)),
            inked=rng.random() < .35))
    return result


def draw_strand(draw, x, top, width, length, color, inked):
    """A falling streak: wide at its trailing bottom, tapered at its head."""
    bottom = top - length
    half = width / 2
    shape = smooth([(x, top + 2), (x + half * .6, top - length * .25),
                    (x + half, bottom + length * .2), (x, bottom - 1),
                    (x - half, bottom + length * .2), (x - half * .6, top - length * .25)],
                   samples=5)
    draw.polygon(px_polygon(shape), fill=color + (235,))
    if inked:
        edge = [(x + half, bottom + length * .25), (x + half * .55, top - length * .3), (x, top)]
        draw.line(px_polygon(smooth(edge, closed=False, samples=5)),
                  fill=INK + (150,), width=max(1, SS - 1))


def draw_column(frame):
    layer = Image.new('RGBA', size(), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    # Static cel shading: a shaded right side and a bright left rim.
    draw.rectangle((*to_px(COLUMN_RIGHT - 16, COLUMN_TOP), *to_px(COLUMN_RIGHT, COLUMN_BOTTOM)),
                   fill=MID + (150,))
    draw.rectangle((*to_px(COLUMN_RIGHT - 7, COLUMN_TOP), *to_px(COLUMN_RIGHT, COLUMN_BOTTOM)),
                   fill=DEEP + (120,))
    draw.rectangle((*to_px(COLUMN_LEFT, COLUMN_TOP), *to_px(COLUMN_LEFT + 7, COLUMN_BOTTOM)),
                   fill=LIGHT + (200,))
    offset = frame * STRAND_PERIOD / FRAMES
    for strand in strands():
        top = strand['y'] - offset
        while top < COLUMN_TOP + STRAND_PERIOD:
            if COLUMN_BOTTOM - 20 < top < COLUMN_TOP + strand['length']:
                draw_strand(draw, strand['x'], top, strand['width'], strand['length'],
                            strand['color'], strand['inked'])
            top += STRAND_PERIOD
    # Keep the falling streaks inside the column; the basin has its own ripples.
    clip = Image.new('L', layer.size, 0)
    ImageDraw.Draw(clip).rectangle((*to_px(COLUMN_LEFT - 2, COLUMN_TOP + 40),
                                    *to_px(COLUMN_RIGHT + 2, COLUMN_BOTTOM + 6)), fill=255)
    layer.putalpha(ImageChops.multiply(layer.getchannel('A'), clip))
    return layer


def draw_cap(frame):
    """Water sliding over the ledge, with highlights running toward the brink."""
    layer = Image.new('RGBA', size(), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    # Darker body where the flow bends down over the cliff edge.
    bend = smooth([(430, 742), (452, 729), (464, 711), (463, 690), (446, 694),
                   (440, 712), (424, 728)], samples=6)
    draw.polygon(px_polygon(bend), fill=MID + (190,))
    # Highlight dashes travel along the flow path and then fall away.
    path = smooth([(312, 731), (336, 739), (365, 743), (398, 743), (428, 737),
                   (449, 724), (457, 704), (458, 684)], closed=False, samples=10)
    for lane, (shift, color, width) in enumerate(((0, LIGHT, 3), (-9, FOAM, 2), (-17, MID, 3))):
        lane_path = [(x, y + shift * (1 - (x - 312) / 300)) for x, y in path]
        for i in range(4):
            start = ((i / 4 + frame / FRAMES + lane * .13) % 1) * (len(lane_path) - 1)
            end = min(len(lane_path) - 1, start + len(lane_path) * .1)
            segment = lane_path[int(start):int(end) + 1]
            if len(segment) > 1:
                draw.line(px_polygon(segment), fill=color + (230,), width=width * SS)
    # Foam curling where the flow tips over the brink.
    for i, (x, y, r) in enumerate(((448, 738, 5), (458, 728, 4.5), (440, 744, 3.5))):
        pulse = 1 + .18 * math.sin(2 * math.pi * (frame / FRAMES + i / 3))
        draw.ellipse((*to_px(x - r * pulse, y + r * pulse), *to_px(x + r * pulse, y - r * pulse)),
                     fill=FOAM + (240,))
    return layer


def draw_pool(frame):
    layer = Image.new('RGBA', size(), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    # Deeper water toward the groove's floor.
    for depth, color in ((14, MID), (32, DEEP)):
        draw.rectangle((*to_px(BOUNDS[0], POOL_LEVEL - depth), *to_px(BOUNDS[2], 0)),
                       fill=color + (100,))
    # Flat ripple lines slide outward from the foot of the column.
    for side, edge in ((-1, COLUMN_LEFT), (1, COLUMN_RIGHT)):
        for i in range(3):
            t = (frame / FRAMES + i / 3) % 1
            for row, (y, length) in enumerate(((POOL_LEVEL - 5, 14), (POOL_LEVEL - 12, 10))):
                x = edge + side * (16 + (t + row * .15) % 1 * 52)
                alpha = round(230 * (1 - (t + row * .15) % 1))
                draw.line((*to_px(x, y), *to_px(x + side * length, y)),
                          fill=LIGHT + (alpha,), width=2 * SS)
    return layer


def wave(frame, x, terms):
    """Loop-safe ripple: every term advances by whole cycles per loop."""
    return sum(amp * math.sin(k * x + 2 * math.pi * (speed * frame / FRAMES + phase))
               for amp, k, speed, phase in terms)


SPLASH_LEFT, SPLASH_RIGHT = COLUMN_LEFT - 22, COLUMN_RIGHT + 22


def splash_profile(frame, x):
    """Height of the churning white water above the surface at x."""
    u = (x - SPLASH_LEFT) / (SPLASH_RIGHT - SPLASH_LEFT)
    envelope = max(0, math.sin(math.pi * u)) ** .7
    return envelope * (12 + wave(frame, x, ((3, .19, 1, 0), (2, .41, -2, .3), (1.2, .83, 3, .6))))


def splash_tips(frame):
    """Thin, outward-leaning spray tongues rising out of the churn."""
    rng = random.Random(7)
    tips = []
    for i in range(9):
        x = SPLASH_LEFT + 14 + i * (SPLASH_RIGHT - SPLASH_LEFT - 28) / 8 + rng.uniform(-4, 4)
        phase = rng.random()
        life = (frame / FRAMES + phase) % 1
        height = rng.uniform(9, 18) * math.sin(math.pi * life)
        if height < 2:
            continue
        side = -1 if x < (COLUMN_LEFT + COLUMN_RIGHT) / 2 else 1
        base = POOL_LEVEL + splash_profile(frame, x) - 2
        half = rng.uniform(2.2, 3.6)
        lean = side * height * rng.uniform(.35, .7)
        tips.append(smooth([(x - half, base), (x - half * .4 + lean * .55, base + height * .6),
                            (x + lean, base + height), (x + half * .5 + lean * .6, base + height * .5),
                            (x + half, base)], samples=5))
    return tips


def draw_splash(frame):
    """White water where the fall strikes the surface, inked like the tiles:
    one thin, broken contour on top and short blue hatching inside."""
    mask = Image.new('L', size(), 0)
    draw = ImageDraw.Draw(mask)
    top = [(x, POOL_LEVEL + splash_profile(frame, x)) for x in range(SPLASH_LEFT, SPLASH_RIGHT + 1, 2)]
    draw.polygon(px_polygon(top + [(SPLASH_RIGHT, POOL_LEVEL - 3), (SPLASH_LEFT, POOL_LEVEL - 3)]), fill=255)
    for tip in splash_tips(frame):
        draw.polygon(px_polygon(tip), fill=255)
    layer = Image.new('RGBA', size(), (0, 0, 0, 0))
    paste_color(layer, FOAM, mask)
    # Pale blue underside where the foam sinks back into the pool.
    under = Image.new('L', size(), 0)
    ImageDraw.Draw(under).rectangle((0, to_px(0, POOL_LEVEL + 3)[1], under.width, under.height), fill=255)
    tint = Image.new('RGBA', size(), LIGHT + (0,))
    tint.putalpha(ImageChops.multiply(mask, under.point(lambda v: v * 200 // 255)))
    layer.alpha_composite(tint)
    # Thin contour, left open in places as in the hand-inked terrain.
    ring = ink_ring(mask, 1)
    ImageDraw.Draw(ring).rectangle((0, to_px(0, POOL_LEVEL + 1)[1], ring.width, ring.height), fill=0)
    gaps = ImageDraw.Draw(ring)
    rng = random.Random(frame // 3)
    for _ in range(5):
        x = rng.uniform(SPLASH_LEFT, SPLASH_RIGHT)
        gaps.rectangle((*to_px(x, POOL_LEVEL + 40), *to_px(x + rng.uniform(4, 9), POOL_LEVEL)), fill=0)
    ink = Image.new('RGBA', size(), INK + (0,))
    ink.putalpha(ring.point(lambda v: v * 190 // 255))
    layer.alpha_composite(ink)
    # Broken fold lines inside the churn, following its contour.
    hatch = ImageDraw.Draw(layer)
    for i in range(8):
        start = SPLASH_LEFT + 8 + ((i + frame / FRAMES) % 8) * (SPLASH_RIGHT - SPLASH_LEFT - 16) / 8
        segment = [(x, POOL_LEVEL + 1 + splash_profile(frame, x) * .5)
                   for x in (start + k * 2 for k in range(6))]
        hatch.line(px_polygon(segment), fill=MID + (170,), width=SS)
    return layer


def draw_droplets(frame):
    """Spray thrown out of the foam along short arcs."""
    layer = Image.new('RGBA', size(), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    rng = random.Random(11)
    for i in range(10):
        side = -1 if i % 2 else 1
        x0 = 410 + side * rng.uniform(20, 58)
        vx, vy = side * rng.uniform(35, 75), rng.uniform(70, 110)
        phase, radius = rng.random(), rng.uniform(1.6, 3)
        t = ((frame / FRAMES + phase) % 1) * .75
        x, y = x0 + vx * t, POOL_LEVEL + 10 + vy * t - 260 * t * t
        if y < POOL_LEVEL + 4:
            continue
        radius *= .8
        box = (*to_px(x - radius - .6, y + radius + .6), *to_px(x + radius + .6, y - radius - .6))
        draw.ellipse(box, fill=MID + (220,))
        draw.ellipse((*to_px(x - radius, y + radius), *to_px(x + radius, y - radius)), fill=FOAM + (255,))
    return layer


def draw_mist(frame):
    layer = Image.new('RGBA', size(), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    rng = random.Random(3)
    for i in range(6):
        phase = (frame / FRAMES + i / 6) % 1
        x = 360 + rng.uniform(0, 100)
        y = POOL_LEVEL + 20 + phase * 46
        r = 9 + phase * 10
        alpha = round(25 * math.sin(math.pi * phase))
        draw.ellipse((*to_px(x - r, y + r), *to_px(x + r, y - r)), fill=FOAM + (alpha,))
    return layer.filter(ImageFilter.GaussianBlur(3 * SS))


def size():
    left, bottom, right, top = BOUNDS
    return ((right - left) * SS, (top - bottom) * SS)


def body_mask():
    mask = Image.new('L', size(), 0)
    outline = smooth(UPPER, closed=False, samples=6) + POOL
    ImageDraw.Draw(mask).polygon(px_polygon(outline), fill=255)
    return mask


def render(frame):
    body = body_mask()
    image = Image.new('RGBA', size(), (0, 0, 0, 0))
    paste_color(image, BODY, body)
    details = Image.new('RGBA', size(), (0, 0, 0, 0))
    for layer in (draw_pool(frame), draw_column(frame), draw_cap(frame)):
        details.alpha_composite(layer)
    details.putalpha(ImageChops.multiply(details.getchannel('A'), body))
    image.alpha_composite(details)
    # Ink the surface and column only; the groove below already has its rim.
    ring = ink_ring(body, SS)
    ImageDraw.Draw(ring).rectangle((0, to_px(0, POOL_LEVEL - 1)[1], ring.width, ring.height), fill=0)
    paste_color(image, INK, ring)
    image.alpha_composite(draw_mist(frame))
    image.alpha_composite(draw_splash(frame))
    image.alpha_composite(draw_droplets(frame))
    return image.resize((BOUNDS[2] - BOUNDS[0], BOUNDS[3] - BOUNDS[1]), Image.Resampling.LANCZOS)


def grayscale(image):
    result = ImageOps.grayscale(image).convert('RGBA')
    result.putalpha(image.getchannel('A'))
    return result


def main(layout=None):
    path = FOLDER / 'layout.json'
    manifest = layout if layout is not None else json.loads(path.read_text(encoding='utf-8'))
    for frame in range(FRAMES):
        image = render(frame)
        image.save(FOLDER / f'waterfall_{frame}.png')
        grayscale(image).save(FOLDER / f'waterfall_{frame}_gray.png')
        manifest[f'waterfall_{frame}'] = list(BOUNDS)
    if layout is None:
        path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest


if __name__ == '__main__':
    main()
