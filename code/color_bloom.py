"""Color seeping back into the gray world around anything that holds a color.

Each spot is a small oval around an object (a source, a lit lamp, a grown
vine, blue water). While the object holds its color, the stage's colored
art shows through in that oval, fading out softly toward its edge, so the
color seems to spread a little way into the forest around it.

The patches are cut from the colored stage art ahead of time by
tools/make_color_bloom.py, two per spot: the terrain, drawn over the gray
terrain, and the props (trees, grass, rocks), drawn over the gray props.
"""
from dataclasses import dataclass
import json
from typing import Callable

from .display import load_smooth_image
from .settings import IMAGE_ROOT, SCREEN_HEIGHT, SCREEN_WIDTH


@dataclass
class Spot:
    key: str
    x: float
    y: float
    rx: float  # Half width and half height of the oval.
    ry: float
    colored: Callable[[], bool]


def folder_for(level):
    name = {'tutorial': 'tutorial', 'temple': 'temple'}.get(getattr(level, 'art', None), 'stage1')
    return IMAGE_ROOT / 'background' / name / 'bloom'


def color_spots(level):
    """Where color spreads in `level`, and when."""
    if getattr(level, 'art', None) == 'temple':
        return temple_spots(level)
    if getattr(level, 'art', None) == 'tutorial':
        pool, lamp, sprout, vine = level.pool, level.lamp, level.sprout, level.vines[0]
        return [
            Spot('pool', (pool.left + pool.right) / 2, (pool.bottom + pool.top) / 2, 250, 120,
                 lambda: pool.has_blue),
            Spot('lamp', (lamp.left + lamp.right) / 2, lamp.bottom + 50, 150, 140, lambda: lamp.active),
            Spot('pillars', 2645, 170, 270, 190, lambda: lamp.active),
            Spot('sprout', sprout.x, sprout.y, 140, 120, lambda: sprout.active),
            Spot('vine', (vine.left + vine.stem_right) / 2, (vine.bottom + vine.top) / 2, 150, 190,
                 lambda: vine.active),
        ]
    spots = []
    for i, vine in enumerate(level.vines):
        spots.append(Spot(f'vine_{i}', (vine.left + vine.stem_right) / 2, (vine.bottom + vine.top) / 2,
                          150, (vine.top - vine.bottom) / 2 + 70, lambda v=vine: v.active))
    for i, vine in enumerate(level.lift_vines):
        mat = vine.platform
        spots.append(Spot(f'lift_{i}', (mat.left + mat.right) / 2, 200, 160, 190, lambda v=vine: v.active))
    lamp, switch = level.upper_lamp, level.elevator_switch
    spots.append(Spot('upper_lamp', (lamp.left + lamp.right) / 2, (lamp.bottom + lamp.top) / 2, 160, 150,
                      lambda: lamp.active))
    spots.append(Spot('elevator', 3600, 170, 230, 170, lambda: switch.active))
    for source in level.color_sources:
        name = getattr(source, 'sprite_name', None) or 'ground_source'
        x, y = (source.left + source.right) / 2, (source.bottom + source.top) / 2
        if hasattr(source, 'has_blue') and not hasattr(source, 'active'):
            holds = (lambda s=source: s.has_blue)
        else:
            holds = (lambda s=source: s.active)
        spots.append(Spot(f'source_{name}', x, y, 150, 130, holds))
    fall, pool = level.water
    spots.append(Spot('waterfall', 420, 380, 230, 420, lambda: fall.has_blue))
    spots.append(Spot('pool', (pool.left + pool.right) / 2, 60, 170, 110, lambda: pool.has_blue))
    return spots


