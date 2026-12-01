import unittest
from types import SimpleNamespace

import pico2d

import main
from code.illustrated_level import IllustratedLevel
from code.temple_stage import TempleStage
from code.tutorial_stage import TutorialStage


def key(k):
    return SimpleNamespace(type=pico2d.SDL_KEYDOWN, key=k)


class StageJumpTests(unittest.TestCase):
    def test_angle_bracket_keys_step_through_the_stages(self):
        tutorial, forest, temple = TutorialStage(), IllustratedLevel(), TempleStage()
        self.assertIs(main.stage_jump(key(pico2d.SDLK_PERIOD), tutorial), IllustratedLevel)
        self.assertIs(main.stage_jump(key(pico2d.SDLK_GREATER), forest), TempleStage)
        self.assertIs(main.stage_jump(key(pico2d.SDLK_COMMA), temple), IllustratedLevel)
        self.assertIs(main.stage_jump(key(pico2d.SDLK_LESS), forest), TutorialStage)
        # No stage before the first or after the last; other keys do nothing.
        self.assertIsNone(main.stage_jump(key(pico2d.SDLK_COMMA), tutorial))
        self.assertIsNone(main.stage_jump(key(pico2d.SDLK_PERIOD), temple))
        self.assertIsNone(main.stage_jump(key(pico2d.SDLK_a), forest))


if __name__ == '__main__':
    unittest.main()
