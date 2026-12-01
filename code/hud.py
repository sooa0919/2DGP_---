"""The color HUD: three sockets for the colors the character can hold.

There is no text. The held color's orb glows in its socket, the others wait
as faint orbs with their 1-3 keycaps, and a refused click shakes the socket
it is about and, when something needs a color, pops a bubble showing it.
"""
import math

from .display import load_smooth_image
from .settings import IMAGE_ROOT, SCREEN_HEIGHT

COLORS = ('blue', 'green', 'yellow')


class ColorHUD:
    SOCKET = 56
    ORB = 34
    KEY = 22
    SPACING = 64
    LEFT = 48
    TOP_MARGIN = 46
    POP_TIME = .3
    SHAKE_TIME = .45
    BUBBLE_TIME = 1.4

    def __init__(self):
        folder = IMAGE_ROOT / 'ui/illustrated'
        self.socket = load_smooth_image(str(folder / 'hud_socket.png'))
        self.orbs = {c: load_smooth_image(str(folder / f'hud_orb_{c}.png')) for c in COLORS}
        self.halos = {c: load_smooth_image(str(folder / f'hud_halo_{c}.png')) for c in COLORS}
        self.keys = {c: load_smooth_image(str(folder / f'hud_key_{i + 1}.png')) for i, c in enumerate(COLORS)}
        self.bubble_image = load_smooth_image(str(folder / 'hud_bubble.png'))
        self.reset()

    def reset(self):
        self.time = 0.0
        self.held = None
        self.pop_age = self.POP_TIME
        self.refusal_serial = 0
        self.shake = None  # (colors it shakes, age)
        self.bubble = None  # (color, world point, age)

    def socket_center(self, index):
        return self.LEFT + index * self.SPACING, SCREEN_HEIGHT - self.TOP_MARGIN

    def update(self, dt, player, colors):
        self.time += dt
        self.pop_age += dt
        if player.color != self.held:
            self.held = player.color
            self.pop_age = 0.0
        serial = getattr(colors, 'refusal_serial', 0)
        if serial != self.refusal_serial:
            self.refusal_serial = serial
            if colors.refusal is not None:
                kind, color, point = colors.refusal
                if kind == 'needs':
                    self.shake = ((color,), 0.0)
                    self.bubble = (color, point, 0.0)
                elif kind == 'full' and color is not None:
                    self.shake = ((color,), 0.0)
                else:
                    self.shake = (COLORS, 0.0)
        if self.shake is not None:
            shaken, age = self.shake
            self.shake = (shaken, age + dt) if age + dt < self.SHAKE_TIME else None
        if self.bubble is not None:
            color, point, age = self.bubble
            self.bubble = (color, point, age + dt) if age + dt < self.BUBBLE_TIME else None

    @staticmethod
    def pop(t):
        """Ease out with a small overshoot."""
        t = max(0.0, min(1.0, t))
        return 1 + 2.2 * (t - 1) ** 3 + 1.2 * (t - 1) ** 2

    def shake_offset(self, color):
        if self.shake is None or color not in self.shake[0]:
            return 0.0
        t = self.shake[1] / self.SHAKE_TIME
        return math.sin(self.shake[1] * 55) * 6 * (1 - t)

    def draw(self, camera_x, camera_y=0):
        for index, color in enumerate(COLORS):
            x, y = self.socket_center(index)
            x += self.shake_offset(color)
            self.socket.draw(x, y, self.SOCKET, self.SOCKET)
            orb = self.orbs[color]
            if color == self.held:
                pulse = .5 + .5 * math.sin(self.time * 2.4)
                halo = self.halos[color]
                halo.opacify(.45 + .2 * pulse)
                halo.draw(x, y, 92, 92)
                halo.opacify(1.0)
                size = self.ORB * self.pop(self.pop_age / self.POP_TIME)
                orb.draw(x, y + 1.5 * math.sin(self.time * 2.4), size, size)
            else:
                needed = self.bubble is not None and self.bubble[0] == color
                if needed:
                    # Blink the socket of the color something just asked for.
                    orb.opacify(.25 + .55 * abs(math.sin(self.bubble[2] * 7)))
                    orb.draw(x, y, self.ORB * .85, self.ORB * .85)
                elif self.held is not None:
                    orb.opacify(.3)
                    orb.draw(x, y, self.ORB * .78, self.ORB * .78)
                orb.opacify(1.0)
            if self.held is not None:
                # Number keys switch the held color.
                key = self.keys[color]
                key.opacify(1.0 if color == self.held else .7)
                key.draw(x + 19, y - 21, self.KEY, self.KEY)
                key.opacify(1.0)
        if self.bubble is not None:
            self.draw_bubble(camera_x, camera_y)

    def draw_bubble(self, camera_x, camera_y):
        color, (px, py), age = self.bubble
        scale = self.pop(age / .25)
        fade = min(1.0, (self.BUBBLE_TIME - age) / .35)
        w, h = 44 * scale, 50 * scale
        x = px - camera_x
        y = py - camera_y + 34 + 8 * min(1.0, age / .4) + h / 2
        self.bubble_image.opacify(fade)
        self.bubble_image.draw(x, y, w, h)
        self.bubble_image.opacify(1.0)
        orb = self.orbs[color]
        orb.opacify(fade)
        # The bubble's round part sits a little above the image centre.
        orb.draw(x, y + h * .08, 26 * scale, 26 * scale)
        orb.opacify(1.0)
