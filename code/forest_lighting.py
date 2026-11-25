"""A quiet green forest wash, swaying sunlight, and local device emission."""
import math

import pico2d

from .settings import IMAGE_ROOT, SCREEN_WIDTH, SCREEN_HEIGHT


class ForestLighting:
    def __init__(self):
        folder = IMAGE_ROOT / 'effects'
        self.shade = pico2d.load_image(str(folder / 'forest_shade.png'))
        self.canopy = pico2d.load_image(str(folder / 'forest_canopy.png'))
        self.sunray = pico2d.load_image(str(folder / 'forest_sunray.png'))
        self.glows = {name: pico2d.load_image(str(folder / f'forest_glow_{name}.png'))
                      for name in ('yellow', 'blue', 'green', 'neutral')}

    def glow(self, x, y, color, size, strength, camera_x, camera_y):
        x, y = x-camera_x, y-camera_y
        if x+size/2 < 0 or x-size/2 > SCREEN_WIDTH or y+size/2 < 0 or y-size/2 > SCREEN_HEIGHT:
            return
        image = self.glows[color]
        image.opacify(strength)
        image.draw(x, y, size, size)
        image.opacify(1)

    def draw(self, level, camera_x, camera_y, time):
        self.shade.draw(SCREEN_WIDTH/2, SCREEN_HEIGHT/2, SCREEN_WIDTH, SCREEN_HEIGHT)
        self.canopy.draw(SCREEN_WIDTH/2+math.sin(time*.24)*12,
                         SCREEN_HEIGHT/2+math.cos(time*.19)*7, SCREEN_WIDTH+48, SCREEN_HEIGHT+32)
        scroll = camera_x * .09 % 480
        for i in range(-1, 4):
            x = i*480 + 140 - scroll + math.sin(time*.35 + i*1.3)*28
            if x < -160 or x > SCREEN_WIDTH+160:
                continue
            self.sunray.opacify(.38 + .065 * math.sin(time*.7 + i*1.4))
            self.sunray.draw(x, SCREEN_HEIGHT/2 + 80 + math.sin(time*.21+i)*8,
                             300 + 10*math.sin(time*.4+i), SCREEN_HEIGHT*1.5)
        self.sunray.opacify(1)
        for i, source in enumerate(level.color_sources):
            color = (source.stored_color if hasattr(source, 'stored_color')
                     else 'blue' if source.has_blue else None)
            if color is None:
                continue
            x, y = (source.left+source.right)/2, (source.bottom+source.top)/2
            if getattr(source, 'sprite_name', None) == 'source_ceiling':
                x, y = 3878, 443  # The luminous orb, rather than its hanging stem.
            self.glow(x, y, color, 135, .58 + .045*math.sin(time*1.7+i), camera_x, camera_y)
        for i, switch in enumerate((level.upper_lamp, level.elevator_switch)):
            self.glow((switch.left+switch.right)/2, (switch.bottom+switch.top)/2,
                      'yellow' if switch.active else 'neutral', 145 if switch.active else 95,
                      .55+.045*math.sin(time*1.9+i) if switch.active else .10,
                      camera_x, camera_y)
        for vine in level.vines:
            if vine.active:
                self.glow((vine.left+vine.stem_right)/2, vine.bottom+25, 'green', 100, .28,
                          camera_x, camera_y)
