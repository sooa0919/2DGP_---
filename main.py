"""Open the title menu, then start the tutorial with `python main.py`."""

from time import perf_counter

import pico2d

from code.blockout import ForestBlockout as Background
from code.camera import Camera
from code.collision_debug import CollisionDebug
from code.display import clear_canvas, configure_fullscreen
from code.player import Player
# A new game starts with the tutorial stage; each stage names the next.
from code.tutorial_stage import TutorialStage as Level
from code.tutorial import Tutorial
from code.color_system import ColorSystem
from code.colors import parts
from code.settings import SCREEN_HEIGHT, SCREEN_WIDTH
from code.title import TitleScreen
from code.loading import LoadingScreen
from code.stage_wipe import StageWipe
from code.ending import EndingScreen
from code.settings_menu import SettingsMenu
from code.audio import MusicManager
from code.respawn import RespawnFade
from code.cursor import GameCursor
from code.hud import ColorHUD, SettingsButton


def scene_position(camera, level):
    effect = getattr(level, 'door_effect', None)
    return camera.view_position(*(effect.shake_offset if effect else (0, 0)))


def stage_order():
    from code.illustrated_level import IllustratedLevel
    from code.temple_stage import TempleStage
    return [Level, IllustratedLevel, TempleStage]


def stage_jump(event, level):
    """The stage to jump to for a < (previous) or > (next) key, else None."""
    if event.type != pico2d.SDL_KEYDOWN:
        return None
    step = {pico2d.SDLK_COMMA: -1, pico2d.SDLK_LESS: -1,
            pico2d.SDLK_PERIOD: 1, pico2d.SDLK_GREATER: 1}.get(event.key)
    if step is None:
        return None
    order = stage_order()
    here = next((i for i, kind in enumerate(order) if type(level) is kind), 0)
    target = here + step
    return order[target] if 0 <= target < len(order) else None


def running_step(music, background, player, footing):
    """A footstep: its sound, and while running, dust and grass kicked up behind."""
    def step():
        ground = footing(player)
        music.play_footstep(ground)
        kick = getattr(background, 'kick', None)
        if kick is not None and player.state == 'run' and player.grounded and not player.in_water:
            kick.spawn(player.x, player.bottom, -player.facing, ground)
    return step


def jump_push(music, background, player, footing):
    """A jump: its sound, and dust (and grass on grass) bursting from the feet."""
    def jump():
        ground = footing(player)
        music.play_jump(ground)
        kick = getattr(background, 'kick', None)
        if kick is not None and not player.in_water:
            back = -player.facing if player.state == 'run' else 0
            kick.spawn_jump(player.x, player.bottom, ground, back)
    return jump


def color_feedback(music, background, player):
    """Sound and light for color leaving or reaching the character."""
    def body():
        return player.x, (player.bottom + player.top) / 2

    def changed(kind, color, point):
        music.play_color(kind)
        effects = getattr(background, 'color_effects', None)
        if effects is None:
            return
        for part in parts(color):  # A mix streams in both its colors.
            if kind == 'switch':
                effects.burst(part, body)
            elif kind in ('extract', 'reclaim'):
                effects.transfer(part, point, body)
            else:
                effects.transfer(part, body, point)
    return changed


