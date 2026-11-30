"""Compact controls, color selection and guidance for the new puzzle route."""
import math
import pico2d
from .display import load_smooth_image

from .settings import FONT_PATH, IMAGE_ROOT, SCREEN_WIDTH, SCREEN_HEIGHT


class Tutorial:
    def __init__(self):
        # Illustrated keycaps and mouse (tools/make_ui_icons.py); frame 1 is pressed.
        folder = IMAGE_ROOT / 'ui/illustrated'
        self.keys = {name: [load_smooth_image(str(folder / f'key_{name}_{frame}.png')) for frame in (0, 1)]
                     for name in ('a', 'd', 's', 'space')}
        self.mouse = [load_smooth_image(str(folder / f'mouse_{frame}.png')) for frame in (0, 1)]
        self.small = pico2d.load_font(str(FONT_PATH), 15)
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

    KEY_WIDTHS = {'space': 72}

    def key_icon(self, name, x, y):
        # Alternate resting and pressed caps; the pressed art already sinks.
        down = int(self.time * 3) % 2
        self.keys[name][down].draw(round(x), round(y), self.KEY_WIDTHS.get(name, 40), 40)

    def head_keys(self, player, camera_x, camera_y):
        x = max(44, min(SCREEN_WIDTH - 44, player.x - camera_x))
        size = player.draw_size
        y = min(SCREEN_HEIGHT - 72, player.bottom - camera_y + size + 22 + math.sin(self.time * 4) * 2)
        if not self.moved:
            self.key_icon('a', x - 24, y)
            self.key_icon('d', x + 24, y)
        elif not self.jumped:
            self.key_icon('space', x, y)
        elif not self.fell and player.drop_platforms:
            self.key_icon('s', x, y)

    def draw(self, level, player, colors, camera_x, camera_y=0):
        if not self.complete and not player.waking_up:
            self.head_keys(player, camera_x, camera_y)
        for index, (color, label, rgb) in enumerate((('blue', '1 파랑', (68, 170, 235)),
                                                     ('green', '2 초록', (75, 195, 110)),
                                                     ('yellow', '3 노랑', (245, 212, 90)))):
            x = SCREEN_WIDTH - 312 + index * 96
            selected = player.color == color
            pico2d.draw_rectangle(x, SCREEN_HEIGHT - 48, x + 88, SCREEN_HEIGHT - 15,
                                  *(rgb if selected else (61, 66, 70)), filled=True)
            self.small.draw(x + 10, SCREEN_HEIGHT - 31, label, (245, 245, 240))
        self.small.draw(28, SCREEN_HEIGHT - 30,
                        colors.notice or ('보유 색 없음' if player.color is None else '보유 색: ' +
                        {'blue': '파랑', 'green': '초록', 'yellow': '노랑'}[player.color]), (245, 245, 240))
        if self.mouse_pos:
            x, y = self.mouse_pos
            target = colors.target_at(x + camera_x, y + camera_y, level, player)
            if target:
                frame = int(self.time * 3) % 2
                self.mouse[frame].draw(min(x + 34, SCREEN_WIDTH - 24),
                                       min(y + 30, SCREEN_HEIGHT - 72), 30, 40)
