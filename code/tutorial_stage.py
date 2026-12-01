"""The tutorial stage, played before stage one.

Five short sections, left to right (after the design sheet in
previews/, not copied exactly):

1. Controls: walk, jump up two steps, drop through a leaf mat with S.
2. Blue: take blue from a pool so it freezes into a bridge.
3. Switching: holding blue, a lamp asks for yellow; press 3 to switch.
4. Yellow: the lit lamp brings out light platforms over a pit.
5. Green: take green from a sprout, grow a vine and climb to the exit gate.

The ground is one soft outline with rounded edges (traced from the red
line in previews/), walked like stage one's terrain: its collision is
the outline itself, sliced into 2px columns. Every pit has a floor and a
way back, so a slip never resets the stage. The art comes from
tools/make_tutorial_stage.py, which draws the same outline.
"""
from dataclasses import replace
import json

from .level import Level, Platform
from .gimmicks import Vine
from .stage_devices import StageDevice, ColorSprout, ShapedWater
from .stage_geometry import terrain_spans, SpanTerrain
from .settings import IMAGE_ROOT

WIDTH, HEIGHT = 4000, 720
GROUND = 72
STEP_TWO = 230  # Top of the second step.
POOL_LEDGE = (1702, 180)  # Left edge and top of the ledge past the pool.
GREEN_LEDGE = (2852, 300)
HIGH_LEDGE = (3462, 520)

# The top of the ground, left to right: (x, y, corner radius).
SURFACE = (
    (-40, GROUND, 0), (306, GROUND, 16), (318, 150, 10), (428, 150, 12), (436, STEP_TWO, 10),
    (596, STEP_TWO, 10), (606, GROUND, 16),  # Runs on under the leaf mat's first part.
    (1360, GROUND, 24), (1400, 38, 18), (1418, 24, 10),  # Down into the pool.
    (1690, 24, 8), (1694, 120, 14), (POOL_LEDGE[0], POOL_LEDGE[1], 10),
    (2346, 180, 14), (2356, 100, 10), (2440, 100, 10), (2452, 24, 12),  # The light pit.
    (2830, 24, 16), (2846, 90, 22), (2843, 240, 22), (GREEN_LEDGE[0], GREEN_LEDGE[1], 12),
    (3440, 300, 16), (3449, 390, 22), (3455, 470, 16), (HIGH_LEDGE[0], HIGH_LEDGE[1], 12),
    (WIDTH + 40, HIGH_LEDGE[1], 0),
)
# Earth hanging from the canopy, narrowing to a rooty tip: too low to pass
# on the leaf mat, high enough to walk under.
HANGING_SHAPE = (
    (650, HEIGHT + 40), (700, 640), (722, 560), (730, 470), (742, 380), (752, 300), (757, 250),
    (770, 205), (790, 182), (812, 176), (838, 178), (862, 186), (884, 205), (894, 260),
    (900, 360), (906, 480), (915, 600), (945, HEIGHT + 40),
)

# Stage one's first leaf mat (sprite leaf_0), moved here as a one-way ledge
# off step two. Its collision is stage one's, shifted by this much.
LEAF_SHIFT = (-962, 25)  # Even, so its spans line up with the 2px columns.
LEAF_ART = (1510, 143, 1705, 218)

POOL_LEVEL = 70  # The pool fills the groove up to here, like stage one's basin.
POOL_SPAN = (1340, 1712)  # Columns the groove lies in.
LAMP = (2130, 180, 2240, 300)  # Stage one's upper lamp sprite, on the ledge.
LIGHT_SLABS = ((2450, 211, 2545, 225), (2600, 246, 2695, 260), (2750, 281, 2840, 295))
SPROUT = (2990, 334)  # Orb centre of the green sprout.
VINE = (3330, GREEN_LEDGE[1], 3400, HIGH_LEDGE[1])  # Stem left, bottom, stem right, top.
GATE = (3790, HIGH_LEDGE[1], 3930, 690)  # The exit arch.