def main():
    pico2d.open_canvas(SCREEN_WIDTH, SCREEN_HEIGHT)
    music = None
    try:
        configure_fullscreen()
        cursor = GameCursor()
        cursor.hide_system_cursor()
        music = MusicManager()
        music.play('title')
        title = TitleScreen(on_click=music.play_click)
        loading = None
        settings_ui = None
        settings_open = False
        collision_debug = CollisionDebug()
        respawn = RespawnFade()
        background = None
        hud = gear = None
        next_level = None  # Set when a stage is cleared.
        ending = None  # The end of the game, after the temple's altar.
        previous = perf_counter()
        running = True
        while running:
            now = perf_counter()
            dt = min(now - previous, 0.05)
            previous = now
            cursor.update(dt)
            for event in pico2d.get_events():
                cursor.handle_event(event)
                collision_debug.handle_event(event, enabled=(
                    title is None and loading is None and not settings_open and not respawn.active))
                if background is not None:
                    background.handle_event(event, enabled=(
                        title is None and loading is None and not settings_open and not respawn.active))
                if event.type == pico2d.SDL_QUIT:
                    running = False
                    break
                elif loading is not None:
                    continue
                elif respawn.active:
                    continue
                elif settings_open:
                    action = settings_ui.handle_event(event)
                    music.set_master_volume(settings_ui.volumes.get('master', 100))
                    music.set_volume(settings_ui.volumes['bgm'])
                    music.set_effects_volume(settings_ui.volumes['sfx'])
                    if action == 'quit':
                        running = False
                        break
                    if action in ('close', 'title'):
                        settings_open = False
                        if action == 'title':
                            respawn.reset()
                            title = TitleScreen(on_click=music.play_click)
                            music.play('title')
                            music.stop_machines()
                            level = background = player = camera = colors = tutorial = hud = gear = next_level = None
                        previous = perf_counter()
                        dt = 0.0
                        break
                elif ending is not None:
                    ending.handle_event(event)
                elif title is not None:
                    action = title.handle_event(event)
                    if action == 'quit':
                        running = False
                        break
                    if action == 'new':
                        loading = LoadingScreen()
                        break
                    if action == 'settings':
                        if settings_ui is None:
                            settings_ui = SettingsMenu(on_click=music.play_click)
                        settings_ui.open(in_game=False)
                        settings_open = True
                else:
                    gear_clicked = gear is not None and gear.clicked(event)
                    if gear_clicked:
                        music.play_click()
                    if gear_clicked or (event.type == pico2d.SDL_KEYDOWN and event.key == pico2d.SDLK_ESCAPE):
                        if settings_ui is None:
                            settings_ui = SettingsMenu(on_click=music.play_click)
                        settings_ui.open(in_game=True)
                        settings_open = True
                        player.keys.clear()
                        colors.left_down = False
                        if tutorial:
                            tutorial.pressed.clear()
                            tutorial.mouse_pos = None
                        continue
                    jump = stage_jump(event, level)
                    if jump is not None:
                        # < and > hop between stages, for checking each one quickly.
                        next_level = jump
                        player.keys.clear()
                        colors.left_down = False
                        loading = StageWipe()
                        continue
                    if player.waking_up:
                        continue
                    if tutorial:
                        tutorial.handle_event(event, player)
                        if tutorial.paused:
                            continue
                    view_x, view_y = scene_position(camera, level)
                    colors.handle_event(event, level, player, view_x, view_y)
                    if event.type == pico2d.SDL_KEYDOWN and event.key == pico2d.SDLK_r:
                        camera.snap_to(player.x, player.y)
                    player.handle_event(event)
            if not running:
                break
            if title is not None:
                title.update(dt)
            if loading is not None:
                if loading.needs_level:
                    respawn.reset()
                    level = (next_level or Level)()
                    next_level = None
                    collision_debug.visible = False
                    background = Background(level)
                    player = Player(level)
                    # Steps sound only on grass, and low through water.
                    footing = getattr(level, 'footing', lambda who: 'grass')
                    player.on_footstep = running_step(music, background, player, footing)
                    player.on_jump = jump_push(music, background, player, footing)
                    player.on_land = background.dust.spawn
                    level.on_vine = music.play_vine
                    player.enter_level(level)
                    if getattr(level, 'is_tutorial', False):
                        player.start_wake_up()  # Collapsed, then up: the tutorial's opening.
                    camera = Camera(SCREEN_WIDTH, level.width,
                                    getattr(level, 'height', SCREEN_HEIGHT))
                    colors = ColorSystem()
                    colors.on_change = color_feedback(music, background, player)
                    tutorial = Tutorial() if getattr(level, 'is_tutorial', False) else None
                    hud = ColorHUD(level)
                    gear = SettingsButton()
                    title = None
                    loading.ready = True
                    previous = perf_counter()
                    dt = 0.0
                loading.update(dt)
                if loading.phase in ('in', 'done'):
                    music.play(getattr(level, 'music', 'tutorial'))
                # Fading out of a cleared stage draws the stage itself below.
                if loading.phase == 'loading' or (loading.phase == 'out' and title is not None):
                    clear_canvas()
                    if loading.phase == 'out':
                        title.draw()
                    loading.draw()
                    cursor.draw()
                    pico2d.update_canvas()
                    pico2d.delay(0.001)
                    continue
            if title is not None:
                clear_canvas()
                title.draw()
                if settings_open:
                    settings_ui.draw()
                cursor.hover, cursor.tint = False, None
                cursor.draw()
                pico2d.update_canvas()
                pico2d.delay(0.001)
                continue
            machines_running = False
            if not settings_open and loading is None and (not tutorial or not tutorial.paused):
                if not respawn.active:
                    player.update(dt)
                    if not player.respawn_pending:
                        if hasattr(level, 'update'):
                            level.update(dt, player)
                            machines_running = True
                        background.update(dt, player)
                respawn.update(dt, level, player, camera, colors, tutorial)
            # Door and elevator sounds while they move; hushed while the game is paused.
            if machines_running:
                music.update_machines(getattr(level, 'moving', ()))
                music.update_ambience(level.ambience(player) if hasattr(level, 'ambience') else {})
            else:
                music.stop_machines()
            if tutorial and loading is None and not settings_open and not respawn.active:
                tutorial.update(dt, level, player, colors)
            following = getattr(level, 'next_level', None)
            if loading is None and following is not None and getattr(level, 'complete', False) is True:
                next_level = following
                player.keys.clear()
                loading = StageWipe()  # Dark from the right, light again from the left.
            elif (ending is None and following is None and getattr(level, 'is_final', False)
                  and getattr(level, 'complete', False) is True):
                player.keys.clear()
                ending = EndingScreen()
            if hud and loading is None and not settings_open:
                hud.update(dt, player, colors)
            target_x, target_y = (level.camera_target(player) if hasattr(level, 'camera_target')
                                  else (player.x, player.y))
            if not respawn.active:
                camera.follow(target_x, target_y, dt)
            view_x, view_y = scene_position(camera, level)
            clear_canvas()
            background.draw(view_x, view_y, player=player)
            player.draw(view_x, view_y)
            background.draw_overlay(view_x, player, view_y)
            collision_debug.draw(level, player, view_x, view_y)
            if tutorial:
                tutorial.draw(level, player, colors, view_x, view_y)
            if hud:
                hud.draw(view_x, view_y)
            if gear:
                gear.update(dt, cursor.position if loading is None and not settings_open else None)
                gear.draw()
            if settings_open:
                settings_ui.draw()
            if loading is not None:
                loading.draw()
                if loading.done:
                    loading = None
            respawn.draw()
            if ending is not None:
                ending.update(dt)
                ending.draw()
                if ending.done:
                    ending = None
                    respawn.reset()
                    title = TitleScreen(on_click=music.play_click)
                    music.play('title')
                    music.stop_machines()
                    level = background = player = camera = colors = tutorial = hud = gear = next_level = None
                    cursor.draw()
                    pico2d.update_canvas()
                    continue
            # The cursor lights up over anything that can take or give color.
            playing = (loading is None and not settings_open and not respawn.active
                       and not player.waking_up and (not tutorial or not tutorial.paused))
            cursor.tint = player.color
            cursor.hover = bool(playing and cursor.position and colors.target_at(
                cursor.position[0] + view_x, cursor.position[1] + view_y, level, player)) or bool(
                gear and gear.hover)
            cursor.draw()
            pico2d.update_canvas()
            pico2d.delay(0.001)
    finally:
        GameCursor.hide_system_cursor(False)
        if music is not None:
            music.close()
        pico2d.close_canvas()


if __name__ == "__main__":
    main()
