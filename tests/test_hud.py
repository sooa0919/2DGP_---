import unittest
from unittest.mock import Mock, patch

import pico2d

from code.color_system import ColorSystem
from code.hud import ColorHUD
from code.illustrated_level import IllustratedLevel
from code.player import Player


class ColorHUDTests(unittest.TestCase):
    def setUp(self):
        with patch('pico2d.load_image', side_effect=lambda *_: Mock(w=64, h=64)):
            self.hud = ColorHUD()
            self.level = IllustratedLevel()
            self.player = Player(self.level)
        self.player.enter_level(self.level)
        self.colors = ColorSystem()

    def drawn(self, image):
        return image.draw.call_count

    def frame(self, dt=1 / 60):
        self.hud.update(dt, self.player, self.colors)
        for image in [self.hud.socket, self.hud.big_socket, *self.hud.orbs.values(),
                      *self.hud.halos.values(), *self.hud.keys.values()]:
            image.draw.reset_mock()
        self.hud.draw(0, 0)

    def test_empty_hands_show_a_big_middle_socket_two_small_ones_and_no_keys(self):
        self.frame()
        self.assertEqual(self.drawn(self.hud.big_socket), 1)
        self.assertEqual(self.drawn(self.hud.socket), 2)
        self.assertEqual(sum(self.drawn(o) for o in self.hud.orbs.values()), 0)
        self.assertEqual(sum(self.drawn(k) for k in self.hud.keys.values()), 0)

    def test_held_color_fills_the_middle_and_the_others_wait_either_side_with_keys(self):
        self.player.color = 'green'
        self.frame()
        self.assertEqual(self.drawn(self.hud.halos['green']), 1)
        first = self.hud.orbs['green'].draw.call_args.args[2]
        for _ in range(30):
            self.frame()
        x, y, settled = self.hud.orbs['green'].draw.call_args.args[:3]
        self.assertLess(first, settled)
        self.assertAlmostEqual(settled, self.hud.ORB)
        self.assertAlmostEqual(x, self.hud.center[0])
        # Blue (1) on the left, yellow (3) on the right, smaller, each with its key.
        blue_x, _, blue_size = self.hud.orbs['blue'].draw.call_args.args[:3]
        yellow_x = self.hud.orbs['yellow'].draw.call_args.args[0]
        self.assertLess(blue_x, x)
        self.assertGreater(yellow_x, x)
        self.assertLess(blue_size, settled * .7)
        self.assertEqual(self.drawn(self.hud.keys['blue']), 1)
        self.assertEqual(self.drawn(self.hud.keys['yellow']), 1)
        self.assertEqual(self.drawn(self.hud.keys['green']), 0)

    def test_switching_slides_the_new_color_into_the_middle_growing(self):
        self.player.color = 'blue'
        for _ in range(40):
            self.frame()
        self.player.color = 'yellow'
        self.frame()
        x, _, size = self.hud.orbs['yellow'].draw.call_args.args[:3]
        self.assertGreater(x, self.hud.center[0] + 5)  # Still on its way in from the right.
        self.assertLess(size, self.hud.ORB)
        for _ in range(40):
            self.frame()
        x, _, size = self.hud.orbs['yellow'].draw.call_args.args[:3]
        self.assertAlmostEqual(x, self.hud.center[0], delta=.5)
        self.assertAlmostEqual(size, self.hud.ORB, delta=.5)
        self.assertLess(self.hud.orbs['blue'].draw.call_args.args[0], self.hud.center[0])

    def test_clicking_something_that_needs_a_color_blinks_that_color_without_a_color_bubble(self):
        lamp = self.level.upper_lamp
        x, y = (lamp.left + lamp.right) / 2, (lamp.bottom + lamp.top) / 2
        self.player.x, self.player.y = x, y
        self.assertFalse(self.colors.interact_at(x, y, self.level, self.player))
        self.assertEqual(self.colors.refusal, ('needs', 'yellow', (x, y)))
        self.frame()
        self.assertFalse(hasattr(self.hud, 'bubble_image'))
        self.assertEqual(self.drawn(self.hud.orbs['yellow']), 1)  # Only the blinking one.
        self.assertEqual(self.hud.shake[0], ('yellow',))
        for _ in range(120):
            self.frame()
        self.assertIsNone(self.hud.needed)
        self.assertIsNone(self.hud.shake)

    def test_switching_with_no_color_shakes_every_socket(self):
        self.colors.handle_event(type('E', (), {'type': pico2d.SDL_KEYDOWN, 'key': pico2d.SDLK_2})(),
                                 self.level, self.player, 0)
        self.assertEqual(self.colors.refusal[0], 'empty')
        self.hud.update(.05, self.player, self.colors)
        self.assertEqual(self.hud.shake[0], ('blue', 'green', 'yellow'))
        self.assertIsNone(self.hud.needed)



    def click_lamp(self, color):
        lamp = self.level.upper_lamp
        x, y = (lamp.left + lamp.right) / 2, (lamp.bottom + lamp.top) / 2
        self.player.x, self.player.y = x, y
        self.player.color = color
        self.hud.update(1 / 60, self.player, self.colors)
        self.assertFalse(self.colors.interact_at(x, y, self.level, self.player))
        self.frame()

    def test_giving_a_wrong_color_puts_a_question_bubble_over_the_head(self):
        self.click_lamp('green')
        self.assertEqual(self.drawn(self.hud.question_image), 0)  # rotate_draw instead.
        self.hud.question_image.rotate_draw.assert_called()
        x, y = self.hud.question_image.rotate_draw.call_args.args[1:3]
        self.assertAlmostEqual(x, self.player.x + 18, delta=1)
        self.assertGreater(y, self.player.top)
        for _ in range(120):
            self.frame()
        self.assertIsNone(self.hud.question)

    def test_giving_to_something_that_already_holds_a_color_puzzles_too(self):
        lamp = self.level.upper_lamp
        lamp.active = True
        self.click_lamp('green')
        self.assertEqual(self.colors.refusal[0], 'full')
        self.assertIsNotNone(self.hud.question)

    def test_clicking_with_empty_hands_is_not_a_give_and_asks_nothing(self):
        self.click_lamp(None)
        self.assertIsNone(self.hud.question)
        self.hud.question_image.rotate_draw.assert_not_called()


