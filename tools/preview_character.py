"""Preview the supplied high-resolution sheets through actual player draw calls."""
from pathlib import Path
import sys
from unittest.mock import patch

from PIL import Image, ImageDraw
import pico2d

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from code.player import Player
from code.settings import GROUND_HEIGHT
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
                    if state in ('jump', 'fall'):
                        speeds = (560, 400, 250, 150, 50) if state == 'jump' else (-50, -100, -180, -300, -500)
                        player.grounded = False
                        player.velocity_y = speeds[min(step % 16, 4)]
                        player._animate(0, 0)
                    else:
                        count = 16 if state == 'idle' else 10
                        player.frame = int(step*.125*player.ANIMATION_FPS[state]) % count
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
    jump_frames = []
    with patch('pico2d.load_image', side_effect=renderer.Sprite):
        player = Player()
        player.color = 'blue'
        player.x, player.y = 220, GROUND_HEIGHT+player.FOOT_OFFSET
        for step in range(42):
            if step == 8:
                player.keys = {pico2d.SDLK_d}
                player.grounded = False
                player.velocity_y = player.JUMP_SPEED
            if step == 30:
                player.keys.clear()
            for _ in range(3):
                player.update(1/60)
            renderer.canvas = Image.new('RGB', (1152, 648), (35, 44, 42))
            ImageDraw.Draw(renderer.canvas).line((0, 648-GROUND_HEIGHT, 1152, 648-GROUND_HEIGHT), fill=(130, 155, 143))
            player.draw(0)
            jump_frames.append(renderer.canvas.crop((96, 648-GROUND_HEIGHT-230, 672, 648-GROUND_HEIGHT+24)))
    jump_frames[0].save(output / 'jump_motion.gif', append_images=jump_frames[1:],
                        save_all=True, duration=50, loop=0)


if __name__ == '__main__':
    main()