def _rounded(corners):
    """Replace each corner with a short curve of its radius."""
    points = []
    for i, (x, y, r) in enumerate(corners):
        if r <= 0 or i == 0 or i == len(corners) - 1:
            points.append((x, y))
            continue
        (px, py, _), (nx, ny, _) = corners[i - 1], corners[i + 1]

        def toward(ox, oy):
            length = ((ox - x) ** 2 + (oy - y) ** 2) ** .5
            t = min(r, length * .45) / length
            return x + (ox - x) * t, y + (oy - y) * t
        a, b = toward(px, py), toward(nx, ny)
        for k in range(7):  # A quadratic curve with the corner as its handle.
            t = k / 6
            points.append(((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * x + t * t * b[0],
                           (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * y + t * t * b[1]))
    return points


def _chaikin(points, rounds=2):
    for _ in range(rounds):
        smooth = []
        for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
            smooth += [(.75 * x1 + .25 * x2, .75 * y1 + .25 * y2), (.25 * x1 + .75 * x2, .25 * y1 + .75 * y2)]
        points = smooth
    return points


def terrain_polygons():
    """The ground (top outline closed below the world) and the hanging earth."""
    ground = _rounded(SURFACE) + [(WIDTH + 40, -40), (-40, -40)]
    return [ground, _chaikin(list(HANGING_SHAPE))]


def terrain_rows(polygons=None, step=2):
    """Solid runs per column, in the format of stage one's terrain_collision.json."""
    polygons = polygons or terrain_polygons()
    rows = []
    for left in range(0, WIDTH, step):
        x = left + step / 2
        for polygon in polygons:
            crossings = sorted(y1 + (y2 - y1) * (x - x1) / (x2 - x1)
                               for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1])
                               if min(x1, x2) <= x < max(x1, x2))
            for bottom, top in zip(crossings[::2], crossings[1::2]):
                bottom, top = max(-40, round(bottom)), min(HEIGHT + 40, round(top))
                if top > bottom:
                    rows.append([left, bottom, left + step, top])
    return rows


def pool_polygon(platforms=None):
    """The groove under POOL_LEVEL: a level surface over the ground's floor."""
    platforms = platforms if platforms is not None else terrain_spans(terrain_rows())
    floor = {}
    for p in platforms:
        if p.bottom <= 0 and POOL_SPAN[0] <= p.left < POOL_SPAN[1]:
            floor[p.left] = max(floor.get(p.left, -1e9), p.top)
    wet = sorted(x for x, top in floor.items() if top < POOL_LEVEL)
    left, right = wet[0], wet[-1] + 2
    bed = [(x + 1, floor[x]) for x in wet]
    return [(left, POOL_LEVEL)] + bed + [(right, POOL_LEVEL)]


def leaf_mat_spans():
    rows = json.loads((IMAGE_ROOT / 'background/stage1/leaf_collision.json').read_text(encoding='utf-8'))[0]
    dx, dy = LEAF_SHIFT
    return [replace(p, left=p.left + dx, right=p.right + dx, bottom=p.bottom + dy, top=p.top + dy,
                    left_top=p.left_top + dy, center_top=p.center_top + dy, right_top=p.right_top + dy)
            for p in terrain_spans(rows, one_way=True, drop_group='tutorial_leaf')]


