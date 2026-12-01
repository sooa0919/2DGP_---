"""The move to the next stage: dark sweeps in from the right, then light
returns, also from the right, on the new stage.

It stands in for LoadingScreen in main's loading flow (phases 'out',
'loading', 'in', 'done'; `needs_level` once the screen is fully dark).
"""
import pico2d

from .display import load_smooth_image
from .settings import IMAGE_ROOT, SCREEN_HEIGHT, SCREEN_WIDTH


class StageWipe:
    OUT = .7
    HOLD = .15  # Fully dark for a moment, while the next stage loads.
    IN = .8
    EDGE = 160  # Width of the soft edge.

    def __init__(self):
        ui = IMAGE_ROOT / 'ui'
        self.black = pico2d.load_image(str(ui / 'fade_black.png'))
        self.edge = load_smooth_image(str(ui / 'wipe_edge.png'))
        self.phase = 'out'
        self.time = 0.0
        self.ready = False
        self.presented = False

    @property
    def needs_level(self):
        return self.phase == 'loading' and self.presented and not self.ready

    @property
    def done(self):
        return self.phase == 'done'

    @staticmethod
    def ease(t):
        t = max(0.0, min(1.0, t))
        return t * t * (3 - 2 * t)

    def update(self, dt):
        self.time += dt
        if self.phase == 'out' and self.time >= self.OUT:
            self.phase, self.time = 'loading', 0.0
        elif self.phase == 'loading' and self.ready and self.time >= self.HOLD:
            self.phase, self.time = 'in', 0.0
        elif self.phase == 'in' and self.time >= self.IN:
            self.phase, self.time = 'done', 0.0

    def boundary(self):
        """Screen x of the moving edge. Going out the dark lies to its right;
        coming in it lies to its left. Both sweep right to left."""
        span = SCREEN_WIDTH + self.EDGE * 2
        if self.phase == 'out':
            return SCREEN_WIDTH + self.EDGE - self.ease(self.time / self.OUT) * span
        if self.phase == 'in':
            return SCREEN_WIDTH + self.EDGE - self.ease(self.time / self.IN) * span
        return -self.EDGE if self.phase == 'loading' else SCREEN_WIDTH + self.EDGE

    def dark_span(self):
        """(left, right) of the fully dark part of the screen."""
        x = self.boundary()
        if self.phase == 'in':
            return 0.0, max(0.0, min(SCREEN_WIDTH, x - self.EDGE))  # Light returns from the right.
        if self.phase == 'done':
            return SCREEN_WIDTH, SCREEN_WIDTH
        return min(SCREEN_WIDTH, max(0.0, x)), SCREEN_WIDTH

    def draw(self):
        if self.done:
            return
        left, right = self.dark_span()
        if right > left:
            self.black.draw((left + right) / 2, SCREEN_HEIGHT / 2, right - left, SCREEN_HEIGHT)
        x = self.boundary()
        if self.phase == 'in':
            # The soft edge faces right: clear on the right, dark toward the left.
            if x > 0 and x - self.EDGE < SCREEN_WIDTH:
                self.edge.composite_draw(0, 'h', x - self.EDGE / 2, SCREEN_HEIGHT / 2, self.EDGE, SCREEN_HEIGHT)
        elif self.phase == 'out' and x > 0 and x - self.EDGE < SCREEN_WIDTH:
            self.edge.draw(x - self.EDGE / 2, SCREEN_HEIGHT / 2, self.EDGE, SCREEN_HEIGHT)
        if self.phase == 'loading':
            self.presented = True
