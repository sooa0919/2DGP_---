"""Cut the color patches that bloom around colored objects (code/color_bloom.py).

For every spot, the colored stage art inside its oval is copied with an
alpha that stays full near the middle and fades smoothly to nothing at the
oval's edge. Terrain and props are kept apart so each patch is drawn over
its own gray layer. Writes image/background/<stage>/bloom/<key>_terrain.png,
<key>_props.png and bloom.json (each patch's world box).
"""
from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from code.color_bloom import color_spots, folder_for  # noqa: E402

INNER = .35  # Fraction of the oval that is fully colored before the fade starts.


def stitched(folder, names, width, height):
    image = Image.new('RGBA', (width, height))
    for i, name in enumerate(names):
        image.alpha_composite(Image.open(folder / name).convert('RGBA'), (i * 1024, 0))
    return np.asarray(image).astype(float)


def falloff(width, height, cx, cy, rx, ry):
    yy, xx = np.mgrid[0:height, 0:width]
    d = np.hypot((xx + .5 - cx) / rx, (yy + .5 - cy) / ry)
    t = np.clip((d - INNER) / (1 - INNER), 0, 1)
    return 1 - t * t * (3 - 2 * t)


def cut(art, spot, map_height):
    h, w = art.shape[:2]
    left, right = max(0, int(spot.x - spot.rx)), min(w, int(spot.x + spot.rx + 1))
    bottom, top = max(0, int(spot.y - spot.ry)), min(map_height, int(spot.y + spot.ry + 1))
    rows = slice(map_height - top, map_height - bottom)
    patch = art[rows, left:right].copy()
    # Oval centre in patch pixels (row 0 is the patch's top).
    fade = falloff(right - left, top - bottom, spot.x - left, top - spot.y, spot.rx, spot.ry)
    patch[..., 3] *= fade
    return patch, [left, bottom, right, top]


def save(patch, path):
    Image.fromarray(np.clip(patch, 0, 255).astype(np.uint8), 'RGBA').save(path)
    return patch[..., 3].max() > 8


def make(level, terrain, props, map_height):
    folder = folder_for(level)
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for spot in color_spots(level):
        land, box = cut(terrain, spot, map_height)
        save(land, folder / f'{spot.key}_terrain.png')
        things, _ = cut(props, spot, map_height)
        has_props = save(things, folder / f'{spot.key}_props.png')
        if not has_props:
            (folder / f'{spot.key}_props.png').unlink()
        manifest[spot.key] = {'box': box, 'props': bool(has_props)}
    (folder / 'bloom.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')


def main():
    from code.illustrated_level import IllustratedLevel
    from code import tutorial_stage as T
    stage1 = ROOT / 'image/background/stage1'
    make(IllustratedLevel(),
         stitched(stage1, [f'stage_color_{i}.png' for i in range(4)], 4096, 1008),
         stitched(stage1, [f'objects_color_{i}.png' for i in range(4)], 4096, 1008), 1008)
    from code import temple_stage as TP
    temple = ROOT / 'image/background/temple'
    count = len(list(temple.glob('terrain_?.png')))
    make(TP.TempleStage(),
         stitched(temple, [f'terrain_{i}.png' for i in range(count)], TP.WIDTH, TP.HEIGHT),
         stitched(temple, [f'backwall_{i}.png' for i in range(count)], TP.WIDTH, TP.HEIGHT), TP.HEIGHT)
    tutorial = ROOT / 'image/background/tutorial'
    count = len(list(tutorial.glob('terrain_?.png')))
    make(T.TutorialStage(),
         stitched(tutorial, [f'terrain_{i}.png' for i in range(count)], T.WIDTH, T.HEIGHT),
         stitched(tutorial, [f'props_{i}.png' for i in range(count)], T.WIDTH, T.HEIGHT), T.HEIGHT)


if __name__ == '__main__':
    main()