class TutorialStage(SpanTerrain, Level):
    is_tutorial = True  # Key hints and the wake-up belong here.
    gimmicks_enabled = True
    show_color_messages = False
    starting_blue = False
    jump_speed = 650.0
    step_height = 10
    object_shadows = False  # Stage one's painted shadows do not fit here.
    art = 'tutorial'  # Drawn by TutorialArt.
    tufts_path = IMAGE_ROOT / 'background/tutorial/grass_tufts.json'
    grass_path = IMAGE_ROOT / 'background/tutorial/grass_columns.json'

    def __init__(self):
        self.name = '숲의 입구'
        self.stage_number = 0
        self.width, self.height = WIDTH, HEIGHT
        self.spawn = (100.0, float(GROUND))
        gate_left, _, gate_right, _ = GATE
        self.end_x = (gate_left + gate_right) / 2 - 20
        self.objects = []
        self.platforms = terrain_spans(terrain_rows())
        self.index_terrain(self.platforms)
        self.leaf_spans = leaf_mat_spans()
        self.thin_platforms = list(self.leaf_spans)
        self.index_thin(self.thin_platforms)
        self.color_sources = [ColorSprout(*SPROUT, 'green')]
        self.sprout = self.color_sources[0]
        self.pool = ShapedWater(pool_polygon(self.platforms))
        self.water = [self.pool]
        self.lamp = StageDevice(*LAMP, '빛 등불', required_color='yellow')
        self.light_slabs = [Platform(*slab, one_way=True) for slab in LIGHT_SLABS]
        stem_left, bottom, stem_right, top = VINE
        self.vines = [Vine(stem_left, bottom, stem_right, top, 0, '오르는 덩굴', cap_right=HIGH_LEDGE[0] + 12)]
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
        self.jumped = self.stood_on_leaf = self.stood_on_light = self.stood_on_vine = False
        self._last_x = None

    def dynamic_platforms(self):
        result = [p for w in self.water if w.solid for p in w.frozen_platforms]
        if self.lamp.active:
            result += self.light_slabs
        for vine in self.vines:
            result += vine.grown_leaves()
        return result

    def collision_platforms(self):
        return self.platforms + self.thin_platforms + self.dynamic_platforms()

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
        if self.pool.has_blue:  # Without blue the water stands still.
            self.water_time += dt
        self.complete |= self.at_end(player)
        self.record_actions(player)
        self.advance_goals(player)

    # Goals in order. Each is ticked off by doing it, never by where you
    # stand, and only once the goals before it are done.
    GOALS = (
        ('A·D로 걸어 보기', lambda self, p: self.walked >= 40),
        ('스페이스로 뛰어 계단 오르기',
         lambda self, p: self.jumped and p.grounded and p.bottom >= STEP_TWO - 3),
        # Dropping through with S (or slipping off the mat) brings you down.
        ('S를 눌러 잎 발판 아래로 내려가기',
         lambda self, p: p.drop_serial > 0 or (self.stood_on_leaf and p.grounded and p.bottom < GROUND + 5
                                               and p.x > LEAF_ART[0] + LEAF_SHIFT[0])),
        ('연못에서 파랑을 추출해 얼리기', lambda self, p: not self.pool.has_blue),
        # A lit lamp means yellow was held, even if switched and given within a frame.
        ('숫자키 3으로 보유 색을 노랑으로 전환하기', lambda self, p: p.color == 'yellow' or self.lamp.active),
        ('등불에 노랑 부여하기', lambda self, p: self.lamp.active),
        ('빛 발판을 밟고 구덩이 건너기',
         lambda self, p: self.stood_on_light and p.grounded and p.x >= GREEN_LEDGE[0]
         and abs(p.bottom - GREEN_LEDGE[1]) < 4),
        ('초록 새싹에서 초록 추출하기', lambda self, p: not self.sprout.active),
        ('덩굴 새싹에 초록 부여하기', lambda self, p: self.vines[0].active),
        ('덩굴을 타고 높은 곳으로 오르기',
         lambda self, p: self.stood_on_vine and p.grounded and p.bottom >= HIGH_LEDGE[1] - 4),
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
                return any(p.left <= player.x < p.right
                           and abs(player.bottom - (p.surface_y(player.x) if hasattr(p, 'surface_y') else p.top)) < 2
                           for p in platforms)
            self.stood_on_leaf |= on(self.leaf_spans)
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
        return player.grounded and player.x >= self.end_x and player.bottom >= gate_bottom - 4
