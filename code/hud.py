"""The color HUD: the held color in a big centre socket with the other two
in small sockets either side, the stage's goals in the top left, and the
settings cog in the top right.

The sockets use no text. The held color's orb fills the centre socket and
glows; the other two wait in the side sockets with their 1-3 keycaps, and
pressing one slides that orb into the middle, growing, while the old one
shrinks out to the side. A refused click shakes the orb it is about
(blinking the color something needs), and a give that cannot work puts a
question mark bubble over the character's head.
"""
import math

from .colors import MIXES, file_key, is_mix, parts
from .display import load_smooth_image
from .settings import FONT_BOLD_PATH, FONT_PATH, IMAGE_ROOT, SCREEN_HEIGHT, SCREEN_WIDTH

COLORS = ('blue', 'green', 'yellow')


class ColorHUD:
    BIG = 92  # Centre socket, for the held color.
    SMALL = 56  # Side sockets, for the other two.
    GAP = 10  # Between the centre socket and each side one.
    # Each orb fills its socket's hollow (tools/make_hud.py): the hollow's
    # diameter and how far its centre sits above the socket's, as fractions
    # of the socket; the orb's own body is 60/64 of its image.
    BIG_HOLLOW, BIG_LIFT = 40 / 64, 1.5 / 64
    SMALL_HOLLOW, SMALL_LIFT = 22.8 / 40, 1.5 / 40
    ORB_FILL = 1.04 / (60 / 64)  # A hair over the hollow, so no dark ring shows.
    KEY = 24
    HALO = 150
    TOP_MARGIN = 58
    SLIDE_RATE = 14.0  # How fast orbs glide to a new slot.
    POP_TIME = .3
    SHAKE_TIME = .45
    BUBBLE_TIME = 1.4

    def __init__(self, level=None):
        folder = IMAGE_ROOT / 'ui/illustrated'
        # Top left: the stage and its goals (when a level is given).
        self.level = level
        self.goals = GoalPanel(level) if level is not None else None
        self.socket = load_smooth_image(str(folder / 'hud_socket.png'))
        self.big_socket = load_smooth_image(str(folder / 'hud_socket_big.png'))
        self.orbs = {c: load_smooth_image(str(folder / f'hud_orb_{file_key(c)}.png')) for c in COLORS + MIXES}
        # Around the middle socket while the held color is a relic's.
        self.relic_ring = load_smooth_image(str(folder / 'hud_relic_ring.png'))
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
        self.needed = None  # (color something asked for, age): its orb blinks.
        self.question = None  # Age of the puzzled bubble over the character's head.
        self.head = None  # World point just above the character's head.
        self.places = {}  # Color -> its orb's (x, y, size) as drawn, gliding to its slot.
        self.relic = None  # The held color's relic, if it came from one.
        self.relic_age = 0.0

    @property
    def center(self):
        return SCREEN_WIDTH / 2, SCREEN_HEIGHT - self.TOP_MARGIN

    def slot_center(self, slot):
        """Socket centre of slot -1 (left), 0 (middle) or 1 (right)."""
        x, y = self.center
        return x + slot * ((self.BIG + self.SMALL) / 2 + self.GAP), y

    def orb_place(self, slot):
        """Where an orb sits in a slot's hollow, and how big it is drawn."""
        x, y = self.slot_center(slot)
        socket, hollow, lift = ((self.BIG, self.BIG_HOLLOW, self.BIG_LIFT) if slot == 0
                                else (self.SMALL, self.SMALL_HOLLOW, self.SMALL_LIFT))
        return x, y + socket * lift, socket * hollow * self.ORB_FILL

    def slots(self):
        """Each color's slot: the held one in the middle, the others either side in key order."""
        if self.held is None:
            return {}
        # A mix shows the two colors it is made of either side.
        others = list(parts(self.held)) if is_mix(self.held) else [c for c in COLORS if c != self.held]
        return {self.held: 0, others[0]: -1, others[1]: 1}

    @property
    def ORB(self):
        return self.orb_place(0)[2]

    def socket_center(self, index):
        return self.slot_center(index - 1)

    def update(self, dt, player, colors):
        self.time += dt
        self.pop_age += dt
        self.head = (player.x, player.top)
        if self.goals is not None:
            self.goals.update(dt)
        if player.color != self.held:
            if self.held is None:
                self.pop_age = 0.0  # The first color pops into the middle.
                self.places = {}
            self.held = player.color
        relic = getattr(player, 'relic', None)
        if relic != self.relic:
            self.relic, self.relic_age = relic, 0.0
        self.relic_age += dt
        # Orbs glide toward their slots, growing into the middle or shrinking out.
        follow = 1 - math.exp(-self.SLIDE_RATE * max(dt, 0))
        for color, slot in self.slots().items():
            goal = self.orb_place(slot)
            now = self.places.get(color, goal)
            self.places[color] = tuple(n + (g - n) * follow for n, g in zip(now, goal))
        serial = getattr(colors, 'refusal_serial', 0)
        if serial != self.refusal_serial:
            self.refusal_serial = serial
            if colors.refusal is not None:
                kind, color, point = colors.refusal
                if kind in ('needs', 'full', 'relic', 'relic_only') and player.color is not None:
                    # Tried to give a color that does not fit, or to something
                    # that already holds one: the character is puzzled.
                    self.question = 0.0
                if kind == 'needs':
                    self.shake = ((color,), 0.0)
                    self.needed = (color, 0.0)
                elif kind in ('full', 'relic', 'relic_only', 'mixed') and color is not None:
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
        if self.shake is None or (color not in self.shake[0]
                                  and not (color == 'all' and len(self.shake[0]) == len(COLORS))):
            return 0.0
        t = self.shake[1] / self.SHAKE_TIME
        return math.sin(self.shake[1] * 55) * 6 * (1 - t)

    def draw(self, camera_x, camera_y=0):
        if self.goals is not None:
            self.goals.draw()
        slots = self.slots()
        by_slot = {slot: color for color, slot in slots.items()}
        for slot in (-1, 0, 1):
            x, y = self.slot_center(slot)
            # A socket shakes with its orb; empty ones when everything does.
            x += self.shake_offset(by_slot.get(slot, 'all'))
            if slot == 0:
                self.big_socket.draw(x, y, self.BIG, self.BIG)
            else:
                self.socket.draw(x, y, self.SMALL, self.SMALL)
        if self.held is None:
            if self.needed is not None:
                # Blink, in the middle, the color something just asked for.
                color, age = self.needed
                x, y, size = self.orb_place(0)
                orb = self.orbs[color]
                orb.opacify(.2 + .5 * abs(math.sin(age * 7)))
                orb.draw(x + self.shake_offset(color), y, size, size)
                orb.opacify(1.0)
        else:
            # Side orbs first, then the held one over them as it slides in.
            for color in sorted(slots, key=lambda c: slots[c] == 0):
                self.draw_orb(color, slots[color])
        if self.question is not None and self.head is not None:
            self.draw_question(camera_x, camera_y)

    def draw_orb(self, color, slot):
        x, y, size = self.places.get(color, self.orb_place(slot))
        x += self.shake_offset(color)
        orb = self.orbs[color]
        if slot == 0:
            pulse = .5 + .5 * math.sin(self.time * 2.4)
            glow = self.HALO * size / self.ORB
            for part in parts(color):  # A mix glows in both its colors.
                halo = self.halos[part]
                halo.opacify((.4 + .2 * pulse) / len(parts(color)) ** .5)
                halo.draw(x, y, glow, glow)
                halo.opacify(1.0)
            size *= self.pop(self.pop_age / self.POP_TIME)
            orb.draw(x, y + 1.2 * math.sin(self.time * 2.4), size, size)
            if self.relic is not None:
                # A relic's color: a slowly turning golden ring around the socket.
                ring = self.relic_ring
                ring.opacify(min(1.0, self.relic_age / .3))
                ring_size = self.BIG * 1.12 * self.pop(self.relic_age / self.POP_TIME)
                ring.rotate_draw(self.time * .4, x, y, ring_size, ring_size)
                ring.opacify(1.0)
            return
        needed = self.needed is not None and self.needed[0] == color
        orb.opacify(.35 + .6 * abs(math.sin(self.needed[1] * 7)) if needed else .9)
        orb.draw(x, y, size, size)
        orb.opacify(1.0)
        if is_mix(self.held) or self.relic is not None:
            return  # A mix or a relic's color cannot be switched: no keys.
        # The number key that brings this color to the middle.
        key = self.keys[color]
        sx, sy = self.slot_center(slot)
        key.draw(sx + self.SMALL * .36, sy - self.SMALL * .36, self.KEY, self.KEY)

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
