"""Art for the tutorial stage, in stage one's inked, cel-shaded style.

Writes image/background/tutorial/:
* terrain_<i>.png / terrain_<i>_gray.png: grassy earth for code/tutorial_stage.py's
  TERRAIN and HANGING, in 1024px wide chunks.
* ice_wall.png, wall_flow_<f>.png: the water wall, frozen and flowing.
* pool_ice.png, pool_water_<f>.png: the pool, frozen and liquid.
* light_on.png, light_off.png: a light platform, lit and waiting.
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
FRAMES = 6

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


def wobble(rng, n, amp, scale):
    """Smooth random offsets: a few summed sines."""
    waves = [(rng.uniform(.5, 1.5) / scale, rng.uniform(0, 6.3), rng.uniform(.4, 1)) for _ in range(3)]
    return [amp * sum(a * math.sin(f * i + p) for f, p, a in waves) / 1.6 for i in range(n)]


def earth_block(rect, rng, grass=True, hanging=False):
    """One block as an RGBA image and its world (left, top) corner."""
    margin = 24
    left, bottom, right, top = rect.left, rect.bottom, rect.right, rect.top
    if bottom <= 0:
        bottom = -margin  # Runs off the bottom of the world.
    if hanging:
        top = T.HEIGHT + margin
    w, h = (right - left + margin * 2), (top - bottom + margin * 2)
    W, H = w * SS, h * SS

    def px(x, y):  # World to local supersampled pixels.
        return (x - left + margin) * SS, (top + margin - y) * SS

    # The silhouette: slightly uneven sides and top.
    side_l = wobble(rng, h + 1, 2.2, 30)
    side_r = wobble(rng, h + 1, 2.2, 30)
    top_edge = wobble(rng, w + 1, 1.2, 40)
    poly = []
    for i in range(0, right - left + 1, 4):
        poly.append(px(left + i, top + (0 if hanging else top_edge[i])))
    for j in range(0, top - bottom + 1, 4):
        poly.append(px(right + side_r[j], top - j))
    if hanging:
        # A ragged lower edge with drooping clumps.
        for i in range(right - left, -1, -4):
            droop = 6 * max(0, math.sin(i * .09 + rng.uniform(0, .2))) ** 3
            poly.append(px(left + i, bottom - droop + wobble(rng, 1, 1, 1)[0]))
    else:
        poly += [px(right, bottom), px(left, bottom)]
    for j in range(top - bottom, -1, -4):
        poly.append(px(left + side_l[j], top - j))
    body = Image.new('L', (W, H), 0)
    ImageDraw.Draw(body).polygon(poly, fill=255)

    # Earth: lighter under the grass, darker with depth, with a soft grain.
    rows = np.arange(H)[:, None] / SS
    if hanging:
        # Lit from below where it is seen; darker up into the canopy.
        depth = .2 + .35 * np.clip(1 - rows / h, 0, 1)
    else:
        depth = .65 * np.clip((rows - margin) / 420.0, 0, 1)
    rgb = np.array(EARTH_TOP, float) * (1 - depth[..., None]) + np.array(EARTH_DEEP, float) * depth[..., None]
    rgb = np.broadcast_to(rgb, (H, W, 3)).copy()
    # Rounded form: lighter on the left, a darker band along the right side.
    cols = np.arange(W)[None, :] / SS
    across = np.clip((cols - margin) / max(1, right - left), 0, 1)
    rgb *= (1.04 - .1 * across - .12 * np.clip(1 - (right - left + margin - cols) / 14, 0, 1))[..., None]
    grain = Image.effect_noise((W // 3 + 1, H // 3 + 1), 30).resize((W, H), Image.BILINEAR)
    rgb += (np.asarray(grain, float)[..., None] - 128) * .09
    earth = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')
    image = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    paint(image, (0, 0, 0), body, 0)
    image.paste(earth, (0, 0), body)
    draw = ImageDraw.Draw(image)
    # Hatching in small clusters, like stage one's cliffs.
    seen_top = min(top, T.HEIGHT)
    seen_bottom = max(bottom, 0)
    for _ in range(max(2, (right - left) * (seen_top - seen_bottom) // 7000)):
        cx = rng.uniform(left + 10, right - 10)
        cy = rng.uniform(seen_bottom + 12, seen_top - (30 if grass else 10))
        for k in range(rng.randint(3, 6)):
            x0, y0 = px(cx + k * 5, cy - k * 1.5)
            length = rng.uniform(8, 16) * SS
            draw.line([(x0, y0), (x0 + length * .8, y0 - length * .35)], fill=HATCH + (120,), width=SS)
    # A few stones bedded in the larger faces.
    for _ in range((right - left) * (seen_top - seen_bottom) // 40000):
        sx, sy = px(rng.uniform(left + 20, right - 20), rng.uniform(seen_bottom + 20, seen_top - 40))
        rw, rh = rng.uniform(7, 14) * SS, rng.uniform(5, 9) * SS
        draw.ellipse([sx - rw, sy - rh, sx + rw, sy + rh], fill=(146, 130, 108, 255), outline=INK + (200,), width=SS)
        draw.arc([sx - rw * .7, sy - rh * .8, sx + rw * .5, sy + rh * .2], 190, 300, fill=(184, 170, 146, 255), width=SS)
    clip = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    clip.paste(image, (0, 0), body)
    image = clip

    shape = body.copy()
    if grass:
        cap = Image.new('L', (W, H), 0)
        under = wobble(rng, w + 1, 3, 18)
        pts = [px(left - 4, top + 3)]
        for i in range(-4, right - left + 5, 3):
            pts.append(px(left + i, top + top_edge[max(0, min(i, len(top_edge) - 1))] + 1))
        pts.append(px(right + 4, top + 3))
        for i in range(right - left + 4, -5, -3):
            ii = max(0, min(i, len(under) - 1))
            drip = 0
            if i < 10 or i > right - left - 10:
                drip = 6 + 4 * math.sin(i)  # Grass spills over the edges.
            pts.append(px(left + i, top - 15 - under[ii] - drip))
        ImageDraw.Draw(cap).polygon(pts, fill=255)
        paint(image, GRASS, cap)
        lit = ImageChops.subtract(cap, ImageChops.offset(cap, 0, 4 * SS))
        paint(image, GRASS_LIGHT, lit, 230)
        shade = ImageChops.subtract(cap, ImageChops.offset(cap, 0, -3 * SS))
        paint(image, GRASS_SHADE, shade, 220)
        # Blades poking up from the top edge.
        blades = Image.new('L', (W, H), 0)
        bd = ImageDraw.Draw(blades)
        x = left + rng.uniform(6, 30)
        while x < right - 8:
            h_blade = rng.uniform(6, 12)
            lean = rng.choice((-1, 1)) * rng.uniform(3, 6)
            base_y = top + top_edge[int(x - left)]
            # A curved blade: wide at the root, bending to a fine tip.
            bd.polygon([px(x - 2.2, base_y), px(x + lean * .3, base_y + h_blade * .6),
                        px(x + lean, base_y + h_blade), px(x + lean * .2, base_y + h_blade * .45),
                        px(x + 1.8, base_y)], fill=255)
            x += rng.uniform(40, 130)
        paint(image, GRASS, blades)
        paint(image, INK, outline(blades, SS) , 255)
        paint(image, INK, ImageChops.subtract(cap.filter(ImageFilter.MaxFilter(3)), cap), 160)
        shape = ImageChops.lighter(ImageChops.lighter(body, cap), blades)
        # Small light speckles on the grass.
        for _ in range((right - left) // 120):
            sx, sy = px(rng.uniform(left + 10, right - 10), top - rng.uniform(4, 9))
            draw = ImageDraw.Draw(image)
            draw.arc([sx - 6 * SS, sy - 2 * SS, sx + 6 * SS, sy + 2 * SS], 200, 340, fill=GRASS_SHADE + (200,), width=SS)
    if hanging:
        draw = ImageDraw.Draw(image)
        for _ in range((right - left) // 25):
            x = rng.uniform(left + 6, right - 6)
            length = rng.uniform(14, 40)
            x0, y0 = px(x, bottom + 2)
            x1, y1 = px(x + rng.uniform(-6, 6), bottom - length)
            draw.line([(x0, y0), ((x0 + x1) / 2 + 4 * SS, (y0 + y1) / 2), (x1, y1)],
                      fill=(96, 82, 64, 255), width=round(2.5 * SS), joint='curve')
            draw.line([(x0, y0), ((x0 + x1) / 2 + 4 * SS, (y0 + y1) / 2), (x1, y1)],
                      fill=INK + (200,), width=1)
    paint(image, INK, outline(shape, round(1.3 * SS)))
    image = image.resize((w, h), Image.LANCZOS)
    return image, (left - margin, top + margin)


def terrain():
    rng = random.Random(7)
    canvas = Image.new('RGBA', (T.WIDTH, T.HEIGHT), (0, 0, 0, 0))
    # Back to front: tall pieces first so lower steps overlap their feet.
    pieces = sorted(T.TERRAIN, key=lambda p: -p.top) + list(T.HANGING)
    for rect in pieces:
        hanging = rect in T.HANGING
        image, (x, y) = earth_block(rect, rng, grass=not hanging, hanging=hanging)
        canvas.alpha_composite(image, (round(x), round(T.HEIGHT - y)))
    canvas = saturate(canvas)
    for i in range(math.ceil(T.WIDTH / CHUNK)):
        part = canvas.crop((i * CHUNK, 0, min(T.WIDTH, (i + 1) * CHUNK), T.HEIGHT))
        part.save(OUT / f'terrain_{i}.png')
        gray(part).save(OUT / f'terrain_{i}_gray.png')


def ice(size, seed):
    """Frozen water: pale ice with a few cracks and an inked rim."""
    rng = random.Random(seed)
    w, h = size
    W, H = w * SS, h * SS
    image = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    m = Image.new('L', (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle([SS, SS, W - SS - 1, H - SS - 1], radius=5 * SS, fill=255)
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    shade = 205 - 25 * y - 12 * np.abs(x - .35)
    rgb = np.dstack([shade - 8, shade, shade + 10])
    body = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), 'RGB').convert('RGBA')
    image.paste(body, (0, 0), m)
    draw = ImageDraw.Draw(image)
    for _ in range(max(2, w * h // 2500)):
        x0, y0 = rng.uniform(0, W), rng.uniform(0, H)
        pts = [(x0, y0)]
        for _ in range(rng.randint(2, 4)):
            x0 += rng.uniform(-14, 14) * SS
            y0 += rng.uniform(-14, 14) * SS
            pts.append((x0, y0))
        draw.line(pts, fill=(150, 160, 170, 220), width=SS)
    # A bright rim along the top and left.
    paint(image, (240, 246, 250), ImageChops.subtract(m, ImageChops.offset(m, 2 * SS, 2 * SS)), 200)
    paint(image, INK, outline(m, round(1.2 * SS)))
    return image.resize(size, Image.LANCZOS)


def liquid(size, frame, falling):
    """Flowing (falling) or rippling water, translucent with light streaks."""
    w, h = size
    W, H = w * SS, h * SS
    t = frame / FRAMES
    y = np.arange(H)[:, None] / SS
    x = np.arange(W)[None, :] / SS
    if falling:
        streak = .5 + .5 * np.sin(x * .55 + 1.3) * np.sin((y / 26 + t) * 2 * math.pi + x * .2)
        light = .35 + .4 * streak
        alpha = 165 + 40 * streak
    else:
        wave = 2.5 * np.sin(x * .07 + t * 2 * math.pi) + 1.5 * np.sin(x * .13 - t * 2 * math.pi)
        surface = (y < 5 + wave)
        light = .3 + .25 * np.exp(-y / 14) + .45 * surface
        alpha = 150 + 60 * surface + 25 * np.exp(-y / 10)
    blue = np.array([60, 160, 240], float)
    white = np.array([215, 240, 255], float)
    rgb = blue * (1 - light[..., None]) + white * light[..., None]
    rgb = np.broadcast_to(rgb, (H, W, 3))
    a = np.broadcast_to(alpha, (H, W))
    image = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), np.clip(a, 0, 255)]).astype(np.uint8), 'RGBA')
    if falling:
        # Foam where it lands.
        foam = Image.new('L', (W, H), 0)
        d = ImageDraw.Draw(foam)
        rng = random.Random(frame)
        for _ in range(9):
            cx = rng.uniform(0, W)
            r = rng.uniform(5, 11) * SS
            d.ellipse([cx - r, H - r * 1.4, cx + r, H + r * .6], fill=255)
        paint(image, (240, 250, 255), foam.filter(ImageFilter.GaussianBlur(SS)), 230)
    return image.resize(size, Image.LANCZOS)


def light_slab(lit):
    w, h = 95, 14
    pad = 18
    W, H = (w + pad * 2) * SS, (h + pad * 2) * SS
    image = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    m = Image.new('L', (W, H), 0)
    box = [pad * SS, pad * SS, (pad + w) * SS, (pad + h) * SS]
    ImageDraw.Draw(m).rounded_rectangle(box, radius=6 * SS, fill=255)
    if lit:
        paint(image, (255, 220, 110), m.filter(ImageFilter.MaxFilter(9 * SS + 1)).filter(ImageFilter.GaussianBlur(6 * SS)), 200)
        paint(image, (255, 214, 92), m)
        paint(image, (255, 246, 200), ImageChops.subtract(m, ImageChops.offset(m, 0, 4 * SS)), 240)
        paint(image, (220, 160, 40), ImageChops.subtract(m, ImageChops.offset(m, 0, -3 * SS)), 200)
        paint(image, INK, outline(m, round(1.2 * SS)))
    else:
        # A faint dashed outline: something could be here.
        ring = outline(m, round(1.2 * SS))
        dashes = Image.new('L', (W, H), 0)
        d = ImageDraw.Draw(dashes)
        for x in range(0, W, 14 * SS):
            d.rectangle([x, 0, x + 8 * SS, H], fill=255)
        paint(image, (235, 230, 205), ImageChops.multiply(ring, dashes), 190)
        paint(image, (235, 230, 205), m, 28)
    return image.resize((w + pad * 2, h + pad * 2), Image.LANCZOS)


def green_sprouts():
    """Stage one's blue sprout with its orb turned green."""
    for i in range(5):
        src = Image.open(STAGE1 / f'blue_sprout_{i}.png').convert('RGBA')
        a = np.asarray(src).astype(float) / 255
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        out = a.copy()
        blueish = (b > r + .08) & (b > g - .02)
        flat = out.reshape(-1, 4)
        for idx in np.flatnonzero(blueish.ravel()):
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
    inner_top = h - 72  # Where the arch starts curving (from the bottom).

    def P(x, y):  # Local (from bottom-left) to pixels.
        return x * SS, (h - y) * SS

    def block(pts, shade=0):
        c = tuple(max(0, min(255, v + shade)) for v in stone)
        d.polygon([P(*p) for p in pts], fill=c + (255,), outline=INK + (255,))
        d.line([P(*pts[0]), P(*pts[1])], fill=(222, 216, 202, 255), width=SS)

    for side in (0, w - pillar):
        y = 0
        while y < inner_top:
            bh = rng.uniform(18, 26)
            top = min(inner_top, y + bh)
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
    # Keystone gem.
    gx, gy = cx, cy + (r_out + r_in) / 2 + 2
    d.polygon([P(gx, gy + 9), P(gx + 7, gy), P(gx, gy - 9), P(gx - 7, gy)], fill=(255, 214, 92, 255),
              outline=INK + (255,))
    # Ivy down the left pillar.
    for k in range(9):
        lx, ly = 4 + rng.uniform(-3, 10), inner_top + 20 - k * 13
        d.ellipse([*P(lx - 6, ly + 4), *P(lx + 6, ly - 4)], fill=GRASS + (255,), outline=INK + (255,))
    image = image.resize((w, h), Image.LANCZOS)
    image.save(OUT / 'gate.png')
    gray(image).save(OUT / 'gate_gray.png')
    # The light filling the opening.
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


