"""Draw the stage's first blue color source as an illustrated sprout.

It follows the stage's own color devices (the vine-wrapped yellow lamps):
curling green stems cradle a luminous orb with a bubble-shaped shine and
inked hatching. Five frames let a dew drop gather on a leaf tip and fall.
"""
from pathlib import Path
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / 'image/background/stage1'

SIZE = (72, 84)  # World pixels; the bottom edge sits on the grass.
SS = 4
FRAMES = 5

INK = (34, 38, 30)
LEAF = (143, 170, 90)
LEAF_LIGHT = (184, 204, 122)
LEAF_DARK = (104, 132, 66)
ORB_CORE = (198, 236, 255)
ORB_EDGE = (48, 140, 214)
ORB_DEEP = (30, 98, 170)
DROP = (170, 222, 250)

ORB = (36, 45, 13)  # Centre x, y (from the top) and radius.


def px(points):
    return [(x * SS, y * SS) for x, y in points]


def smooth(points, samples=8, closed=False):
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


def new_mask():
    return Image.new('L', (SIZE[0] * SS, SIZE[1] * SS), 0)


def ring(mask, width=SS // 2):
    return ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(width * 2 + 1)), mask)


def paint(image, color, mask, alpha=255):
    layer = Image.new('RGBA', image.size, color + (0,))
    layer.putalpha(mask.point(lambda v: v * alpha // 255))
    image.alpha_composite(layer)


def shifted(mask, dx, dy):
    return ImageChops.offset(mask, round(dx * SS), round(dy * SS))


def inked(image, mask, base, light, dark, light_dir=(-1, -1), depth=2.5):
    """Flat cel fill with a lit edge, a shaded edge and a thin ink contour."""
    paint(image, base, mask)
    paint(image, light, ImageChops.subtract(mask, shifted(mask, -light_dir[0] * depth, -light_dir[1] * depth)), 220)
    paint(image, dark, ImageChops.subtract(mask, shifted(mask, light_dir[0] * depth, light_dir[1] * depth)), 200)
    paint(image, INK, ring(mask), 235)


def leaf(tip, base, width, bend=0):
    """A pointed leaf from base to tip, bulging to both sides."""
    (bx, by), (tx, ty) = base, tip
    dx, dy = tx - bx, ty - by
    length = math.hypot(dx, dy) or 1
    nx, ny = -dy / length, dx / length
    mid = (bx + dx * .45 + nx * bend, by + dy * .45 + ny * bend)
    return smooth([(bx, by), (mid[0] + nx * width, mid[1] + ny * width), (tx, ty),
                   (mid[0] - nx * width, mid[1] - ny * width)], samples=6, closed=True)


def stem(points, width):
    mask = new_mask()
    ImageDraw.Draw(mask).line(px(smooth(points)), fill=255, width=round(width * SS), joint='curve')
    for x, y in (points[0], points[-1]):
        r = width / 2
        ImageDraw.Draw(mask).ellipse(((x - r) * SS, (y - r) * SS, (x + r) * SS, (y + r) * SS), fill=255)
    return mask


def polygon_mask(points):
    mask = new_mask()
    ImageDraw.Draw(mask).polygon(px(points), fill=255)
    return mask


def draw_leaf(image, tip, base, width, bend=0):
    mask = polygon_mask(leaf(tip, base, width, bend))
    inked(image, mask, LEAF, LEAF_LIGHT, LEAF_DARK)
    # A midrib stroke like the stage's leaves.
    (bx, by), (tx, ty) = base, tip
    ImageDraw.Draw(image).line(px([(bx + (tx - bx) * .2, by + (ty - by) * .2),
                                   (bx + (tx - bx) * .75, by + (ty - by) * .75)]),
                               fill=LEAF_DARK + (255,), width=SS)


def draw_stem(image, points, width=3.2):
    inked(image, stem(points, width), LEAF, LEAF_LIGHT, LEAF_DARK, depth=1.2)


def draw_orb(image, filled=True):
    cx, cy, r = ORB
    mask = new_mask()
    ImageDraw.Draw(mask).ellipse(((cx - r) * SS, (cy - r) * SS, (cx + r) * SS, (cy + r) * SS), fill=255)
    orb = Image.new('RGBA', image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(orb)
    # Radial glow from a core offset toward the light.
    for i in range(24, 0, -1):
        t = i / 24
        color = tuple(round(a + (b - a) * t) for a, b in zip(ORB_CORE, ORB_EDGE))
        rr = r * t
        ox, oy = cx - 3 * (1 - t), cy - 3 * (1 - t)
        draw.ellipse(((ox - rr) * SS, (oy - rr) * SS, (ox + rr) * SS, (oy + rr) * SS), fill=color + (255,))
    # Deep blue lower-right with ink hatching, like the yellow lamps.
    shade = ImageChops.subtract(mask, shifted(mask, -4, -4))
    paint(orb, ORB_DEEP, shade.filter(ImageFilter.GaussianBlur(SS)), 170)
    hatch = new_mask()
    hdraw = ImageDraw.Draw(hatch)
    for k in range(4):
        x = cx + 2 + k * 2.6
        hdraw.line(px([(x, cy + 3 + k * .5), (x - 2.2, cy + 10 - k * .6)]), fill=255, width=SS)
    paint(orb, INK, ImageChops.multiply(hatch, mask), 130)
    orb.putalpha(ImageChops.multiply(orb.getchannel('A'), mask))
    image.alpha_composite(orb)
    # Bubble-shaped shine as on the stage's glowing fruit.
    shine = new_mask()
    sdraw = ImageDraw.Draw(shine)
    for x, y, rr in ((cx - 5.5, cy - 6, 2.6), (cx - 2.6, cy - 7.2, 2.4), (cx - 3.6, cy - 4.2, 2.2)):
        sdraw.ellipse(((x - rr) * SS, (y - rr) * SS, (x + rr) * SS, (y + rr) * SS), fill=255)
    paint(image, (255, 255, 255), shine)
    paint(image, INK, ring(shine, SS // 3), 200)
    paint(image, INK, ring(mask), 240)


def draw_drop(image, frame):
    """Dew gathers on the right leaf tip, swells, falls and is gone."""
    tip_x, tip_y = 62, 30
    if frame < 3:
        r = 1.4 + frame * .7
        x, y = tip_x, tip_y + 1 + r
    elif frame == 3:
        r, x, y = 2.2, tip_x + .5, tip_y + 14
    else:
        return
    mask = new_mask()
    ImageDraw.Draw(mask).ellipse(((x - r) * SS, (y - r * 1.15) * SS, (x + r) * SS, (y + r) * SS), fill=255)
    paint(image, DROP, mask)
    paint(image, INK, ring(mask, SS // 3), 220)
    ImageDraw.Draw(image).ellipse(((x - r * .45) * SS, (y - r * .6) * SS, (x - r * .05) * SS,
                                   (y - r * .2) * SS), fill=(255, 255, 255, 255))


def render(frame):
    image = Image.new('RGBA', (SIZE[0] * SS, SIZE[1] * SS), (0, 0, 0, 0))
    # Cupped leaves behind the orb.
    draw_leaf(image, (10, 24), (31, 70), 7, bend=-3)
    draw_leaf(image, (62, 29), (41, 70), 6.5, bend=3)
    draw_stem(image, [(34, 84), (31, 72), (25, 60), (22, 47), (25, 34), (33, 28), (41, 30)])
    draw_orb(image)
    # Stems wrapping over the front of the orb.
    draw_stem(image, [(38, 84), (41, 72), (49, 60), (51, 48), (47, 38), (42, 36)], 3.0)
    draw_stem(image, [(24, 58), (33, 57), (42, 54), (49, 48)], 2.6)
    draw_leaf(image, (8, 54), (24, 62), 4, bend=-1.5)
    draw_leaf(image, (65, 63), (47, 66), 4, bend=1.5)
    # Small grass tuft where the sprout meets the ground.
    for lean, height in ((-8, 9), (-3, 12), (4, 11), (9, 8)):
        draw_leaf(image, (36 + lean, 84 - height), (36 + lean * .3, 85), 1.6)
    draw_drop(image, frame)
    return image.resize(SIZE, Image.Resampling.LANCZOS)


def grayscale(image):
    gray = ImageOps.grayscale(image).convert('RGBA')
    gray.putalpha(image.getchannel('A'))
    return gray


def main():
    try:
        from tools.color_adjust import saturate
    except ModuleNotFoundError:
        from color_adjust import saturate
    for frame in range(FRAMES):
        # A slight saturation lift, gentler than the character's.
        image = saturate(render(frame))
        image.save(FOLDER / f'blue_sprout_{frame}.png')
        grayscale(image).save(FOLDER / f'blue_sprout_{frame}_gray.png')


if __name__ == '__main__':
    main()
