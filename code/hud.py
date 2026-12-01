"""The color HUD: three sockets for the colors the character can hold,
and the settings cog in the top right corner.

There is no text. The held color's orb glows in its socket, the others wait
as faint orbs with their 1-3 keycaps, and a refused click shakes the socket
it is about and, when something needs a color, pops a bubble showing it.
"""
import math

from .display import load_smooth_image
from .settings import IMAGE_ROOT, SCREEN_HEIGHT, SCREEN_WIDTH

COLORS = ('blue', 'green', 'yellow')


class ColorHUD:
    SOCKET = 68
    ORB = 42
    KEY = 26
    HALO = 112
    SPACING = 80
    TOP_MARGIN = 54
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
        self.question_image = load_smooth_image(str(folder / 'hud_question.png'))
        self.reset()

    def reset(self):
        self.time = 0.0
        self.held = None
        self.pop_age = self.POP_TIME
        self.refusal_serial = 0
        self.shake = None  # (colors it shakes, age)
        self.bubble = None  # (color, world point, age)
        self.question = None  # Age of the puzzled bubble over the character's head.
        self.head = None  # World point just above the character's head.

    def socket_center(self, index):
        # Centred along the top of the screen.
        return SCREEN_WIDTH / 2 + (index - 1) * self.SPACING, SCREEN_HEIGHT - self.TOP_MARGIN

    def update(self, dt, player, colors):
        self.time += dt
        self.pop_age += dt
        self.head = (player.x, player.top)
        if player.color != self.held:
            self.held = player.color
            self.pop_age = 0.0
        serial = getattr(colors, 'refusal_serial', 0)
        if serial != self.refusal_serial:
            self.refusal_serial = serial
            if colors.refusal is not None:
                kind, color, point = colors.refusal
                if kind in ('needs', 'full') and player.color is not None:
                    # Tried to give a color that does not fit, or to something
                    # that already holds one: the character is puzzled.
                    self.question = 0.0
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
        if self.question is not None:
            self.question = self.question + dt if self.question + dt < self.BUBBLE_TIME else None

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
                halo.draw(x, y, self.HALO, self.HALO)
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
                key.draw(x + 23, y - 26, self.KEY, self.KEY)
                key.opacify(1.0)
        if self.bubble is not None:
            self.draw_bubble(camera_x, camera_y)
        if self.question is not None and self.head is not None:
            self.draw_question(camera_x, camera_y)

    def draw_question(self, camera_x, camera_y):
        age = self.question
        scale = self.pop(age / .25)
        fade = min(1.0, (self.BUBBLE_TIME - age) / .35)
        w, h = 46 * scale, 52 * scale
        x = self.head[0] - camera_x + 18
        y = self.head[1] - camera_y - 2 + 6 * min(1.0, age / .4) + h / 2
        image = self.question_image
        image.opacify(fade)
        # A small puzzled tilt back and forth.
        image.rotate_draw(.12 * math.sin(age * 9) * (1 - age / self.BUBBLE_TIME), x, y, w, h)
        image.opacify(1.0)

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


class SettingsButton:
    """A parchment cog in the top right; clicking it opens the settings."""
    SIZE = 48
    MARGIN = 40

    def __init__(self):
        folder = IMAGE_ROOT / 'ui/illustrated'
        self.image = load_smooth_image(str(folder / 'hud_gear.png'))
        self.hover_image = load_smooth_image(str(folder / 'hud_gear_hover.png'))
        self.hover = False
        self.angle = 0.0

    @property
    def center(self):
        return SCREEN_WIDTH - self.MARGIN, SCREEN_HEIGHT - self.MARGIN

    def contains(self, x, y):
        """`x`, `y` in game coordinates (origin at the bottom left)."""
        cx, cy = self.center
        return (x - cx) ** 2 + (y - cy) ** 2 <= (self.SIZE / 2 + 4) ** 2

    def clicked(self, event):
        import pico2d
        return (event.type == pico2d.SDL_MOUSEBUTTONDOWN and event.button == pico2d.SDL_BUTTON_LEFT
                and self.contains(event.x, SCREEN_HEIGHT - event.y))

    def update(self, dt, mouse):
        self.hover = mouse is not None and self.contains(*mouse)
        # The cog turns a little while the cursor rests on it.
        if self.hover:
            self.angle += dt * 1.6

    def draw(self):
        x, y = self.center
        image = self.hover_image if self.hover else self.image
        image.rotate_draw(self.angle, x, y, self.SIZE, self.SIZE)
