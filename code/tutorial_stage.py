"""The tutorial stage, played before stage one.

Five short sections, left to right (after the design sheet in
previews/, not copied exactly):

1. Controls: walk, jump up two steps, drop through a leaf mat with S.
2. Blue: give blue to a frozen water wall so it flows and lets you through,
   then take blue from a pool so it freezes into a bridge.
3. Switching: holding blue, a lamp asks for yellow; press 3 to switch.
4. Yellow: the lit lamp brings out light platforms over a pit.
5. Green: take green from a sprout, grow a vine and climb to the exit gate.

Every pit has a floor and a way back, so a slip never resets the stage.
Terrain art comes from tools/make_tutorial_stage.py, which reads the same
geometry from here.
"""
from dataclasses import dataclass, replace
import json

from .level import Level, Platform, Water
from .diamond import Diamond
from .gimmicks import Vine
from .stage_devices import StageDevice
from .stage_geometry import terrain_spans
from .settings import IMAGE_ROOT

WIDTH, HEIGHT = 4000, 720
GROUND = 72

# Solid terrain, drawn as grassy earth (or, for the hanging wall, as earth
# hanging from above).
TERRAIN = (
    Platform(0, 0, 1400, GROUND),
    Platform(330, GROUND, 450, 150),  # Step one.
    Platform(450, GROUND, 570, 230),  # Step two.
    Platform(1400, 0, 1700, 24),  # Floor under the pool.
    Platform(1700, 0, 2350, 180),  # Ledge after the pool.
    Platform(2350, 0, 2850, 24),  # Floor of the light pit.
    Platform(2350, 24, 2440, 100),  # A step back out of the light pit.
    Platform(2850, 0, 3460, 300),  # The green ledge.
    Platform(3460, 0, WIDTH, 520),  # The high ledge with the exit.
)
HANGING = (Platform(745, 200, 905, HEIGHT),)  # Too low to pass on the leaf mat.

# Stage one's first leaf mat (sprite leaf_0), moved here as a one-way ledge
# off step two. Its collision is stage one's, shifted by this much.
LEAF_SHIFT = (-963, 25)
LEAF_ART = (1510, 143, 1705, 218)

ICE_WALL = (1150, GROUND, 1210, HEIGHT)
POOL = (1400, 24, 1700, 70)
LAMP = (2130, 180, 2240, 300)  # Stage one's upper lamp sprite, on the ledge.
LIGHT_SLABS = ((2450, 211, 2545, 225), (2600, 246, 2695, 260), (2750, 281, 2840, 295))
SPROUT = (2990, 334)  # Orb centre of the green sprout.
VINE = (3330, 300, 3400, 520)  # Stem left, bottom, stem right, top.
GATE = (3790, 520, 3930, 690)  # The exit arch.


@dataclass
class ColorSprout:
    """A sprout cradling a color orb, like stage one's blue source."""
    x: float
    y: float
    color: str
    active: bool = True
    animation_time: float = 0.0
    sprite_name: str = 'sprout'  # Drawn by the stage art, not DiamondRenderer.

    WIDTH = 32
    HEIGHT = 36
    FRAMES = 5
    FPS = 8

    left = property(lambda self: self.x - self.WIDTH / 2)
    right = property(lambda self: self.x + self.WIDTH / 2)
    bottom = property(lambda self: self.y - self.HEIGHT / 2)
    top = property(lambda self: self.y + self.HEIGHT / 2)

    @property
    def required_color(self):
        return self.color

    @property
    def stored_color(self):
        return self.color if self.active else None

    @property
    def frame(self):
        return int(self.animation_time * self.FPS) % self.FRAMES

    def update(self, dt):
        self.animation_time = (self.animation_time + dt) % (self.FRAMES / self.FPS)

    def reset(self):
        self.active = True
        self.animation_time = 0.0


def leaf_mat_spans():
    rows = json.loads((IMAGE_ROOT / 'background/stage1/leaf_collision.json').read_text(encoding='utf-8'))[0]
    dx, dy = LEAF_SHIFT
    return [replace(p, left=p.left + dx, right=p.right + dx, bottom=p.bottom + dy, top=p.top + dy,
                    left_top=p.left_top + dy, center_top=p.center_top + dy, right_top=p.right_top + dy)
            for p in terrain_spans(rows, one_way=True, drop_group='tutorial_leaf')]


