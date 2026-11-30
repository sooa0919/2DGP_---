"""Render hover mouse guidance and the complete black-screen respawn."""
from pathlib import Path
import sys
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import preview_levels as renderer
from tools.preview_tutorial import rectangle, Font
from code.blockout import ForestBlockout
from code.camera import Camera
from code.color_system import ColorSystem
from code.illustrated_level import IllustratedLevel
from code.player import Player
from code.respawn import RespawnFade
from code.tutorial import Tutorial


def main():
    output = Path('previews/stage1')
    with patch('pico2d.load_image', side_effect=renderer.Sprite), \
            patch('pico2d.load_font', side_effect=Font), \
            patch('pico2d.draw_rectangle', side_effect=rectangle):
        level = IllustratedLevel()
        bg = ForestBlockout(level)
        player = Player(level)
        player.enter_level(level)
        colors, tutorial, fade = ColorSystem(), Tutorial(), RespawnFade()
        camera = Camera(1152, level.width, level.height)

        def render():
            x, y = camera.view_position()
            renderer.canvas = Image.new('RGB', (1152, 648))
            bg.draw(x, y, player=player)
            player.draw(x, y)
            bg.draw_overlay(x, player, y)
            tutorial.draw(level, player, colors, x, y)
            fade.draw()
            return renderer.canvas.copy()

        tutorial.mouse_pos = (164, 112)
        tutorial.moved = tutorial.jumped = tutorial.fell = True
        frames = []
        for t in (0, .4, .8, 1.2):
            tutorial.time = t
            frames.append(render())
        frames[0].save(output / 'interaction_mouse.gif', append_images=frames[1:],
                       save_all=True, duration=400, loop=0)
        tutorial.mouse_pos = None
        player.start_wake_up()
        wake_frames = []
        for _ in range(20):
            wake_frames.append(render().resize((864, 486), Image.Resampling.LANCZOS))
            player.update(.1)
            bg.update(.1)
        wake_frames[0].save(output / 'wake_up_start.gif', append_images=wake_frames[1:],
                            save_all=True, duration=100, loop=0)
        camera.snap_to(1120, 160)
        player.x, player.y = 1120, 180+player.FOOT_OFFSET
        player.grounded = False
        falling = []
        for _ in range(40):
            player.update(.05)
            bg.update(.05)
            falling.append(render().resize((864, 486), Image.Resampling.LANCZOS))
            if player.respawn_pending:
                break
        fade.update(0, level, player, camera, colors, tutorial)
        frames = [render().resize((864, 486), Image.Resampling.LANCZOS)]
        for _ in range(59):
            fade.update(.05, level, player, camera, colors, tutorial)
            if not fade.active:
                player.update(.05)
            frames.append(render().resize((864, 486), Image.Resampling.LANCZOS))
        animation = falling+frames
        animation[0].save(output / 'respawn_fade.gif', append_images=animation[1:],
                       save_all=True, duration=50, loop=0)
        contact = Image.new('RGB', (1728, 972))
        for i, frame in enumerate((3, 9, 16, 59)):
            contact.paste(frames[frame], ((i % 2)*864, (i // 2)*486))
        contact.save(output / 'respawn_fade_contact.png')


if __name__ == '__main__':
    main()
