"""Illustrated key, mouse and cursor art matching the stage's inked style.

Replaces the pixel-art controller sheet: parchment keycaps and a mouse with
thin ink outlines and soft cel shading, a leaf-shaped cursor, and the ring
used for click ripples. Every icon has a resting and a pressed frame.
"""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / 'image/ui/illustrated'
FONT = ROOT / 'fonts/KkakdugiDrafting-v1.003/KkakdugiDrafting-Bold.ttf'
SS = 4  # Supersampling; the saved images are drawn at 2x their on-screen size.

INK = (43, 41, 34)
FACE = (246, 240, 222)
FACE_LIGHT = (255, 252, 242)
SIDE = (203, 191, 160)
SIDE_DARK = (170, 157, 126)
PRESS = (205, 236, 236)  # A cool, misty tint for pressed parts.
GLOW = (120, 205, 235)
CURSOR_HOTSPOT = (6, 6)  # Tip of the pointer within cursor.png, at 1x.
RIPPLE_COLORS = {'neutral': (250, 246, 232), 'blue': (110, 200, 255),
                 'green': (140, 225, 120), 'yellow': (255, 220, 110)}


def mask(size):
    return Image.new('L', (size[0] * SS, size[1] * SS), 0)


def paint(image, color, m, alpha=255):
    layer = Image.new('RGBA', image.size, color + (0,))
    layer.putalpha(m.point(lambda v: v * alpha // 255))
    image.alpha_composite(layer)


def ring(m, width):
    return ImageChops.subtract(m.filter(ImageFilter.MaxFilter(width * 2 + 1)), m)


def rounded(size, box, radius):
    m = mask(size)
    ImageDraw.Draw(m).rounded_rectangle([v * SS for v in box], radius=radius * SS, fill=255)
    return m


def finish(image, size):
    return image.resize((size[0] * 2, size[1] * 2), Image.Resampling.LANCZOS)


def keycap(label, width, pressed):
    """A parchment keycap; pressed caps sink, lose depth and glow softly."""
    size = (width, 40)
    image = Image.new('RGBA', (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
    depth = 2 if pressed else 6
    top = 4 + (6 - depth)
    if pressed:
        halo = rounded(size, (5, top + 1, width - 5, 35), 8).filter(ImageFilter.GaussianBlur(2 * SS))
        paint(image, GLOW, halo, 170)
    body = rounded(size, (3, top, width - 3, 36), 8)
    face = rounded(size, (3, top, width - 3, 36 - depth), 8)
    paint(image, SIDE, body)
    paint(image, SIDE_DARK, ImageChops.subtract(body, ImageChops.offset(body, 0, -2 * SS)), 200)
    paint(image, PRESS if pressed else FACE, face)
    # Light catching the upper-left rim of the face.
    rim = ImageChops.subtract(face, ImageChops.offset(face, 2 * SS, 2 * SS))
    paint(image, FACE_LIGHT, rim, 230)
    paint(image, INK, ring(body, SS // 2 + 1))
    paint(image, INK, ImageChops.subtract(face.filter(ImageFilter.MaxFilter(3)), face)
          .point(lambda v: v if v > 0 else 0), 90)
    draw = ImageDraw.Draw(image)
    centre_y = (top + 36 - depth) / 2 * SS
    if label == 'space':
        y = centre_y + 2 * SS
        draw.line([(width * .3 * SS, y - 5 * SS), (width * .3 * SS, y), (width * .7 * SS, y),
                   (width * .7 * SS, y - 5 * SS)], fill=INK + (255,), width=round(2.2 * SS), joint='curve')
    else:
        font = ImageFont.truetype(str(FONT), 22 * SS)
        draw.text((width / 2 * SS, centre_y + SS), label, font=font, fill=INK + (255,), anchor='mm')
    return finish(image, size)


def mouse(pressed):
    """A rounded mouse with the left button lit when pressed."""
    size = (30, 40)
    image = Image.new('RGBA', (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
    body = mask(size)
    ImageDraw.Draw(body).rounded_rectangle([4 * SS, 3 * SS, 26 * SS, 37 * SS], radius=11 * SS, fill=255)
    paint(image, FACE, body)
    shade = ImageChops.subtract(body, ImageChops.offset(body, -3 * SS, -3 * SS))
    paint(image, SIDE, shade, 220)
    left = mask(size)
    ImageDraw.Draw(left).rectangle([4 * SS, 3 * SS, 15 * SS, 17 * SS], fill=255)
    left = ImageChops.multiply(left, body)
    if pressed:
        paint(image, GLOW, left.filter(ImageFilter.GaussianBlur(SS)), 255)
        paint(image, (200, 240, 255), left.filter(ImageFilter.MinFilter(4 * SS + 1)), 200)
    draw = ImageDraw.Draw(image)
    draw.line([(4 * SS, 17 * SS), (26 * SS, 17 * SS)], fill=INK + (255,), width=round(1.6 * SS))
    draw.line([(15 * SS, 3 * SS), (15 * SS, 17 * SS)], fill=INK + (255,), width=round(1.6 * SS))
    draw.rounded_rectangle([13.6 * SS, 7 * SS, 16.4 * SS, 12 * SS], radius=1.4 * SS, fill=SIDE_DARK + (255,))
    paint(image, INK, ring(body, SS // 2 + 1))
    if pressed:
        # Two tiny strokes showing the click.
        for (x0, y0, x1, y1) in ((1, 5, -2, 2), (5, 1, 4, -2)):
            draw.line([(x0 * SS + 2 * SS, y0 * SS + 2 * SS), (x1 * SS + 2 * SS, y1 * SS + 2 * SS)],
                      fill=INK + (255,), width=round(1.4 * SS))
    return finish(image, size)


LEAF = (150, 186, 92)
LEAF_LIGHT = (198, 222, 140)
LEAF_DARK = (104, 140, 62)
LEAF_HOVER = (178, 224, 110)


def leaf_outline(tip, base, width, steps=24):
    """Points around a leaf from its tip to its base and back."""
    import math
    (tx, ty), (bx, by) = tip, base
    dx, dy = bx - tx, by - ty
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    side_a, side_b = [], []
    for i in range(steps + 1):
        u = i / steps
        # A sharp, slender tip for pointing; fullest a little past the middle.
        half = width * math.sin(math.pi * u) ** 1.1 * (.55 + .45 * min(1, u / .6))
        x, y = tx + dx * u, ty + dy * u
        side_a.append((x + nx * half, y + ny * half))
        side_b.append((x - nx * half * .9, y - ny * half * .9))
    return side_a + side_b[::-1]


def cursor(hover):
    """A leaf pointer; its tip at CURSOR_HOTSPOT is the exact click point."""
    size = (30, 36)
    image = Image.new('RGBA', (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
    tip, base = (6, 6), (20, 27)
    shape = mask(size)
    draw_mask = ImageDraw.Draw(shape)
    draw_mask.polygon([(x * SS, y * SS) for x, y in leaf_outline(tip, base, 7)], fill=255)
    # A short curled stem at the base.
    draw_mask.line([(19 * SS, 26 * SS), (22 * SS, 30 * SS), (25.5 * SS, 31 * SS)],
                   fill=255, width=round(2 * SS), joint='curve')
    shape = shape.filter(ImageFilter.GaussianBlur(SS * .4)).point(lambda v: 255 if v > 110 else 0)
    if hover:
        halo = shape.filter(ImageFilter.MaxFilter(5 * SS + 1)).filter(ImageFilter.GaussianBlur(2 * SS))
        paint(image, GLOW, halo, 190)
    paint(image, LEAF_HOVER if hover else LEAF, shape)
    lit = ImageChops.subtract(shape, ImageChops.offset(shape, 2 * SS, 1 * SS))
    paint(image, LEAF_LIGHT, lit, 230)
    shadow = ImageChops.subtract(shape, ImageChops.offset(shape, -2 * SS, -2 * SS))
    paint(image, LEAF_DARK, shadow, 210)
    draw = ImageDraw.Draw(image)
    # Midrib and a few side veins, inked like the stage's leaves.
    vein = LEAF_DARK + (255,)
    draw.line([(7.5 * SS, 7.5 * SS), (19 * SS, 25.5 * SS)], fill=vein, width=round(1.1 * SS))
    for u, side in ((.35, 1), (.5, -1), (.62, 1), (.75, -1)):
        x, y = 6 + 14 * u, 6 + 21 * u
        ex, ey = (x + 4.2, y - .6) if side > 0 else (x - 3.2, y + 3)
        draw.line([(x * SS, y * SS), (ex * SS, ey * SS)], fill=vein, width=round(.8 * SS))
    paint(image, INK, ring(shape, SS // 2 + 1))
    if hover:
        # A small sparkle beside the tip: something here can take or give color.
        cx, cy = 22 * SS, 7 * SS
        for dx, dy in ((1, 0), (0, 1)):
            draw.line([(cx - dx * 4 * SS, cy - dy * 4 * SS), (cx + dx * 4 * SS, cy + dy * 4 * SS)],
                      fill=(255, 255, 255, 255), width=round(1.6 * SS))
        draw.ellipse([cx - 1.6 * SS, cy - 1.6 * SS, cx + 1.6 * SS, cy + 1.6 * SS], fill=GLOW + (255,))
    return finish(image, size)


def ripple(color):
    size = (64, 64)
    image = Image.new('RGBA', (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
    soft = mask(size)
    ImageDraw.Draw(soft).ellipse([4 * SS, 4 * SS, 60 * SS, 60 * SS], outline=255, width=5 * SS)
    paint(image, color, soft.filter(ImageFilter.GaussianBlur(1.6 * SS)), 200)
    line = mask(size)
    ImageDraw.Draw(line).ellipse([6 * SS, 6 * SS, 58 * SS, 58 * SS], outline=255, width=round(1.2 * SS))
    paint(image, (255, 255, 255), line, 230)
    return finish(image, size)


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    for label, name, width in (('A', 'a', 40), ('D', 'd', 40), ('S', 's', 40), ('space', 'space', 72)):
        for frame in (0, 1):
            keycap(label, width, bool(frame)).save(FOLDER / f'key_{name}_{frame}.png')
    for frame in (0, 1):
        mouse(bool(frame)).save(FOLDER / f'mouse_{frame}.png')
    cursor(False).save(FOLDER / 'cursor.png')
    cursor(True).save(FOLDER / 'cursor_hover.png')
    for name, color in RIPPLE_COLORS.items():
        ripple(color).save(FOLDER / f'ripple_{name}.png')


if __name__ == '__main__':
    main()
