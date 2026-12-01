"""The end of the game: the colored world fades to a warm light, a few lines
appear one after another, and a click (or any key) returns to the title."""
import math

import pico2d

from .settings import FONT_BOLD_PATH, FONT_PATH, IMAGE_ROOT, SCREEN_HEIGHT, SCREEN_WIDTH


class EndingScreen:
    FADE_TIME = 2.0
    LINES = (
        (0, '세 가지 색이 제단에 모이자', 24),
        (1, '잿빛이던 세상이 다시 색을 되찾았어요.', 24),
        (3, '플레이해 주셔서 고마워요', 20),
    )
    LINE_GAP = 1.1  # Seconds between lines.
    TITLE_AT = 4.6  # When THE END appears.
    READY_AT = 5.6  # From then a click returns to the title.
    INK = (70, 58, 40)

    def __init__(self):
        folder = IMAGE_ROOT / 'ui'
        self.page = pico2d.load_image(str(folder / 'fade_light.png'))
        self.big = pico2d.load_font(str(FONT_BOLD_PATH), 46)
        self.fonts = {size: pico2d.load_font(str(FONT_PATH), size) for size in {s for _, _, s in self.LINES}}
        self.small = pico2d.load_font(str(FONT_PATH), 16)
        self.time = 0.0
        self.done = False

    @property
    def ready(self):
        return self.time >= self.READY_AT

    def update(self, dt):
        self.time += dt

    def handle_event(self, event):
        if not self.ready:
            return
        if event.type in (pico2d.SDL_MOUSEBUTTONDOWN, pico2d.SDL_KEYDOWN):
            self.done = True

    @staticmethod
    def text_width(text, size):
        return sum(size * (.8 if ord(c) >= 0x2E80 else .4) for c in text)

    def write(self, font, size, text, y, alpha, color):
        if alpha <= 0:
            return
        x = SCREEN_WIDTH / 2 - self.text_width(text, size) / 2
        r, g, b = color
        # Fonts have no opacity: fade the ink toward the warm page instead.
        page = (250, 243, 226)
        mixed = tuple(round(p + (c - p) * alpha) for c, p in zip((r, g, b), page))
        font.draw(x, y, text, mixed)

    def draw(self):
        fade = min(1.0, self.time / self.FADE_TIME)
        # A warm page of light over the colored world.
        self.page.opacify(fade)
        self.page.draw(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, SCREEN_WIDTH, SCREEN_HEIGHT)
        self.page.opacify(1.0)
        if fade < 1:
            return
        t = self.time - self.FADE_TIME
        for i, (row, text, size) in enumerate(self.LINES):
            alpha = max(0.0, min(1.0, (t - i * self.LINE_GAP) / .8))
            self.write(self.fonts[size], size, text, SCREEN_HEIGHT * .62 - row * 44, alpha, self.INK)
        alpha = max(0.0, min(1.0, (t - self.TITLE_AT + self.FADE_TIME) / 1.0))
        self.write(self.big, 46, 'THE END', SCREEN_HEIGHT * .3, alpha, (150, 110, 40))
        if self.ready:
            blink = .55 + .45 * math.sin(self.time * 3)
            self.write(self.small, 16, '클릭하면 타이틀로 돌아가요', 60, blink, self.INK)
