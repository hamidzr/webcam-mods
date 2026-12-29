"""Frame failures either end the run with a fix or are logged without flooding."""

import threading
import unittest
from unittest.mock import patch

from loguru import logger
from typer.testing import CliRunner

from cli_fixtures import HeadlessCliTestCase
from test_startup_frames import StartupSink, StartupSource

from webcam_mods import entry, models
from webcam_mods.doctor import SetupError
from webcam_mods.input.input import AdapterMetadata, CameraStartupCancelled
from webcam_mods.loopback import live_loop
from webcam_mods.profiles import Profile
from webcam_mods.settings import StartupSettings
from webcam_mods.utils.config import Config
from webcam_mods.utils.video import Frame


def run(mod, *, repeat_frames: bool, frames: int = 20) -> StartupSink:
    source = StartupSource()
    source.release.set()
    sink = StartupSink(lambda frame: None)

    def stop() -> bool:
        return source.reads >= frames

    live_loop(
        mod=mod,
        fIn=source,
        fOut=sink,
        interactive_listener=None,
        pace=False,
        should_stop=stop,
        settings=StartupSettings(repeat_frames=repeat_frames),
    )
    return sink


class LoopErrorTest(unittest.TestCase):
    def test_setup_error_ends_the_run(self) -> None:
        for repeat_frames in (False, True):
            calls = 0

            def missing_model(frame: Frame) -> Frame:
                nonlocal calls
                calls += 1
                raise SetupError("models: could not download; fix: connect")

            with self.subTest(repeat_frames=repeat_frames):
                with self.assertRaisesRegex(SetupError, "could not download"):
                    run(missing_model, repeat_frames=repeat_frames)
                self.assertEqual(calls, 1)

    def test_a_stop_during_camera_startup_is_not_a_failure(self) -> None:
        source = StartupSource()
        stopped = threading.Event()

        def setup() -> AdapterMetadata:
            stopped.wait(5)
            raise CameraStartupCancelled

        # a window close stops through the producer, the menu app asks the camera first
        for ask_camera_first in (False, True):
            stopped.clear()

            def should_stop() -> bool:
                if ask_camera_first:
                    stopped.set()
                return True

            with (
                self.subTest(ask_camera_first=ask_camera_first),
                patch.object(source, "setup", side_effect=setup),
                patch.object(source, "request_stop", side_effect=stopped.set),
            ):
                live_loop(
                    fIn=source,
                    fOut=StartupSink(lambda frame: None),
                    interactive_listener=None,
                    pace=False,
                    should_stop=should_stop,
                    settings=StartupSettings(),
                )

    def test_a_repeating_frame_error_is_logged_once(self) -> None:
        messages: list[str] = []
        sink_id = logger.add(messages.append, level="ERROR")
        self.addCleanup(logger.remove, sink_id)

        def broken(frame: Frame) -> Frame:
            raise ValueError("same every frame")

        run(broken, repeat_frames=False)
        self.assertEqual(sum("same every frame" in line for line in messages), 1)

    def test_a_first_error_without_text_is_logged_just_after_boot(self) -> None:
        messages: list[str] = []
        sink_id = logger.add(messages.append, level="ERROR")
        self.addCleanup(logger.remove, sink_id)

        def broken(frame: Frame) -> Frame:
            raise ValueError

        with patch("webcam_mods.loopback.time.monotonic", return_value=1.0):
            run(broken, repeat_frames=False)
        self.assertEqual(len(messages), 1)


class OfflineFirstRunTest(HeadlessCliTestCase):
    def test_bg_blur_without_its_model_prints_the_fix_and_exits(self) -> None:
        failed = SetupError("models: could not download; fix: connect")
        source = StartupSource()
        source.release.set()
        with (
            patch.object(entry, "create_camera", return_value=source),
            patch.object(models, "cached_path", return_value=None),
            patch.dict(models._failures, {"selfie_segmenter": (float("inf"), failed)}),
            patch(
                "webcam_mods.mods.person_segmentation.select_delegate",
                return_value="cpu",
            ),
            patch(
                "webcam_mods.loopback.default_frame_output",
                return_value=StartupSink(lambda frame: None),
            ),
        ):
            result = CliRunner().invoke(entry.app, ["--no-controls", "bg-blur"])
        self.assertEqual(result.exit_code, 1, result.output)
        self.assertIn("could not download; fix: connect", result.output)
        self.assertNotIn("Traceback", result.output)


class CameraFailureTest(HeadlessCliTestCase):
    def assert_plain_exit(self, args: list[str], reason: str) -> None:
        # loguru prints DEBUG and up to the real stderr, which CliRunner does not see
        logged: list[str] = []
        sink_id = logger.add(logged.append, level="DEBUG")
        try:
            result = CliRunner().invoke(entry.app, args)
        finally:
            logger.remove(sink_id)
        self.assertNotIn("Traceback", "".join(logged))
        self.assertEqual(result.exit_code, 1, result.output)
        self.assertIsInstance(result.exception, SystemExit)
        self.assertIn(f"Error: {reason}", result.output)
        self.assertIn("webcam_mods doctor", result.output)

    def test_camera_that_opens_badly_exits_without_a_traceback(self) -> None:
        failures = (
            TimeoutError("camera produced no frame before startup timeout"),
            ValueError("camera cannot deliver 640x480 at 30 fps"),
            RuntimeError("could not open camera: in use"),
        )
        for failure in failures:
            source = StartupSource()
            with (
                self.subTest(failure=failure),
                patch.object(source, "setup", side_effect=failure),
                patch.object(entry, "create_camera", return_value=source),
                patch(
                    "webcam_mods.loopback.default_frame_output",
                    return_value=StartupSink(lambda frame: None),
                ),
                patch("webcam_mods.session.Config", return_value=Config(path=None)),
            ):
                self.assert_plain_exit(["--no-controls", "test-loop"], str(failure))

    def test_unknown_camera_exits_without_a_traceback(self) -> None:
        with (
            patch.object(
                entry, "create_camera", side_effect=ValueError("camera index 3 gone")
            ),
            patch("webcam_mods.session.Config", return_value=Config(path=None)),
        ):
            self.assert_plain_exit(["--no-controls", "test-loop"], "camera index 3")

    def test_profile_run_exits_without_a_traceback(self) -> None:
        with (
            patch("webcam_mods.profiles.ProfileStore.get", return_value=Profile()),
            patch(
                "webcam_mods.control.run_profile",
                side_effect=ValueError("saved camera is no longer available"),
            ),
        ):
            self.assert_plain_exit(["profile-run", "Call"], "saved camera")


if __name__ == "__main__":
    unittest.main()
