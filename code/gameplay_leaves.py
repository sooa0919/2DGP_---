"""Small, continuous leaf particles in two independent scene depths."""
from dataclasses import dataclass
import math
import random

from .display import load_smooth_image
from .settings import IMAGE_ROOT, SCREEN_WIDTH, SCREEN_HEIGHT


@dataclass(frozen=True)
class Leaf:
    x: float
    y: float
    size: float
    wind: float
    fall: float
    sway: float
    frequency: float
    phase: float
    spin: float
    variant: int


class GameplayLeaves:
    FRAME_WIDTH, FRAME_HEIGHT, PADDING = 64, 48, 4
    MARGIN = 48

    def __init__(self):
        folder = IMAGE_ROOT / 'effects'
        self.back_image = load_smooth_image(str(folder / 'gameplay_leaves_back.png'))
        self.front_image = load_smooth_image(str(folder / 'gameplay_leaves.png'))
        self.gray_image = load_smooth_image(str(folder / 'gameplay_leaves_gray.png'))
        self.colored = False
        self.back = self.make_leaves(35, 7, False, 921)
        self.front = self.make_leaves(18, 6, True, 1743)

    @staticmethod
    def make_leaves(count, columns, foreground, seed):
        rng = random.Random(seed)
        rows = math.ceil(count/columns)
        return [Leaf(
            (i % columns + rng.uniform(.2, .8)) / columns * SCREEN_WIDTH,
            (i // columns + rng.uniform(.2, .8)) / rows * SCREEN_HEIGHT,
            rng.uniform(14, 22) if foreground else rng.uniform(8, 13),
            rng.uniform(18, 36) if foreground else rng.uniform(7, 20),
            rng.uniform(35, 60) if foreground else rng.uniform(18, 35),
            rng.uniform(10, 26), rng.uniform(.65, 1.15),
            rng.uniform(0, math.tau), rng.uniform(-.65, .65), rng.randrange(4))
            for i in range(count)]

    @classmethod
    def pose(cls, leaf, time, camera_x, camera_y, foreground):
        parallax = 1.05 if foreground else .22
        x = leaf.x + leaf.wind*time + math.sin(time*leaf.frequency+leaf.phase)*leaf.sway
        y = leaf.y - leaf.fall*time + math.sin(time*.65+leaf.phase)*6
        x = (x-camera_x*parallax+cls.MARGIN) % (SCREEN_WIDTH+cls.MARGIN*2)-cls.MARGIN
        y = (y-camera_y*parallax+cls.MARGIN) % (SCREEN_HEIGHT+cls.MARGIN*2)-cls.MARGIN
        angle = leaf.phase + leaf.spin*time + .3*math.sin(time*leaf.frequency)
        width = leaf.size * (.45+.55*abs(math.cos(time*1.4+leaf.phase)))
        return x, y, angle, width, leaf.size*.75

    def draw_layer(self, camera_x, camera_y, time, foreground):
        image = self.front_image if foreground else self.back_image
        if not self.colored:
            image = self.gray_image
        image.opacify(1.0 if foreground else .60)
        for leaf in self.front if foreground else self.back:
            x, y, angle, width, height = self.pose(leaf, time, camera_x, camera_y, foreground)
            if x+leaf.size < 0 or x-leaf.size > SCREEN_WIDTH or y+leaf.size < 0 or y-leaf.size > SCREEN_HEIGHT:
                continue
            image.clip_composite_draw(leaf.variant*(self.FRAME_WIDTH+self.PADDING*2)+self.PADDING,
                                      self.PADDING, self.FRAME_WIDTH, self.FRAME_HEIGHT,
                                      angle, '', x, y, width, height)
        image.opacify(1)

    def draw_background(self, camera_x, camera_y, time):
        self.draw_layer(camera_x, camera_y, time, False)

    def draw_foreground(self, camera_x, camera_y, time):
        self.draw_layer(camera_x, camera_y, time, True)
