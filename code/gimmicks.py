"""State-based vines, a light switch and independently falling water blocks."""
from dataclasses import dataclass

from .level import Platform


@dataclass
class Vine:
    left: float
    bottom: float
    stem_right: float
    top: float
    unlock_stage: int
    name: str
    active: bool = False
    animation_time: float = 0.0
    required_color: str = 'green'
    cap_right: float | None = None
    min_leaf_top: float | None = None
    # 0 = dormant sprout, 1 = fully grown. Grows toward 1 while green, and
    # withers back (the growth played in reverse) once green is taken.
    growth: float = 0.0

    GROW_TIME = .9
    LEAF_MARGIN = 12  # A leaf is solid once the stem has grown this far past it.

    @property
    def right(self):
        return self.cap_right if self.active and self.cap_right is not None else self.stem_right

    @property
    def stored_color(self):
        return self.required_color if self.active else None

    def reset(self):
        self.active = False
        self.animation_time = 0.0
        self.growth = 0.0

    def update(self, dt):
        step = max(0.0, dt) / self.GROW_TIME
        self.growth = min(1.0, self.growth + step) if self.active else max(0.0, self.growth - step)

    @property
    def reach(self):
        """Current height of the stem top, with an eased growth curve."""
        g = self.growth
        eased = 1 - (1 - g) ** 2.2  # Shoots up quickly, then settles.
        return self.bottom + (self.top - self.bottom) * eased

    def grown_leaves(self):
        return [leaf for leaf in self.leaves()
                if leaf.top <= self.reach - self.LEAF_MARGIN or self.growth >= 1]

    def leaves(self):
        heights = list(range(int(self.bottom) + 80, int(self.top), 80)) + [int(self.top)]
        return [Platform(self.left, y - 8,
                         self.cap_right if y == self.top and self.cap_right is not None else self.stem_right,
                         y, one_way=True) for y in heights
                if self.min_leaf_top is None or y >= self.min_leaf_top]


@dataclass
class LiftVine:
    """A bright vine that grows under a leaf platform and pushes it up.

    Dormant, it is a small sprout like the climbing vine's. It takes green
    through the sprout, its stem, or the mat it carries, so it can be used
    from on top of the mat. It has no climbing leaves. When its green is
    taken back it withers slowly and lowers the platform back to rest, so a
    fall never strands the climb; it waits while someone still stands on it.
    """
    left: float
    bottom: float  # Ground under the stem.
    right: float
    support: float  # Where the stem meets the platform before any lift.
    lift: float  # How far it can raise the platform.
    name: str
    platform: object = None  # The LeafPlatform it carries (has `offset`).
    active: bool = False
    animation_time: float = 0.0
    required_color: str = 'green'
    unlock_stage: int = 0
    growth: float = 0.0

    GROW_TIME = 1.8
    WITHER_TIME = 4.0  # Slower than growing: the mat sinks gently.
    BUD_HEIGHT = 70  # Clickable height of the dormant sprout.

    @property
    def stored_color(self):
        return self.required_color if self.active else None

    @property
    def stem_right(self):
        return self.right

    @property
    def full_height(self):
        return self.support + self.lift

    @property
    def reach(self):
        g = self.growth
        eased = g * g * (3 - 2 * g)  # Smooth start and stop, so a rider is carried gently.
        return self.bottom + (self.full_height - self.bottom) * eased

    @property
    def top(self):
        return max(self.bottom + self.BUD_HEIGHT, self.reach + 6)

    def mat_box(self):
        p = self.platform
        if p is None:
            return None
        return p.left, p.bottom + p.offset, p.right, p.top + p.offset

    @property
    def bounds(self):
        """Hit rectangle around the sprout or stem and the carried mat."""
        box = self.mat_box()
        if box is None:
            return self.left, self.bottom, self.right, self.top
        return (min(self.left, box[0]), self.bottom, max(self.right, box[2]), max(self.top, box[3]))

    def contains_point(self, x, y):
        if self.left <= x < self.right and self.bottom <= y <= self.top:
            return True
        box = self.mat_box()
        return box is not None and box[0] <= x < box[2] and box[1] <= y <= box[3]

    def reset(self):
        self.active = False
        self.animation_time = 0.0
        self.growth = 0.0

    def update(self, dt, ridden=False):
        """`ridden`: someone stands on the mat, so a withering vine holds it up
        until they step off (they can still jump on from a full-height mat)."""
        dt = max(0.0, dt)
        if self.active:
            self.growth = min(1.0, self.growth + dt / self.GROW_TIME)
        elif not ridden:
            self.growth = max(0.0, self.growth - dt / self.WITHER_TIME)
        if self.platform is not None:
            pushed = max(0.0, min(self.lift, self.reach - self.support))
            self.platform.offset = self.platform.rest + pushed


@dataclass
class Lamp:
    left: float
    bottom: float
    right: float
    top: float
    unlock_stage: int = 7
    name: str = '출구 등불'
    active: bool = False
    animation_time: float = 0.0
    required_color: str = 'yellow'

    @property
    def stored_color(self):
        return 'yellow' if self.active else None

    def reset(self):
        self.active = False
        self.animation_time = 0.0


@dataclass
class FallingWaterGroup:
    has_blue: bool = True


@dataclass
class FallingWater:
    left: float
    bottom: float
    right: float
    top: float
    initial_top: float
    group: FallingWaterGroup | None = None
    animation_time: float = 0.0
    unlock_stage: int = 6
    required_color: str = 'blue'
    name: str = '떨어지는 물'
    speed: float = 100.0

    def __post_init__(self):
        if self.group is None:
            self.group = FallingWaterGroup()

    @property
    def has_blue(self):
        return self.group.has_blue

    @has_blue.setter
    def has_blue(self, value):
        self.group.has_blue = value

    @property
    def color_owner(self):
        return self.group

    @property
    def stored_color(self):
        return 'blue' if self.has_blue else None

    @property
    def solid(self):
        return not self.has_blue

    def reset(self):
        self.has_blue = True
        self.animation_time = 0.0
        self.top = self.initial_top
        self.bottom = self.top - 80

    def update(self, dt):
        if not self.has_blue:
            return
        self.top = 96 + (self.top - 96 - self.speed * dt) % 880
        self.bottom = self.top - 80

    def platform(self):
        return Platform(self.left, self.bottom, self.right, self.top, one_way=True)
