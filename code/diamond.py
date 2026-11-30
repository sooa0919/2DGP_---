"""The first blue color source: a sprout cradling a glowing orb."""
from dataclasses import dataclass

from .display import load_smooth_image
from .settings import IMAGE_ROOT, SCREEN_WIDTH


@dataclass
class Diamond:
    x: float
    y: float
    has_blue: bool = True
    animation_time: float = 0.0

    WIDTH = 32
    HEIGHT = 36
    FRAMES = 5
    FPS = 8

    @property
    def left(self):
        return self.x - self.WIDTH / 2

    @property
    def right(self):
        return self.x + self.WIDTH / 2

    @property
    def bottom(self):
        return self.y - self.HEIGHT / 2

    @property
    def top(self):
        return self.y + self.HEIGHT / 2

    @property
    def frame(self):
        return int(self.animation_time * self.FPS) % self.FRAMES

    def update(self, dt):
        self.animation_time = (self.animation_time + dt) % (self.FRAMES / self.FPS)

    def reset(self):
        self.has_blue = True
        self.animation_time = 0.0


class DiamondRenderer:
    """Draws the sprout (tools/make_color_sources.py) rooted in the grass.

    The orb is the interactive part, so the sprite is placed with its orb on
    the source's centre and its roots just below the source's hit box.
    """
    SIZE = (72, 84)
    ORB_FROM_TOP = 45  # Orb centre within the sprite.
    ORB_OFFSET = 3  # Lift the orb slightly so the roots sink into the grass.

    def __init__(self):
        folder = IMAGE_ROOT / 'background/stage1'
        self.frames = {
            True: [load_smooth_image(str(folder / f'blue_sprout_{i}.png')) for i in range(Diamond.FRAMES)],
            False: [load_smooth_image(str(folder / f'blue_sprout_{i}_gray.png')) for i in range(Diamond.FRAMES)],
        }

    def draw(self, sources, camera_x, camera_y=0):
        for source in sources:
            if getattr(source, 'sprite_name', None):
                continue  # Illustrated sources draw their supplied art.
            width, height = self.SIZE
            if source.x + width / 2 < camera_x or source.x - width / 2 > camera_x + SCREEN_WIDTH:
                continue
            # Once its blue is taken the sprout stays gray and still.
            image = self.frames[bool(source.has_blue)][source.frame if source.has_blue else 0]
            center_y = source.y + self.ORB_OFFSET + self.ORB_FROM_TOP - height / 2
            image.draw(source.x - camera_x, center_y - camera_y, width, height)
