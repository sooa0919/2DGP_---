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
