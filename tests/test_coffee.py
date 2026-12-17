"""Exercise coffee loops with simulated screens and no game input."""

import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np


@unittest.skipUnless(os.name == "nt", "Windows coffee client")
class CoffeeLoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from silverpalace import coffee

        cls.coffee = coffee

    def simulate(self, mode, pages, reason, stop=False):
        user = Mock()
        user.FindWindowExW.return_value = 1
        user.GetForegroundWindow.return_value = 0 if stop else 1
        user.IsIconic.return_value = False
        user.GetAsyncKeyState.return_value = 0x8000 if stop else 0
        clicks = []
        pages = iter(pages)
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)

        def screen():
            nonlocal current
            current = next(pages)
            if "daily" in current:
                frame[:, 50:58, 1] = 255
            if "red" in current:
                frame[925:952, 1332:1362, 2] = 255
            return frame

        current = ()
        with patch.multiple(
            self.coffee,
            u=user,
            STOP=Mock(exists=lambda: False),
            time=SimpleNamespace(sleep=lambda _: None, monotonic=lambda: 100),
            screen=screen,
            match=lambda a, key: float(key in current),
            levels=lambda a: [3] * 7,
            save=lambda *args: None,
            log=lambda *args: None,
            click=lambda *xy: clicks.append(xy),
        ):
            with self.assertRaisesRegex(SystemExit, reason):
                self.coffee.run([mode])
        return clicks

    def test_peak_many_replays_then_red_cost(self):
        reward = {"claim3"}
        received = {"exit", "again"}
        pages = [reward] + [reward, reward, received, received] * 1800
        pages += [{"claim3", "red"}] * 2
        self.assertEqual(self.simulate("peak", pages, "共领奖 1800 次"), [(1298, 988), (1213, 988)] * 1800)

    def test_fast_replay_then_red_cost(self):
        pages = [{"daily", "start"}] * 3 + [{"claim3"}] * 2
        pages += [{"exit", "again"}] * 2 + [{"claim3", "red"}] * 2
        clicks = self.simulate("fast", pages, "共领奖 1 次")
        self.assertEqual(clicks[2:], [(1298, 988), (1213, 988)])

    def test_fast_refill_does_not_count_as_reward(self):
        pages = [{"daily", "start"}] * 3 + [{"claim3"}] * 2 + [{"refill"}] * 2
        clicks = self.simulate("fast", pages, "共领奖 0 次")
        self.assertEqual(clicks[2:], [(1298, 988), (788, 763)])

    def test_peak_menu_mismatch_stops_before_start(self):
        pages = [{"peak", "peakstart"}] * 2
        self.assertEqual(self.simulate("peak", pages, "开局界面与模板不符"), [])

    def test_unverified_reward_layout(self):
        for mode, menu in [("fast", [{"daily", "start"}] * 3), ("peak", [{"peak", "peakstart", "two"}] * 2)]:
            clicks = self.simulate(mode, menu + [{"claim", "cost"}], "无法核对")
            self.assertNotIn((1205, 990), clicks)

    def test_stop_while_waiting_for_focus(self):
        self.assertEqual(self.simulate("fast", [], "F8", stop=True), [])


@unittest.skipUnless(os.name == "nt", "Windows coffee client")
class CoffeeTemplateTests(unittest.TestCase):
    def test_every_template_loads_and_fits_the_frame(self):
        from silverpalace import coffee

        self.assertEqual(set(coffee.UI), set(coffee.XY) | {"mark", "arrow"})
        for name, (x, y) in coffee.XY.items():
            h, w = coffee.UI[name].shape[:2]
            self.assertEqual(coffee.UI[name].shape[2], 3, name)
            self.assertTrue(x >= 10 and y >= 5 and x + w + 10 <= 1920 and y + h + 5 <= 1080, name)

    def test_a_template_matches_itself_at_its_position(self):
        from silverpalace import coffee

        frame = np.zeros((1080, 1920, 3), np.uint8)
        x, y = coffee.XY["refill"]
        h, w = coffee.UI["refill"].shape[:2]
        frame[y : y + h, x : x + w] = coffee.UI["refill"]
        self.assertGreater(coffee.match(frame, "refill"), 0.99)
        self.assertLess(coffee.match(frame, "daily"), 0.5)
