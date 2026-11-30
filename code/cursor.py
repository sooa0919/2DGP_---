"""An illustrated mouse cursor with a ripple spreading from every click."""
import math

import pico2d

from .display import load_smooth_image
from .settings import IMAGE_ROOT, SCREEN_HEIGHT

RIPPLE_COLORS = ('neutral', 'blue', 'green', 'yellow')


class GameCursor:
    SIZE = (30, 36)  # On-screen size of cursor.png (drawn at 2x).
    HOTSPOT = (6, 6)  # The pointer's tip, from the image's top-left.
    RIPPLE_LIFE = .5
    # Two rings: a wide one right away and a smaller echo just after.
    RINGS = ((0.0, 76), (.09, 46))

    def __init__(self):
        folder = IMAGE_ROOT / 'ui/illustrated'
        self.image = load_smooth_image(str(folder / 'cursor.png'))
        self.hover_image = load_smooth_image(str(folder / 'cursor_hover.png'))
        self.ripple_images = {name: load_smooth_image(str(folder / f'ripple_{name}.png'))
                              for name in RIPPLE_COLORS}
        self.position = None
        self.hover = False  # Something under the cursor can exchange color.
        self.tint = None  # The color the character carries, if any.
        self.ripples = []

    @staticmethod
    def hide_system_cursor(hidden=True):
        try:
            pico2d.SDL_ShowCursor(pico2d.SDL_DISABLE if hidden else pico2d.SDL_ENABLE)
        except (AttributeError, OSError):
            pass  # Headless renderers have no system cursor.

    def handle_event(self, event):
        kind = event.type
        if kind in (pico2d.SDL_MOUSEMOTION, pico2d.SDL_MOUSEBUTTONDOWN, pico2d.SDL_MOUSEBUTTONUP):
            # Logical-size rendering already maps events into the game view.
            self.position = (event.x, SCREEN_HEIGHT - event.y)
            if kind == pico2d.SDL_MOUSEBUTTONDOWN and event.button == pico2d.SDL_BUTTON_LEFT:
                color = self.tint if self.tint in RIPPLE_COLORS else 'neutral'
                self.ripples.append({'at': self.position, 'age': 0.0, 'color': color})
        elif kind == pico2d.SDL_WINDOWEVENT and event.event == pico2d.SDL_WINDOWEVENT_LEAVE:
            self.position = None

    def update(self, dt):
        for ripple in self.ripples:
            ripple['age'] += max(0.0, dt)
        last = self.RIPPLE_LIFE + self.RINGS[-1][0]
        self.ripples = [r for r in self.ripples if r['age'] < last]

    def draw(self):
        for ripple in self.ripples:
            image = self.ripple_images[ripple['color']]
            x, y = ripple['at']
            for delay, reach in self.RINGS:
                t = (ripple['age'] - delay) / self.RIPPLE_LIFE
                if not 0 <= t < 1:
                    continue
                grow = 1 - (1 - t) ** 3  # Fast at first, settling outward.
                size = 8 + reach * grow
                image.opacify(.95 * (1 - t) ** 1.3)
                image.draw(x, y, size, size)
            image.opacify(1.0)
        if self.position is None:
            return
        x, y = self.position
        image = self.hover_image if self.hover else self.image
        w, h = self.SIZE
        image.draw(x - self.HOTSPOT[0] + w / 2, y + self.HOTSPOT[1] - h / 2, w, h)
