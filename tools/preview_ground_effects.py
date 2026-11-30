"""Render the grass sway and landing dust as zoomed preview GIFs."""
import sys
from pathlib import Path
from unittest.mock import patch

from PIL import Image
import pico2d

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import preview_levels as renderer
from tools.preview_tutorial import rectangle
from code.illustrated_level import IllustratedLevel
from code.blockout import ForestBlockout
from code.player import Player


def main():
    out = Path('previews/stage1')
    out.mkdir(parents=True, exist_ok=True)
    with patch('pico2d.load_image', side_effect=renderer.Sprite), \
            patch('pico2d.draw_rectangle', side_effect=rectangle):
        level = IllustratedLevel()
        bg = ForestBlockout(level)
        bg.colored = True
        player = Player(level)
        player.enter_level(level)
        player.on_land = bg.dust.spawn

        def step(dt=1 / 30):
            for _ in range(4):
                player.update(dt / 4)
                level.update(dt / 4, player)
            bg.update(dt, player)

        def shot(box):
            renderer.canvas = Image.new('RGB', (1152, 648))
            bg.draw(0, 0, player=player)
            player.draw(0, 0)
            bg.draw_overlay(0, player, 0)
            return renderer.canvas.crop(box).resize(((box[2] - box[0]) * 2, (box[3] - box[1]) * 2),
                                                    Image.Resampling.LANCZOS)

        box = (20, 480, 340, 640)
        for _ in range(10):
            step()
        frames = []
        player.keys.add(pico2d.SDLK_d)
        for i in range(30):
            step()
            frames.append(shot(box))
        player.keys.clear()
        for _ in range(18):
            step()
            frames.append(shot(box))
        frames[0].save(out / 'grass_sway.gif', append_images=frames[1:], save_all=True,
                       duration=33, loop=0)
        frames[12].save(out / 'grass_sway.png')

        player.enter_level(level)
        for _ in range(10):
            step()
        player.velocity_y = level.jump_speed
        player.grounded = False
        frames = []
        for i in range(48):
            step()
            frames.append(shot((20, 400, 340, 640)))
        frames[0].save(out / 'landing_dust.gif', append_images=frames[1:], save_all=True,
                       duration=33, loop=0)
        frames[min(len(frames) - 1, 30)].save(out / 'landing_dust.png')


if __name__ == '__main__':
    main()
