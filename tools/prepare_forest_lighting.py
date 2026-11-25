"""Build soft procedural lighting textures without repainting map assets."""
from pathlib import Path
import math

from PIL import Image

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
    canopy = Image.new('RGBA', (512, 288))
    patches = ((45, 38, 85, 38), (185, 28, 90, 55), (350, 0, 80, 35),
               (475, 70, 85, 65), (100, 230, 70, 45), (330, 260, 120, 40))
    pixels = []
    for y in range(288):
        for x in range(512):
            density = max(math.exp(-.5*((x-cx)/rx)**2-.5*((y-cy)/ry)**2)
                          for cx, cy, rx, ry in patches)
            pixels.append((8, 28, 13, round(42*density)))
    canopy.putdata(pixels)
    canopy.save(folder / 'forest_canopy.png')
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
    for name, color in (('yellow', (255, 238, 137)), ('blue', (143, 241, 255)),
                        ('green', (151, 242, 156)), ('neutral', (220, 230, 218))):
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
