"""Prepare the loading screen's black fade and the stage wipe's soft edge
(Pillow required).

The orbs used to come from the 12-frame loading.webp strip; they are now
drawn in code from tools/make_loading_orbs.py, which keeps them sharp and
turning around a fixed centre.
"""
from pathlib import Path

from PIL import Image


def main():
    ui = Path(__file__).resolve().parent.parent / 'image/ui'
    Image.new('RGBA', (1, 1), (0, 0, 0, 255)).save(ui / 'fade_black.png')
    # Clear on the left, black on the right, eased: the leading edge of a wipe.
    edge = Image.new('RGBA', (256, 1), (0, 0, 0, 0))
    for x in range(256):
        t = x / 255
        edge.putpixel((x, 0), (0, 0, 0, round(255 * t * t * (3 - 2 * t))))
    edge.save(ui / 'wipe_edge.png')


if __name__ == '__main__':
    main()