class GoalPanelTests(unittest.TestCase):
    def setUp(self):
        from code.tutorial_stage import TutorialStage
        self.level = TutorialStage()
        with patch('pico2d.load_image', side_effect=lambda *_: Mock(w=64, h=64)),              patch('pico2d.load_font', side_effect=lambda *_: Mock()):
            self.hud = ColorHUD(self.level)
        self.panel = self.hud.goals

    def texts(self, font):
        return [call.args[2] for call in font.draw.call_args_list]

    def test_box_shows_the_stage_and_current_goal_in_the_top_left(self):
        self.panel.draw()
        self.assertIn('STAGE 0 : 숲의 입구', self.texts(self.panel.title_font))
        self.assertIn('A·D로 걸어 보기', self.texts(self.panel.goal_font))
        left, mid, right = self.panel.panel
        x, y = left.draw.call_args.args[:2]
        self.assertLess(x, 60)
        self.assertLess(y, 648 - 60)  # Lower than the very top edge.
        # The box stretches to fit the longer line.
        self.assertGreater(mid.draw.call_args.args[2], 100)
        self.panel.bullet.draw.assert_called()

    def test_done_goal_is_ticked_and_struck_through_then_the_next_appears(self):
        self.level.goal_index = 1
        self.panel.update(1 / 60)
        self.panel.update(self.panel.STRIKE_TIME)
        self.panel.draw()
        self.panel.check.draw.assert_called()
        self.assertEqual(self.texts(self.panel.goal_font)[-1], 'A·D로 걸어 보기')
        width = self.panel.strike.draw.call_args.args[2]
        from code.hud import text_width
        self.assertAlmostEqual(width, text_width('A·D로 걸어 보기', self.panel.GOAL_SIZE), delta=1)
        self.panel.update(self.panel.HOLD_TIME + .05)
        self.panel.goal_font.draw.reset_mock()
        self.panel.draw()
        self.assertEqual(self.texts(self.panel.goal_font)[-1], '스페이스로 뛰어 계단 오르기')

    def test_resetting_the_stage_brings_back_the_first_goal(self):
        self.level.goal_index = 3
        for _ in range(4):
            self.panel.update(1.2)
        self.level.reset()
        self.panel.update(1 / 60)
        self.assertEqual(self.panel.goal, 'A·D로 걸어 보기')


class HUDLayoutTests(unittest.TestCase):
    def test_sockets_are_centred_along_the_top(self):
        from code.settings import SCREEN_HEIGHT, SCREEN_WIDTH
        with patch('pico2d.load_image', side_effect=lambda *_: Mock(w=64, h=64)):
            hud = ColorHUD()
        xs = [hud.socket_center(i)[0] for i in range(3)]
        self.assertAlmostEqual(xs[1], SCREEN_WIDTH / 2)
        self.assertAlmostEqual(xs[0] + xs[2], SCREEN_WIDTH)
        self.assertGreater(hud.socket_center(0)[1], SCREEN_HEIGHT - 80)


if __name__ == '__main__':
    unittest.main()
