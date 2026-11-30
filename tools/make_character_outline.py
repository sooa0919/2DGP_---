"""Ink outline sheets that keep the character readable against the forest.

The character art is soft and pale, close in value to the gray world. Each
sheet gets a matching outline sheet (same cell layout): the silhouette of
every color variant, grown by a few pixels and inked like the stage art.
It is drawn just behind the character with the same frame and flip.
"""
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
CHARACTER = ROOT / 'image/character'
OUT = CHARACTER / 'outline'
CELL = 256
# The sprite is drawn at about a third of its source size, so 4 source
# pixels become a fine ~1.5 pixel line, like the stage's ink.
GROW = 4
INK = (30, 30, 34)

SHEETS = {
    'idle': [CHARACTER / f'idle/idle_{c}.png' for c in ('gray', 'blue', 'green', 'yellow')],
    'run': [CHARACTER / f'run/run_{c}.png' for c in ('gray', 'blue', 'green', 'yellow')],
    'jump': [CHARACTER / f'jump/jump_{c}.png' for c in ('gray', 'blue', 'green', 'yellow')],
    'wake_up': [CHARACTER / 'wake_up.png'],
}


def outline_cell(alpha):
    solid = alpha.point(lambda v: 255 if v > 60 else 0)
    grown = solid.filter(ImageFilter.MaxFilter(GROW * 2 + 1))
    # Soften only the outer edge so the line does not alias when scaled.
    return grown.filter(ImageFilter.GaussianBlur(1.2))


def make(name, paths):
    sheets = [Image.open(p).convert('RGBA') for p in paths if p.exists()]
    alpha = sheets[0].getchannel('A')
    for sheet in sheets[1:]:
        alpha = ImageChops.lighter(alpha, sheet.getchannel('A'))
    result = Image.new('L', alpha.size, 0)
    # Grow each cell separately so neighbouring frames never bleed together.
    for top in range(0, alpha.height, CELL):
        for left in range(0, alpha.width, CELL):
            box = (left, top, left + CELL, top + CELL)
            result.paste(outline_cell(alpha.crop(box)), box[:2])
    image = Image.new('RGBA', alpha.size, INK + (0,))
    image.putalpha(result.point(lambda v: v * 215 // 255))
    image.save(OUT / f'{name}.png')


def main():
    OUT.mkdir(exist_ok=True)
    for name, paths in SHEETS.items():
        make(name, paths)


if __name__ == '__main__':
    main()
