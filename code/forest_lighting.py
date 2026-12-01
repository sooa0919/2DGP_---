"""A quiet green forest wash, swaying sunlight, and local device emission."""
import math

import pico2d

from .settings import IMAGE_ROOT, SCREEN_WIDTH, SCREEN_HEIGHT


class ForestLighting:
    def __init__(self):
        folder = IMAGE_ROOT / 'effects'
        self.shade = pico2d.load_image(str(folder / 'forest_shade.png'))
        self.object_shadows = [pico2d.load_image(str(folder / f'forest_object_shadow_{i}.png')) for i in range(4)]
        self.sunray = pico2d.load_image(str(folder / 'forest_sunray.png'))
        self.gray_sunray = pico2d.load_image(str(folder / 'forest_sunray_gray.png'))
        self.glows = {name: pico2d.load_image(str(folder / f'forest_glow_{name}.png'))
                      for name in ('yellow', 'blue', 'green', 'neutral', 'white')}

    def glow(self, x, y, color, size, strength, camera_x, camera_y):
        x, y = x-camera_x, y-camera_y
        if x+size/2 < 0 or x-size/2 > SCREEN_WIDTH or y+size/2 < 0 or y-size/2 > SCREEN_HEIGHT:
            return
        image = self.glows[color]
        image.opacify(strength)
        image.draw(x, y, size, size)
        image.opacify(1)

    def draw(self, level, camera_x, camera_y, time, colored=False):
        # The shade lifts as the world gets its color back (the temple's end).
        restored = getattr(level, 'restored', 0.0)
        if restored:
            self.shade.opacify(1 - .7 * restored)
        self.shade.draw(SCREEN_WIDTH/2, SCREEN_HEIGHT/2, SCREEN_WIDTH, SCREEN_HEIGHT)
        self.shade.opacify(1)
        sunray = self.sunray if colored or restored >= .5 else self.gray_sunray
        scroll = camera_x * .09 % 480
        for i in range(-1, 4):
            x = i*480 + 140 - scroll + math.sin(time*.35 + i*1.3)*28
            if x < -160 or x > SCREEN_WIDTH+160:
                continue
            sunray.opacify(.38 + .065 * math.sin(time*.7 + i*1.4))
            sunray.draw(x, SCREEN_HEIGHT/2 + 80 + math.sin(time*.21+i)*8,
                             300 + 10*math.sin(time*.4+i), SCREEN_HEIGHT*1.5)
        sunray.opacify(1)
        if getattr(level, 'object_shadows', True):
            self.draw_object_shadows(camera_x, camera_y)
        for i, source in enumerate(level.color_sources):
            color = (source.stored_color if hasattr(source, 'stored_color')
                     else 'blue' if source.has_blue else None)
            if color is None:
                continue
            x, y = (source.left+source.right)/2, (source.bottom+source.top)/2
            if getattr(source, 'sprite_name', None) == 'source_ceiling':
                x, y = 3878, 443  # The luminous orb, rather than its hanging stem.
            self.glow(x, y, color, 135, .58 + .045*math.sin(time*1.7+i), camera_x, camera_y)
        switches = getattr(level, 'light_switches', None) or (level.upper_lamp, level.elevator_switch)
        for i, switch in enumerate(switches):
            self.glow((switch.left+switch.right)/2, (switch.bottom+switch.top)/2,
                      'yellow' if switch.active else 'neutral', 145 if switch.active else 95,
                      .55+.045*math.sin(time*1.9+i) if switch.active else .10,
                      camera_x, camera_y)
        for vine in level.vines + getattr(level, 'lift_vines', []):
            if vine.active:
                self.glow((vine.left+vine.stem_right)/2, vine.bottom+25, 'green', 100, .28,
                          camera_x, camera_y)
    def draw_player_glow(self, player, camera_x, camera_y, time):
        # The player's actual color remains independent of the map preview.
        held = (player.color or '').split('+')[0]  # A mix glows in its first color.
        color = held if held in ('blue', 'green', 'yellow') else 'white'
        y = (player.bottom + player.top) / 2
        pulse = 1 + .04 * math.sin(time*1.8)
        self.glow(player.x, y, color, 180, .32*pulse, camera_x, camera_y)
        self.glow(player.x, y, color, 90, .16*pulse, camera_x, camera_y)

    def draw_object_shadows(self, camera_x, camera_y):
        camera_x, camera_y = round(camera_x), round(camera_y)
        bottom, top = max(0, camera_y), min(1008, camera_y+SCREEN_HEIGHT)
        if top <= bottom:
            return
        for i, image in enumerate(self.object_shadows):
            origin = i*1024
            left, right = max(origin, camera_x), min(origin+1024, camera_x+SCREEN_WIDTH)
            if right > left:
                image.clip_draw(left-origin, bottom, right-left, top-bottom,
                                (left+right)/2-camera_x, (bottom+top)/2-camera_y,
                                right-left, top-bottom)
