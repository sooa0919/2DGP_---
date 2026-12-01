"""Tile-derived terrain spans with continuous walking surfaces."""
from dataclasses import dataclass
import json

from .level import Platform
from .settings import IMAGE_ROOT


@dataclass(frozen=True)
class TerrainSpan(Platform):
    left_top: float = 0
    center_top: float = 0
    right_top: float = 0
    drop_group: str = ''

    def surface_y(self, x):
        middle = (self.left + self.right) / 2
        if x <= middle:
            t = max(0, min(1, (x-self.left)/(middle-self.left)))
            return self.left_top + (self.center_top-self.left_top)*t
        t = max(0, min(1, (x-middle)/(self.right-middle)))
        return self.center_top + (self.right_top-self.center_top)*t


def collision_rectangles(step=4, polygons=()):
    """Represent polygon interiors by narrow vertical spans, including undersides."""
    from .level import Platform
    rectangles = []
    for polygon in polygons:
        first = int(min(x for x, _ in polygon)) // step * step
        last = int(max(x for x, _ in polygon))
        previous = {}
        for left in range(first, last, step):
            right = min(left + step, last)
            x = (left + right) / 2
            crossings = []
            for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1]):
                if min(x1, x2) <= x < max(x1, x2):
                    crossings.append(y1 + (y2 - y1) * (x - x1) / (x2 - x1))
            crossings.sort()
            current = {}
            for bottom, top in zip(crossings[::2], crossings[1::2]):
                bounds = (round(bottom), round(top))
                if bounds[1] <= bounds[0]:
                    continue
                old = previous.get(bounds)
                if old is not None and rectangles[old].right == left:
                    p = rectangles[old]
                    rectangles[old] = Platform(p.left, p.bottom, right, p.top)
                    current[bounds] = old
                else:
                    current[bounds] = len(rectangles)
                    rectangles.append(Platform(left, bounds[0], right, bounds[1]))
            previous = current
    return rectangles


def terrain_collision_rectangles():
    path = IMAGE_ROOT / 'background/stage1/terrain_collision.json'
    rows = json.loads(path.read_text(encoding='utf-8'))
    return terrain_spans(rows)


def terrain_spans(rows, one_way=False, drop_group=''):
    columns = {}
    for row in rows:
        columns.setdefault(row[0], []).append(row)

    def edge(row, side):
        left, bottom, right, top = row
        neighbors = columns.get(left-2 if side < 0 else right, ())
        candidates = [other for other in neighbors
                      if abs(other[3]-top) <= 8
                      and (one_way or min(top, other[3])-max(bottom, other[1]) >= 8)]
        if not candidates:
            return float(top)
        neighbor = min(candidates, key=lambda other: abs(other[3]-top))
        return (top+neighbor[3])/2

    result = []
    for row in rows:
        left, bottom, right, top = row
        ly, ry = edge(row, -1), edge(row, 1)
        result.append(TerrainSpan(left, bottom, right, max(top, ly, ry), one_way, ly, top, ry, drop_group))
    return result


class SpanTerrain:
    """Walking over TerrainSpan columns (2px wide), shared by the stages.

    A level calls index_terrain() with its solid spans and index_thin() with
    its one-way spans (leaf mats), and provides thin_platforms,
    dynamic_platforms(), step_height and max_walk_slope.
    """
    max_walk_slope = 1.25

    def index_terrain(self, platforms):
        self._bins = {}
        self._terrain_columns = {}
        for p in platforms:
            self._terrain_columns.setdefault(p.left, []).append(p)
            for col in range(int(p.left) // 128, int(p.right) // 128 + 1):
                self._bins.setdefault(col, []).append(p)

    def index_thin(self, platforms):
        self._leaf_columns = {}
        for p in platforms:
            if hasattr(p, 'surface_y'):
                self._leaf_columns.setdefault(p.left, []).append(p)

    grass_path = None  # grass_columns.json (tools/make_grass_map.py); None: all grass.

    @property
    def grass_columns(self):
        if not hasattr(self, '_grass_columns'):
            path = self.grass_path
            self._grass_columns = (
                {tuple(c) for c in json.loads(path.read_text(encoding='utf-8'))}
                if path is not None and path.exists() else None)
        return self._grass_columns

    def footing(self, player):
        """What the feet are on, for footstep sounds: 'water' when wading,
        'grass' on a grassy floor, 'hard' on other ground, None on anything
        else (leaf mats, vines, light, lifts)."""
        if getattr(player, 'in_water', False):
            return 'water'
        column = int(player.x // 2) * 2
        for p in self._terrain_columns.get(column, ()):
            if abs(p.surface_y(player.x) - player.bottom) < 3:
                grass = self.grass_columns
                return 'grass' if grass is None or (p.left, round(p.center_top)) in grass else 'hard'
        return None

    def collision_platforms_near(self, left, right):
        result = {}
        for col in range(int(left) // 128, int(right) // 128 + 1):
            for p in self._bins.get(col, ()):
                result[p] = p
        return list(result.values()) + [p for p in self.thin_platforms + self.dynamic_platforms()
                                       if p.right >= left and p.left <= right]

    def terrain_surface(self, x, reference_y, limit=10):
        candidates = []
        column = int(x // 2) * 2
        for p in self._terrain_columns.get(column, []) + getattr(self, '_leaf_columns', {}).get(column, []):
            height = p.surface_y(x)
            if abs(height-reference_y) <= limit + .01:
                candidates.append((p, height))
        return min(candidates, key=lambda item: abs(item[1]-reference_y)) if candidates else None

    def walk_terrain(self, start_x, end_x, start_y):
        """Follow connected nearby floors; reject real cliffs and steep walls."""
        import math
        steps = max(1, math.ceil(abs(end_x-start_x) / 2))
        height = start_y
        spans = set()
        for i in range(steps+1):
            x = start_x + (end_x-start_x) * i/steps
            surface = self.terrain_surface(x, height, self.step_height)
            if surface is None:
                return None, spans
            p, next_height = surface
            if abs(next_height-start_y) > self.step_height + self.max_walk_slope * abs(x-start_x):
                return None, spans
            height = next_height
            spans.add(p)
            if p.one_way:
                # A vine end can sit just above the rock it joins. Include
                # that supporting rock so its narrow side cannot snag a foot.
                spans.update(q for q in self._terrain_columns.get(int(x // 2)*2, [])
                             if not q.one_way and 0 <= height-q.surface_y(x) <= self.step_height)
        return height, spans
