"""Character sheets for mixed colors, made in the temple's color mixer.

The colored sheets differ only in the hood flame, the cape and the clasp,
pixel for pixel. A mixed sheet blends two of them inside every 256px cell:
the first color at the top (the flame) fading into the second toward the
bottom (the cape's hem). Writes image/character/vivid/<state>/<state>_<a>_<b>.png.
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from code.colors import MIXES, parts  # noqa: E402

ART = ROOT / 'image/character/vivid'  # The sheets the game draws (code/player.py).
CELL = 256
FADE = (70, 200)  # Rows of a cell where the first color gives way to the second.


def blend(first, second):
    a = np.asarray(Image.open(first).convert('RGBA'), dtype=float)
    b = np.asarray(Image.open(second).convert('RGBA'), dtype=float)
    rows = np.arange(a.shape[0]) % CELL
    t = np.clip((rows - FADE[0]) / (FADE[1] - FADE[0]), 0, 1)
    t = (t * t * (3 - 2 * t))[:, None, None]
    out = a * (1 - t) + b * t
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA')


def main():
    for state in ('idle', 'run', 'jump'):
        for mix in MIXES:
            a, b = parts(mix)
            blend(ART / state / f'{state}_{a}.png', ART / state / f'{state}_{b}.png').save(
                ART / state / f'{state}_{a}_{b}.png')


if __name__ == '__main__':
    main()
