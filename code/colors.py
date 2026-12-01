"""The three colors, and the mixes the temple's mixer makes from two of them.

A color is a string: 'blue', 'green' or 'yellow', or a mix of two written
in that order with a '+' ('blue+green', 'blue+yellow', 'green+yellow').
"""
BASE = ('blue', 'green', 'yellow')
NAMES = {'blue': '파랑', 'green': '초록', 'yellow': '노랑'}


def mix(a, b):
    """The mix of two different base colors (in BASE order)."""
    first, second = sorted((a, b), key=BASE.index)
    return f'{first}+{second}'


MIXES = (mix('blue', 'green'), mix('blue', 'yellow'), mix('green', 'yellow'))


def parts(color):
    """The base colors in `color`: one for a base color, two for a mix."""
    return tuple(color.split('+')) if color else ()


def is_mix(color):
    return bool(color) and '+' in color


def name(color):
    return '·'.join(NAMES[c] for c in parts(color))


def file_key(color):
    """'blue+green' -> 'blue_green', for image file names."""
    return color.replace('+', '_')
