"""Prepare intact terrain, decoration, and gimmick layers at shared coordinates."""
from pathlib import Path
import json

from PIL import Image, ImageOps, ImageChops

ROOT = Path(__file__).resolve().parent.parent
STAGE_SIZE = (4096, 1008)
CHUNK_WIDTH = 1024

# Rectangles on the shared canvas, measured from its top-left corner.
REGIONS = {
    'leaf_0': (1510, 790, 1705, 865),
    'leaf_1': (1830, 790, 2030, 865),
    'leaf_2': (2135, 790, 2330, 865),
    'leaf_3': (2395, 375, 2590, 455),
    'lamp_upper': (3010, 290, 3120, 410),
    'door': (2870, 505, 2940, 955),
    'lamp_door': (3110, 510, 3235, 710),
    'ropes': (3400, 0, 3650, 830),
    'elevator': (3400, 830, 3650, 910),
    'lamp_elevator': (3645, 835, 3735, 945),
}


# Object-art boxes (left, top, right, bottom in image pixels) to clear.
ERASE_OBJECTS = [(1917, 740, 1938, 872)]


def grayscale(image):
    result = ImageOps.grayscale(image).convert('RGBA')
    result.putalpha(image.getchannel('A'))
    return result


def main():
    folder = ROOT / 'image/background/stage1'
    folder.mkdir(exist_ok=True)
    with Image.open(ROOT / 'image/background/tile/tile.png') as image:
        terrain = image.convert('RGBA').resize(STAGE_SIZE, Image.Resampling.LANCZOS)
    stage = grayscale(terrain)
    sheets = {}
    for name in ('water_tile', 'color_system', 'object'):
        with Image.open(ROOT / f'image/background/tile/{name}.png') as image:
            sheets[name] = image.convert('RGBA').resize(STAGE_SIZE, Image.Resampling.LANCZOS)
    manifest = {}

    try:
        from tools.color_adjust import saturate
    except ModuleNotFoundError:
        from color_adjust import saturate
    # Color sources get a slight saturation lift so they read in the gray world.
    SOURCES = ('lamp_door', 'source_ceiling')

    def save(name, image, bounds, behind_terrain=False):
        crop = image.crop(bounds)
        if name in SOURCES:
            crop = saturate(crop)
        if behind_terrain:
            # Clip the WATER layer only. This lets it tint the player while
            # keeping opaque tiles in front, without changing any tile pixels.
            visible = ImageOps.invert(terrain.getchannel('A').crop(bounds))
            crop.putalpha(ImageChops.multiply(crop.getchannel('A'), visible))
        crop.save(folder / f'{name}.png')
        gray = ImageOps.grayscale(crop).convert('RGBA')
        gray.putalpha(crop.getchannel('A'))
        gray.save(folder / f'{name}_gray.png')
        left, top, right, bottom = bounds
        manifest[name] = [left, STAGE_SIZE[1] - bottom, right, STAGE_SIZE[1] - top]

    save('pool', sheets['water_tile'], sheets['water_tile'].getbbox(), behind_terrain=True)
    for name, bounds in REGIONS.items():
        save(name, sheets['color_system'], bounds)
    door = sheets['color_system'].crop(REGIONS['door'])
    door.save(folder / 'door_on.png')
    ceiling_bounds = (3850, 515, 3935, 610)
    save('source_ceiling', terrain, ceiling_bounds)
    # The leafy strand hanging from the tree right behind the first lift
    # vine doubled its stem; remove it from the object layer only.
    for box in ERASE_OBJECTS:
        sheets['object'].paste((0, 0, 0, 0), box)
    objects = grayscale(sheets['object'])
    # Tile pixels and alpha are never erased, dilated, repaired or sampled from
    # neighboring tiles. Objects and gimmicks are separate layers behind them.
    for left in range(0, stage.width, CHUNK_WIDTH):
        bounds = (left, 0, min(left + CHUNK_WIDTH, stage.width), stage.height)
        index = left // CHUNK_WIDTH
        stage.crop(bounds).save(folder / f'stage_{index}.png')
        objects.crop(bounds).save(folder / f'objects_{index}.png')
        terrain.crop(bounds).save(folder / f'stage_color_{index}.png')
        sheets['object'].crop(bounds).save(folder / f'objects_color_{index}.png')
    # This source belongs to tile.png itself. Switch only its original colors;
    # both versions have exactly the same terrain shape and alpha.
    source = terrain.crop(ceiling_bounds)
    source_mask = Image.new('L', source.size)
    # Keep only the cyan source colored, rather than its entire rectangular
    # crop (which also included a piece of the right-hand cliff).
    pixels = source.get_flattened_data() if hasattr(source, 'get_flattened_data') else source.getdata()
    source_mask.putdata([255 if a and g > r + 10 and b > r + 10 else 0
                         for r, g, b, a in pixels])
    colored_source = stage.copy()
    colored_source.paste(saturate(source), ceiling_bounds[:2], source_mask)
    colored_source.crop((3072, 0, 4096, 1008)).save(folder / 'stage_3_source.png')
    empty_source = terrain.copy()
    empty_source.paste(stage.crop(ceiling_bounds), ceiling_bounds[:2], source_mask)
    empty_source.crop((3072, 0, 4096, 1008)).save(folder / 'stage_color_3_empty.png')
    try:
        from tools.terrain_mask import solid_mask, spans, leaf_spans
    except ModuleNotFoundError:
        from terrain_mask import solid_mask, spans, leaf_spans
    mask = solid_mask(terrain)
    (folder / 'terrain_collision.json').write_text(json.dumps(spans(mask)), encoding='utf-8')
    mask.save(folder / 'terrain_collision_mask.png')
    leaves = []
    for i in range(4):
        bounds = REGIONS[f'leaf_{i}']
        leaves.append(leaf_spans(sheets['color_system'].crop(bounds), bounds[0], STAGE_SIZE[1]-bounds[1], terrain))
    (folder / 'leaf_collision.json').write_text(json.dumps(leaves), encoding='utf-8')
    # The waterfall is drawn procedurally to fit the extended left cliff.
    try:
        from tools.make_waterfall import main as make_waterfall
    except ModuleNotFoundError:
        from make_waterfall import main as make_waterfall
    make_waterfall(manifest)
    (folder / 'layout.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
