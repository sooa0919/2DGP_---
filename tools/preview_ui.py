"""Render the illustrated cursor, click ripple and control icons in game."""
import sys
from pathlib import Path
from types import SimpleNamespace as Event
from unittest.mock import patch

from PIL import Image
import pico2d

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import preview_levels as renderer
from tools.preview_tutorial import Font, rectangle
from code.illustrated_level import IllustratedLevel
from code.blockout import ForestBlockout
from code.color_system import ColorSystem
from code.cursor import GameCursor
from code.player import Player
from code.settings import SCREEN_HEIGHT
from code.tutorial import Tutorial


def main():
    out = Path('previews/ui')
    out.mkdir(parents=True, exist_ok=True)
    with patch('pico2d.load_image', side_effect=renderer.Sprite), \
            patch('pico2d.load_font', side_effect=Font), \
            patch('pico2d.draw_rectangle', side_effect=rectangle):
        level = IllustratedLevel()
        bg = ForestBlockout(level)
        player = Player(level)
        player.enter_level(level)
        tutorial = Tutorial()
        colors = ColorSystem()
        cursor = GameCursor()
        source = level.color_sources[0]

        def render(dt=0.0):
            cursor.update(dt)
            tutorial.time += dt
            renderer.canvas = Image.new('RGB', (1152, 648))
            bg.draw(0, 0, player=player)
            player.draw(0, 0)
            bg.draw_overlay(0, player, 0)
            tutorial.draw(level, player, colors, 0, 0)
            cursor.hover = colors.target_at(*cursor.position, level, player) is not None
            cursor.draw()
            return renderer.canvas.crop((0, 300, 520, 648))

        def mouse(kind, x, y):
            event = Event(type=kind, x=x, y=SCREEN_HEIGHT - y, button=pico2d.SDL_BUTTON_LEFT)
            cursor.handle_event(event)
            tutorial.handle_event(event, player)

        shots = []
        mouse(pico2d.SDL_MOUSEMOTION, 300, 200)
        shots.append(render())  # Plain cursor; A / D prompt over the head.
        tutorial.time = .4
        mouse(pico2d.SDL_MOUSEMOTION, source.x, source.y)
        shots.append(render())  # Hovering the source: lit cursor and mouse prompt.
        tutorial.moved = True
        player.color = 'blue'
        cursor.tint = 'blue'
        mouse(pico2d.SDL_MOUSEBUTTONDOWN, 330, 190)
        shots.append(render(.08))  # Space prompt and a blue click ripple.
        shots.append(render(.12))
        sheet = Image.new('RGB', (1040, 696))
        for i, shot in enumerate(shots):
            sheet.paste(shot, (i % 2 * 520, i // 2 * 348))
        sheet.save(out / 'cursor_and_icons.png')


if __name__ == '__main__':
    main()
