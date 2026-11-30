"""Paint the bluish forest parallax layers in the stage's illustrated style.

Five horizontally seamless layers replace the old pixel-art jungle: a misty
sky, three tree rows that grow darker and more inked as they come closer,
and a foreground canopy with large trunks. Each layer also gets a grayscale
copy for the uncolored world.
"""
from pathlib import Path
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
COLOR_FOLDER = ROOT / 'image/background/background_layer/forest_painted'
GRAY_FOLDER = ROOT / 'image/background/grayscale/forest_painted'

# Drawn at the world height with the screen's aspect ratio (see blockout.py).
WIDTH, HEIGHT = 1792, 1008
SS = 2


def rgb(value):
    value = value.lstrip('#')
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def canvas(mode='RGBA'):
    return Image.new(mode, (WIDTH * SS, HEIGHT * SS), 0 if mode == 'L' else (0, 0, 0, 0))


def scaled(points):
    return [(x * SS, y * SS) for x, y in points]


def wrapped(x):
    """Copies needed so a shape crossing either edge tiles seamlessly."""
    return (x - WIDTH, x, x + WIDTH)


def fill(image, color, mask, alpha=255):
    layer = Image.new('RGBA', image.size, color + (0,))
    layer.putalpha(mask.point(lambda v: v * alpha // 255))
    image.alpha_composite(layer)


def ring(mask, width):
    return ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(width * 2 + 1)), mask)


def shifted(mask, dx, dy):
    """Shift with horizontal wrap (the layers tile) but no vertical wrap."""
    moved = ImageChops.offset(mask, round(dx * SS), 0)
    dy = round(dy * SS)
    result = Image.new(mask.mode, mask.size, 0)
    result.paste(moved, (0, dy))
    # Shapes touching the top or bottom edge continue past it; extend the
    # edge row instead of exposing an empty strip that would read as a rim.
    width, height = mask.size
    if dy > 0:
        result.paste(moved.crop((0, 0, width, 1)).resize((width, dy)), (0, 0))
    elif dy < 0:
        result.paste(moved.crop((0, height - 1, width, height)).resize((width, -dy)), (0, height + dy))
    return result


def smooth(points, samples=6):
    """Closed Catmull-Rom curve through points."""
    result = []
    count = len(points)
    for i in range(count):
        p0, p1, p2, p3 = (points[(i + k) % count] for k in (-1, 0, 1, 2))
        for step in range(samples):
            t = step / samples
            t2, t3 = t * t, t * t * t
            result.append(tuple(.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2
                                      + (-a + 3 * b - 3 * c + d) * t3)
                                for a, b, c, d in zip(p0, p1, p2, p3)))
    return result


# ---------------------------------------------------------------- shapes
def trunk_shape(x, bottom, top, width, lean, rng):
    """A tapering, gently bending trunk with flared roots."""
    left, right = [], []
    steps = 10
    bend = rng.uniform(-1, 1) * width * .6
    for i in range(steps + 1):
        t = i / steps
        y = bottom + (top - bottom) * t
        cx = x + lean * t + bend * math.sin(math.pi * t)
        half = width / 2 * (1 - .45 * t)
        if t < .12:
            half *= 1 + (1 - t / .12) * .9  # Root flare.
        left.append((cx - half, y))
        right.append((cx + half, y))
    return smooth(left + right[::-1], samples=3)


def branch_shape(x, y, length, angle, width):
    dx, dy = math.cos(angle) * length, -math.sin(angle) * length
    nx, ny = -math.sin(angle), -math.cos(angle)
    mid = (x + dx * .55 + nx * length * .08, y + dy * .55 + ny * length * .08)
    w0, w1 = width / 2, width / 6
    return smooth([(x - nx * w0, y - ny * w0), (mid[0] - nx * w0 * .6, mid[1] - ny * w0 * .6),
                   (x + dx - nx * w1, y + dy - ny * w1), (x + dx + nx * w1, y + dy + ny * w1),
                   (mid[0] + nx * w0 * .6, mid[1] + ny * w0 * .6), (x + nx * w0, y + ny * w0)],
                  samples=4)


def canopy_circles(cx, cy, rx, ry, rng, count=None):
    """Scalloped cloud of foliage like the trees drawn on the stage."""
    # A solid core plus overlapping lobes around its rim, so the outline is
    # one scalloped mass rather than separate bubbles.
    circles = [(cx, cy, min(rx, ry) * .72)]
    lobes = count or max(7, int((rx + ry) / 14))
    for i in range(lobes):
        a = 2 * math.pi * (i + rng.uniform(-.25, .25)) / lobes
        r = min(rx, ry) * rng.uniform(.32, .45)
        x = cx + math.cos(a) * (rx - r) * rng.uniform(.75, .95)
        y = cy + math.sin(a) * (ry - r) * rng.uniform(.75, .95)
        circles.append((x, y, r))
    return circles


