"""Color HUD art in the same inked, parchment style as the key icons.

* hud_socket_big: the centre socket for the held color, with a leafy wreath;
  hud_socket: the small side sockets for the other two colors.
* hud_orb_<color>: a glossy orb that fills a socket's hollow, with something
  of its color inside (waves, bubbles and a droplet; a sprout; a sun).
* hud_halo_<color>: a soft light around the held orb.
* hud_key_<n>: small number keycaps for switching colors.
* hud_question: a parchment speech bubble with a question mark, over a
  puzzled character.
* goal_panel_<left|mid|right>: the translucent objective box, in three slices
  so it stretches to the text; goal_bullet / goal_check mark each goal.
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


def socket(big=False):
    """A round parchment socket around a dark hollow. The big one (for the
    held color) has a leafy wreath; the small ones two tucked leaves."""
    n = 64 if big else 40
    size = (n, n)
    image = Image.new('RGBA', (n * SS, n * SS), (0, 0, 0, 0))
    k = n / 56
    if big:
        # Small leaves fanning out along the lower rim, and two at the top.
        for a, turn in ((150, .35), (178, .35), (206, .35), (334, -.35), (2, -.35), (30, -.35)):
            r = math.radians(a)
            base = (n / 2 + math.cos(r) * n * .4, n / 2 + math.sin(r) * n * .4)
            tip = (n / 2 + math.cos(r + turn) * n * .5, n / 2 + math.sin(r + turn) * n * .5)
            small_leaf(image, size, tip, base, 3.6 * k)
        for side in (-1, 1):
            small_leaf(image, size, (n / 2 + side * 14 * k, 2.5 * k), (n / 2 + side * 3 * k, 7 * k), 3.4 * k)
    else:
        small_leaf(image, size, (4 * k, 46 * k), (20 * k, 42 * k), 5 * k)
        small_leaf(image, size, (52 * k, 46 * k), (36 * k, 42 * k), 5 * k)
    rim = ellipse(size, (6 * k, 5 * k, n - 6 * k, n - 5 * k))
    paint(image, SIDE, rim)
    face = ellipse(size, (6 * k, 4 * k, n - 6 * k, n - 8 * k))
    paint(image, FACE, face)
    paint(image, FACE_LIGHT, ImageChops.subtract(face, ImageChops.offset(face, 2 * SS, 2 * SS)), 230)
    if big:  # Little studs around the rim, like a carved setting.
        d = ImageDraw.Draw(image)
        c, rr = n / 2, n / 2 - 8.2 * k
        for a in range(0, 360, 30):
            r = math.radians(a + 15)
            x, y = c + math.cos(r) * rr, c - 1.5 * k + math.sin(r) * rr
            d.ellipse([(x - .9) * SS, (y - .9) * SS, (x + .9) * SS, (y + .9) * SS], fill=SIDE_DARK + (255,))
    hollow = ellipse(size, HOLLOW_BIG if big else HOLLOW_SMALL)
    paint(image, (92, 84, 66), hollow, 210)
    paint(image, (52, 46, 36), ImageChops.subtract(hollow, ImageChops.offset(hollow, 0, 3 * SS)), 160)
    paint(image, INK, ring(hollow, SS // 2), 200)
    paint(image, INK, ring(rim, SS // 2 + 1))
    return finish(image, size)


# The hollow each orb fills, in socket coordinates (64 and 40 px sockets).
HOLLOW_BIG = (12, 10.5, 52, 50.5)
HOLLOW_SMALL = (8.6, 7.1, 31.4, 29.9)


def radial(size, center, radius, inner, outer, power=1.0):
    import numpy as np
    W, H = size[0] * SS, size[1] * SS
    yy, xx = np.mgrid[0:H, 0:W]
    t = np.clip(np.hypot(xx - center[0] * SS, yy - center[1] * SS) / (radius * SS), 0, 1) ** power
    rgb = np.array(inner, float) * (1 - t[..., None]) + np.array(outer, float) * t[..., None]
    out = np.zeros((H, W, 4), np.uint8)
    out[..., :3] = rgb.astype(np.uint8)
    out[..., 3] = 255
    return Image.fromarray(out, 'RGBA')


def orb(color):
    """A glossy orb that fills its socket, with something of its color inside:
    waves and bubbles for blue, a sprout for green, a sun for yellow."""
    n = 64
    size = (n, n)
    base, light, dark = ORB_COLORS[color]
    body = ellipse(size, (2, 2, n - 2, n - 2))
    sphere = radial(size, (n * .38, n * .34), n * .72, light, dark, 1.1)
    image = Image.new('RGBA', (n * SS, n * SS), (0, 0, 0, 0))
    image.paste(sphere, (0, 0), body)
    detail = Image.new('RGBA', image.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(detail)

    def P(x, y):
        return x * SS, y * SS

    if color == 'blue':
        below = mask(size)
        ImageDraw.Draw(below).polygon([P(x, 40 + 2.4 * math.sin(x / 5.5)) for x in range(0, n + 1, 2)]
                                      + [P(n, n), P(0, n)], fill=255)
        paint(detail, (30, 90, 170), below, 80)
        for row, (y, amp, alpha) in enumerate(((40, 2.4, 190), (47, 2.0, 150), (54, 1.6, 120))):
            pts = [P(x, y + amp * math.sin(x / 5.5 + row * 1.3)) for x in range(0, n + 1, 2)]
            d.line(pts, fill=(225, 245, 255, alpha), width=round(1.6 * SS), joint='curve')
        for bx, by, r in ((20, 31, 2.6), (26, 22, 1.8), (44, 28, 2.2), (38, 14, 1.4), (48, 37, 1.5)):
            d.ellipse([*P(bx - r, by - r), *P(bx + r, by + r)], outline=(235, 250, 255, 220), width=round(.9 * SS))
            d.ellipse([*P(bx - r * .5, by - r * .6), *P(bx - r * .1, by - r * .2)], fill=(255, 255, 255, 230))
        # A droplet at the heart.
        drop = mask(size)
        pts = []
        for j in range(25):
            a = j / 24 * 2 * math.pi
            r = 6.5 * (1 - .55 * max(0.0, math.cos(a)) ** 3)
            pts.append(P(33 + math.sin(a) * r * .95, 30 - math.cos(a) * r * 1.2))
        pts = [P(33, 18)] + pts[3:-3]
        ImageDraw.Draw(drop).polygon(pts, fill=255)
        paint(detail, (200, 238, 255), drop, 230)
        paint(detail, (40, 110, 190), ring(drop, SS // 2 + 1), 230)
        d.ellipse([*P(30, 27), *P(32.5, 31)], fill=(255, 255, 255, 240))
    elif color == 'green':
        stem = [(32, 60), (31, 50), (33, 41), (32, 33), (30, 27)]
        d.line([P(*q) for q in stem], fill=(40, 105, 45, 255), width=round(2.6 * SS), joint='curve')
        for tip, base_pt, w in (((13, 31), (31, 41), 5.5), ((51, 25), (33, 35), 6), ((22, 15), (30, 28), 4.2)):
            leaf = mask(size)
            ImageDraw.Draw(leaf).polygon([P(x, y) for x, y in leaf_outline(tip, base_pt, w)], fill=255)
            paint(detail, (150, 225, 110), leaf)
            paint(detail, (215, 250, 175), ImageChops.subtract(leaf, ImageChops.offset(leaf, SS, SS)), 220)
            paint(detail, (40, 105, 45), ring(leaf, SS // 2 + 1), 230)
            d.line([P(*tip), P(*base_pt)], fill=(80, 150, 70, 255), width=SS)
        for mx, my, r in ((17, 46, 1.6), (47, 47, 1.3), (45, 13, 1.2), (12, 20, 1.0)):
            d.ellipse([*P(mx - r, my - r), *P(mx + r, my + r)], fill=(235, 255, 200, 230))
    else:
        c = (32, 33)
        rays = mask(size)
        rd = ImageDraw.Draw(rays)
        for k2 in range(12):
            a = k2 * math.pi / 6 + .2
            long = 25 if k2 % 2 == 0 else 19
            rd.polygon([P(c[0] + math.cos(a - .13) * 11, c[1] + math.sin(a - .13) * 11),
                        P(c[0] + math.cos(a) * long, c[1] + math.sin(a) * long),
                        P(c[0] + math.cos(a + .13) * 11, c[1] + math.sin(a + .13) * 11)], fill=255)
        paint(detail, (255, 248, 200), rays.filter(ImageFilter.GaussianBlur(SS * .6)), 190)
        core = ellipse(size, (c[0] - 11, c[1] - 11, c[0] + 11, c[1] + 11))
        paint(detail, (255, 236, 140), core.filter(ImageFilter.GaussianBlur(SS * 2)), 255)
        sun = ellipse(size, (c[0] - 7, c[1] - 7, c[0] + 7, c[1] + 7))
        paint(detail, (255, 252, 225), sun, 255)
        paint(detail, (230, 160, 40), ring(sun, SS // 2 + 1), 200)
        for sx, sy, r in ((47, 17, 4.5), (17, 47, 3.2), (49, 46, 2.4)):
            star = [P(sx, sy - r), P(sx + r * .25, sy - r * .25), P(sx + r, sy), P(sx + r * .25, sy + r * .25),
                    P(sx, sy + r), P(sx - r * .25, sy + r * .25), P(sx - r, sy), P(sx - r * .25, sy - r * .25)]
            d.polygon(star, fill=(255, 255, 240, 240))
    clipped = Image.new('RGBA', image.size, (0, 0, 0, 0))
    clipped.paste(detail, (0, 0), ImageChops.multiply(detail.getchannel('A'), body))
    image.alpha_composite(clipped)
    # Depth: a dark rim low on the right, then the gloss on top.
    paint(image, dark, ImageChops.multiply(ImageChops.subtract(body, ImageChops.offset(body, -4 * SS, -4 * SS))
                                           .filter(ImageFilter.GaussianBlur(2 * SS)), body), 200)
    gloss = ellipse(size, (10, 6, 34, 22)).filter(ImageFilter.GaussianBlur(2.5 * SS))
    paint(image, (255, 255, 255), ImageChops.multiply(gloss, body), 120)
    paint(image, (255, 255, 255), ellipse(size, (14, 9, 22, 15)), 235)
    paint(image, (255, 255, 255), ellipse(size, (44, 48, 48, 52)), 140)
    paint(image, INK, ring(body, SS // 2 + 1))
    return finish(image, size)


def mixed_orb(first, second):
    """An orb made in the temple's mixer: one color sweeping into the other,
    with two motes chasing each other round its middle."""
    import numpy as np
    n = 64
    size = (n, n)
    body = ellipse(size, (2, 2, n - 2, n - 2))
    a_base, a_light, a_dark = ORB_COLORS[first]
    b_base, b_light, b_dark = ORB_COLORS[second]
    W = n * SS
    yy, xx = np.mgrid[0:W, 0:W] / SS
    # Diagonal sweep from the first color (upper left) to the second.
    t = np.clip(((xx + yy) / (2 * n) - .3) / .4, 0, 1)
    t = t * t * (3 - 2 * t)
    shade = np.clip(np.hypot(xx - n * .38, yy - n * .34) / (n * .72), 0, 1) ** 1.1
    light = np.array(a_light, float) * (1 - t[..., None]) + np.array(b_light, float) * t[..., None]
    dark = np.array(a_dark, float) * (1 - t[..., None]) + np.array(b_dark, float) * t[..., None]
    rgb = light * (1 - shade[..., None]) + dark * shade[..., None]
    sphere = np.zeros((W, W, 4), np.uint8)
    sphere[..., :3] = rgb.astype(np.uint8)
    sphere[..., 3] = 255
    image = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    image.paste(Image.fromarray(sphere, 'RGBA'), (0, 0), body)
    detail = Image.new('RGBA', image.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(detail)
    c = n / 2

    def P(x, y):
        return x * SS, y * SS

    # Two comma-shaped motes swirling around the centre, one of each color.
    for k, (color, glow) in enumerate(((a_light, a_base), (b_light, b_base))):
        turn = k * math.pi
        pts = []
        for j in range(18):
            u = j / 17
            ang = turn + u * 2.4
            r = 6 + 9 * u
            pts.append(P(c + math.cos(ang) * r, c + math.sin(ang) * r))
        d.line(pts, fill=tuple(glow) + (230,), width=round(4.5 * SS), joint='curve')
        d.line(pts, fill=(255, 255, 255, 150), width=round(1.6 * SS), joint='curve')
        hx, hy = c + math.cos(turn) * 6, c + math.sin(turn) * 6
        d.ellipse([*P(hx - 4, hy - 4), *P(hx + 4, hy + 4)], fill=tuple(color) + (255,), outline=INK + (200,))
    for sx, sy, r in ((47, 16, 3.6), (16, 46, 2.6)):
        d.polygon([P(sx, sy - r), P(sx + r * .25, sy - r * .25), P(sx + r, sy), P(sx + r * .25, sy + r * .25),
                   P(sx, sy + r), P(sx - r * .25, sy + r * .25), P(sx - r, sy), P(sx - r * .25, sy - r * .25)],
                  fill=(255, 255, 245, 235))
    clipped = Image.new('RGBA', image.size, (0, 0, 0, 0))
    clipped.paste(detail, (0, 0), ImageChops.multiply(detail.getchannel('A'), body))
    image.alpha_composite(clipped)
    gloss = ellipse(size, (10, 6, 34, 22)).filter(ImageFilter.GaussianBlur(2.5 * SS))
    paint(image, (255, 255, 255), ImageChops.multiply(gloss, body), 120)
    paint(image, (255, 255, 255), ellipse(size, (14, 9, 22, 15)), 235)
    paint(image, INK, ring(body, SS // 2 + 1))
    return finish(image, size)


GOLD, GOLD_LIGHT, GOLD_DARK = (232, 184, 72), (255, 236, 160), (170, 118, 36)


def relic_ring():
    """A golden ring set with small leaves and sparkles: around the HUD's
    middle socket while the held color is a relic's."""
    n = 72
    size = (n, n)
    image = Image.new('RGBA', (n * SS, n * SS), (0, 0, 0, 0))
    outer = ellipse(size, (3, 3, n - 3, n - 3))
    inner = ellipse(size, (8, 8, n - 8, n - 8))
    band = ImageChops.subtract(outer, inner)
    paint(image, GOLD, band)
    paint(image, GOLD_LIGHT, ImageChops.subtract(band, ImageChops.offset(band, SS, SS)), 230)
    paint(image, GOLD_DARK, ImageChops.subtract(band, ImageChops.offset(band, -SS, -SS)), 200)
    paint(image, INK, ring(outer, SS // 2 + 1))
    paint(image, INK, ring(ImageChops.invert(inner), SS // 2 + 1), 200)
    d = ImageDraw.Draw(image)
    c = n / 2
    for k in range(4):  # Diamond studs at the quarters, sparkles between.
        a = k * math.pi / 2
        x, y = c + math.cos(a) * (c - 5.5), c + math.sin(a) * (c - 5.5)
        r = 3.6
        d.polygon([(x * SS, (y - r) * SS), ((x + r * .7) * SS, y * SS), (x * SS, (y + r) * SS),
                   ((x - r * .7) * SS, y * SS)], fill=(255, 250, 225, 255), outline=INK + (255,))
        a += math.pi / 4
        x, y = c + math.cos(a) * (c - 1.5), c + math.sin(a) * (c - 1.5)
        r = 4.2
        d.polygon([(x * SS, (y - r) * SS), ((x + r * .22) * SS, (y - r * .22) * SS), ((x + r) * SS, y * SS),
                   ((x + r * .22) * SS, (y + r * .22) * SS), (x * SS, (y + r) * SS),
                   ((x - r * .22) * SS, (y + r * .22) * SS), ((x - r) * SS, y * SS),
                   ((x - r * .22) * SS, (y - r * .22) * SS)], fill=(255, 248, 200, 240))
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


PANEL_H = 70
PANEL_CAP = 22


def goal_panel():
    """A dark, see-through box with a parchment rim and a leaf at its corner,
    cut into left cap, stretchable middle and right cap."""
    width = PANEL_CAP * 2 + 40
    size = (width, PANEL_H)
    image = Image.new('RGBA', (width * SS, PANEL_H * SS), (0, 0, 0, 0))
    box = mask(size)
    ImageDraw.Draw(box).rounded_rectangle([2 * SS, 2 * SS, (width - 2) * SS, (PANEL_H - 2) * SS],
                                          radius=12 * SS, fill=255)
    paint(image, (28, 33, 26), box, 150)
    paint(image, (255, 252, 236), ImageChops.subtract(box, ImageChops.offset(box, 0, 2 * SS)), 70)
    rim = ring(box, SS)
    paint(image, FACE, ImageChops.subtract(box, box.filter(ImageFilter.MinFilter(2 * SS + 1))), 170)
    paint(image, INK, rim, 200)
    small_leaf(image, size, (3, 18), (14, 7), 4)
    image = finish(image, size)
    s2 = 2
    left = image.crop((0, 0, PANEL_CAP * s2, PANEL_H * s2))
    mid = image.crop((PANEL_CAP * s2 + 10, 0, PANEL_CAP * s2 + 14, PANEL_H * s2))
    right = image.crop(((width - PANEL_CAP) * s2, 0, width * s2, PANEL_H * s2))
    return left, mid, right


def goal_marks():
    size = (20, 20)
    bullet = Image.new('RGBA', (20 * SS, 20 * SS), (0, 0, 0, 0))
    dot = ellipse(size, (4, 4, 16, 16))
    paint(bullet, FACE, dot)
    paint(bullet, LEAF, ellipse(size, (7, 7, 13, 13)))
    paint(bullet, INK, ring(dot, SS // 2 + 1))
    check = Image.new('RGBA', (20 * SS, 20 * SS), (0, 0, 0, 0))
    paint(check, FACE, dot)
    paint(check, INK, ring(dot, SS // 2 + 1))
    d = ImageDraw.Draw(check)
    d.line([(5.5 * SS, 10.5 * SS), (9 * SS, 14 * SS), (16.5 * SS, 4.5 * SS)], fill=LEAF_DARK + (255,),
           width=round(2.6 * SS), joint='curve')
    return finish(bullet, size), finish(check, size)


def main():
    FOLDER.mkdir(parents=True, exist_ok=True)
    socket().save(FOLDER / 'hud_socket.png')
    socket(big=True).save(FOLDER / 'hud_socket_big.png')
    for color in ORB_COLORS:
        orb(color).save(FOLDER / f'hud_orb_{color}.png')
        halo(color).save(FOLDER / f'hud_halo_{color}.png')
    from itertools import combinations
    for first, second in combinations(ORB_COLORS, 2):
        mixed_orb(first, second).save(FOLDER / f'hud_orb_{first}_{second}.png')
    relic_ring().save(FOLDER / 'hud_relic_ring.png')
    for n in '123':
        keycap(n, 40, False).save(FOLDER / f'hud_key_{n}.png')
    bubble('?').save(FOLDER / 'hud_question.png')
    for name, part in zip(('left', 'mid', 'right'), goal_panel()):
        part.save(FOLDER / f'goal_panel_{name}.png')
    bullet, check = goal_marks()
    bullet.save(FOLDER / 'goal_bullet.png')
    check.save(FOLDER / 'goal_check.png')
    # The strike drawn through a finished goal: a parchment stroke, stretched.
    Image.new('RGBA', (4, 4), FACE + (235,)).save(FOLDER / 'goal_strike.png')
    gear(False).save(FOLDER / 'hud_gear.png')
    gear(True).save(FOLDER / 'hud_gear_hover.png')


if __name__ == '__main__':
    main()
