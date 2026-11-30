"""Preview the supplied high-resolution sheets through actual player draw calls."""
from pathlib import Path
import sys
from unittest.mock import patch

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from code.player import Player
from tools import preview_levels as renderer


def main():
    output = Path('previews/character')
    output.mkdir(exist_ok=True)
    frames = []
    with patch('pico2d.load_image', side_effect=renderer.Sprite):
        player = Player()
        player.x, player.y = 96, 84+player.FOOT_OFFSET
        for step in range(32):
            grid = Image.new('RGB', (1024, 1120), (35, 44, 42))
            for row, color in enumerate((None, 'blue', 'green', 'yellow')):
                player.color = color
                for column, state in enumerate(('idle', 'run', 'jump', 'fall')):
                    player.state = state
                    count = 16 if state == 'idle' else 10 if state == 'run' else 2
                    player.frame = int(step*.125*player.ANIMATION_FPS[state]) % count
                    if state == 'fall':
                        player.frame += 2
                    player.facing = 1 if step < 16 else -1
                    renderer.canvas = Image.new('RGB', (1152, 648), (35, 44, 42))
                    ImageDraw.Draw(renderer.canvas).line((0, 648-84, 1152, 648-84), fill=(130, 155, 143))
                    player.draw(0)
                    cell = renderer.canvas.crop((32, 448, 160, 588)).resize((256, 280), Image.Resampling.LANCZOS)
                    ImageDraw.Draw(cell).text((12, 14), f'{color or "gray"} / {state}', fill='white')
                    grid.paste(cell, (column*256, row*280))
            frames.append(grid)
    frames[0].save(output / 'updated_sheets.png')
    frames[0].save(output / 'updated_sheets.gif', append_images=frames[1:],
                   save_all=True, duration=125, loop=0)


if __name__ == '__main__':
    main()
