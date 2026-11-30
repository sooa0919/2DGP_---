"""Vivid copies of the character sheets so it pops out of the gray forest.

The original watercolor sheets are soft and slightly muddy. These copies
stretch the tonal range (cleaner whites, deeper darks) and boost color
saturation (cape tints, glowing eyes, the brooch), keeping every pixel's
alpha and position unchanged. The originals stay untouched.
"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'image/character'
OUT = SOURCE / 'vivid'

BLACK_POINT = 14  # Values at or below become pure dark.
WHITE_POINT = 228  # Values at or above become pure white.
SATURATION = 1.55
CONTRAST = .18  # Strength of the gentle S-curve after the levels stretch.


def vivid(image):
    rgba = np.asarray(image.convert('RGBA')).astype(float) / 255
    rgb, alpha = rgba[..., :3], rgba[..., 3:]
    original = rgb.copy()
    # Levels stretch.
    rgb = np.clip((rgb - BLACK_POINT / 255) / ((WHITE_POINT - BLACK_POINT) / 255), 0, 1)
    # Gentle S-curve for punchier midtones: darks go down, lights go up.
    rgb = np.clip(rgb - CONTRAST / np.pi * np.sin(2 * np.pi * rgb), 0, 1)
    # Saturation around each pixel's own luminance.
    luma = (rgb @ np.array([.299, .587, .114]))[..., None]
    rgb = np.clip(luma + (rgb - luma) * SATURATION, 0, 1)
    # Semi-transparent edge pixels carry the dark paper fringe; stretching
    # them would draw a new line around the character, so fade the effect
    # out toward the edge and keep their original, softer values.
    weight = np.clip((alpha - .45) / .45, 0, 1)
    weight = weight * weight * (3 - 2 * weight)
    rgb = original + (rgb - original) * weight
    out = np.concatenate([rgb, alpha], axis=-1)
    return Image.fromarray(np.round(out * 255).astype('uint8'), 'RGBA')


def main():
    for state in ('idle', 'run', 'jump'):
        (OUT / state).mkdir(parents=True, exist_ok=True)
        for color in ('gray', 'blue', 'green', 'yellow'):
            name = f'{state}/{state}_{color}.png'
            vivid(Image.open(SOURCE / name)).save(OUT / name)
    vivid(Image.open(SOURCE / 'wake_up.png')).save(OUT / 'wake_up.png')


if __name__ == '__main__':
    main()
