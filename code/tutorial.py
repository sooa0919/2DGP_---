"""Key and mouse hints for the new puzzle route (the color HUD is in hud.py)."""
import math
import pico2d
from .display import load_smooth_image

from .settings import IMAGE_ROOT, SCREEN_WIDTH, SCREEN_HEIGHT


class Tutorial:
    def __init__(self):
        # Illustrated keycaps and mouse (tools/make_ui_icons.py); frame 1 is pressed.
        folder = IMAGE_ROOT / 'ui/illustrated'
        self.keys = {name: [load_smooth_image(str(folder / f'key_{name}_{frame}.png')) for frame in (0, 1)]
                     for name in ('a', 'd', 's', 'space')}
        self.mouse = [load_smooth_image(str(folder / f'mouse_{frame}.png')) for frame in (0, 1)]
        # 1-3 keycaps (tools/make_hud.py) for switching the held color.
        self.number_keys = {color: load_smooth_image(str(folder / f'hud_key_{i + 1}.png'))
                            for i, color in enumerate(('blue', 'green', 'yellow'))}
        self.reset()

    def reset(self):
        self.pressed = set()
        self.mouse_pos = None
        self.paused = False
        self.complete = False
        self.message = None
        self.time = 0.0
        self.moved = False
        self.jumped = False
        self.fell = False
        self.drop_serial = 0
        self.refusal_serial = 0
        self.switch_to = None  # A color something asked for while another was held.

    def handle_event(self, event, player):
        if event.type in (pico2d.SDL_MOUSEMOTION, pico2d.SDL_MOUSEBUTTONDOWN, pico2d.SDL_MOUSEBUTTONUP):
            self.mouse_pos = (event.x, SCREEN_HEIGHT - event.y)
        elif event.type == pico2d.SDL_KEYDOWN:
            if event.key == pico2d.SDLK_r:
                self.reset()
            elif event.key == pico2d.SDLK_SPACE and player.grounded:
                self.jumped = True
        elif event.type == pico2d.SDL_WINDOWEVENT and event.event == pico2d.SDL_WINDOWEVENT_FOCUS_LOST:
            self.mouse_pos = None

    def update(self, dt, level, player, colors):
        self.time += dt
        self.moved |= abs(player.x - level.spawn[0]) >= 24
        if player.drop_serial != self.drop_serial:
            self.drop_serial = player.drop_serial
            self.fell = True
        self.complete = level.complete
        serial = getattr(colors, 'refusal_serial', 0)
        if serial != self.refusal_serial:
            self.refusal_serial = serial
            refusal = getattr(colors, 'refusal', None)
            if refusal and refusal[0] == 'needs' and player.color is not None:
                self.switch_to = refusal[1]
        if self.switch_to is not None and player.color in (None, self.switch_to):
            self.switch_to = None

    KEY_WIDTHS = {'space': 72}

    def key_icon(self, name, x, y):
        # Alternate resting and pressed caps; the pressed art already sinks.
        down = int(self.time * 3) % 2
        self.keys[name][down].draw(round(x), round(y), self.KEY_WIDTHS.get(name, 40), 40)

    def head_keys(self, player, camera_x, camera_y):
        x = max(44, min(SCREEN_WIDTH - 44, player.x - camera_x))
        size = player.draw_size
        y = min(SCREEN_HEIGHT - 72, player.bottom - camera_y + size + 22 + math.sin(self.time * 4) * 2)
        if self.switch_to is not None:
            # Press the number of the color that was asked for.
            self.number_keys[self.switch_to].draw(round(x), round(y), 40, 40)
        elif not self.moved:
            self.key_icon('a', x - 24, y)
            self.key_icon('d', x + 24, y)
        elif not self.jumped:
            self.key_icon('space', x, y)
        elif not self.fell and player.drop_platforms:
            self.key_icon('s', x, y)

    def draw(self, level, player, colors, camera_x, camera_y=0):
        if not self.complete and not player.waking_up:
            self.head_keys(player, camera_x, camera_y)
        if self.mouse_pos:
            x, y = self.mouse_pos
            target = colors.target_at(x + camera_x, y + camera_y, level, player)
            if target:
                frame = int(self.time * 3) % 2
                self.mouse[frame].draw(min(x + 34, SCREEN_WIDTH - 24),
                                       min(y + 30, SCREEN_HEIGHT - 72), 30, 40)
