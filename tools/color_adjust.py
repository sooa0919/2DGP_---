"""Shared, alpha-preserving color adjustments for generated sprites."""
import numpy as np
from PIL import Image

# Color sources get a lighter lift than the character (1.55), so they read
# clearly in the gray world without competing with it.
SOURCE_SATURATION = 1.3


def saturate(image, amount=SOURCE_SATURATION):
    """Scale saturation around each pixel's luminance; alpha is unchanged.

    Semi-transparent edge pixels keep their original values so the
    adjustment never draws a new rim around the sprite.
    """
    rgba = np.asarray(image.convert('RGBA')).astype(float) / 255
    rgb, alpha = rgba[..., :3], rgba[..., 3:]
    luma = (rgb @ np.array([.299, .587, .114]))[..., None]
    boosted = np.clip(luma + (rgb - luma) * amount, 0, 1)
    weight = np.clip((alpha - .45) / .45, 0, 1)
    weight = weight * weight * (3 - 2 * weight)
    rgb = rgb + (boosted - rgb) * weight
    out = np.concatenate([rgb, alpha], axis=-1)
    return Image.fromarray(np.round(out * 255).astype('uint8'), 'RGBA')
