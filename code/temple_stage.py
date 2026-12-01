"""The last stage: deep inside the temple.

Unlike the stages before it, the temple is explored back and forth. Three
relic pedestals hold the colors the world lost; each must be carried to the
altar in the middle of the great hall. Only a relic's own color will do,
so plain colors from the ordinary sources cannot stand in for them.

Map (left to right):

* Entrance hall: a sun crystal offers yellow.
* West wing: a green sprout; a vine grows to the west gallery, where the
  green relic rests.
* Great hall: the color mixer, and the altar on its dais. A brazier lit
  with yellow raises stone pillars to the east gallery.
* East gallery: a door sealed with blue and yellow, mixed in the mixer.
  Behind it, the yellow relic.
* Crypt (under the east gallery): a pool. Taking its blue freezes it so it
  can be crossed to the blue relic on the far ledge.

Colors move only one at a time and every ordinary device can be reclaimed,
so there is always a way on: a vine's or the brazier's color can be taken
back and switched (1-3) for the mix. A relic's color cannot be switched.

When the altar holds all three, color flows back into the world (restored
goes 0 to 1) and the game ends.
"""
from .colors import NAMES
from .level import Level
from .gimmicks import Vine
from .settings import IMAGE_ROOT
from .stage_devices import ColorSprout, ShapedWater, StageColorSource, StageDevice
from .stage_geometry import SpanTerrain, terrain_spans
from .temple_devices import Altar, Mixer, RelicPedestal, SealDoor
from .tutorial_stage import LightPillar, TutorialStage

WIDTH, HEIGHT = 3400, 1200
FLOOR = 80
WEST_GALLERY = (30, 520, 1180, 560)  # left, bottom, right, top
EAST_GALLERY = (2530, 520, 3370, 560)
FAR_LEDGE = (2900, 185)  # Left edge and top of the ledge past the crypt pool.
POOL_LEVEL = 62
POOL_SPAN = (2600, 2900)
DAIS = (1520, 1880)  # The altar's dais: stairs up to 140 on both sides.
DAIS_TOP = 140

SUN_CRYSTAL = (380, FLOOR, 460, 190)
SPROUT = (820, FLOOR + 34)  # Orb centre.
VINE = (1185, FLOOR, 1255, WEST_GALLERY[3])  # Stem left, bottom, stem right, top.
MIXER = (1290, FLOOR, 1430, 230)
ALTAR = (1610, DAIS_TOP, 1790, 330)
BRAZIER = (2010, FLOOR, 2110, 200)
PILLARS = ((2170, 200, 2260), (2290, 320, 2380), (2410, 440, 2500))  # left, top, right
SEAL = (2720, EAST_GALLERY[3], 2770, 860)
RELICS = {'green': (290, WEST_GALLERY[3], 380, WEST_GALLERY[3] + 130),
          'yellow': (3160, EAST_GALLERY[3], 3250, EAST_GALLERY[3] + 130),
          'blue': (3160, FAR_LEDGE[1], 3250, FAR_LEDGE[1] + 130)}
RESTORE_DELAY = 1.2  # After the last relic, before color starts flowing back.
RESTORE_TIME = 4.0
END_HOLD = 2.5  # Seconds with the world in color before the ending.


def _stairs(x0, y0, x1, y1, steps):
    """Corner points of a flight of steps from (x0, y0) to (x1, y1)."""
    points = []
    for k in range(steps):
        x = x0 + (x1 - x0) * k / steps
        y = y0 + (y1 - y0) * (k + 1) / steps
        points += [(x, y0 + (y1 - y0) * k / steps), (x, y)]
    return points


def terrain_polygons():
    """Solid stone: the floor (with the dais and the crypt), walls, ceilings, galleries."""
    left, right = DAIS
    floor = ([(-40, FLOOR)] + _stairs(left, FLOOR, left + 60, DAIS_TOP, 6)
             + _stairs(right, FLOOR, right - 60, DAIS_TOP, 6)[::-1]
             + [(right, FLOOR), (POOL_SPAN[0], FLOOR), (POOL_SPAN[0] + 10, 30), (POOL_SPAN[0] + 30, 6),
                (POOL_SPAN[1] - 20, 6), (POOL_SPAN[1] - 4, 40), (FAR_LEDGE[0], FAR_LEDGE[1]),
                (WIDTH + 40, FAR_LEDGE[1]), (WIDTH + 40, -40), (-40, -40)])
    gl, gb, gr, gt = WEST_GALLERY
    el, eb, er, et = EAST_GALLERY
    return [
        floor,
        [(-40, FLOOR), (30, FLOOR), (30, 900), (-40, 900)],  # West wall.
        [(3370, FAR_LEDGE[1]), (WIDTH + 40, FAR_LEDGE[1]), (WIDTH + 40, 860), (3370, 860)],  # East wall.
        [(-40, 900), (1250, 900), (1250, HEIGHT + 40), (-40, HEIGHT + 40)],  # West ceiling.
        [(1250, 1120), (2150, 1120), (2150, HEIGHT + 40), (1250, HEIGHT + 40)],  # Great hall's vault.
        [(2150, 860), (WIDTH + 40, 860), (WIDTH + 40, HEIGHT + 40), (2150, HEIGHT + 40)],  # East ceiling.
        [(gl, gb), (gr, gb), (gr, gt), (gl, gt)],
        [(el, eb), (er, eb), (er, et), (el, et)],
    ]


