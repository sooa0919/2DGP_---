"""Hide the reset behind a fully black frame before revealing the spawn."""
import pico2d

from .settings import IMAGE_ROOT, SCREEN_WIDTH, SCREEN_HEIGHT


class RespawnFade:
    FADE_OUT = .45
    FADE_IN = .65

    def __init__(self):
        self.black = pico2d.load_image(str(IMAGE_ROOT / 'ui/fade_black.png'))
        self.reset()

    def reset(self):
        self.phase = 'idle'
        self.time = 0.0
        self.presented = False

    @property
    def active(self):
        return self.phase != 'idle'

    @property
    def opacity(self):
        if self.phase == 'out':
            return min(1, self.time / self.FADE_OUT)
        if self.phase == 'black':
            return 1
        if self.phase == 'in':
            return max(0, 1 - self.time / self.FADE_IN)
        return 0

    def update(self, dt, level, player, camera, colors, tutorial=None):
        if not self.active:
            if player.respawn_pending:
                self.phase, self.time = 'out', 0.0
                player.keys.clear()
                colors.left_down = False
            return
        self.time += max(0, dt)
        if self.phase == 'out' and self.time >= self.FADE_OUT:
            self.phase, self.time = 'black', 0.0
        elif self.phase == 'black' and self.presented:
            if hasattr(level, 'soft_respawn'):
                level.soft_respawn(player)  # A big stage keeps its progress.
            else:
                player.enter_level(level)
            if getattr(level, 'is_tutorial', False):
                player.start_wake_up()
            camera.snap_to(player.x, player.y)
            colors.reset()
            if tutorial is not None:
                tutorial.reset()
            self.phase, self.time = 'in', 0.0
        elif self.phase == 'in' and self.time >= self.FADE_IN:
            self.reset()

    def draw(self):
        if not self.active:
            return
        self.black.opacify(self.opacity)
        self.black.draw(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2, SCREEN_WIDTH, SCREEN_HEIGHT)
        self.black.opacify(1)
        if self.phase == 'black':
            self.presented = True
