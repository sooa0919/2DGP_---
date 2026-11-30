"""Render color extraction, giving and switching effects as preview GIFs."""
import sys
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image
import pico2d

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import preview_levels as renderer
from tools.preview_tutorial import rectangle
from code.illustrated_level import IllustratedLevel
from code.blockout import ForestBlockout
from code.color_system import ColorSystem
from code.player import Player
import main as game


def main():
    out = Path('previews/stage1')
    out.mkdir(parents=True, exist_ok=True)
    with patch('pico2d.load_image', side_effect=renderer.Sprite), \
            patch('pico2d.draw_rectangle', side_effect=rectangle):
        level = IllustratedLevel()
        bg = ForestBlockout(level)
        player = Player(level)
        player.enter_level(level)
        colors = ColorSystem()
        colors.on_change = game.color_feedback(Mock(), bg, player)
        source = level.color_sources[0]
        player.x = source.x - 70

        def step(dt=1 / 30):
            player.update(dt)
            level.update(dt, player)
            bg.update(dt, player)

        def shot():
            renderer.canvas = Image.new('RGB', (1152, 648))
            bg.draw(0, 0, player=player)
            player.draw(0, 0)
            bg.draw_overlay(0, player, 0)
            return renderer.canvas.crop((0, 340, 480, 640))

        for _ in range(8):
            step()
        sheets = []
        frames = []
        colors.interact_at(source.x, source.y, level, player)
        for i in range(30):
            step()
            frames.append(shot())
        sheets += [frames[i] for i in (3, 9, 13, 17)]
        colors.handle_event(Mock(type=pico2d.SDL_KEYDOWN, key=pico2d.SDLK_2), level, player, 0)
        for i in range(20):
            step()
            frames.append(shot())
        sheets += [frames[30 + i] for i in (2, 6)]
        frames[0].save(out / 'color_effects.gif', append_images=frames[1:], save_all=True,
                       duration=33, loop=0)
        sheet = Image.new('RGB', (480 * 3, 300 * 2))
        for i, frame in enumerate(sheets):
            sheet.paste(frame, (i % 3 * 480, i // 3 * 300))
        sheet.save(out / 'color_effects.png')


if __name__ == '__main__':
    main()