def terrain_rows(polygons=None, step=2):
    """Solid runs per 2px column (as tutorial_stage.terrain_rows)."""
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
    """The crypt's water: a level surface over the pool's stone bed."""
    platforms = platforms if platforms is not None else terrain_spans(terrain_rows())
    floor = {}
    for p in platforms:
        if p.bottom <= 0 and POOL_SPAN[0] <= p.left < POOL_SPAN[1]:
            floor[p.left] = max(floor.get(p.left, -1e9), p.top)
    wet = sorted(x for x, top in floor.items() if top < POOL_LEVEL)
    left, right = wet[0], wet[-1] + 2
    return [(left, POOL_LEVEL)] + [(x + 1, floor[x]) for x in wet] + [(right, POOL_LEVEL)]


class TempleStage(SpanTerrain, Level):
    is_tutorial = False
    is_final = True
    gimmicks_enabled = True
    show_color_messages = False
    starting_blue = False
    jump_speed = 650.0
    step_height = 10
    object_shadows = False
    art = 'temple'  # Drawn by TempleArt.
    music = 'temple'
    tufts_path = False  # Stone floors: no swaying grass.

    def __init__(self):
        self.name = '사원 깊은 곳'
        self.stage_number = 4
        self.width, self.height = WIDTH, HEIGHT
        self.spawn = (120.0, float(FLOOR))
        self.objects = []
        self.platforms = terrain_spans(terrain_rows())
        self.index_terrain(self.platforms)
        self.thin_platforms = []
        self.index_thin(self.thin_platforms)
        # Ordinary sources: their colors can go anywhere but the altar.
        self.sun_crystal = StageColorSource(*SUN_CRYSTAL, '해의 수정', 'sun_crystal', 'yellow')
        self.sprout = ColorSprout(*SPROUT, 'green')
        self.color_sources = [self.sun_crystal, self.sprout]
        self.pool = ShapedWater(pool_polygon(self.platforms))
        self.water = [self.pool]
        self.vines = [Vine(*VINE[:2], VINE[2], VINE[3], 0, '서쪽 덩굴', cap_right=VINE[2])]
        self.lift_vines = []
        self.lamp = StageDevice(*BRAZIER, '빛의 화로', required_color='yellow')
        self.pillars = [LightPillar(left, top, right, FLOOR, i * LightPillar.STAGGER)
                        for i, (left, top, right) in enumerate(PILLARS)]
        self.mixer = Mixer(*MIXER)
        self.seal = SealDoor(*SEAL, 'blue+yellow')
        self.relics = {color: RelicPedestal(*box, color, f'{NAMES[color]}의 성물')
                       for color, box in RELICS.items()}
        self.altar = Altar(*ALTAR)
        self.on_vine = None
        self.progress = 99
        self.reset()

    # What color can reach, and what lights up.
    @property
    def devices(self):
        return self.vines + [self.lamp, self.mixer, self.seal, self.altar] + list(self.relics.values())

    @property
    def light_switches(self):
        return [self.lamp]

    @property
    def grass_columns(self):
        return set()  # No grass in the temple.

    def footing(self, player):
        """Stone underfoot nearly everywhere (floors, galleries, risen pillars,
        the frozen pool); vine leaves are quiet, water splashes."""
        under = super().footing(player)
        if under == 'water':
            return under
        if not player.grounded:
            return 'stone' if under is not None else None
        leaves = [leaf for vine in self.vines for leaf in vine.grown_leaves()]
        if any(p.left <= player.x < p.right and abs(player.bottom - p.top) <= 2 for p in leaves):
            return None
        return 'stone'

    next_level = None  # The end of the game.

    def reset(self):
        super().reset()
        self.pool.has_blue = True
        for thing in self.color_sources + self.devices:
            thing.reset()
        self._vine_states = {}
        for pillar in self.pillars:
            pillar.reset()
        self.moving = set()
        self.dust_events = []
        self.water_time = 0.0
        self.complete = False
        self.finale_time = None  # Seconds since the last relic was offered.

    light_slabs = TutorialStage.light_slabs
    _move_pillars = TutorialStage._move_pillars

    def dynamic_platforms(self):
        result = [p for w in self.water if w.solid for p in w.frozen_platforms]
        result += self.light_slabs
        for vine in self.vines:
            result += vine.grown_leaves()
        door = self.seal.platform()
        if door is not None:
            result.append(door)
        return result

    def collision_platforms(self):
        return self.platforms + self.thin_platforms + self.dynamic_platforms()

    @property
    def restored(self):
        """How much color has come back to the world, 0 to 1."""
        if self.finale_time is None:
            return 0.0
        t = max(0.0, min(1.0, (self.finale_time - RESTORE_DELAY) / RESTORE_TIME))
        return t * t * (3 - 2 * t)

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
        for device in (self.mixer, self.seal, self.altar, *self.relics.values()):
            device.update(dt)
        if self.pool.has_blue:
            self.water_time += dt
        self._move_pillars(dt, player)
        if self.seal.opening:
            self.moving.add('door')
        if self.altar.complete:
            self.finale_time = 0.0 if self.finale_time is None else self.finale_time + dt
            if self.finale_time >= RESTORE_DELAY + RESTORE_TIME + END_HOLD:
                self.complete = True

    @property
    def goals(self):
        return [f'성물의 색 세 가지를 제단에 바치기 ({self.altar.count}/3)']

    @property
    def goal_index(self):
        return 1 if self.altar.complete else 0

    def objective(self, player=None):
        return '' if self.altar.complete else self.goals[0]

    def camera_target(self, player):
        # While the color returns, the view settles on the altar.
        weight = min(1.0, (self.finale_time or 0.0) / RESTORE_DELAY) if self.finale_time is not None else 0.0
        x, y = self.altar.center
        return player.x + (x - player.x) * weight, player.y + (y + 120 - player.y) * weight
