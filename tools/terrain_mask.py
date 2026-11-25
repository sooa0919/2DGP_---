"""Derive physical terrain without editing the source artwork."""
import numpy as np
from PIL import Image, ImageFilter


def solid_mask(terrain):
    # Thin grass tips, hanging decorative vines and detached color-source
    # ornaments are not physical floors or walls.
    alpha = terrain.getchannel('A').point(lambda a: 255 if a >= 160 else 0)
    alpha = alpha.filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(9))
    pixels = np.asarray(alpha) > 0
    parent, runs = [], []

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    previous = []
    for y, row in enumerate(pixels):
        edges = np.flatnonzero(np.diff(np.r_[False, row, False]))
        current = []
        for left, right in zip(edges[::2], edges[1::2]):
            i = len(parent)
            parent.append(i)
            runs.append((y, int(left), int(right)))
            current.append((int(left), int(right), i))
            for old_left, old_right, old_i in previous:
                if left < old_right and right > old_left:
                    a, b = root(i), root(old_i)
                    if a != b:
                        parent[a] = b
        previous = current
    areas = {}
    for i, (_, left, right) in enumerate(runs):
        key = root(i)
        areas[key] = areas.get(key, 0) + right-left
    result = np.zeros(pixels.shape, dtype='uint8')
    for i, (y, left, right) in enumerate(runs):
        if areas[root(i)] >= 4096:
            result[y, left:right] = 255
    return Image.fromarray(result)


def spans(mask, step=2):
    pixels = np.asarray(mask) > 0
    height, width = pixels.shape
    result = []
    for left in range(0, width, step):
        x = min(width-1, left+step//2)
        edges = np.flatnonzero(np.diff(np.r_[False, pixels[:, x], False]))
        for start, end in zip(edges[::2], edges[1::2]):
            if end-start >= 8:
                result.append([left, height-int(end), min(left+step, width), height-int(start)])
    return result
