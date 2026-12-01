"""Bits kicked up behind a running character: clipped grass blades.

Small inked slivers in the stage's grass colors (the dust itself reuses
dust_puff.png). Writes image/effects/grass_bit_<i>.png and _gray.png.
"""
from pathlib import Path
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
EFFECTS = ROOT / 'image/effects'
SS = 4
INK = (38, 40, 30)
COLORS = ((166, 180, 104), (196, 206, 128), (128, 148, 78))
SIZE = 14


def blade(color, bend, length):
    W = SIZE * SS
    mask = Image.new('L', (W, W), 0)
    left, right = [], []
    for i in range(9):
        t = i / 8
        x = W / 2 + (t - .5) * length * SS
        y = W / 2 + math.sin(t * math.pi) * bend * SS
        half = (1 - abs(t - .4) / .6) * 1.6 * SS + .3 * SS
        left.append((x, y - half))
        right.append((x, y + half))
    ImageDraw.Draw(mask).polygon(left + right[::-1], fill=255)
    image = Image.new('RGBA', (W, W), (0, 0, 0, 0))
    layer = Image.new('RGBA', (W, W), color + (255,))
    image.paste(layer, (0, 0), mask)
    ink = ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(2 * SS + 1)), mask)
    line = Image.new('RGBA', (W, W), INK + (255,))
    image.paste(line, (0, 0), ink)
    return image.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    for i, (color, bend, length) in enumerate(zip(COLORS, (1.5, -2.0, 2.5), (11, 9, 12))):
        image = blade(color, bend, length)
        image.save(EFFECTS / f'grass_bit_{i}.png')
        gray = ImageOps.grayscale(image).convert('RGBA')
        gray.putalpha(image.getchannel('A'))
        gray.save(EFFECTS / f'grass_bit_{i}_gray.png')


if __name__ == '__main__':
    main()
