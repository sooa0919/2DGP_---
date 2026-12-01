"""Devices of the temple, the last stage.

* Mixer: takes up to two different colors and gives them back as one mix.
  A mix put back into an empty mixer comes apart into its two colors, so a
  wrong mix never locks colors away.
* RelicPedestal: holds one of the three relic colors. A color taken from it
  is marked as that relic's (player.relic) and is the only one the altar
  accepts; it may also be put back on its own pedestal.
* Altar: three sockets, one per relic. When all three are filled, the world
  gets its color back.
* SealDoor: a door sealed with a mixed color. Given that mix, it slides up
  into the ceiling and stays open (the seal keeps the color).

Each decides for itself what it takes and gives (can_exchange, exchange)
and why it refuses (refusal), for ColorSystem.
"""
from .colors import BASE, is_mix, mix, parts
from .level import Platform


class Box:
    def __init__(self, left, bottom, right, top, name):
        self.left, self.bottom, self.right, self.top, self.name = left, bottom, right, top, name
        self.animation_time = 0.0

    @property
    def center(self):
        return (self.left + self.right) / 2, (self.bottom + self.top) / 2


class Mixer(Box):
    MAX = 2

    def __init__(self, left, bottom, right, top, name='색 혼합기'):
        super().__init__(left, bottom, right, top, name)
        self.reset()

    def reset(self):
        self.slots = []
        self.animation_time = 0.0
        self.mixed_age = None  # Time since the two colors blended; None while apart.

    @property
    def blended(self):
        return self.mixed_age is not None

    @property
    def stored_color(self):
        """What a click takes: the mix once blended, else the last color put in."""
        if self.blended:
            return mix(*self.slots)
        return self.slots[-1] if self.slots else None

    @property
    def required_color(self):
        return None

    def update(self, dt):
        self.animation_time += dt
        if self.mixed_age is not None:
            self.mixed_age += dt

    def can_exchange(self, player):
        if player.color is None:
            return bool(self.slots)
        if getattr(player, 'relic', None) is not None:
            return False
        if is_mix(player.color):
            return not self.slots  # A mix goes back into an empty mixer, to be split.
        return len(self.slots) < self.MAX and player.color not in self.slots

    def refusal(self, player):
        if player.color is None:
            return ('needs', None)  # Nothing in it to take.
        if getattr(player, 'relic', None) is not None:
            return ('relic', player.color)
        return ('full', player.color)  # A mix, a color it already has, or no room.

    def exchange(self, player):
        if player.color is None:
            color = self.stored_color
            if self.blended:
                self.slots.clear()
            else:
                self.slots.pop()
            self.mixed_age = None
            player.color = color
            return 'reclaim', color
        color = player.color
        player.color = None
        if is_mix(color):
            # A mix put back comes apart: one color in each cup, taken out one by one.
            self.slots = list(parts(color))
            self.mixed_age = None
            return 'give', color
        self.slots.append(color)
        if len(self.slots) == 2:
            self.mixed_age = 0.0  # Two different colors blend at once.
        return 'give', color


class RelicPedestal(Box):
    def __init__(self, left, bottom, right, top, color, name):
        super().__init__(left, bottom, right, top, name)
        self.color = color
        self.key = color  # One relic per color.
        self.reset()

    def reset(self):
        self.active = True
        self.animation_time = 0.0

    @property
    def stored_color(self):
        return self.color if self.active else None

    @property
    def required_color(self):
        return self.color

    def update(self, dt):
        self.animation_time += dt

    def can_exchange(self, player):
        if self.active:
            return player.color is None
        return player.color == self.color and getattr(player, 'relic', None) == self.key

    def refusal(self, player):
        if self.active:
            return ('full', player.color)
        return ('relic_only', self.color)

    def exchange(self, player):
        if self.active:
            self.active = False
            player.color = self.color
            player.relic = self.key
            return 'extract', self.color
        self.active = True
        player.color = None
        return 'deposit', self.color


class Altar(Box):
    def __init__(self, left, bottom, right, top, name='색의 제단'):
        super().__init__(left, bottom, right, top, name)
        self.reset()

    def reset(self):
        self.filled = {color: False for color in BASE}
        self.fill_age = {color: None for color in BASE}
        self.animation_time = 0.0

    @property
    def stored_color(self):
        return None  # What is offered stays.

    @property
    def required_color(self):
        return next((c for c in BASE if not self.filled[c]), None)

    @property
    def count(self):
        return sum(self.filled.values())

    @property
    def complete(self):
        return all(self.filled.values())

    def update(self, dt):
        self.animation_time += dt
        for color, age in self.fill_age.items():
            if age is not None:
                self.fill_age[color] = age + dt

    def can_exchange(self, player):
        relic = getattr(player, 'relic', None)
        return relic is not None and player.color == relic and not self.filled[relic]

    def refusal(self, player):
        if player.color is None or is_mix(player.color):
            return ('relic_only', self.required_color)
        return ('relic_only', player.color)  # Any color, not the relic's.

    def exchange(self, player):
        color = player.color
        self.filled[color] = True
        self.fill_age[color] = 0.0
        player.color = None
        return 'give', color


class SealDoor(Box):
    OPEN_TIME = 1.6

    def __init__(self, left, bottom, right, top, required_color, name='봉인된 문'):
        super().__init__(left, bottom, right, top, name)
        self.required_color = required_color
        self.reset()

    def reset(self):
        self.active = False
        self.offset = 0.0  # How far it has slid up into the ceiling.
        self.animation_time = 0.0

    @property
    def stored_color(self):
        return None  # The seal keeps its color; the door stays open.

    @property
    def height(self):
        return self.top - self.bottom

    @property
    def opening(self):
        return self.active and self.offset < self.height

    def update(self, dt):
        self.animation_time += dt
        if self.active:
            p = min(1.0, self.offset / self.height + max(dt, 0) / self.OPEN_TIME)
            self.offset = self.height * p

    def can_exchange(self, player):
        return (not self.active and player.color == self.required_color
                and getattr(player, 'relic', None) is None)

    def refusal(self, player):
        if self.active:
            return ('full', player.color)
        if getattr(player, 'relic', None) is not None:
            return ('relic', player.color)
        return ('needs', self.required_color)

    def exchange(self, player):
        color = player.color
        self.active = True
        player.color = None
        return 'give', color

    def platform(self):
        bottom = self.bottom + self.offset
        return Platform(self.left, bottom, self.right, self.top) if bottom < self.top - 1 else None

    @property
    def colors(self):
        return parts(self.required_color)
