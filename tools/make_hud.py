"""Color HUD art in the same inked, parchment style as the key icons.

* hud_socket: a round parchment socket with a dark hollow and two small
  leaves, one per color the character can hold.
* hud_orb_<color>: a glossy color orb that sits in a socket.
* hud_halo_<color>: a soft light around the held orb.
* hud_key_<n>: small number keycaps for switching colors.
* hud_bubble: a parchment speech bubble that shows the color something needs.
* hud_question: the same bubble with a question mark, over a puzzled character.
* hud_gear / hud_gear_hover: the settings button, a parchment cog.
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_ui_icons import (FOLDER, FONT, SS, INK, FACE, FACE_LIGHT, SIDE, SIDE_DARK, LEAF, LEAF_DARK, LEAF_LIGHT, GLOW,
                           mask, paint, ring, finish, keycap, leaf_outline)

ORB_COLORS = {'blue': ((92, 186, 255), (190, 232, 255), (40, 112, 190)),
              'green': ((120, 210, 100), (205, 245, 170), (58, 140, 62)),
              'yellow': ((255, 208, 80), (255, 240, 180), (205, 140, 30))}


def ellipse(size, box):
    m = mask(size)
    ImageDraw.Draw(m).ellipse([v * SS for v in box], fill=255)
    return m


def small_leaf(image, size, tip, base, width):
    shape = mask(size)
    ImageDraw.Draw(shape).polygon([(x * SS, y * SS) for x, y in leaf_outline(tip, base, width)], fill=255)
    paint(image, LEAF, shape)
    paint(image, LEAF_LIGHT, ImageChops.subtract(shape, ImageChops.offset(shape, SS, SS)), 220)
    paint(image, LEAF_DARK, ImageChops.subtract(shape, ImageChops.offset(shape, -SS, -SS)), 200)
    ImageDraw.Draw(image).line([(tip[0] * SS, tip[1] * SS), (base[0] * SS, base[1] * SS)],
                               fill=LEAF_DARK + (255,), width=round(.8 * SS))
    paint(image, INK, ring(shape, SS // 2 + 1))


def socket():
    size = (56, 56)
    image = Image.new('RGBA', (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
    # Two leaves tucked under the lower rim.
    small_leaf(image, size, (4, 46), (20, 42), 5)
    small_leaf(image, size, (52, 46), (36, 42), 5)
    rim = ellipse(size, (6, 5, 50, 49))
    paint(image, SIDE, rim)
    face = ellipse(size, (6, 4, 50, 46))
    paint(image, FACE, face)
    paint(image, FACE_LIGHT, ImageChops.subtract(face, ImageChops.offset(face, 2 * SS, 2 * SS)), 230)
    hollow = ellipse(size, (12, 10, 44, 42))
    paint(image, (92, 84, 66), hollow, 200)
    # Inner shadow: the hollow is deeper at the top.
    paint(image, (52, 46, 36), ImageChops.subtract(hollow, ImageChops.offset(hollow, 0, 3 * SS)), 160)
    paint(image, INK, ring(hollow, SS // 2), 200)
    paint(image, INK, ring(rim, SS // 2 + 1))
    return finish(image, size)


def orb(color):
    size = (40, 40)
    base, light, dark = ORB_COLORS[color]
    image = Image.new('RGBA', (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
    body = ellipse(size, (4, 4, 36, 36))
    paint(image, base, body)
    # Shade the lower right, light the upper left: a little sphere.
    paint(image, dark, ImageChops.subtract(body, ImageChops.offset(body, -5 * SS, -5 * SS))
          .filter(ImageFilter.GaussianBlur(2 * SS)), 230)
    lit = ellipse(size, (8, 7, 26, 23)).filter(ImageFilter.GaussianBlur(3 * SS))
    paint(image, light, ImageChops.multiply(lit, body), 230)
    paint(image, (255, 255, 255), ellipse(size, (11, 10, 18, 16)), 235)
    paint(image, (255, 255, 255), ellipse(size, (24, 26, 27, 29)), 150)
    paint(image, INK, ring(body, SS // 2 + 1))
    return finish(image, size)


def halo(color):
    size = (80, 80)
    image = Image.new('RGBA', (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
    soft = ellipse(size, (14, 14, 66, 66)).filter(ImageFilter.GaussianBlur(9 * SS))
    paint(image, ORB_COLORS[color][1], soft, 255)
    return finish(image, size)


def bubble(mark=None):
    """A parchment bubble with a tail pointing down at what was clicked, or
    with an inked `mark` (the character's puzzled question mark)."""
    size = (56, 64)
    image = Image.new('RGBA', (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
    shape = mask(size)
    draw = ImageDraw.Draw(shape)
    draw.ellipse([4 * SS, 3 * SS, 52 * SS, 51 * SS], fill=255)
    draw.polygon([(20 * SS, 46 * SS), (36 * SS, 46 * SS), (27 * SS, 61 * SS)], fill=255)
    shape = shape.filter(ImageFilter.GaussianBlur(SS * .5)).point(lambda v: 255 if v > 110 else 0)
    paint(image, FACE, shape)
    paint(image, SIDE, ImageChops.subtract(shape, ImageChops.offset(shape, -2 * SS, -3 * SS)), 200)
    paint(image, FACE_LIGHT, ImageChops.subtract(shape, ImageChops.offset(shape, 2 * SS, 2 * SS)), 230)
    paint(image, INK, ring(shape, SS // 2 + 1))
    if mark:
        font = ImageFont.truetype(str(FONT), 36 * SS)
        ImageDraw.Draw(image).text((28 * SS, 28 * SS), mark, font=font, fill=INK + (255,), anchor='mm')
    return finish(image, size)


def gear(hover):
    """A parchment cog with eight teeth and a hollow centre."""
    size = (48, 48)
    image = Image.new('RGBA', (size[0] * SS, size[1] * SS), (0, 0, 0, 0))
    c = 24 * SS
    shape = mask(size)
    draw = ImageDraw.Draw(shape)
    draw.ellipse([c - 15 * SS, c - 15 * SS, c + 15 * SS, c + 15 * SS], fill=255)
    for k in range(8):
        a = k * math.pi / 4
        pts = []
        for da, r in ((-.2, 13), (-.13, 21), (.13, 21), (.2, 13)):
            pts.append((c + math.cos(a + da) * r * SS, c + math.sin(a + da) * r * SS))
        draw.polygon(pts, fill=255)
    shape = shape.filter(ImageFilter.GaussianBlur(SS * .6)).point(lambda v: 255 if v > 120 else 0)
    hole = ellipse(size, (17, 17, 31, 31))
    shape = ImageChops.subtract(shape, hole)
    if hover:
        paint(image, GLOW, shape.filter(ImageFilter.MaxFilter(5 * SS + 1)).filter(ImageFilter.GaussianBlur(2 * SS)), 200)
    paint(image, SIDE, shape)
    face = ImageChops.subtract(shape, ImageChops.offset(shape, 0, -2 * SS))
    paint(image, (255, 252, 242) if hover else FACE, ImageChops.subtract(shape, face))
    paint(image, FACE_LIGHT, ImageChops.subtract(shape, ImageChops.offset(shape, 2 * SS, 2 * SS)), 230)
    paint(image, SIDE_DARK, face, 200)
    # A thin inner ring around the hollow, like the HUD sockets.
    paint(image, INK, ring(hole, SS // 2), 220)
    paint(image, INK, ring(shape, SS // 2 + 1))
    return finish(image, size)


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    socket().save(FOLDER / 'hud_socket.png')
    for color in ORB_COLORS:
        orb(color).save(FOLDER / f'hud_orb_{color}.png')
        halo(color).save(FOLDER / f'hud_halo_{color}.png')
    for n in '123':
        keycap(n, 40, False).save(FOLDER / f'hud_key_{n}.png')
    bubble().save(FOLDER / 'hud_bubble.png')
    bubble('?').save(FOLDER / 'hud_question.png')
    gear(False).save(FOLDER / 'hud_gear.png')
    gear(True).save(FOLDER / 'hud_gear_hover.png')


if __name__ == '__main__':
    main()
