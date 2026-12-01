"""Forest backdrop and the supplied, fully assembled stage illustration."""
import pico2d
from .display import load_smooth_image

from .settings import IMAGE_ROOT, SCREEN_WIDTH, SCREEN_HEIGHT
from .diamond import DiamondRenderer
from .stage_art import StageArt
from .tutorial_art import TutorialArt
from .door_effect import DoorEffectRenderer
from .forest_lighting import ForestLighting
from .gameplay_leaves import GameplayLeaves
from .color_bloom import ColorBloom
from .ground_effects import GrassField, KickUp, LandingDust, WaterRipples
from .color_effects import ColorEffects


class ForestBlockout:
    def __init__(self, level):
        self.level = level
        # Painted bluish forest (tools/make_forest_background.py), drawn in
        # the same illustrated style as the stage rather than as pixel art.
        folder = IMAGE_ROOT / 'background/grayscale/forest_painted'
        self.layers = [load_smooth_image(str(folder / f'layer_{i}.png')) for i in range(1, 6)]
        folder = IMAGE_ROOT / 'background/background_layer/forest_painted'
        self.color_layers = [load_smooth_image(str(folder / f'layer_{i}.png')) for i in range(1, 6)]
        self.colored = False
        self.palette_key_down = False
        self.diamonds = DiamondRenderer()
        # Each stage draws its own terrain and devices.
        art = getattr(level, 'art', None)
        if art == 'temple':
            from .temple_art import TempleArt
            self.stage = TempleArt(level)
        else:
            self.stage = (TutorialArt if art == 'tutorial' else StageArt)(level)
        # The temple has its own back wall and no falling leaves.
        self.indoors = getattr(self.stage, 'covers_backdrop', False)
        self.door_effect = DoorEffectRenderer()
        self.lighting = ForestLighting()
        self.leaves = GameplayLeaves()
        self.grass = GrassField(getattr(level, 'tufts_path', None))
        self.dust = LandingDust()
        self.kick = KickUp()
        self.bloom = ColorBloom(level)  # Color seeping out around colored objects.
        self.ripples = WaterRipples()
        self.color_effects = ColorEffects()
        self.time = 0.0
        self.scroll_rates = (0, .12, .24, .4, .6)

    def update(self, dt, player=None):
        self.time += dt
        self.grass.update(dt, player)
        # Dust a stage machine kicked up (the tutorial's rising pillars).
        events = getattr(self.level, 'dust_events', None)
        if events:
            for x, y, strength in events:
                self.dust.spawn(x, y, strength)
            events.clear()
        self.dust.update(dt)
        self.kick.update(dt)
        self.bloom.update(dt)
        self.ripples.update(dt, player, self.level)
        self.color_effects.update(dt)

    def handle_event(self, event, enabled=True):
        if event.type == pico2d.SDL_WINDOWEVENT:
            if event.event == pico2d.SDL_WINDOWEVENT_FOCUS_LOST:
                self.palette_key_down = False
        elif event.type == pico2d.SDL_KEYUP and event.key == pico2d.SDLK_v:
            self.palette_key_down = False
        elif event.type == pico2d.SDL_KEYDOWN and event.key == pico2d.SDLK_v:
            if enabled and not self.palette_key_down:
                self.colored = not self.colored
            self.palette_key_down = True

    def draw(self, camera_x, camera_y=0, player=None):
        height = max(SCREEN_HEIGHT, self.level.height)
        width = round(height * SCREEN_WIDTH / SCREEN_HEIGHT)
        self.stage.colored = self.colored
        self.stage.time = self.time
        self.leaves.colored = self.colored
        for layer, rate in zip(() if self.indoors else self.color_layers if self.colored else self.layers,
                               self.scroll_rates):
            offset = round(camera_x * rate) % width
            for start in (-offset, width - offset):
                layer.draw(start + width / 2, height / 2 - camera_y, width, height)
        if not self.indoors:
            self.leaves.draw_background(camera_x, camera_y, self.time)
        self.stage.draw_objects(camera_x, camera_y)
        if not self.colored:
            self.bloom.draw('props', camera_x, camera_y)
        self.diamonds.draw(self.level.color_sources, camera_x, camera_y)
        self.stage.draw_devices(camera_x, camera_y, include_water=False)
        self.stage.draw_terrain(camera_x, camera_y)
        if not self.colored:
            self.bloom.draw('terrain', camera_x, camera_y)
        if player is not None:
            self.lighting.draw_player_glow(player, camera_x, camera_y, self.time)

    def draw_overlay(self, camera_x, player, camera_y=0):
        # Grass sits around the feet, in front of the character.
        self.grass.draw(camera_x, camera_y, colored=self.colored)
        self.stage.draw_water(camera_x, camera_y)
        # Water keeps its full source color. Revealing only the character's
        # own alpha silhouette avoids making the rest of the water see-through.
        if player is not None and player.in_water:
            player.draw(camera_x, camera_y, opacity=.65)
        self.ripples.draw(camera_x, camera_y)
        if getattr(self.level, 'door_effect', None) is not None:
            self.door_effect.draw(self.level.door_effect, camera_x, camera_y)
        self.lighting.draw(self.level, camera_x, camera_y, self.time,
                           colored=self.colored)
        self.stage.draw_dormant_vines(camera_x, camera_y)
        if player is not None and not player.in_water:
            # Keep the character out from under the forest shade so it stays
            # bright, with the grass right at its feet still in front.
            player.draw(camera_x, camera_y)
            self.grass.draw(camera_x, camera_y, colored=self.colored, near=(player.x, player.bottom))
        marks = getattr(self.stage, 'draw_player_marks', None)
        if player is not None and marks is not None:
            marks(player, camera_x, camera_y)
        self.dust.draw(camera_x, camera_y, colored=self.colored)
        self.kick.draw(camera_x, camera_y, colored=self.colored)
        if not self.indoors:
            self.leaves.draw_foreground(camera_x, camera_y, self.time)
        # Color always glows on top, untouched by the forest shade.
        self.color_effects.draw(camera_x, camera_y)
        finale = getattr(self.stage, 'draw_finale', None)
        if finale is not None:
            finale(camera_x, camera_y)
