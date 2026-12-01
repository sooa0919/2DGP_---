"""Which ground is grass, for grass-only footsteps.

For every 2px terrain column the colored art just under its walkable top
is checked: green there means a grassy floor, anything else (bark, stone,
bare earth) does not. Writes grass_columns.json, a list of
[column left, column top], for stage one and the tutorial.
"""
from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def is_grass(pixels):
    r, g, b = (pixels[..., i].astype(int) for i in range(3))
    # Stage one's grass is a yellowish green: green at least as strong as
    # red and well above blue. Earth and bark have more red than green.
    green = (g >= r - 2) & (g > b + 20) & (pixels[..., 3] > 128)
    return green.mean() > .4


def grass_columns(rows, art, height):
    found = []
    for left, bottom, right, top in rows:
        x = left + 1
        if not 0 <= x < art.shape[1]:
            continue
        ys = [height - (top - d) for d in range(2, 11)]
        ys = [y for y in ys if 0 <= y < art.shape[0]]
        if ys and is_grass(art[ys, x][None]):
            found.append([left, top])
    return found


def stitched(folder, name, count, width, height):
    image = Image.new('RGBA', (width, height))
    for i in range(count):
        image.alpha_composite(Image.open(folder / f'{name}_{i}.png').convert('RGBA'), (i * 1024, 0))
    return np.asarray(image)


def main():
    from code import tutorial_stage as T
    stage1 = ROOT / 'image/background/stage1'
    rows = json.loads((stage1 / 'terrain_collision.json').read_text(encoding='utf-8'))
    art = stitched(stage1, 'stage_color', 4, 4096, 1008)
    (stage1 / 'grass_columns.json').write_text(json.dumps(grass_columns(rows, art, 1008)), encoding='utf-8')
    tutorial = ROOT / 'image/background/tutorial'
    art = stitched(tutorial, 'terrain', 4, T.WIDTH, T.HEIGHT)
    (tutorial / 'grass_columns.json').write_text(
        json.dumps(grass_columns(T.terrain_rows(), art, T.HEIGHT)), encoding='utf-8')


if __name__ == '__main__':
    main()