class TutorialStage(Level):
    is_tutorial = True  # Key hints and the wake-up belong here.
    gimmicks_enabled = True
    show_color_messages = False
    starting_blue = False
    jump_speed = 650.0
    step_height = 10
    object_shadows = False  # Stage one's painted shadows do not fit here.
    art = 'tutorial'  # Drawn by TutorialArt.
    grass_path = IMAGE_ROOT / 'background/tutorial/grass_tufts.json'

    def __init__(self):
        self.name = '숲의 입구'
        self.stage_number = 0
        self.width, self.height = WIDTH, HEIGHT
        self.spawn = (100.0, float(GROUND))
        gate_left, _, gate_right, _ = GATE
        self.end_x = (gate_left + gate_right) / 2 - 20
        self.objects = []
        self.platforms = list(TERRAIN) + list(HANGING)
        self.leaf_spans = leaf_mat_spans()
        self.color_sources = [Diamond(1000, 106),
                              ColorSprout(*SPROUT, 'green')]
        self.ice_wall = Water(*ICE_WALL, is_waterfall=True)
        self.pool = Water(*POOL)
        self.water = [self.ice_wall, self.pool]
        self.lamp = StageDevice(*LAMP, '빛 등불', required_color='yellow')
        self.light_slabs = [Platform(*slab, one_way=True) for slab in LIGHT_SLABS]
        stem_left, bottom, stem_right, top = VINE
        self.vines = [Vine(stem_left, bottom, stem_right, top, 0, '오르는 덩굴', cap_right=TERRAIN[-1].left + 12)]
        self.lift_vines = []
        self.on_vine = None
        self.progress = 99
        self.reset()

    # Which devices a color can reach (ColorSystem), and which light up.
    @property
    def devices(self):
        return self.vines + [self.lamp]

    @property
    def light_switches(self):
        return [self.lamp]

    @property
    def next_level(self):
        from .illustrated_level import IllustratedLevel
        return IllustratedLevel

    def reset(self):
        super().reset()  # Water to gray, sources full.
        self.pool.has_blue = True  # The pool starts as water to be frozen.
        for device in self.devices:
            device.reset()
        self._vine_states = {}
        self.water_time = 0.0
        self.complete = False
        self.goal_index = 0
        # What the player has actually done, for the goals.
        self.walked = 0.0
        self.jumped = self.stood_on_light = self.stood_on_vine = False
        self._last_x = None

    def collision_platforms(self):
        result = self.platforms + self.leaf_spans
        result += [Platform(w.left, w.bottom, w.right, w.top) for w in self.water if w.solid]
        if self.lamp.active:
            result += self.light_slabs
        for vine in self.vines:
            result += vine.grown_leaves()
        return result

    def terrain_surface(self, x, reference_y, limit=10):
        candidates = [(p, p.surface_y(x)) for p in self.leaf_spans if p.left <= x < p.right]
        candidates = [c for c in candidates if abs(c[1] - reference_y) <= limit + .01]
        return min(candidates, key=lambda c: abs(c[1] - reference_y)) if candidates else None

    max_walk_slope = 1.25

    def walk_terrain(self, start_x, end_x, start_y):
        """Follow the leaf mat's uneven top, as stage one does (see IllustratedLevel)."""
        import math
        steps = max(1, math.ceil(abs(end_x - start_x) / 2))
        height, spans = start_y, set()
        for i in range(steps + 1):
            x = start_x + (end_x - start_x) * i / steps
            surface = self.terrain_surface(x, height, self.step_height)
            if surface is None:
                return None, spans
            p, next_height = surface
            if abs(next_height - start_y) > self.step_height + self.max_walk_slope * abs(x - start_x):
                return None, spans
            height = next_height
            spans.add(p)
        return height, spans

    def update(self, dt, player):
        for source in self.color_sources:
            source.update(dt)
        for vine in self.vines:
            was = self._vine_states.get(id(vine), False)
            if vine.active != was:
                self._vine_states[id(vine)] = vine.active
                if self.on_vine is not None:
                    self.on_vine(vine.active, False)
            vine.update(dt)
        self.water_time += dt
        self.complete |= self.at_end(player)
        self.record_actions(player)
        self.advance_goals(player)

    # Goals in order. Each is ticked off by doing it, never by where you
    # stand, and only once the goals before it are done.
    GOALS = (
        ('A·D로 걸어 보기', lambda self, p: self.walked >= 40),
        ('스페이스로 뛰어 계단 오르기',
         lambda self, p: self.jumped and p.grounded and p.bottom >= TERRAIN[2].top - 2),
        ('S를 눌러 잎 발판 아래로 내려가기', lambda self, p: p.drop_serial > 0),
        ('다이아몬드를 클릭해 파랑 얻기', lambda self, p: not self.color_sources[0].has_blue),
        ('얼음벽을 클릭해 파랑 주기', lambda self, p: self.ice_wall.has_blue),
        ('연못을 클릭해 파랑을 뽑아 얼리기', lambda self, p: not self.pool.has_blue),
        # A lit lamp means yellow was held, even if switched and given within a frame.
        ('숫자키 3을 눌러 노랑으로 바꾸기', lambda self, p: p.color == 'yellow' or self.lamp.active),
        ('등불을 클릭해 노랑 주기', lambda self, p: self.lamp.active),
        ('빛 발판을 밟고 구덩이 건너기',
         lambda self, p: self.stood_on_light and p.grounded and p.x >= TERRAIN[7].left
         and abs(p.bottom - TERRAIN[7].top) < 2),
        ('초록 새싹을 클릭해 초록 얻기', lambda self, p: not self.color_sources[1].active),
        ('덩굴 새싹을 클릭해 초록 주기', lambda self, p: self.vines[0].active),
        ('덩굴을 타고 높은 곳으로 오르기',
         lambda self, p: self.stood_on_vine and p.grounded and p.bottom >= TERRAIN[8].top - 2),
        ('돌문으로 들어가기', lambda self, p: self.complete),
    )

    @property
    def goals(self):
        return [text for text, _ in self.GOALS]

    def record_actions(self, player):
        import pico2d
        if self._last_x is not None and player.grounded and (
                pico2d.SDLK_a in player.keys or pico2d.SDLK_d in player.keys):
            self.walked += abs(player.x - self._last_x)
        self._last_x = player.x
        if not player.grounded and player.velocity_y > 0:
            self.jumped = True
        if player.grounded:
            def on(platforms):
                return any(p.left <= player.x < p.right and abs(player.bottom - p.top) < 2 for p in platforms)
            self.stood_on_light |= self.lamp.active and on(self.light_slabs)
            self.stood_on_vine |= on(self.vines[0].grown_leaves())

    def advance_goals(self, player):
        while self.goal_index < len(self.GOALS) and self.GOALS[self.goal_index][1](self, player):
            self.goal_index += 1

    def objective(self, player=None):
        """The current goal's text ('' once all are done)."""
        return self.goals[self.goal_index] if self.goal_index < len(self.GOALS) else ''

    def at_end(self, player):
        _, gate_bottom, _, _ = GATE
        return player.grounded and player.x >= self.end_x and player.bottom >= gate_bottom - 2
