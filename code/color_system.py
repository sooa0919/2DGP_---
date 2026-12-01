"""A single convertible color shared by the player and compatible devices."""
import pico2d

from .colors import is_mix, name as color_name
from .settings import SCREEN_HEIGHT, SCREEN_WIDTH


class ColorSystem:
    INTERACTION_RADIUS = 140

    KEY_COLORS = {pico2d.SDLK_1: 'blue', pico2d.SDLK_2: 'green', pico2d.SDLK_3: 'yellow'}

    def __init__(self):
        # Called as on_change(kind, color, point) after a successful exchange
        # ('extract', 'deposit', 'reclaim', 'give' with the clicked world
        # point) or a 1-3 key switch ('switch', point None).
        self.on_change = None
        self.reset()

    def reset(self):
        self.left_down = False
        self.last_transfer = None
        self.transfer_serial = 0
        self.notice = ''
        # Why the last click or key did nothing, for the HUD to show without
        # words: (kind, color, world point). Kinds: 'empty' (no color to
        # switch), 'locked', 'full' (both already hold a color), 'needs'
        # (the target wants `color`), 'relic' (a relic's color is held: it
        # cannot be switched or given to anything but the altar) and
        # 'relic_only' (the altar wants a relic's `color`, not any `color`).
        # The serial changes on each refusal.
        self.refusal = None
        self.refusal_serial = 0

    def refuse(self, kind, color, point, notice):
        self.notice = notice
        self.refusal = (kind, color, point)
        self.refusal_serial += 1

    @staticmethod
    def stored_color(target):
        if hasattr(target, 'stored_color'):
            return target.stored_color
        return 'blue' if target.has_blue else None

    @classmethod
    def can_exchange(cls, target, player):
        # Temple devices (mixer, relic pedestals, altar) decide for themselves.
        if hasattr(target, 'exchange'):
            return target.can_exchange(player)
        if getattr(player, 'relic', None) is not None:
            return False  # A relic's color only goes to the altar (or back home).
        stored = cls.stored_color(target)
        required = getattr(target, 'required_color', 'blue')
        return (player.color is None and stored is not None) or (
            player.color == required and stored is None)

    @staticmethod
    def hits(target, x, y):
        left, bottom, right, top = getattr(target, 'bounds', None) or (
            target.left, target.bottom, target.right, target.top)
        return (left <= x < right and bottom <= y <= top
                and (not hasattr(target, 'contains_point') or target.contains_point(x, y)))

    def target_at(self, x, y, level, player):
        """Share exact validation between hover feedback and actual clicks."""
        if (player.x - x) ** 2 + (player.y - y) ** 2 > self.INTERACTION_RADIUS ** 2:
            return None
        targets = (list(getattr(level, 'color_sources', [])) + level.water
                   + list(getattr(level, 'devices', [])))
        return next((w for w in targets
                     if self.hits(w, x, y)
                     and getattr(w, 'unlock_stage', 0) <= getattr(level, 'progress', 99)
                     and self.can_exchange(w, player)), None)

    def handle_event(self, event, level, player, camera_x, camera_y=0):
        if event.type == pico2d.SDL_MOUSEBUTTONUP and event.button == pico2d.SDL_BUTTON_LEFT:
            self.left_down = False
        elif event.type == pico2d.SDL_WINDOWEVENT and event.event == pico2d.SDL_WINDOWEVENT_FOCUS_LOST:
            self.left_down = False
        elif event.type == pico2d.SDL_KEYDOWN and event.key == pico2d.SDLK_r:
            player.enter_level(level)
            self.reset()
        elif event.type == pico2d.SDL_KEYDOWN and event.key in (pico2d.SDLK_1, pico2d.SDLK_2, pico2d.SDLK_3):
            if getattr(player, 'relic', None) is not None:
                self.refuse('relic', player.color, None, '성물의 색은 바꿀 수 없어요.')
            elif is_mix(player.color):
                # A mix would fall apart into one color: keep it (the mixer can take it back).
                self.refuse('mixed', player.color, None, '섞인 색은 바꿀 수 없어요.')
            elif player.color is not None:
                color = self.KEY_COLORS[event.key]
                changed = color != player.color
                player.color = color
                self.notice = ''
                if changed and self.on_change is not None:
                    self.on_change('switch', color, None)
            else:
                self.refuse('empty', None, None, '색을 먼저 회수하세요.')
        elif event.type == pico2d.SDL_MOUSEBUTTONDOWN and event.button == pico2d.SDL_BUTTON_LEFT:
            if not self.left_down:
                # SDL logical-size rendering already maps mouse events to the game view.
                if 0 <= event.x < SCREEN_WIDTH and 0 <= event.y < SCREEN_HEIGHT:
                    self.interact_at(event.x + camera_x, SCREEN_HEIGHT - event.y + camera_y,
                                     level, player)
            self.left_down = True

    def interact_at(self, x, y, level, player):
        pool = self.target_at(x, y, level, player)
        if pool is None:
            if (player.x - x) ** 2 + (player.y - y) ** 2 <= self.INTERACTION_RADIUS ** 2:
                candidates = list(getattr(level, 'color_sources', [])) + level.water + list(getattr(level, 'devices', []))
                hit = next((w for w in candidates if self.hits(w, x, y)), None)
                if hit is not None:
                    refusal = hit.refusal(player) if hasattr(hit, 'refusal') else None
                    if refusal is not None:
                        kind, color = refusal
                        self.refuse(kind, color, (x, y), '')
                    elif getattr(hit, 'unlock_stage', 0) > getattr(level, 'progress', 99):
                        self.refuse('locked', None, (x, y), '앞 구간을 먼저 통과하세요.')
                    elif getattr(player, 'relic', None) is not None and player.color is not None:
                        self.refuse('relic', player.color, (x, y), '성물의 색은 제단에만 넣을 수 있어요.')
                    elif self.stored_color(hit) is not None and player.color is not None:
                        self.refuse('full', player.color, (x, y), '보유한 색을 먼저 부여하세요.')
                    else:
                        need = getattr(hit, 'required_color', 'blue')
                        self.refuse('needs', need, (x, y), color_name(need) + '이 필요한 장치예요.')
            return False
        if hasattr(pool, 'exchange'):
            action, color = pool.exchange(player)
            return self._done(action, color, x, y)
        extracting = self.stored_color(pool) is not None
        color = self.stored_color(pool) if extracting else player.color
        if hasattr(pool, 'active'):
            pool.active = not extracting
        else:
            pool.has_blue = not extracting
        player.color = color if extracting else None
        pool.animation_time = 0.0
        is_source = any(pool is source for source in getattr(level, 'color_sources', []))
        if pool in getattr(level, 'droplets', []) and pool.solid:
            for part in level.droplets:
                if part.color_owner is pool.color_owner:
                    player.resolve_solid_water(part)
        elif not is_source and pool in level.water and pool.solid:
            for part in level.water:
                if part.color_owner is pool.color_owner:
                    player.resolve_solid_water(part)
        action = ('extract' if extracting else 'deposit') if is_source else (
            'reclaim' if extracting else 'give')
        return self._done(action, color, x, y)

    def _done(self, action, color, x, y):
        self.transfer_serial += 1
        self.last_transfer = (color, action)
        self.notice = ''
        if self.on_change is not None:
            self.on_change(action, color, (x, y))
        return True
