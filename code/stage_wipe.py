"""The move to the next stage: dark sweeps in from the right, then light
returns from the left on the new stage.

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

    def dark_from(self):
        """Screen x where the dark begins; it covers everything to its right."""
        if self.phase == 'out':
            # The edge starts just off the right side and ends past the left.
            t = self.ease(self.time / self.OUT)
            return SCREEN_WIDTH + self.EDGE - t * (SCREEN_WIDTH + self.EDGE * 2)
        if self.phase == 'in':
            # Light comes back from the left: the dark retreats to the right.
            t = self.ease(self.time / self.IN)
            return -self.EDGE + t * (SCREEN_WIDTH + self.EDGE * 2)
        if self.phase == 'loading':
            return -self.EDGE
        return SCREEN_WIDTH + self.EDGE

    def draw(self):
        if self.done:
            return
        x = self.dark_from()
        solid = max(0.0, x)
        if solid < SCREEN_WIDTH:
            self.black.draw((solid + SCREEN_WIDTH) / 2, SCREEN_HEIGHT / 2, SCREEN_WIDTH - solid, SCREEN_HEIGHT)
        if x - self.EDGE < SCREEN_WIDTH and x > 0:
            self.edge.draw(x - self.EDGE / 2, SCREEN_HEIGHT / 2, self.EDGE, SCREEN_HEIGHT)
        if self.phase == 'loading':
            self.presented = True
