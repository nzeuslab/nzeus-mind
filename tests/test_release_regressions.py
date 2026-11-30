"""Regression checks for the beta's input safety and headset setup."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nzeus_mind import device, engine, typer


class ReleaseRegressionTests(unittest.TestCase):
    def test_typing_cannot_follow_focus_to_another_window_or_control(self):
        current = [(1, 11, "Editor", 100)]
        with patch.object(typer, "foreground", side_effect=lambda: current[0][:3]), \
             patch.object(typer, "focused_control", side_effect=lambda hwnd: current[0][3], create=True), \
             patch.object(typer, "_send", return_value=True) as sent:
            writer = typer.AppTyper()
            self.assertTrue(writer.sync("hello"))
            for target in ((2, 22, "Editor", 200), (1, 11, "Editor", 101)):
                current[0] = target
                sent.reset_mock()
                self.assertFalse(writer.sync("hell"))
                self.assertFalse(writer.sync("hello"))
                self.assertFalse(writer.enter())
                sent.assert_not_called()
            current[0] = (1, 11, "Editor", 100)
            self.assertTrue(writer.sync("hell"))
            self.assertTrue(writer.enter())

    def test_title_change_does_not_freeze_the_message(self):
        """Notepad adds "*" to its title after the first letter; chat apps show "(1)" when a message
        arrives. The same window and text box must keep receiving the message."""
        current = [(1, 11, "Untitled - Notepad", 100)]
        with patch.object(typer, "foreground", side_effect=lambda: current[0][:3]), \
             patch.object(typer, "focused_control", side_effect=lambda hwnd: current[0][3], create=True), \
             patch.object(typer, "_send", return_value=True):
            writer = typer.AppTyper()
            self.assertTrue(writer.sync("he"))
            current[0] = (1, 11, "*Untitled - Notepad", 100)
            self.assertTrue(writer.sync("hello"))
            self.assertTrue(writer.enter())

    def test_app_without_a_reported_text_box_still_types(self):
        """Some apps (UWP) don't tell Windows which box has the focus: typing must still work there."""
        with patch.object(typer, "foreground", return_value=(5, 55, "Some app")), \
             patch.object(typer, "focused_control", return_value=None, create=True), \
             patch.object(typer, "_send", return_value=True):
            writer = typer.AppTyper()
            self.assertEqual(writer.target(), "Some app")
            self.assertTrue(writer.sync("hi"))

    def test_serial_device_ids_reach_brainflow(self):
        for kind in ("crown", "brainbit", "unicorn"):
            with self.subTest(kind=kind), patch.object(device.BoardShim, "__init__", return_value=None) as board, \
                 patch.object(device.BoardShim, "__del__"):
                device.Headset(kind, address="Example-ID")
                self.assertEqual(board.call_args.args[1].serial_number, "Example-ID")

    def test_stopped_stream_cannot_finish_eyes_closed_gesture(self):
        e = engine.Engine(gestures_file=Path(__file__).with_name("absent-test-gestures.json"))
        # Only the first poll receives samples, but the previous EEG remains cached.
        e.relax = type("Meter", (), {"update": lambda self, data: 0.9, "score": None})()
        e._gestures = e._moves = e._heart = None
        e._relax_ch = ["demo"]
        e._hs = type("Headset", (), {"sample_rate": 1, "newest_eeg_time": 0.1,
                                    "latest_eeg": lambda self, names, seconds: np.ones((1, 4))})()
        e._rec = type("Recorder", (), {"event": lambda *args: None})()
        e._brain = type("Brain", (), {"waves": lambda *args, **kw: None,
                                      "bands": lambda *args: None, "quality": lambda *args: None})()
        clock = [0.0]

        def read():
            e._new = {"eeg": np.ones((1, 4))} if clock[0] <= 0.11 else {}
            if clock[0] > 4:
                e._stop.set()

        e._read = read
        with patch.object(engine.time, "time", side_effect=lambda: clock[0]), \
             patch.object(engine.time, "monotonic", side_effect=lambda: clock[0]), \
             patch.object(engine.time, "sleep", side_effect=lambda dt: clock.__setitem__(0, clock[0] + dt)), \
             patch.object(e, "_gesture") as gesture:
            e._loop()
        gesture.assert_not_called()


if __name__ == "__main__":
    unittest.main()
