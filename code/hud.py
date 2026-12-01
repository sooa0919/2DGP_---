"""The color HUD: three sockets for the colors the character can hold,
the stage's goals in the top left, and the settings cog in the top right.

The sockets use no text. The held color's orb glows in its socket, the others wait
as faint orbs with their 1-3 keycaps, and a refused click shakes the socket
it is about (blinking the color something needs), and a give that cannot
work puts a question mark bubble over the character's head.
"""
import math

from .display import load_smooth_image
from .settings import FONT_BOLD_PATH, FONT_PATH, IMAGE_ROOT, SCREEN_HEIGHT, SCREEN_WIDTH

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

    def __init__(self, level=None):
        folder = IMAGE_ROOT / 'ui/illustrated'
        # Top left: the stage and its goals (when a level is given).
        self.level = level
        self.goals = GoalPanel(level) if level is not None else None
        self.socket = load_smooth_image(str(folder / 'hud_socket.png'))
        self.orbs = {c: load_smooth_image(str(folder / f'hud_orb_{c}.png')) for c in COLORS}
        self.halos = {c: load_smooth_image(str(folder / f'hud_halo_{c}.png')) for c in COLORS}
        self.keys = {c: load_smooth_image(str(folder / f'hud_key_{i + 1}.png')) for i, c in enumerate(COLORS)}
        self.question_image = load_smooth_image(str(folder / 'hud_question.png'))
        self.reset()

    def reset(self):
        self.time = 0.0
        self.held = None
        self.pop_age = self.POP_TIME
        self.refusal_serial = 0
        self.shake = None  # (colors it shakes, age)
        self.needed = None  # (color something asked for, age): its socket blinks.
        self.question = None  # Age of the puzzled bubble over the character's head.
        self.head = None  # World point just above the character's head.

    def socket_center(self, index):
        # Centred along the top of the screen.
        return SCREEN_WIDTH / 2 + (index - 1) * self.SPACING, SCREEN_HEIGHT - self.TOP_MARGIN

    def update(self, dt, player, colors):
        self.time += dt
        self.pop_age += dt
        self.head = (player.x, player.top)
        if self.goals is not None:
            self.goals.update(dt)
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
                    self.needed = (color, 0.0)
                elif kind == 'full' and color is not None:
                    self.shake = ((color,), 0.0)
                else:
                    self.shake = (COLORS, 0.0)
        if self.shake is not None:
            shaken, age = self.shake
            self.shake = (shaken, age + dt) if age + dt < self.SHAKE_TIME else None
        if self.needed is not None:
            color, age = self.needed
            self.needed = (color, age + dt) if age + dt < self.BUBBLE_TIME else None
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
        if self.goals is not None:
            self.goals.draw()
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
                needed = self.needed is not None and self.needed[0] == color
                if needed:
                    # Blink the socket of the color something just asked for.
                    orb.opacify(.25 + .55 * abs(math.sin(self.needed[1] * 7)))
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


def text_width(text, size):
    """Kkakdugi Drafting is near fixed-pitch: wide (CJK) glyphs are 0.8 of
    the size, everything else 0.4 (measured with Pillow)."""
    return sum(size * (.8 if ord(c) >= 0x2E80 else .4) for c in text)


class GoalPanel:
    """The stage name and its current goal in a see-through box.

    A goal done is ticked and struck through, then the next one appears.
    Goals come from the level (`goals`, `goal_index`), which ticks them off
    by what the player does.
    """
    LEFT = 18
    TOP_MARGIN = 40  # From the top of the screen to the top of the box.
    HEIGHT = 70
    CAP = 22
    PAD = 16
    TITLE_SIZE = 18
    GOAL_SIZE = 15
    TITLE_COLOR = (250, 246, 232)
    GOAL_COLOR = (236, 228, 196)
    DONE_COLOR = (170, 166, 148)
    SHADOW = (24, 28, 22)
    STRIKE_TIME = .3
    HOLD_TIME = .7
    POP_TIME = .3

    def __init__(self, level):
        import pico2d
        folder = IMAGE_ROOT / 'ui/illustrated'
        self.level = level
        self.title_font = pico2d.load_font(str(FONT_BOLD_PATH), self.TITLE_SIZE)
        self.goal_font = pico2d.load_font(str(FONT_PATH), self.GOAL_SIZE)
        self.panel = [load_smooth_image(str(folder / f'goal_panel_{part}.png')) for part in ('left', 'mid', 'right')]
        self.bullet = load_smooth_image(str(folder / 'goal_bullet.png'))
        self.check = load_smooth_image(str(folder / 'goal_check.png'))
        self.strike = load_smooth_image(str(folder / 'goal_strike.png'))
        self.shown = getattr(level, 'goal_index', 0)  # The goal on screen.
        self.done_age = None  # Time since the shown goal was done.
        self.pop_age = self.POP_TIME

    @property
    def title(self):
        return f"STAGE {getattr(self.level, 'stage_number', 0)} : {self.level.name}"

    @property
    def goals(self):
        return list(getattr(self.level, 'goals', ()))

    @property
    def goal(self):
        goals = self.goals
        if self.shown < len(goals):
            return goals[self.shown]
        return goals[-1] if goals else ''

    def update(self, dt):
        self.pop_age += dt
        index = getattr(self.level, 'goal_index', 0)
        if index < self.shown:  # The stage was reset.
            self.shown, self.done_age = index, None
            return
        if index > self.shown:
            if self.done_age is None:
                self.done_age = 0.0
            else:
                self.done_age += dt
            last = self.shown >= len(self.goals) - 1
            if self.done_age >= self.STRIKE_TIME + self.HOLD_TIME and not last:
                self.shown += 1
                self.done_age = None
                self.pop_age = 0.0

    @property
    def strike_progress(self):
        if self.done_age is None:
            return 0.0
        t = min(1.0, self.done_age / self.STRIKE_TIME)
        return t * t * (3 - 2 * t)

    def draw_text(self, font, x, y, text, color):
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            font.draw(x + dx, y + dy, text, self.SHADOW)
        font.draw(x, y, text, color)

    def draw(self):
        title, goal = self.title, self.goal
        bullet = 20
        goal_width = text_width(goal, self.GOAL_SIZE)
        inner = max(text_width(title, self.TITLE_SIZE), bullet + 8 + goal_width)
        width = inner + self.PAD * 2
        top = SCREEN_HEIGHT - self.TOP_MARGIN
        y = top - self.HEIGHT / 2
        left, mid, right = self.panel
        left.draw(self.LEFT + self.CAP / 2, y, self.CAP, self.HEIGHT)
        mid.draw(self.LEFT + width / 2, y, width - self.CAP * 2 + 1, self.HEIGHT)
        right.draw(self.LEFT + width - self.CAP / 2, y, self.CAP, self.HEIGHT)
        x = self.LEFT + self.PAD
        self.draw_text(self.title_font, x, top - 20, title, self.TITLE_COLOR)
        if not goal:
            return
        goal_y = top - 48
        done = self.done_age is not None
        # The bullet pops in with a new goal and turns into a tick when done.
        scale = ColorHUD.pop(self.pop_age / self.POP_TIME) if not done else 1.0
        (self.check if done else self.bullet).draw(x + bullet / 2, goal_y, bullet * scale, bullet * scale)
        text_x = x + bullet + 8
        self.draw_text(self.goal_font, text_x, goal_y, goal, self.DONE_COLOR if done else self.GOAL_COLOR)
        if done:
            length = goal_width * self.strike_progress
            if length > 0:
                self.strike.draw(text_x + length / 2, goal_y, length, 2)
