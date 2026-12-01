import pico2d
import json
from .display import load_smooth_image

from .colors import MIXES, file_key
from .settings import GROUND_HEIGHT, IMAGE_ROOT, SCREEN_HEIGHT, WORLD_WIDTH

# Brighter, more saturated copies of the character sheets (same layout and
# alpha; tools/make_character_vivid.py) so it stands out from the forest.
CHARACTER_ART = IMAGE_ROOT / 'character' / 'vivid'


class Player:
    SIZE = 64
    DRAW_SIZE = 72
    VISUAL_SCALE = 1.2
    SOURCE_SIZE = 256
    SHEET_ROWS = {'idle': 2, 'run': 1, 'jump': 1, 'fall': 1, 'wake_up': 1}
    # Visible foot edges in the updated 256px source cells.
    IDLE_FOOT_ROWS = (246, 246, 246, 247, 246, 246, 246, 246,
                      246, 246, 246, 246, 246, 246, 246, 246)
    RUN_FOOT_ROWS = (246, 246, 245, 245, 246, 246, 246, 246, 246, 246)
    JUMP_FOOT_ROWS = (247, 247, 247, 247)
    # Gameplay bounds use a stable 64-unit reference, independently of source
    # resolution, so a higher-resolution sheet does not alter movement physics.
    HALF_WIDTH = 26 * DRAW_SIZE / SIZE
    FOOT_HALF_WIDTH = 7 * DRAW_SIZE / SIZE
    TOP_OFFSET = 24 * DRAW_SIZE / SIZE
    FOOT_OFFSET = DRAW_SIZE / 2
    SPEED = 240.0
    GRAVITY = 1500.0
    JUMP_SPEED = 560.0
    ANIMATION_FPS = {"idle": 8.0, "run": 10.0, "jump": 8.0, "fall": 8.0}
    # Quick, light steps: four evenly spaced points in the ten-frame run
    # cycle, including the widest strides (4 and 9) where a foot lands.
    STEP_FRAMES = (1.5, 4, 6.5, 9)
    # Airborne time needed before touching down counts as a landing step, so
    # momentary gaps while walking down slopes stay silent.
    LANDING_AIR_TIME = .15
    MOVEMENT_KEYS = (pico2d.SDLK_SPACE, pico2d.SDLK_a, pico2d.SDLK_s, pico2d.SDLK_d)

    def __init__(self, level=None):
        self.level = level
        self.images = {
            state: load_smooth_image(
                str(CHARACTER_ART / state / f"{state}_blue.png")
            )
            for state in ("idle", "run", "jump")
        }
        self.gray_images = {
            state: load_smooth_image(str(CHARACTER_ART / state / f'{state}_gray.png'))
            for state in ('idle', 'run', 'jump')
        }
        self.images["fall"] = self.images["jump"]
        self.gray_images["fall"] = self.gray_images["jump"]
        self.color_images = {'blue': self.images}
        for color in ('green', 'yellow'):
            sheets = {state: load_smooth_image(str(
                CHARACTER_ART / state / f'{state}_{color}.png'))
                for state in ('idle', 'run', 'jump')}
            sheets['fall'] = sheets['jump']
            self.color_images[color] = sheets
        # Mixed colors from the temple's mixer: one color fading into the other.
        for color in MIXES:
            key = file_key(color)
            sheets = {state: load_smooth_image(str(CHARACTER_ART / state / f'{state}_{key}.png'))
                      for state in ('idle', 'run', 'jump')}
            sheets['fall'] = sheets['jump']
            self.color_images[color] = sheets
        wake_image = load_smooth_image(str(CHARACTER_ART / 'wake_up.png'))
        self.wake_info = json.loads((IMAGE_ROOT / 'character/wake_up.json').read_text(encoding='utf-8'))
        for sheets in (self.gray_images, *self.color_images.values()):
            sheets['wake_up'] = wake_image
        self.waking_up = False
        self.wake_time = 0.0
        self.has_blue = getattr(level, 'starting_blue', False)
        # Which relic pedestal the held color came from (the temple), if any:
        # only that color may go into the final altar.
        self.relic = None
        self.x = 200.0
        self.y = GROUND_HEIGHT + self.DRAW_SIZE / 2
        self.keys = set()
        self.state = "idle"
        self.frame = 0.0
        self.facing = 1
        self.velocity_y = 0.0
        self.grounded = True
        self.ignored_platforms = []
        self.drop_serial = 0
        self.respawn_pending = False
        self.on_footstep = None  # Called once per footstep or landing.
        self.on_jump = None  # Called when the character pushes off the ground.
        self.on_land = None  # Called with (x, feet y) when touching down after a jump.
        self.air_time = 0.0
        self.step_pending = False
        self.bounce = None  # (start x, start bottom, end x, end bottom, elapsed)

    def handle_event(self, event):
        if self.waking_up:
            return
        if event.type == pico2d.SDL_WINDOWEVENT:
            if event.event == pico2d.SDL_WINDOWEVENT_FOCUS_LOST:
                self.keys.clear()
        elif event.type == pico2d.SDL_KEYDOWN and event.key in self.MOVEMENT_KEYS:
            if event.key == pico2d.SDLK_s and event.key not in self.keys:
                self.drop_through()
            if (event.key == pico2d.SDLK_SPACE
                    and event.key not in self.keys and self.grounded):
                self.velocity_y = getattr(self.level, 'jump_speed', self.JUMP_SPEED)
                self.grounded = False
                if self.on_jump is not None:
                    self.on_jump()
            self.keys.add(event.key)
        elif event.type == pico2d.SDL_KEYUP:
            self.keys.discard(event.key)

    def update(self, dt):
        if self.waking_up:
            self.wake_time += max(0, dt)
            remaining = self.wake_time
            for frame, duration in enumerate(self.wake_info['durations']):
                if remaining < duration - 1e-9:
                    self.frame = float(frame)
                    return
                remaining -= duration
            self.waking_up = False
            self.state, self.frame = 'idle', 0.0
            return
        if self.respawn_pending:
            return
        if self.bounce is not None:
            self._update_bounce(dt)
            return
        dx = int(pico2d.SDLK_d in self.keys) - int(pico2d.SDLK_a in self.keys)
        if self.level is not None:
            start_x = self.x
            remaining = dt
            while remaining > 1e-9:
                step = min(remaining, 1 / 120)
                self._move_on_platforms(step, dx)
                if self.respawn_pending:
                    break
                remaining -= step
            landed = self._animate(dt, dx)
            # Pushing against a wall keeps the run cycle but makes no steps.
            walked = self.step_pending and abs(self.x - start_x) > .5
            # Steps in water too: the listener picks the sound from the footing.
            if (walked or landed) and self.on_footstep is not None:
                self.on_footstep()
            if landed and not self.in_water and self.on_land is not None:
                self.on_land(self.x, self.bottom)
            self.step_pending = False
            return
        self.x += dx * self.SPEED * dt
        if not self.grounded:
            gravity = self.GRAVITY
            self.y += self.velocity_y * dt - 0.5 * gravity * dt * dt
            self.velocity_y -= gravity * dt
        self.x = max(self.HALF_WIDTH, min(self.x, WORLD_WIDTH - self.HALF_WIDTH))
        if self.bottom <= GROUND_HEIGHT:
            self.y = GROUND_HEIGHT + self.FOOT_OFFSET
            self.velocity_y = 0.0
            self.grounded = True
        elif self.top > SCREEN_HEIGHT:
            self.y = SCREEN_HEIGHT - self.TOP_OFFSET
            self.velocity_y = min(0.0, self.velocity_y)
        self._animate(dt, dx)

    def enter_level(self, level):
        self.waking_up = False
        self.wake_time = 0.0
        self.level = level
        level.reset()
        self.has_blue = getattr(level, 'starting_blue', False)
        self.relic = None
        self.x, floor = level.spawn
        self.y = floor + self.DRAW_SIZE / 2
        self.velocity_y = 0.0
        self.grounded = True
        self.air_time = 0.0
        self.state, self.frame = "idle", 0.0
        self.keys.clear()
        self.ignored_platforms.clear()
        self.drop_serial = 0
        self.respawn_pending = False
        self.bounce = None

    def start_wake_up(self):
        self.waking_up = True
        self.wake_time = 0.0
        self.state, self.frame = 'wake_up', 0.0
        self.velocity_y = 0.0
        self.keys.clear()

    @property
    def draw_size(self):
        return round(self.DRAW_SIZE*self.VISUAL_SCALE)

    @property
    def drop_platforms(self):
        if self.level is None or not self.grounded:
            return []
        platforms = self.level.collision_platforms()
        supports = [p for p in platforms if p.one_way
                    and abs(self.bottom - (p.surface_y(self.x) if hasattr(p, 'surface_y') else p.top)) < .1
                    and (p.left <= self.x < p.right if hasattr(p, 'surface_y') else
                         self.x + self.FOOT_HALF_WIDTH > p.left and self.x - self.FOOT_HALF_WIDTH < p.right)]
        groups = {p.drop_group for p in supports if getattr(p, 'drop_group', '')}
        return [p for p in platforms if p in supports or getattr(p, 'drop_group', None) in groups]

    def drop_through(self):
        supports = self.drop_platforms
        if not supports:
            return
        if any(not p.one_way and abs(self.bottom - p.top) < .1
               and self.x + self.FOOT_HALF_WIDTH > p.left
               and self.x - self.FOOT_HALF_WIDTH < p.right
               for p in self.level.collision_platforms()):
            return
        self.ignored_platforms = supports
        self.grounded = False
        self.velocity_y = min(self.velocity_y, -40.0)
        self.drop_serial += 1

    @property
    def in_water(self):
        return self.level is not None and any(
            pool.has_blue and self.right > pool.left and self.left < pool.right
            and self.bottom < pool.top and self.top > pool.bottom
            and (not hasattr(pool, 'overlaps') or pool.overlaps(self.left, self.bottom, self.right, self.top))
            for pool in self.level.water)

    @property
    def left(self):
        return self.x - self.HALF_WIDTH

    @property
    def right(self):
        return self.x + self.HALF_WIDTH

    @property
    def bottom(self):
        return self.y - self.FOOT_OFFSET

    @property
    def top(self):
        return self.y + self.TOP_OFFSET

    def _move_on_platforms(self, dt, dx):
        was_grounded = self.grounded
        self.ignored_platforms = [p for p in self.ignored_platforms
                                 if self.top >= p.bottom]
        nearby = getattr(self.level, 'collision_platforms_near', None)
        candidates = (nearby(self.left - abs(dx * self.SPEED * dt) - 12,
                             self.right + abs(dx * self.SPEED * dt) + 12)
                      if nearby else self.level.collision_platforms())
        solids = [p for p in candidates
                  if p not in self.ignored_platforms]
        old_x = self.x
        old_floor = self.bottom
        speed = self.SPEED * (0.7 if self.in_water else 1.0)
        self.x = max(self.HALF_WIDTH, min(self.x + dx * speed * dt, self.level.width - self.HALF_WIDTH))
        step_height = getattr(self.level, 'step_height', 0)
        ramp_spans = set()
        terrain_start = (self.level.terrain_surface(old_x, old_floor, 3)
                         if hasattr(self.level, 'terrain_surface') and was_grounded else None)
        if terrain_start is not None and dx:
            floor, ramp_spans = self.level.walk_terrain(old_x, self.x, old_floor)
            if floor is not None:
                rise = floor - self.bottom
                blocked = any(not p.one_way and p.right > self.left and p.left < self.right
                              and self.top-.01 <= p.bottom < self.top+max(0, rise) for p in solids)
                if not blocked:
                    self.y = floor + self.FOOT_OFFSET
                    _, ahead = self.level.walk_terrain(self.x, self.x+dx*self.HALF_WIDTH, floor)
                    ramp_spans.update(ahead)
                else:
                    ramp_spans.clear()
                    self.x = old_x
        if self.grounded and dx and step_height:
            steps = [p.top for p in solids if not p.one_way
                     and not hasattr(p, 'surface_y')
                     and self.right > p.left and self.left < p.right
                     and self.bottom < p.top <= self.bottom + step_height
                     and p.bottom < self.top]
            if steps:
                rise = max(steps) - self.bottom
                blocked = any(not p.one_way and p.right > self.left and p.left < self.right
                              and p.bottom >= self.top and p.bottom < self.top + rise
                              for p in solids)
                if not blocked:
                    self.y += rise
        for p in solids:
            if p.one_way or p in ramp_spans:
                continue
            if self.top <= p.bottom + 0.01 or self.bottom >= p.top - 0.01:
                continue
            if self.right > p.left and self.left < p.right:
                if dx > 0 and old_x + self.HALF_WIDTH <= p.left + 0.01:
                    self.x = min(self.x, p.left - self.HALF_WIDTH)
                elif dx < 0 and old_x - self.HALF_WIDTH >= p.right - 0.01:
                    self.x = max(self.x, p.right + self.HALF_WIDTH)
        if ramp_spans and terrain_start is not None:
            surface = self.level.terrain_surface(self.x, self.bottom, step_height)
            if surface is not None:
                self.y = surface[1] + self.FOOT_OFFSET
        old_bottom, old_top = self.bottom, self.top
        gravity = self.GRAVITY
        self.y += self.velocity_y * dt - gravity * dt * dt / 2
        self.velocity_y -= gravity * dt
        self.grounded = False
        for p in solids:
            if self.right <= p.left or self.left >= p.right:
                continue
            terrain = hasattr(p, 'surface_y')
            floor = p.surface_y(self.x) if terrain else p.top
            foot_overlaps = (p.left <= self.x < p.right if terrain else
                             self.x + self.FOOT_HALF_WIDTH > p.left and self.x - self.FOOT_HALF_WIDTH < p.right)
            if self.velocity_y <= 0 and old_bottom >= floor - 0.01 and self.bottom <= floor:
                if foot_overlaps:
                    self.y = floor + self.FOOT_OFFSET
                    self.velocity_y = 0.0
                    self.grounded = True
            elif not p.one_way and self.velocity_y > 0 and old_top <= p.bottom + 0.01 and self.top >= p.bottom:
                self.y = p.bottom - self.TOP_OFFSET
                self.velocity_y = 0.0
        if step_height and was_grounded and not self.grounded and self.velocity_y <= 0:
            supports = []
            for p in solids:
                terrain = hasattr(p, 'surface_y')
                floor = p.surface_y(self.x) if terrain else p.top
                overlaps = (p.left <= self.x < p.right if terrain else
                            self.x + self.FOOT_HALF_WIDTH > p.left and self.x - self.FOOT_HALF_WIDTH < p.right)
                if overlaps and 0 <= self.bottom-floor <= step_height:
                    supports.append(floor)
            if supports:
                self.y = max(supports) + self.FOOT_OFFSET
                self.velocity_y = 0
                self.grounded = True
        world_height = getattr(self.level, 'height', SCREEN_HEIGHT)
        if self.top > world_height:
            self.y = world_height - self.TOP_OFFSET
            self.velocity_y = min(0.0, self.velocity_y)
        if self.top < -96:
            self.respawn_pending = True
            self.velocity_y = 0
            self.keys.clear()

    def _animate(self, dt, dx):
        if dx:
            self.facing = 1 if dx > 0 else -1
        state = ("run" if dx else "idle") if self.grounded else (
            "jump" if self.velocity_y > 0 else "fall")
        image = self.current_images[state]
        cell = image.h // self.SHEET_ROWS[state]
        count = (image.w // cell) * self.SHEET_ROWS[state]
        if not self.grounded:
            self.air_time += max(0, dt)
            # Follow the jump arc once instead of flapping between two poses.
            launch = getattr(self.level, 'jump_speed', self.JUMP_SPEED)
            pose = (0 if self.velocity_y > launch*.65 else
                    1 if self.velocity_y > 100 else
                    2 if self.velocity_y > -140 else 3)
            self.state, self.frame = state, float(min(count-1, pose))
            return False
        landed = self.air_time >= self.LANDING_AIR_TIME
        self.air_time = 0.0
        if state != self.state:
            self.state, self.frame = state, 0.0
        before = self.frame
        self.frame = (self.frame + self.ANIMATION_FPS[state] * dt) % count
        if state == 'run' and not landed:
            after = self.frame
            self.step_pending = any(
                (before < f <= after) if after >= before else (f > before or f <= after)
                for f in self.STEP_FRAMES)
        return landed

    def draw(self, camera_x, camera_y=0, opacity=1.0):
        image = self.current_images[self.state]
        cell = image.h // self.SHEET_ROWS[self.state]
        columns = image.w // cell
        row, column = divmod(int(self.frame), columns)
        # Run and jump sprites face right; idle sprites face left.
        flip = (self.facing > 0) if self.state in ('idle', 'wake_up') else (self.facing < 0)
        draw_size = self.draw_size
        foot_rows = self.RUN_FOOT_ROWS if self.state == "run" else (
            self.JUMP_FOOT_ROWS if self.state in ("jump", "fall") else
            (self.wake_info['foot_row'],)*5 if self.state == 'wake_up' else self.IDLE_FOOT_ROWS)
        foot_row = foot_rows[int(self.frame) % len(foot_rows)]
        draw_y = self.bottom + draw_size / 2 - (self.SOURCE_SIZE-foot_row) * draw_size / self.SOURCE_SIZE
        if opacity != 1:
            image.opacify(opacity)
        image.clip_composite_draw(
            column * cell, image.h - (row + 1) * cell,
            cell, cell, 0, "h" if flip else "",
            round(self.x - camera_x), round(draw_y - camera_y), draw_size, draw_size,
        )
        if opacity != 1:
            image.opacify(1)

    @property
    def current_images(self):
        return self.color_images.get(self.color, self.gray_images)

    @property
    def has_blue(self):
        return self.color == 'blue'

    @has_blue.setter
    def has_blue(self, value):
        self.color = 'blue' if value else None

    @property
    def color(self):
        return self._color

    @color.setter
    def color(self, value):
        # A relic's color is that relic's only while it is held unchanged.
        if value != getattr(self, '_color', None):
            self.relic = None
        self._color = value

    BOUNCE_TIME = .34
    BOUNCE_HEIGHT = 46

    def start_bounce(self, x, bottom):
        """Hop sideways in an arc to (x, bottom), then fall back to normal physics."""
        self.bounce = (self.x, self.bottom, x, bottom, 0.0)
        self.facing = 1 if x >= self.x else -1
        self.velocity_y = 0.0
        self.grounded = False

    def _update_bounce(self, dt):
        x0, b0, x1, b1, elapsed = self.bounce
        elapsed = min(self.BOUNCE_TIME, elapsed + max(0.0, dt))
        t = elapsed / self.BOUNCE_TIME
        ease = 1 - (1 - t) ** 2
        peak = max(b0, b1) + self.BOUNCE_HEIGHT
        # A parabola through the start, the raised peak and the landing point.
        bottom = (1 - t) ** 2 * b0 + 2 * (1 - t) * t * (2 * peak - (b0 + b1) / 2) + t * t * b1
        self.x = x0 + (x1 - x0) * ease
        self.y = bottom + self.FOOT_OFFSET
        self.state = 'jump'
        self.frame = min(3.0, t * 4)
        if elapsed >= self.BOUNCE_TIME:
            self.bounce = None
            self.velocity_y = -60.0
            self.air_time = self.LANDING_AIR_TIME
        else:
            self.bounce = (x0, b0, x1, b1, elapsed)

    def resolve_solid_water(self, pool):
        if hasattr(pool, 'frozen_platforms'):
            touching = [p for p in pool.frozen_platforms if p.right > self.left and p.left < self.right
                        and p.top > self.bottom and p.bottom < self.top]
            if not touching:
                return
            # Water that freezes around the character throws it sideways out
            # through the nearer edge of the connected ice, never on top.
            level = [p for p in pool.frozen_platforms if p.top > self.bottom and p.bottom < self.top]
            left = min(p.left for p in touching)
            right = max(p.right for p in touching)
            grown = True
            while grown:
                grown = False
                for p in level:
                    if p.left < left <= p.right:
                        left, grown = p.left, True
                    if p.left <= right < p.right:
                        right, grown = p.right, True
            left -= self.HALF_WIDTH + 2
            right += self.HALF_WIDTH + 2
            x = min((left, right), key=lambda x: abs(x - self.x))
            bottom = self.bottom
            surface = (self.level.terrain_surface(x, self.bottom, 80)
                       if self.level is not None and hasattr(self.level, 'terrain_surface') else None)
            if surface is not None:
                bottom = max(bottom, surface[1])
            self.start_bounce(x, bottom)
            return
        if (self.right > pool.left and self.left < pool.right
                and self.bottom < pool.top and self.top > pool.bottom):
            if getattr(pool, 'is_waterfall', False):
                # Push sideways out of a refrozen wall, never onto its ceiling.
                self.x = (pool.left - self.HALF_WIDTH if self.x < (pool.left + pool.right) / 2
                          else pool.right + self.HALF_WIDTH)
                return
            self.y = pool.top + self.FOOT_OFFSET
            self.velocity_y = 0.0
            self.grounded = True
