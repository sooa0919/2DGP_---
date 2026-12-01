"""High-resolution light orbs for the loading screen.

The supplied 12-frame strip (loading.webp) is small and hand-placed: its
centre drifts by up to ~15px and its last frame repeats the first, so the
orbs jump each time the loop restarts. The loading screen now rotates these
three orbs in code instead, around a fixed centre at an even speed. Their
look follows the strip: a white core, the color, then a soft falloff.
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image

FOLDER = Path(__file__).resolve().parent.parent / 'image/ui'
SIZE = 72  # Diameter in the strip's pixels.
SS = 4  # Saved at 4x, so the orb stays sharp when scaled.
# (inner, outer) color around the white core, sampled from the strip.
COLORS = {'blue': ((110, 235, 255), (30, 135, 255)),
          'green': ((165, 254, 70), (72, 195, 22)),
          'yellow': ((254, 252, 110), (250, 198, 6))}


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def orb(color):
    n = SIZE * SS
    y, x = np.mgrid[0:n, 0:n] + .5
    r = np.hypot(x - n / 2, y - n / 2) / SS  # Radius in strip pixels.
    inner, outer = (np.array(c, float) for c in COLORS[color])
    a = smoothstep(4, 10, r)[..., None]
    b = smoothstep(10, 19, r)[..., None]
    rgb = (1 - a) * 255 + a * ((1 - b) * inner + b * outer)
    bright = np.where(r < 17, 1.0, np.exp(-(r - 17) / 5.5))
    bright *= smoothstep(SIZE / 2, SIZE / 2 - 4, r)  # Fade to nothing at the edge.
    lit = rgb * bright[..., None]
    # On black, light is its own alpha: unpremultiply so it blends the same.
    alpha = lit.max(axis=2)
    safe = np.maximum(alpha, 1e-6)[..., None]
    image = np.dstack([np.clip(lit / safe * 255, 0, 255), alpha]).astype(np.uint8)
    return Image.fromarray(image, 'RGBA')


def main():
    for color in COLORS:
        orb(color).save(FOLDER / f'loading_orb_{color}.png')


if __name__ == '__main__':
    main()
