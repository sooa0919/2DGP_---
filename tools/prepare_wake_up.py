"""Pack the five irregularly spaced wake-up poses into aligned 256px cells."""
from pathlib import Path
import json

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent


def main():
    folder = ROOT / 'image/character'
    with Image.open(folder / 'wake_up.webp') as source:
        source = source.convert('RGBA')
    alpha = np.array(source.getchannel('A'))
    columns = (alpha >= 64).sum(axis=0) > 3
    edges = np.flatnonzero(np.diff(np.r_[False, columns, False]))
    groups = [(int(a), int(b)) for a, b in zip(edges[::2], edges[1::2]) if b-a > 100]
    if len(groups) != 5:
        raise ValueError('wake_up.webp must contain five separate poses')
    boxes = []
    for left, right in groups:
        mask = source.getchannel('A').crop((left, 0, right, source.height)).point(lambda a: 255 if a >= 64 else 0)
        x1, y1, x2, y2 = mask.getbbox()
        boxes.append((left+x1, y1, left+x2, y2))
    scale = 225 / (boxes[-1][3]-boxes[-1][1])
    sheet = Image.new('RGBA', (1280, 256))
    for i, box in enumerate(boxes):
        # Small padding retains antialiased edges, with a common scale and foot anchor.
        left, top, right, bottom = box
        crop = source.crop((left-3, top-3, right+3, bottom+3))
        crop = crop.resize((round(crop.width*scale), round(crop.height*scale)), Image.Resampling.LANCZOS)
        x = i*256 + (256-crop.width)//2
        y = 246-round((bottom-top+3)*scale)
        sheet.alpha_composite(crop, (x, y))
    sheet.save(folder / 'wake_up.png')
    (folder / 'wake_up.json').write_text(json.dumps({'cell': 256, 'frames': 5,
        'durations': [.24, .16, .16, .16, .16], 'foot_row': 246, 'source_boxes': boxes}, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
