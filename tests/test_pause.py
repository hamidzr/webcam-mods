"""User pause: capture closes, output shows the loading picture, resume is live."""

from pathlib import Path
import tempfile
import threading
from typing import Any
import unittest
from unittest.mock import patch

import numpy as np

from test_frame_repetition import Sink, Source

from webcam_mods.control import Controller
from webcam_mods.loopback import live_loop
from webcam_mods.profiles import Profile, ProfileStore
from webcam_mods.settings import StartupSettings


class LiveLoopPauseTests(unittest.TestCase):
    def test_pause_closes_capture_and_resume_returns_live_frames(self) -> None:
        source = Source()
        paused = threading.Event()
        paused.set()
        held: list[np.ndarray] = []

        def delivered(frame: np.ndarray) -> None:
            if paused.is_set():
                held.append(frame.copy())
                if len(held) == 5:
                    paused.clear()
            elif np.all(frame >= 1):
                sink.stop = True
            if len(sink.frames) >= 200:
                raise AssertionError("live frame never arrived after resume")

        sink = Sink(delivered)
        live: list[np.ndarray] = []
        live_loop(
            fIn=source,
            fOut=sink,
            interactive_listener=None,
            settings=StartupSettings(repeat_frames=True, processing_fps=30),
            should_pause=paused.is_set,
            on_live_frame=live.append,
        )
        # neither the pause nor reopening the camera counts as video
        self.assertGreater(len(live), 0)
        self.assertTrue(all(np.ptp(frame) == 0 for frame in live))
        # the paused picture is the loading pattern, never a camera frame
        self.assertGreater(int(np.ptp(held[0])), 0)
        self.assertGreater(source.calls, 0)
        self.assertFalse(source.active)


class ControllerPauseTests(unittest.TestCase):
    def test_pause_needs_running_session_and_reaches_runner(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        events: list[dict] = []
        started = threading.Event()
        checks: list = []

        def runner(profile, stop, ready, source_ready, **callbacks):
            checks.append(callbacks["should_pause"])
            ready()
            started.set()
            stop.wait(5)

        with patch("webcam_mods.control.run_profile", runner):
            controller = Controller(
                ProfileStore(Path(directory.name) / "profiles.db"), events.append
            )
        self.addCleanup(controller.stop)
        dispatch = controller.dispatch
        with self.assertRaisesRegex(RuntimeError, "not running"):
            dispatch("session.pause", {"paused": True})
        controller.start(Profile(), "preview")
        self.assertTrue(started.wait(1))
        for params in ({}, {"paused": 1}, {"paused": True, "x": 0}):
            with self.subTest(params=params):
                with self.assertRaisesRegex(ValueError, "paused true or false"):
                    dispatch("session.pause", params)
        self.assertFalse(checks[0]())
        events.clear()
        self.assertTrue(dispatch("session.pause", {"paused": True})["paused"])
        self.assertTrue(checks[0]())
        self.assertEqual(events[-1]["data"]["paused"], True)
        # repeating the same request does not emit another status
        dispatch("session.pause", {"paused": True})
        self.assertEqual(len(events), 1)
        self.assertNotIn("paused", dispatch("session.pause", {"paused": False}))
        self.assertFalse(checks[0]())
        controller.stop()
        self.assertNotIn("paused", controller.status())

    def test_a_frame_in_flight_is_not_kept_past_a_pause(self) -> None:
        checked, release = threading.Event(), threading.Event()
        callbacks: dict[str, Any] = {}
        started = threading.Event()

        def runner(profile, stop, ready, source_ready, **given):
            callbacks.update(given)
            ready()
            started.set()
            stop.wait(5)

        with tempfile.TemporaryDirectory() as directory:
            with patch("webcam_mods.control.run_profile", runner):
                controller = Controller(
                    ProfileStore(Path(directory) / "profiles.db"), lambda _: None
                )
            self.addCleanup(controller.stop)
            controller.start(Profile(), "preview")
            self.assertTrue(started.wait(1))
            is_set = controller.paused.is_set

            def slow_check() -> bool:
                value = is_set()
                if threading.current_thread() is output:
                    checked.set()
                    release.wait(5)
                return value

            output = threading.Thread(
                target=callbacks["on_live_frame"], args=(np.zeros((2, 2, 3), np.uint8),)
            )
            pausing = threading.Thread(target=controller.pause, args=(True,))
            with patch.object(controller.paused, "is_set", slow_check):
                output.start()
                self.assertTrue(checked.wait(1))
                pausing.start()
                pausing.join(0.05)
                release.set()
                output.join(1)
                pausing.join(1)
            self.assertIsNone(controller.delivered)


class BoundedPauseTests(unittest.TestCase):
    def test_bounded_pause_sends_loading_picture_without_capture(self) -> None:
        source, sink = Source(), Sink()
        live: list[np.ndarray] = []
        live_loop(
            fIn=source,
            fOut=sink,
            interactive_listener=None,
            max_frames=3,
            pace=False,
            should_pause=lambda: True,
            on_live_frame=live.append,
        )
        self.assertEqual(live, [])
        self.assertEqual(len(sink.frames), 3)
        self.assertEqual(source.calls, 0)
        self.assertFalse(source.active)


if __name__ == "__main__":
    unittest.main()
