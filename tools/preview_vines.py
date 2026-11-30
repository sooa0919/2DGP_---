"""Render the green vine growing and withering, as a GIF and a contact sheet."""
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
        player.x = 470
        vine = level.vines[0]
        camera = (300, 0)

        def shot():
            renderer.canvas = Image.new('RGB', (1152, 648))
            bg.draw(*camera, player=player)
            player.draw(*camera)
            bg.draw_overlay(camera[0], player, camera[1])
            return renderer.canvas.crop((150, 100, 450, 600))

        def step(dt=1 / 30):
            level.update(dt, player)
            bg.update(dt, player)

        frames = [shot() for _ in range(6)]
        vine.active = True
        for _ in range(36):
            step()
            frames.append(shot())
        for _ in range(12):
            frames.append(shot())
        vine.active = False
        for _ in range(36):
            step()
            frames.append(shot())
        frames[0].save(out / 'vine_grow.gif', append_images=frames[1:], save_all=True, duration=33, loop=0)
        picks = [0, 10, 14, 19, 26, 50, 66, 89]
        sheet = Image.new('RGB', (300 * len(picks), 500))
        for i, k in enumerate(picks):
            sheet.paste(frames[k], (i * 300, 0))
        sheet.resize((sheet.width // 2, 250)).save(out / 'vine_grow.png')


if __name__ == '__main__':
    main()
