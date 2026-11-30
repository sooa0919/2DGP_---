"""Preview the separate small leaves on both sides of the gameplay world."""
import sys
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import preview_levels as renderer
from tools.preview_tutorial import rectangle
from code.blockout import ForestBlockout
from code.illustrated_level import IllustratedLevel
from code.player import Player


def main():
    out = Path('previews/stage1')
    out.mkdir(exist_ok=True)
    with patch('pico2d.load_image', side_effect=renderer.Sprite), \
            patch('pico2d.draw_rectangle', side_effect=rectangle):
        level = IllustratedLevel()
        bg = ForestBlockout(level)
        player = Player(level)
        player.enter_level(level)

        def render():
            renderer.canvas = Image.new('RGB', (1152, 648))
            bg.draw(0, 0, player=player)
            player.draw(0, 0)
            bg.draw_overlay(0, player, 0)
            return renderer.canvas.copy()

        bg.time = 1.5
        render().save(out / 'gameplay_leaves.png')
        bg.colored = True
        render().save(out / 'gameplay_leaves_color.png')
        bg.colored = False
        bg.time = 0
        frames = []
        for _ in range(36):
            frames.append(render().resize((864, 486), Image.Resampling.LANCZOS))
            bg.update(.1)
        frames[0].save(out / 'gameplay_leaves.gif', append_images=frames[1:],
                        save_all=True, duration=100, loop=0)


if __name__ == '__main__':
    main()
