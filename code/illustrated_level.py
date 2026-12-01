"""Stage one: collision and devices placed on the supplied illustration."""
from .level import Level, Platform
from .diamond import Diamond
from .stage_geometry import terrain_collision_rectangles
from .stage_devices import StageDevice, StageColorSource, ColorSprout, LeafPlatform, ShapedWater, Elevator, RisingDoor
from .gimmicks import Vine, LiftVine
from .door_effect import DoorOpeningEffect


WATERFALL_FRAMES = 12
WATERFALL_FRAME_TIME = .05
WATERFALL_PERIOD = WATERFALL_FRAMES * WATERFALL_FRAME_TIME


class IllustratedLevel(Level):
    is_tutorial = False  # Key hints and the wake-up are in the tutorial stage.
    gimmicks_enabled = True
    show_color_messages = False
    starting_blue = False
    jump_speed = 650.0
    LEAF_SUPPORT = 175  # Underside of the middle leaf mats, where a lift vine meets them.
    THIRD_MAT_RAISE = 45
    WALL_MAT_DROP = 40  # The last mat, on the great branch's wall, sits this much lower than the art.
    step_height = 10
    max_walk_slope = 1.25

    def __init__(self):
        self.name = '색의 숲'
        self.stage_number = 1
        self.width, self.height = 4096, 1008
        self.spawn = (80.0, 78.0)
        self.end_x, self.end_y = 4020, 827
        self.objects = []
        self.platforms = terrain_collision_rectangles()
        self.thin_platforms = []
        self.color_sources = [Diamond(164, 112),
            StageColorSource(3130, 315, 3220, 390, '천장 노랑 원천', 'lamp_door', 'yellow'),
            StageColorSource(3850, 398, 3935, 493, '천장 파랑 원천', 'source_ceiling', 'blue'),
            # Green, on the cliff the first vine climbs to (orb centre, as Diamond).
            ColorSprout(905, 475, 'green')]
        # Matches tools/make_waterfall.py: the cap over the left cliff, the
        # straight column and a level basin filling the groove below it.
        fall = ((304, 727), (333, 745), (360, 750), (396, 750), (429, 744),
                (452, 731), (465, 712), (467, 692), (464, 660), (463, 54),
                (538.6, 54), (536, 46), (532, 38), (525, 34), (520, 24),
                (516, 16), (504, 8), (496, 5), (356, 2), (344, 7), (336, 14),
                (328, 22), (325, 30), (320, 40), (317, 43), (316.5, 54), (357, 54),
                (358, 716), (345, 718), (325, 721), (306, 724))
        pool = ((2490, 66), (2535, 68), (2590, 66), (2665, 69),
                (2655, 47), (2615, 35), (2570, 34), (2520, 43))
        self.water = [ShapedWater(fall, True), ShapedWater(pool)]
        self.leaves = [LeafPlatform(*bounds, f'덩굴 발판 {i + 1}', required_color='green', sprite_index=i)
                       for i, bounds in enumerate(((1510, 143, 1705, 218),
                            (1830, 143, 2030, 218), (2135, 143, 2330, 218),
                            (2395, 553, 2590, 633)))]
        # Green climbing vines bridge the tall sections while retaining the
        # original jump physics. They grow when given green, wither without.
        self.vines = [Vine(550, 75, 630, 438, 0, '덩굴 1')]
        # Bright vines under the middle leaf mats push them up: the way up to
        # the hanging leaves under the great branch. Taking the green back
        # lets a mat sink slowly to where it started.
        # The third mat starts higher than a jump from the ground, so it is
        # reached from the second mat.
        self.leaves[2].rest = self.THIRD_MAT_RAISE
        self.leaves[3].rest = -self.WALL_MAT_DROP
        self.lift_vines = [
            LiftVine(1917, 74, 1957, self.LEAF_SUPPORT, 190, '받침 덩굴 1', self.leaves[1]),
            LiftVine(2212, 74, 2252, self.LEAF_SUPPORT + self.THIRD_MAT_RAISE, 255, '받침 덩굴 2',
                     self.leaves[2])]
        self.on_vine = None  # Called as on_vine(growing, lift) when a vine starts to grow or wither.
        self.droplets = []
        self.upper_lamp = StageDevice(3010, 598, 3120, 718, '윗가지 등불')
        self.door_switch = self.upper_lamp
        self.elevator_switch = StageDevice(3645, 63, 3735, 173, '엘리베이터 장치')
        self.lamp = self.elevator_switch
        self.door = Platform(2882, 75, 2928, 486)
        self.door_motion = RisingDoor()
        self.elevator = Elevator(self.elevator_switch)
        self.door_effect = DoorOpeningEffect()
        self._bins = {}
        self._terrain_columns = {}
        for p in self.platforms:
            self._terrain_columns.setdefault(p.left, []).append(p)
            for col in range(int(p.left) // 128, int(p.right) // 128 + 1):
                self._bins.setdefault(col, []).append(p)
        self.reset()

    @property
    def devices(self):
        return self.vines + self.lift_vines + [self.upper_lamp, self.elevator_switch]

    def _place_leaves(self):
        """Rebuild the one-way leaf spans after a lift vine moved a leaf mat."""
        self._leaf_offsets = [leaf.offset for leaf in self.leaves]
        self.thin_platforms = [p for leaf in self.leaves for p in leaf.platforms()]
        self._leaf_columns = {}
        for p in self.thin_platforms:
            self._leaf_columns.setdefault(p.left, []).append(p)

    def dynamic_platforms(self):
        result = [self.elevator.platform()]
        # The waterfall basin reaches the world's lower edge; keep its bed at
        # that edge even though the illustration is cropped below the water.
        fall = self.water[0]
        result.append(Platform(fall.left, -32, fall.right, 0))
        # Leaves are solid only where the vine has actually grown.
        result += [leaf for vine in self.vines for leaf in vine.grown_leaves()]
        for water in self.water:
            if water.solid:
                result += water.frozen_platforms
        door = self.door_motion.platform(self.door)
        if door is not None:
            result.append(door)
        return result

    def collision_platforms(self):
        return self.platforms + self.thin_platforms + self.dynamic_platforms()

    def collision_platforms_near(self, left, right):
        result = {}
        for col in range(int(left) // 128, int(right) // 128 + 1):
            for p in self._bins.get(col, ()):
                result[p] = p
        return list(result.values()) + [p for p in self.thin_platforms + self.dynamic_platforms()
                                       if p.right >= left and p.left <= right]

    def terrain_surface(self, x, reference_y, limit=10):
        candidates = []
        column = int(x // 2) * 2
        for p in self._terrain_columns.get(column, []) + getattr(self, '_leaf_columns', {}).get(column, []):
            height = p.surface_y(x)
            if abs(height-reference_y) <= limit + .01:
                candidates.append((p, height))
        return min(candidates, key=lambda item: abs(item[1]-reference_y)) if candidates else None

    def walk_terrain(self, start_x, end_x, start_y):
        """Follow connected nearby floors; reject real cliffs and steep walls."""
        import math
        steps = max(1, math.ceil(abs(end_x-start_x) / 2))
        height = start_y
        spans = set()
        for i in range(steps+1):
            x = start_x + (end_x-start_x) * i/steps
            surface = self.terrain_surface(x, height, self.step_height)
            if surface is None:
                return None, spans
            p, next_height = surface
            if abs(next_height-start_y) > self.step_height + self.max_walk_slope * abs(x-start_x):
                return None, spans
            height = next_height
            spans.add(p)
            if p.one_way:
                # A vine end can sit just above the rock it joins. Include
                # that supporting rock so its narrow side cannot snag a foot.
                spans.update(q for q in self._terrain_columns.get(int(x // 2)*2, [])
                             if not q.one_way and 0 <= height-q.surface_y(x) <= self.step_height)
        return height, spans

    def reset(self):
        super().reset()
        for device in self.devices + self.leaves:
            device.reset()
        self._place_leaves()
        self._vine_states = {}
        self.elevator.reset()
        self.door_motion.reset()
        self.door_effect.reset()
        self.progress = 99  # No invisible checkpoints from the former map.
        self.complete = False

    def update(self, dt, player):
        for source in self.color_sources:
            source.update(dt)
        for vine in self.vines + self.lift_vines:
            was = self._vine_states.get(id(vine), False)
            if vine.active != was:
                self._vine_states[id(vine)] = vine.active
                if self.on_vine is not None:
                    self.on_vine(vine.active, vine in self.lift_vines)
        for vine in self.vines:
            vine.update(dt)
        self._lift_leaves(dt, player)
        for water in self.water:
            if water.has_blue:
                water.animation_time = (water.animation_time + dt) % WATERFALL_PERIOD
        self.elevator.update(dt, player, self.collision_platforms_near(player.left, player.right))
        self.door_motion.update(dt, self.door, self.door_switch.active, player)
        effect_dt = dt
        if self.door_motion.opening_started and not self.door_effect.was_open:
            effect_dt = min(dt, self.door_motion.sequence_age - self.door_motion.PAN_DURATION)
        self.door_effect.update(effect_dt, self.door, self.door_motion.opening_started)
        self.complete |= self.at_end(player)

    def _riding(self, leaf, player):
        if leaf is None or player is None or getattr(player, 'level', None) is not self or not player.grounded:
            return False
        return any(p.left <= player.x < p.right and p not in player.ignored_platforms
                   and abs(player.bottom - p.surface_y(player.x)) <= 2 for p in leaf.platforms())

    def _lift_leaves(self, dt, player):
        for vine in self.lift_vines:
            vine.update(dt, self._riding(vine.platform, player))
        if [leaf.offset for leaf in self.leaves] == self._leaf_offsets:
            return
        for leaf, before in zip(self.leaves, self._leaf_offsets):
            rise = leaf.offset - before
            if not rise or player is None or getattr(player, 'level', None) is not self:
                continue
            now, leaf.offset = leaf.offset, before
            spans = leaf.platforms()
            leaf.offset = now
            # Carry a character standing on the moving mat, like the elevator.
            if player.velocity_y <= 0 and any(
                    p.left <= player.x < p.right and p not in player.ignored_platforms
                    and abs(player.bottom - p.surface_y(player.x)) <= 2 for p in spans):
                player.y += rise
                player.velocity_y = 0.0
                player.grounded = True
        self._place_leaves()

    goals = ('숲 깊은 곳의 출구 찾기',)

    @property
    def goal_index(self):
        return 1 if self.complete else 0

    def objective(self, player=None):
        """The current goal, shown under the stage name (top left)."""
        return '' if self.complete else self.goals[0]

    def at_end(self, player):
        return player.grounded and player.x >= self.end_x and player.bottom >= 815

    def camera_target(self, player):
        weight = self.door_motion.camera_weight
        x = (self.door.left + self.door.right) / 2
        y = (self.door.bottom + self.door.top) / 2
        return (player.x + (x - player.x) * weight,
                player.y + (y - player.y) * weight)
