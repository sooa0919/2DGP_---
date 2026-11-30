"""Build soft procedural lighting textures without repainting map assets."""
from pathlib import Path
import math

import numpy as np
from PIL import Image, ImageChops, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent


def main():
    folder = ROOT / 'image/effects'
    folder.mkdir(exist_ok=True)
    shade = Image.new('RGBA', (512, 288))
    pixels = []
    for y in range(288):
        for x in range(512):
            radius = min(1, math.hypot((x-256)/320, (y-144)/220))
            pixels.append((10, 32, 18, round(42 + 65 * radius ** 1.55)))
    shade.putdata(pixels)
    shade.save(folder / 'forest_shade.png')
    with Image.open(ROOT / 'image/background/tile/object.png') as source:
        objects = source.convert('RGBA').resize((1024, 252), Image.Resampling.LANCZOS)
    with Image.open(ROOT / 'image/background/tile/tile.png') as source:
        terrain = source.convert('RGBA').resize((4096, 1008), Image.Resampling.LANCZOS)
    receivers = terrain.getchannel('A')
    coarse_ground = np.asarray(receivers.resize((1024, 252), Image.Resampling.BOX), dtype=float)/255
    blockers = np.asarray(objects.getchannel('A'), dtype=float)/255 * (1-coarse_ground)
    field = np.zeros((252, 1024), dtype=float)
    # Sun enters from the upper left. Actual tree/rock silhouettes project
    # down-right in world space; camera movement never detaches their shadows.
    for distance in range(1, 193):
        dx, dy = round(distance*.55), distance
        strength = .48 * (1-distance/193) ** .65
        shifted = blockers[:-dy, :1024-dx] if dx else blockers[:-dy, :]
        target = field[dy:, dx:] if dx else field[dy:, :]
        np.maximum(target, shifted*strength, out=target)
    alpha = Image.fromarray(np.rint(field*255).astype('uint8')).resize((4096, 1008), Image.Resampling.LANCZOS)
    alpha = ImageChops.multiply(alpha.filter(ImageFilter.GaussianBlur(5)), receivers)
    shadow = Image.new('RGBA', (4096, 1008), (6, 18, 10, 0))
    shadow.putalpha(alpha)
    for i in range(4):
        shadow.crop((i*1024, 0, (i+1)*1024, 1008)).save(folder / f'forest_object_shadow_{i}.png')
    sun = Image.new('RGBA', (256, 512))
    pixels = []
    for y in range(512):
        t = y / 511
        center, width = 65 + 110 * t, 11 + 34 * t
        for x in range(256):
            profile = math.exp(-.5 * ((x-center)/width) ** 2)
            alpha = round(225 * profile * (1-t) ** .5)
            pixels.append((228, 242, 186, alpha))
    sun.putdata(pixels)
    sun.save(folder / 'forest_sunray.png')
    gray_sun = ImageOps.grayscale(sun).convert('RGBA')
    gray_sun.putalpha(sun.getchannel('A'))
    gray_sun.save(folder / 'forest_sunray_gray.png')
    for name, color in (('yellow', (255, 238, 137)), ('blue', (143, 241, 255)),
                        ('green', (151, 242, 156)), ('neutral', (220, 230, 218)),
                        ('white', (230, 230, 230))):
        glow = Image.new('RGBA', (128, 128))
        pixels = []
        for y in range(128):
            for x in range(128):
                radius = min(1, math.hypot(x-63.5, y-63.5)/63.5)
                core = max(0, 1-radius*3)
                rgb = tuple(round(c + (255-c) * core * .65) for c in color)
                pixels.append((*rgb, round(200 * (1-radius) ** 2.3)))
        glow.putdata(pixels)
        glow.save(folder / f'forest_glow_{name}.png')


if __name__ == '__main__':
    main()
