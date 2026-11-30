"""Audit the whole tile silhouette and show object-derived world shadows."""
from pathlib import Path
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from code.illustrated_level import IllustratedLevel
from tools.prepare_stage import grayscale

ROOT = Path(__file__).resolve().parent.parent


def main():
    folder = ROOT / 'image/background/stage1'
    output = ROOT / 'previews/stage1'
    with Image.open(ROOT / 'image/background/tile/tile.png') as image:
        tile = grayscale(image.convert('RGBA').resize((4096, 1008), Image.Resampling.LANCZOS))
    canvas = Image.new('RGBA', (4096, 1008), (37, 44, 39, 255))
    with Image.open(ROOT / 'image/background/tile/object.png') as image:
        canvas.alpha_composite(grayscale(image.convert('RGBA').resize(canvas.size, Image.Resampling.LANCZOS)))
    level = IllustratedLevel()
    for leaf in level.leaves:
        with Image.open(folder / f'leaf_{leaf.sprite_index}_gray.png') as sprite:
            canvas.alpha_composite(sprite, (int(leaf.left), int(1008-leaf.top)))
    canvas.alpha_composite(tile)
    for i in range(4):
        with Image.open(folder.parent.parent / f'effects/forest_object_shadow_{i}.png') as shadow:
            canvas.alpha_composite(shadow, (i*1024, 0))
    canvas.resize((2048, 504), Image.Resampling.LANCZOS).save(output / 'object_shadows_overview.png')
    overlay = Image.new('RGBA', canvas.size)
    draw = ImageDraw.Draw(overlay)
    for p in level.platforms + level.thin_platforms:
        middle = (p.left+p.right)/2
        draw.line(((p.left, 1008-p.surface_y(p.left)), (middle, 1008-p.surface_y(middle)),
                   (p.right, 1008-p.surface_y(p.right))),
                  fill=(80, 255, 130, 255) if p.one_way else (255, 75, 75, 255), width=2)
        draw.line(((p.left, 1008-p.bottom), (p.right, 1008-p.bottom)), fill=(80, 190, 255, 190), width=1)
    canvas.alpha_composite(overlay)
    canvas.resize((2048, 504), Image.Resampling.LANCZOS).save(output / 'terrain_collision_overview.png')


if __name__ == '__main__':
    main()
