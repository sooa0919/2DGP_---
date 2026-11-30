"""Render the bright lift vines raising the middle leaf mats, as a GIF and a sheet."""
import sys
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import preview_levels as renderer
from tools.preview_tutorial import rectangle
from code.illustrated_level import IllustratedLevel
from code.blockout import ForestBlockout
from code.player import Player


def main():
    out = Path('previews/stage1')
    with patch('pico2d.load_image', side_effect=renderer.Sprite), \
            patch('pico2d.draw_rectangle', side_effect=rectangle):
        level = IllustratedLevel()
        bg = ForestBlockout(level)
        player = Player(level)
        player.enter_level(level)
        leaf = level.leaves[2]
        player.x = 2240
        player.y = 250 + player.FOOT_OFFSET
        player.grounded = False
        camera = (1650, 0)

        def shot():
            renderer.canvas = Image.new('RGB', (1152, 648))
            bg.draw(*camera, player=player)
            player.draw(*camera)
            bg.draw_overlay(camera[0], player, camera[1])
            return renderer.canvas.crop((150, 0, 750, 648))

        def step(dt=1 / 30):
            player.update(dt)
            level.update(dt, player)
            bg.update(dt, player)

        for _ in range(20):
            step()
        frames = []
        for _ in range(10):
            step()
            frames.append(shot())
        for vine in level.lift_vines:
            vine.active = True
        for _ in range(60):
            step()
            frames.append(shot())
        for vine in level.lift_vines:
            vine.active = False
        for _ in range(60):
            step()
            frames.append(shot())
        frames[0].save(out / 'lift_vines.gif', append_images=frames[1:], save_all=True, duration=33, loop=0)
        picks = [0, 25, 40, 69, 100, 129]
        sheet = Image.new('RGB', (600 * len(picks), 648))
        for i, k in enumerate(picks):
            sheet.paste(frames[k], (i * 600, 0))
        sheet.resize((sheet.width // 2, 324)).save(out / 'lift_vines.png')


if __name__ == '__main__':
    main()