def grass_tufts():
    rng = random.Random(11)
    avoid = [(T.ICE_WALL[0] - 20, T.ICE_WALL[2] + 20), (T.POOL[0] - 10, T.POOL[2] + 10),
             (T.VINE[0] - 10, T.VINE[2] + 10), (T.GATE[0], T.GATE[2])]
    tufts = []
    for rect in T.TERRAIN:
        x = rect.left + rng.uniform(4, 20)
        while x < rect.right - 4:
            covered = any(o is not rect and o.left <= x < o.right and o.top > rect.top for o in T.TERRAIN)
            if not covered and not any(a <= x <= b for a, b in avoid):
                tufts.append({'x': round(x), 'y': rect.top + 4, 'variant': rng.randrange(3),
                              'scale': round(rng.uniform(.85, 1.1), 2), 'flip': rng.random() < .5})
            x += rng.uniform(14, 48)
    (OUT / 'grass_tufts.json').write_text(json.dumps(tufts), encoding='utf-8')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    terrain()
    left, bottom, right, top = T.ICE_WALL
    ice((right - left, top - bottom), 1).save(OUT / 'ice_wall.png')
    left, bottom, right, top = T.POOL
    ice((right - left, top - bottom), 2).save(OUT / 'pool_ice.png')
    for f in range(FRAMES):
        l, b, r, t = T.ICE_WALL
        liquid((r - l, t - b), f, True).save(OUT / f'wall_flow_{f}.png')
        l, b, r, t = T.POOL
        liquid((r - l, t - b), f, False).save(OUT / f'pool_water_{f}.png')
    light_slab(True).save(OUT / 'light_on.png')
    light_slab(False).save(OUT / 'light_off.png')
    green_sprouts()
    gate()
    vine_stem()
    grass_tufts()


if __name__ == '__main__':
    main()
