"""Compare character emission and sunlight in both map palettes."""
from pathlib import Path
import sys
from unittest.mock import patch

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import preview_levels as renderer
from tools.preview_tutorial import rectangle
from code.blockout import ForestBlockout
from code.illustrated_level import IllustratedLevel
from code.player import Player


def main():
    output = Path('previews/stage1')
    with patch('pico2d.load_image', side_effect=renderer.Sprite), \
            patch('pico2d.draw_rectangle', side_effect=rectangle):
        level = IllustratedLevel()
        bg = ForestBlockout(level)
        player = Player(level)
        player.enter_level(level)
        player.x = 2100
        player.y = max(p.surface_y(player.x) for p in level.platforms
                       if p.left <= player.x < p.right and p.center_top < 150) + player.FOOT_OFFSET
        comparison = Image.new('RGB', (1152, 1296))
        for row, color in enumerate((None, 'blue', 'green', 'yellow')):
            player.color = color
            for column, colored in enumerate((False, True)):
                bg.colored = colored
                renderer.canvas = Image.new('RGB', (1152, 648))
                bg.draw(1550, 0, player=player)
                player.draw(1550, 0)
                bg.draw_overlay(1550, player, 0)
                label = ('COLOR' if colored else 'GRAY') + ' / ' + (color or 'white')
                ImageDraw.Draw(renderer.canvas).text((24, 24), label, fill='white')
                shot = renderer.canvas.resize((576, 324), Image.Resampling.LANCZOS)
                comparison.paste(shot, (column*576, row*324))
        comparison.save(output / 'player_lighting_comparison.png')


if __name__ == '__main__':
    main()