def draw_circles(draw, circles, value=255):
    for x, y, r in circles:
        for wx in wrapped(x):
            draw.ellipse(((wx - r) * SS, (y - r) * SS, (wx + r) * SS, (y + r) * SS), fill=value)


def draw_polygon(draw, points, value=255):
    for offset in (-WIDTH, 0, WIDTH):
        draw.polygon(scaled([(x + offset, y) for x, y in points]), fill=value)


# ---------------------------------------------------------------- styling
class Palette:
    def __init__(self, base, light, dark, ink, ink_alpha):
        self.base, self.light, self.dark = rgb(base), rgb(light), rgb(dark)
        self.ink, self.ink_alpha = rgb(ink), ink_alpha


def shade_element(image, mask, palette, light_dir=(-1, -1), detail=1.0, ink_width=1):
    """Flat cel fill, a lit rim toward the sun and a darker underside."""
    fill(image, palette.base, mask)
    lit = ImageChops.subtract(mask, shifted(mask, -light_dir[0] * 7, -light_dir[1] * 7))
    fill(image, palette.light, lit.filter(ImageFilter.GaussianBlur(SS)), round(200 * detail))
    shadow = ImageChops.subtract(mask, shifted(mask, light_dir[0] * 14, light_dir[1] * 14))
    fill(image, palette.dark, shadow.filter(ImageFilter.GaussianBlur(SS)), round(190 * detail))
    if palette.ink_alpha:
        fill(image, palette.ink, ring(mask, ink_width * SS // 2 or 1), palette.ink_alpha)


def hatch(image, mask, palette, rng, count, length=14, alpha=120):
    """Short parallel ink strokes, as on the stage's trunks and cliffs."""
    strokes = Image.new('L', image.size, 0)
    draw = ImageDraw.Draw(strokes)
    box = mask.getbbox()
    if not box:
        return
    pixels = mask.load()
    for _ in range(count * 6):
        x = rng.uniform(box[0], box[2] - 1)
        y = rng.uniform(box[1], box[3] - 1)
        if not pixels[int(x), int(y)]:
            continue
        for k in range(rng.randint(2, 3)):
            ox = x + k * 4 * SS
            draw.line((ox, y, ox + length * .35 * SS, y + length * SS), fill=255, width=SS)
        count -= 1
        if count <= 0:
            break
    fill(image, palette.ink, ImageChops.multiply(strokes, mask), alpha)


def gradient(top, bottom, stops=None):
    image = Image.new('RGBA', (WIDTH * SS, HEIGHT * SS))
    draw = ImageDraw.Draw(image)
    stops = stops or [(0, top), (1, bottom)]
    for y in range(HEIGHT * SS):
        t = y / (HEIGHT * SS - 1)
        for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
            if t0 <= t <= t1:
                u = (t - t0) / (t1 - t0)
                color = tuple(round(a + (b - a) * u) for a, b in zip(c0, c1))
                break
        draw.line((0, y, WIDTH * SS, y), fill=color + (255,))
    return image


# ---------------------------------------------------------------- layers
def sky():
    # Clear blue overhead, paling into a bright haze near the forest floor.
    image = gradient(None, None, [(0, rgb('#5f9fd8')), (.4, rgb('#8fc0e8')),
                                  (.72, rgb('#c4e0f3')), (1, rgb('#b2d4ea'))])
    rng = random.Random(1)
    mist = canvas('L')
    draw = ImageDraw.Draw(mist)
    for _ in range(14):
        x, y = rng.uniform(0, WIDTH), rng.uniform(420, 760)
        rx, ry = rng.uniform(160, 340), rng.uniform(26, 60)
        for wx in wrapped(x):
            draw.ellipse(((wx - rx) * SS, (y - ry) * SS, (wx + rx) * SS, (y + ry) * SS), fill=150)
    fill(image, rgb('#eef6fb'), mist.filter(ImageFilter.GaussianBlur(40 * SS)), 200)
    return image


def tree_row(seed, palette, count, trunk_width, canopy_y, canopy_size, ground_y,
             ink_width=1, detail=1.0, hatching=0, vines=0, blur=0, leaf_palette=None):
    leaf_palette = leaf_palette or palette
    rng = random.Random(seed)
    image = canvas()
    spacing = WIDTH / count
    elements = []
    for i in range(count):
        x = (i + rng.uniform(.15, .85)) * spacing
        width = trunk_width * rng.uniform(.75, 1.25)
        top = canopy_y + rng.uniform(-40, 40)
        lean = rng.uniform(-1, 1) * width * 1.2
        rx = canopy_size[0] * rng.uniform(.8, 1.2)
        ry = canopy_size[1] * rng.uniform(.8, 1.2)
        elements.append((rng.random(), x, width, top, lean, rx, ry))
    # Ground haze/undergrowth band shared by the whole row.
    ground = canvas('L')
    gdraw = ImageDraw.Draw(ground)
    edge = [(x, ground_y + 14 * math.sin(x / WIDTH * 2 * math.pi * 5 + seed)
             + 8 * math.sin(x / WIDTH * 2 * math.pi * 13)) for x in range(0, WIDTH + 1, 8)]
    gdraw.polygon(scaled(edge + [(WIDTH, HEIGHT), (0, HEIGHT)]), fill=255)
    bushes = []
    for _ in range(count * 3):
        bushes += canopy_circles(rng.uniform(0, WIDTH), ground_y - 4, 34, 24, rng, count=5)
    draw_circles(gdraw, bushes)
    for depth, x, width, top, lean, rx, ry in sorted(elements):
        mask = canvas('L')
        draw = ImageDraw.Draw(mask)
        draw_polygon(draw, trunk_shape(x, ground_y + 30, top + ry * .3, width, lean, rng))
        for side in (-1, 1):
            angle = math.pi / 2 + side * rng.uniform(.5, .9)
            draw_polygon(draw, branch_shape(x + lean * .7, top + ry * .9, rx * .7, angle, width * .45))
        trunk_mask = mask.copy()
        foliage = canvas('L')
        draw_circles(ImageDraw.Draw(foliage), canopy_circles(x + lean, top, rx, ry, rng))
        trunk_layer = canvas()
        shade_element(trunk_layer, trunk_mask, palette, detail=detail * .8, ink_width=ink_width)
        if hatching:
            hatch(trunk_layer, trunk_mask, palette, rng, hatching, length=16)
        image.alpha_composite(trunk_layer)
        leaf_layer = canvas()
        shade_element(leaf_layer, foliage, leaf_palette, detail=detail, ink_width=ink_width)
        image.alpha_composite(leaf_layer)
        for _ in range(vines):
            vx = x + lean + rng.uniform(-rx * .6, rx * .6)
            vy = top + ry * rng.uniform(.3, .6)
            draw_vine(image, vx, vy, rng.uniform(60, 180), leaf_palette, rng, ink_width)
    ground_layer = canvas()
    shade_element(ground_layer, ground, leaf_palette, light_dir=(0, -1), detail=detail, ink_width=ink_width)
    image.alpha_composite(ground_layer)
    if blur:
        image = image.filter(ImageFilter.GaussianBlur(blur * SS))
    return image


def draw_vine(image, x, y, length, palette, rng, ink_width):
    layer = Image.new('L', image.size, 0)
    draw = ImageDraw.Draw(layer)
    sway = rng.uniform(-18, 18)
    points = [(x + sway * math.sin(t * math.pi) + 6 * math.sin(t * 9), y + length * t)
              for t in (k / 20 for k in range(21))]
    for offset in (-WIDTH, 0, WIDTH):
        draw.line(scaled([(px + offset, py) for px, py in points]), fill=255, width=3 * SS, joint='curve')
        if rng.random() < .5:
            ex, ey = points[-1]
            r = rng.uniform(7, 12)
            draw.ellipse(((ex + offset - r) * SS, ey * SS, (ex + offset + r) * SS, (ey + 2 * r) * SS),
                         outline=255, width=3 * SS)
    fill(image, palette.ink, ring(layer, max(1, ink_width * SS // 2)), palette.ink_alpha)
    fill(image, palette.base, layer)
    # Small leaves along the vine.
    leaves = Image.new('L', image.size, 0)
    ldraw = ImageDraw.Draw(leaves)
    for px, py in points[4::6]:
        side = rng.choice((-1, 1))
        for offset in (-WIDTH, 0, WIDTH):
            x0, x1 = sorted((px + offset + side * 2, px + offset + side * 11))
            ldraw.ellipse((x0 * SS, (py - 3) * SS, x1 * SS, (py + 3) * SS), fill=255)
    shade_element(image, leaves, palette, detail=.6, ink_width=ink_width)


def foreground():
    # The nearest trees keep their own colors (bark and leaves), only a little
    # deeper than the stage so the playable terrain still reads in front.
    bark = Palette('#6a5241', '#86684f', '#523f33', '#1c1713', 220)
    leaves = Palette('#4d6e45', '#688c55', '#3b5638', '#151d13', 220)
    palette = bark
    rng = random.Random(55)
    image = canvas()
    # Big trunks behind the hanging canopy.
    for x in (210, 860, 1430):
        x += rng.uniform(-40, 40)
        mask = canvas('L')
        draw = ImageDraw.Draw(mask)
        width = rng.uniform(80, 110)
        draw_polygon(draw, trunk_shape(x, HEIGHT - 60, 80, width, rng.uniform(-50, 50), rng))
        for side in (-1, 1):
            draw_polygon(draw, branch_shape(x, rng.uniform(200, 300), rng.uniform(160, 230),
                                            math.pi / 2 + side * rng.uniform(.7, 1.0), width * .4))
        layer = canvas()
        shade_element(layer, mask, palette, ink_width=2)
        hatch(layer, mask, palette, rng, 26, length=22, alpha=150)
        image.alpha_composite(layer)
    # Canopy band across the top edge.
    canopy = canvas('L')
    draw = ImageDraw.Draw(canopy)
    draw.rectangle((0, 0, WIDTH * SS, 40 * SS), fill=255)
    circles = []
    for i in range(14):
        circles += canopy_circles(i * WIDTH / 14 + rng.uniform(-20, 20), rng.uniform(40, 90),
                                  rng.uniform(100, 150), rng.uniform(60, 90), rng)
    draw_circles(draw, circles)
    layer = canvas()
    shade_element(layer, canopy, leaves, light_dir=(-.5, 1), ink_width=2)
    image.alpha_composite(layer)
    for _ in range(14):
        draw_vine(image, rng.uniform(0, WIDTH), rng.uniform(90, 150), rng.uniform(90, 260),
                  leaves, rng, 2)
    # Ground with grass tufts along its top.
    ground = canvas('L')
    gdraw = ImageDraw.Draw(ground)
    edge = [(x, HEIGHT - 70 + 10 * math.sin(x / WIDTH * 2 * math.pi * 4)
             + 5 * math.sin(x / WIDTH * 2 * math.pi * 11)) for x in range(0, WIDTH + 1, 8)]
    gdraw.polygon(scaled(edge + [(WIDTH, HEIGHT), (0, HEIGHT)]), fill=255)
    for _ in range(90):
        x, base = rng.uniform(0, WIDTH), HEIGHT - 64
        for k in range(rng.randint(4, 7)):
            bx = x + rng.uniform(-10, 10)
            lean = rng.uniform(-14, 14)
            height = rng.uniform(14, 34)
            blade = [(bx - 2.2, base + 6), (bx - 1 + lean * .5, base - height * .55),
                     (bx + lean, base - height), (bx + 1 + lean * .45, base - height * .5),
                     (bx + 2.2, base + 6)]
            draw_polygon(gdraw, blade)
    layer = canvas()
    shade_element(layer, ground, leaves, light_dir=(0, -1), ink_width=2)
    image.alpha_composite(layer)
    return image


def layers():
    return [
        sky(),
        tree_row(2, Palette('#98bedb', '#b2d0e6', '#88afcd', '#000000', 0),
                 count=16, trunk_width=12, canopy_y=330, canopy_size=(70, 70), ground_y=760, blur=1.4),
        tree_row(3, Palette('#7ba3c3', '#98bcd7', '#6b93b4', '#476884', 60),
                 count=11, trunk_width=20, canopy_y=260, canopy_size=(95, 90), ground_y=800, blur=.6),
        # Nearer row: bark and leaves begin to show through the blue haze.
        tree_row(4, Palette('#6c7d8c', '#879aa8', '#5b6b7a', '#2b3440', 140),
                 count=7, trunk_width=34, canopy_y=190, canopy_size=(125, 110), ground_y=850,
                 hatching=10, vines=1,
                 leaf_palette=Palette('#5b8489', '#76a0a1', '#4b7179', '#26393d', 140)),
        foreground(),
    ]


def grayscale(image):
    gray = ImageOps.grayscale(image).convert('RGBA')
    gray.putalpha(image.getchannel('A'))
    return gray


def main():
    COLOR_FOLDER.mkdir(parents=True, exist_ok=True)
    GRAY_FOLDER.mkdir(parents=True, exist_ok=True)
    for i, image in enumerate(layers(), 1):
        image = image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
        image.save(COLOR_FOLDER / f'layer_{i}.png', optimize=True)
        grayscale(image).save(GRAY_FOLDER / f'layer_{i}.png', optimize=True)


if __name__ == '__main__':
    main()