def temple_spots(level):
    def middle(thing):
        return (thing.left + thing.right) / 2, (thing.bottom + thing.top) / 2

    crystal, sprout, pool, lamp, vine = level.sun_crystal, level.sprout, level.pool, level.lamp, level.vines[0]
    mixer, seal, altar = level.mixer, level.seal, level.altar
    spots = [
        Spot('sun_crystal', *middle(crystal), 150, 130, lambda: crystal.active),
        Spot('sprout', sprout.x, sprout.y, 140, 120, lambda: sprout.active),
        Spot('pool', (pool.left + pool.right) / 2, 70, 230, 120, lambda: pool.has_blue),
        Spot('brazier', *middle(lamp), 160, 150, lambda: lamp.active),
        Spot('pillars', 2340, 260, 230, 220, lambda: lamp.active),
        Spot('vine', (vine.left + vine.stem_right) / 2, (vine.bottom + vine.top) / 2, 150, 290, lambda: vine.active),
        Spot('mixer', *middle(mixer), 160, 140, lambda: bool(mixer.slots)),
        Spot('far_mixer', *middle(level.mixers[1]), 160, 140, lambda: bool(level.mixers[1].slots)),
        Spot('garden_mixer', *middle(level.mixers[2]), 160, 140, lambda: bool(level.mixers[2].slots)),
        Spot('fountain', *middle(level.fountain), 140, 130, lambda: level.fountain.active),
        Spot('far_sprout', level.far_sprout.x, level.far_sprout.y, 130, 120, lambda: level.far_sprout.active),
        Spot('garden_crystal', *middle(level.garden_crystal), 140, 130, lambda: level.garden_crystal.active),
        Spot('garden_sprout', level.garden_sprout.x, level.garden_sprout.y, 130, 120,
             lambda: level.garden_sprout.active),
        Spot('lily', (level.lily.span[0] + level.lily.span[1]) / 2, level.lily.deck, 280, 150,
             lambda: level.lily.active),
        Spot('bloom', *middle(level.bloom), 170, 230, lambda: level.bloom.active),
        Spot('seal', *middle(seal), 150, 200, lambda: seal.active),
        Spot('altar', altar.center[0], altar.center[1] + 60, 260, 230, lambda: altar.count > 0),
    ]
    for color, relic in level.relics.items():
        spots.append(Spot(f'relic_{color}', *middle(relic), 150, 140, lambda r=relic: r.active))
    return spots


class ColorBloom:
    FADE_TIME = .7  # Seconds for the color to spread in (or drain away).

    def __init__(self, level):
        self.spots = color_spots(level) if level is not None and hasattr(level, 'water') else []
        folder = folder_for(level)
        manifest_path = folder / 'bloom.json'
        manifest = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {}
        self.patches = {}  # key -> (box, terrain image, props image or None)
        for spot in self.spots:
            entry = manifest.get(spot.key)
            if entry is None:
                continue
            props = load_smooth_image(str(folder / f'{spot.key}_props.png')) if entry['props'] else None
            self.patches[spot.key] = (entry['box'], load_smooth_image(str(folder / f'{spot.key}_terrain.png')),
                                      props)
        # Start as things are: sources already hold their color.
        self.strength = {spot.key: 1.0 if spot.colored() else 0.0 for spot in self.spots}

    def update(self, dt):
        step = max(dt, 0) / self.FADE_TIME
        for spot in self.spots:
            goal = 1.0 if spot.colored() else 0.0
            now = self.strength[spot.key]
            self.strength[spot.key] = min(goal, now + step) if goal > now else max(goal, now - step)

    def draw(self, layer, camera_x, camera_y=0):
        """`layer` is 'terrain' or 'props'."""
        for key, (box, terrain, props) in self.patches.items():
            alpha = self.strength.get(key, 0.0)
            image = terrain if layer == 'terrain' else props
            if alpha <= 0 or image is None:
                continue
            left, bottom, right, top = box
            if right < camera_x or left > camera_x + SCREEN_WIDTH or top < camera_y or bottom > camera_y + SCREEN_HEIGHT:
                continue
            # Ease the fade so the color blooms rather than switching on.
            image.opacify(alpha * alpha * (3 - 2 * alpha))
            image.draw((left + right) / 2 - camera_x, (bottom + top) / 2 - camera_y, right - left, top - bottom)
            image.opacify(1.0)
