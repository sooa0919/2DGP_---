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
        for image in [self.hud.socket, self.hud.bubble_image, *self.hud.orbs.values(),
                      *self.hud.halos.values(), *self.hud.keys.values()]:
            image.draw.reset_mock()
        self.hud.draw(0, 0)

    def test_empty_hands_show_three_empty_sockets_and_no_keys(self):
        self.frame()
        self.assertEqual(self.drawn(self.hud.socket), 3)
        self.assertEqual(sum(self.drawn(o) for o in self.hud.orbs.values()), 0)
        self.assertEqual(sum(self.drawn(k) for k in self.hud.keys.values()), 0)

    def test_held_color_glows_and_pops_in_while_others_wait_faintly(self):
        self.player.color = 'green'
        self.frame()
        self.assertEqual(self.drawn(self.hud.halos['green']), 1)
        first = self.hud.orbs['green'].draw.call_args.args[2]
        for _ in range(30):
            self.frame()
        settled = self.hud.orbs['green'].draw.call_args.args[2]
        self.assertLess(first, settled)
        self.assertAlmostEqual(settled, self.hud.ORB)
        self.assertEqual(self.drawn(self.hud.orbs['blue']), 1)
        self.hud.orbs['blue'].opacify.assert_any_call(.3)
        self.assertEqual(sum(self.drawn(k) for k in self.hud.keys.values()), 3)

    def test_clicking_something_that_needs_a_color_pops_a_bubble_with_that_color(self):
        lamp = self.level.upper_lamp
        x, y = (lamp.left + lamp.right) / 2, (lamp.bottom + lamp.top) / 2
        self.player.x, self.player.y = x, y
        self.assertFalse(self.colors.interact_at(x, y, self.level, self.player))
        self.assertEqual(self.colors.refusal, ('needs', 'yellow', (x, y)))
        self.frame()
        self.assertEqual(self.drawn(self.hud.bubble_image), 1)
        self.assertEqual(self.drawn(self.hud.orbs['yellow']), 2)  # Blinking socket + bubble.
        self.assertEqual(self.hud.shake[0], ('yellow',))
        for _ in range(120):
            self.frame()
        self.assertIsNone(self.hud.bubble)
        self.assertIsNone(self.hud.shake)

    def test_switching_with_no_color_shakes_every_socket(self):
        self.colors.handle_event(type('E', (), {'type': pico2d.SDL_KEYDOWN, 'key': pico2d.SDLK_2})(),
                                 self.level, self.player, 0)
        self.assertEqual(self.colors.refusal[0], 'empty')
        self.hud.update(.05, self.player, self.colors)
        self.assertEqual(self.hud.shake[0], ('blue', 'green', 'yellow'))
        self.assertIsNone(self.hud.bubble)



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
