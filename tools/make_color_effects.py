"""Glowing motes, sparkles and rings used when colors move or change."""
from pathlib import Path
import math

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / 'image/effects'
COLORS = {'blue': (92, 186, 255), 'green': (132, 222, 112), 'yellow': (255, 214, 92)}
SS = 4


def radial(size, color, core=.25, falloff=1.6):
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    pixels = image.load()
    c = (size - 1) / 2
    for y in range(size):
        for x in range(size):
            d = min(1, math.hypot(x - c, y - c) / c)
            white = max(0, 1 - d / core)
            rgb = tuple(round(v + (255 - v) * white) for v in color)
            pixels[x, y] = rgb + (round(255 * (1 - d) ** falloff),)
    return image


def mote(color):
    return radial(32, color, core=.32, falloff=1.1)


def sparkle(color):
    size = 32 * SS
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    c = size / 2
    for angle, length, width in ((0, .48, .09), (math.pi / 2, .48, .09),
                                 (math.pi / 4, .26, .06), (-math.pi / 4, .26, .06)):
        dx, dy = math.cos(angle), math.sin(angle)
        nx, ny = -dy, dx
        l, w = length * size, width * size
        draw.polygon([(c + dx * l, c + dy * l), (c + nx * w, c + ny * w),
                      (c - dx * l, c - dy * l), (c - nx * w, c - ny * w)], fill=color + (255,))
    image = image.filter(ImageFilter.GaussianBlur(SS * .6))
    core = radial(size // 3, (255, 255, 255), core=.6, falloff=1.2)
    image.alpha_composite(core, (size // 2 - core.width // 2, size // 2 - core.height // 2))
    return image.resize((32, 32), Image.Resampling.LANCZOS)


def ring(color):
    size = 128 * SS
    image = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    m = 8 * SS
    draw.ellipse((m, m, size - m, size - m), outline=color + (255,), width=10 * SS)
    image = image.filter(ImageFilter.GaussianBlur(2.5 * SS))
    bright = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(bright).ellipse((m + 2 * SS, m + 2 * SS, size - m - 2 * SS, size - m - 2 * SS),
                                   outline=(255, 255, 255, 170), width=2 * SS)
    image.alpha_composite(bright.filter(ImageFilter.GaussianBlur(SS * .7)))
    return image.resize((128, 128), Image.Resampling.LANCZOS)


def main():
    for name, color in COLORS.items():
        mote(color).save(FOLDER / f'color_mote_{name}.png')
        sparkle(color).save(FOLDER / f'color_spark_{name}.png')
        ring(color).save(FOLDER / f'color_ring_{name}.png')


if __name__ == '__main__':
    main()
