"""Prepare the loading screen's black fade (Pillow required).

The orbs used to come from the 12-frame loading.webp strip; they are now
drawn in code from tools/make_loading_orbs.py, which keeps them sharp and
turning around a fixed centre.
"""
from pathlib import Path

from PIL import Image


def main():
    ui = Path(__file__).resolve().parent.parent / 'image/ui'
    Image.new('RGBA', (1, 1), (0, 0, 0, 255)).save(ui / 'fade_black.png')


if __name__ == '__main__':
    main()
