import unittest
from types import SimpleNamespace as Event
from unittest.mock import Mock, patch

import pico2d

from code.cursor import GameCursor
from code.settings import SCREEN_HEIGHT


class GameCursorTests(unittest.TestCase):
    def setUp(self):
        with patch('pico2d.load_image', side_effect=lambda *_: Mock()):
            self.cursor = GameCursor()

    def move(self, x, y, kind=pico2d.SDL_MOUSEMOTION, button=pico2d.SDL_BUTTON_LEFT):
        self.cursor.handle_event(Event(type=kind, x=x, y=y, button=button))

    def test_tip_of_the_drawn_pointer_sits_on_the_mouse(self):
        self.move(200, 100)
        self.cursor.draw()
        x, y, w, h = self.cursor.image.draw.call_args.args
        self.assertEqual((x - w / 2 + GameCursor.HOTSPOT[0], y + h / 2 - GameCursor.HOTSPOT[1]),
                         (200, SCREEN_HEIGHT - 100))
        self.cursor.hover = True
        self.cursor.draw()
        self.cursor.hover_image.draw.assert_called_once()

    def test_left_click_spreads_two_fading_rings_in_the_carried_color(self):
        self.cursor.tint = 'green'
        self.move(50, 60, pico2d.SDL_MOUSEBUTTONDOWN)
        self.move(50, 60, pico2d.SDL_MOUSEBUTTONDOWN, button=pico2d.SDL_BUTTON_RIGHT)
        self.assertEqual(len(self.cursor.ripples), 1)
        ring = self.cursor.ripple_images['green']
        sizes = []
        for _ in range(4):
            self.cursor.update(.1)
            ring.draw.reset_mock()
            self.cursor.draw()
            sizes.append(max(c.args[2] for c in ring.draw.call_args_list))
        self.assertEqual(sizes, sorted(sizes))  # Spreading outward.
        self.assertEqual(len(ring.draw.call_args_list), 2)
        self.cursor.update(1)
        self.assertEqual(self.cursor.ripples, [])

    def test_without_a_color_the_ripple_is_neutral_and_leaving_hides_cursor(self):
        self.move(10, 10, pico2d.SDL_MOUSEBUTTONDOWN)
        self.assertEqual(self.cursor.ripples[0]['color'], 'neutral')
        self.cursor.handle_event(Event(type=pico2d.SDL_WINDOWEVENT, event=pico2d.SDL_WINDOWEVENT_LEAVE))
        self.cursor.ripples.clear()
        self.cursor.draw()
        self.cursor.image.draw.assert_not_called()


if __name__ == '__main__':
    unittest.main()
