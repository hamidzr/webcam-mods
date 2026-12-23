"""Running sessions apply live profile changes without reopening devices."""

from dataclasses import replace
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np

from webcam_mods.control import Controller
from webcam_mods.effects import ProfileEffect
from webcam_mods.input.input import AdapterMetadata, FrameInput
from webcam_mods.profiles import RESTART_FIELDS, Profile, ProfileStore
from webcam_mods.settings import StartupSettings


class FakeCamera(FrameInput):
    def __init__(self) -> None:
        super().__init__(width=64, height=48, fps=30, device="fake")
        self.open = False

    def setup(self) -> AdapterMetadata:
        self.open = True
        return {"width": 64, "height": 48, "fps": 30}

    def frame(self) -> np.ndarray:
        time.sleep(0.005)
        return np.full((48, 64, 3), 10, np.uint8)

    def is_setup(self) -> bool:
        return self.open

    def teardown(self, *args: object, **kwargs: object) -> None:
        self.open = False


class ControllerLiveUpdateTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = ProfileStore(Path(directory.name) / "profiles.db")
        self.effect = Mock()
        self.started = threading.Event()
        self.events: list[dict[str, object]] = []

        def runner(profile, stop, ready, source_ready, **callbacks):
            callbacks["on_effect"](self.effect)
            self.warn = callbacks["on_warning"]
            self.undone = callbacks["on_undone"]
            ready()
            self.started.set()
            stop.wait(5)

        with patch("webcam_mods.control.run_profile", runner):
            self.controller = Controller(self.store, self.events.append)
        self.addCleanup(self.controller.stop)

    def start(self, profile: Profile) -> None:
        self.controller.start(profile, "preview")
        self.assertTrue(self.started.wait(1))

    def test_update_requires_running_session(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "no running session"):
            self.controller.dispatch("session.update", {"config": {}})

    def test_live_fields_reach_effect_and_restart_fields_are_rejected(self) -> None:
        self.start(Profile(effect="blur"))
        config = {"effect": "color", "color": 90, "brightness": 30, "mirror": True}
        result = self.controller.dispatch("session.update", {"config": config})
        self.assertEqual(result["state"], "running")
        self.effect.update.assert_called_once_with(Profile.parse(config))
        for name, value in (("width", 1280), ("fps", 60.0), ("capture", "opencv")):
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, f"restart required.*{name}"),
            ):
                self.controller.dispatch(
                    "session.update", {"config": {**config, name: value}}
                )
        self.assertEqual(self.effect.update.call_count, 1)
        self.assertEqual(self.controller.profile, Profile.parse(config))

    def test_rejected_effect_update_keeps_running_profile(self) -> None:
        self.start(Profile())
        self.effect.update.side_effect = ValueError("background image unreadable")
        with self.assertRaisesRegex(ValueError, "unreadable"):
            self.controller.dispatch(
                "session.update",
                {"config": {"effect": "image", "image_path": "/missing.jpg"}},
            )
        self.assertEqual(self.controller.profile, Profile())

    def test_update_params_and_stop_clear_effect(self) -> None:
        self.start(Profile())
        with self.assertRaisesRegex(ValueError, "requires only config"):
            self.controller.dispatch("session.update", {"config": {}, "extra": 1})
        self.warn("Could not apply settings: test")
        self.assertIn(
            {"event": "warning", "data": {"message": "Could not apply settings: test"}},
            self.events,
        )
        self.controller.stop()
        with self.assertRaisesRegex(RuntimeError, "no running session"):
            self.controller.dispatch("session.update", {"config": {}})

    def test_undone_settings_are_reported_without_camera_hardware(self) -> None:
        self.start(Profile())
        self.undone(
            Profile(reactions=True, brightness=5, camera_focus=40), Profile(crop=None)
        )
        self.assertEqual(
            self.events[-1],
            {
                "event": "undone",
                "data": {
                    "failed": {"brightness": 5, "reactions": True},
                    "restored": {"brightness": 0, "reactions": False},
                },
            },
        )

    def test_restart_fields_cover_capture_and_output_shape(self) -> None:
        self.assertTrue(
            {"width", "height", "fps", "camera_id", "output_width", "capture"}
            <= RESTART_FIELDS
        )
        self.assertFalse(
            {"effect", "track", "brightness", "mirror", "segmentation"} & RESTART_FIELDS
        )

    def test_a_refused_setting_is_reported_by_a_real_session(self) -> None:
        running, reported = threading.Event(), threading.Event()

        def emit(event: dict[str, object]) -> None:
            self.events.append(event)
            if event["event"] == "warning":
                reported.set()
            elif controller.state == "running":
                running.set()

        profile = Profile(width=64, height=48)
        controller = Controller(self.store, emit)
        self.addCleanup(controller.stop)
        with (
            patch("webcam_mods.capture.create_camera", return_value=FakeCamera()),
            patch("webcam_mods.camera_controls.CameraControls"),
            patch(
                "webcam_mods.mods.gestures.model_path",
                side_effect=RuntimeError("offline"),
            ),
        ):
            controller.start(profile, "preview")
            self.assertTrue(running.wait(5), self.events)
            controller.update(replace(profile, reactions=True))
            self.assertTrue(reported.wait(5))
            controller.stop()
        self.assertIn(
            {
                "event": "undone",
                "data": {
                    "failed": {"reactions": True},
                    "restored": {"reactions": False},
                },
            },
            self.events,
        )


class BackgroundFailureSessionTests(unittest.TestCase):
    def test_unreadable_background_file_releases_the_camera(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        for name in ("missing.jpg", "broken.jpg", "broken.mp4"):
            path = Path(directory.name, name)
            if name.startswith("broken"):
                path.write_bytes(b"not a picture")
            with self.subTest(name=name):
                events: list[dict[str, object]] = []
                running, failed = threading.Event(), threading.Event()

                def emit(event: dict[str, object]) -> None:
                    events.append(event)
                    if event["event"] == "status":
                        state = event["data"]["state"]  # type: ignore[index]
                        {"running": running, "error": failed}.get(
                            state, threading.Event()
                        ).set()

                controller = Controller(
                    ProfileStore(Path(directory.name) / "profiles.db"), emit
                )
                self.addCleanup(controller.stop)
                camera = FakeCamera()
                with patch("webcam_mods.capture.create_camera", return_value=camera):
                    controller.start(Profile(), "preview")
                    self.assertTrue(running.wait(5), events)
                    self.assertTrue(camera.open)
                    controller.dispatch(
                        "session.update",
                        {"config": {"effect": "image", "image_path": str(path)}},
                    )
                    self.assertTrue(failed.wait(5), events)
                self.assertFalse(camera.open)
                self.assertRegex(
                    str(controller.status()["error"]),
                    "Camera stopped so your room does not show.*(could not be read|no readable)",
                )
                self.assertFalse(
                    {"warning", "undone"} & {event["event"] for event in events}
                )

    def test_file_chosen_before_the_session_has_loaded(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        bad = {"effect": "image", "image_path": "/missing/bg.jpg"}
        for start, state in (
            (Profile(width=64, height=48), "error"),
            (Profile(width=64, height=48, effect="blur"), "running"),
        ):
            with self.subTest(effect=start.effect):
                events: list[dict[str, object]] = []
                settled, loading = threading.Event(), threading.Event()

                def emit(event: dict[str, object]) -> None:
                    events.append(event)
                    if (
                        event["event"] == "status"
                        and event["data"]["state"] == state  # type: ignore[index]
                    ):
                        settled.set()

                def slow_effect(*args: object, **kwargs: object) -> ProfileEffect:
                    loading.wait(5)
                    return ProfileEffect(*args, **kwargs)  # type: ignore[arg-type]

                controller = Controller(
                    ProfileStore(Path(directory.name) / "profiles.db"), emit
                )
                self.addCleanup(controller.stop)
                camera = FakeCamera()
                with (
                    patch("webcam_mods.capture.create_camera", return_value=camera),
                    patch("webcam_mods.effects.ProfileEffect", slow_effect),
                    patch("webcam_mods.camera_controls.CameraControls") as controls,
                    patch("webcam_mods.entry.BackgroundEffect") as background,
                ):
                    background.return_value.side_effect = lambda frame: frame
                    background.return_value.mask = None
                    controller.start(start, "preview")
                    with self.assertRaisesRegex(ValueError, "restart required"):
                        controller.update(replace(start, width=128))
                    controller.dispatch(
                        "session.update", {"config": {**bad, "width": 64, "height": 48}}
                    )
                    loading.set()
                    self.assertTrue(settled.wait(5), events)
                    names = [event["event"] for event in events]
                    if state == "error":
                        self.assertFalse(camera.open)
                        self.assertRegex(
                            str(controller.status()["error"]),
                            "room does not show.*could not be read",
                        )
                        self.assertNotIn("undone", names)
                    else:
                        self.assertIn("undone", names)
                        self.assertIn("warning", names)
                        self.assertEqual(controller.profile, start)
                    controller.stop()

    def test_background_chosen_before_the_session_has_loaded_applies(self) -> None:
        loading, running = threading.Event(), threading.Event()

        def runner(profile, stop, ready, source_ready, **callbacks):
            loading.wait(5)
            callbacks["on_controls"](controls)
            callbacks["on_effect"](effect)
            ready()
            running.set()
            stop.wait(5)

        effect, controls = Mock(), Mock()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        with patch("webcam_mods.control.run_profile", runner):
            controller = Controller(
                ProfileStore(Path(directory.name) / "profiles.db"), lambda _: None
            )
        self.addCleanup(controller.stop)
        controller.start(Profile(), "preview")
        controller.update(Profile(effect="color"))
        controller.update(Profile(effect="blur"))
        loading.set()
        self.assertTrue(running.wait(5))
        self.assertEqual(
            [call.args[0].effect for call in effect.update.call_args_list],
            ["color", "blur"],
        )
        controls.update.assert_called_once_with(Profile(effect="blur"))
        self.assertEqual(controller.profile, Profile(effect="blur"))

    def test_refused_early_edit_keeps_the_background_chosen_before_it(self) -> None:
        color = Profile(width=64, height=48, effect="color")
        for refused in (
            replace(color, logo_path="/missing/logo.png", camera_focus=40),
            replace(color, effect="image", image_path="/missing/bg.jpg"),
        ):
            with self.subTest(effect=refused.effect):
                loading, running = threading.Event(), threading.Event()
                events: list[dict[str, object]] = []

                def emit(event: dict[str, object]) -> None:
                    events.append(event)
                    if event["event"] == "status":
                        if event["data"]["state"] == "running":  # type: ignore[index]
                            running.set()

                def slow_effect(*args: object, **kwargs: object) -> ProfileEffect:
                    loading.wait(5)
                    return ProfileEffect(*args, **kwargs)  # type: ignore[arg-type]

                directory = tempfile.TemporaryDirectory()
                self.addCleanup(directory.cleanup)
                controller = Controller(
                    ProfileStore(Path(directory.name) / "profiles.db"), emit
                )
                self.addCleanup(controller.stop)
                with (
                    patch(
                        "webcam_mods.capture.create_camera", return_value=FakeCamera()
                    ),
                    patch("webcam_mods.effects.ProfileEffect", slow_effect),
                    patch("webcam_mods.camera_controls.CameraControls") as controls,
                    patch("webcam_mods.entry.BackgroundEffect") as background,
                ):
                    background.return_value.side_effect = lambda frame: frame
                    background.return_value.mask = None
                    controller.start(Profile(width=64, height=48), "preview")
                    controller.update(color)
                    controller.update(refused)
                    loading.set()
                    self.assertTrue(running.wait(5), events)
                    assert controller.effect is not None
                    self.assertEqual(controller.effect.profile, color)
                    self.assertEqual(controller.profile, color)
                    controls.return_value.update.assert_called_once_with(refused)
                    controller.stop()
                undone = [e["data"] for e in events if e["event"] == "undone"]
                self.assertEqual(len(undone), 1)
                self.assertIn("warning", [event["event"] for event in events])
                if refused.logo_path:
                    self.assertEqual(
                        undone[0],
                        {
                            "failed": {"logo_path": refused.logo_path},
                            "restored": {"logo_path": ""},
                        },
                    )

    def test_unreadable_file_chosen_while_paused_ends_on_resume(self) -> None:
        running, failed = threading.Event(), threading.Event()

        def emit(event: dict[str, object]) -> None:
            if event["event"] == "status":
                state = event["data"]["state"]  # type: ignore[index]
                {"running": running, "error": failed}.get(
                    state, threading.Event()
                ).set()

        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        controller = Controller(
            ProfileStore(Path(directory.name) / "profiles.db"), emit
        )
        self.addCleanup(controller.stop)
        camera = FakeCamera()
        with patch("webcam_mods.capture.create_camera", return_value=camera):
            controller.start(Profile(), "preview")
            self.assertTrue(running.wait(5))
            controller.pause(True)
            deadline = time.monotonic() + 5
            while camera.open:
                self.assertLess(time.monotonic(), deadline)
                time.sleep(0.005)
            controller.update(Profile(effect="image", image_path="/missing/bg.jpg"))
            self.assertFalse(failed.wait(0.2))
            controller.pause(False)
            self.assertTrue(failed.wait(5))
        self.assertFalse(camera.open)
        self.assertRegex(str(controller.status()["error"]), "room does not show")

    def test_failed_background_releases_the_camera_and_can_start_again(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        events: list[dict[str, object]] = []
        controller = Controller(
            ProfileStore(Path(directory.name) / "profiles.db"), events.append
        )
        self.addCleanup(controller.stop)
        cameras = [FakeCamera(), FakeCamera()]

        def wait_for(state: str) -> None:
            deadline = time.monotonic() + 5
            while controller.status()["state"] != state:
                self.assertLess(time.monotonic(), deadline, controller.status())
                time.sleep(0.005)

        with patch("webcam_mods.capture.create_camera", side_effect=cameras):
            controller.start(Profile(), "preview")
            wait_for("running")
            self.assertTrue(cameras[0].open)
            effect = controller.effect
            assert effect is not None
            with patch(
                "webcam_mods.entry.BackgroundEffect",
                side_effect=RuntimeError("no model"),
            ):
                controller.update(Profile(effect="blur"))
                wait_for("error")
            self.assertFalse(cameras[0].open)
            self.assertRegex(
                str(controller.status()["error"]), "room does not show.*no model"
            )
            self.assertNotIn("restart_required", controller.status())
            self.assertIsNone(controller.effect)
            self.assertIsNone(controller.preview)
            with self.assertRaisesRegex(RuntimeError, "closed"):
                effect.update(Profile())
            self.assertFalse(
                {"warning", "undone"} & {event["event"] for event in events}
            )
            assert controller.thread is not None
            controller.thread.join(5)
            controller.start(Profile(), "preview")
            wait_for("running")
            self.assertTrue(cameras[1].open)
            controller.stop()
        self.assertFalse(cameras[1].open)


class ProfileEffectLiveTests(unittest.TestCase):
    frame = np.full((48, 64, 3), 10, np.uint8)

    def effect(self, profile: Profile, **kwargs: object) -> ProfileEffect:
        effect = ProfileEffect(
            profile, StartupSettings(out_width=64, out_height=48), **kwargs  # type: ignore[arg-type]
        )
        self.addCleanup(effect.close)
        return effect

    def test_background_mode_changes_reuse_segmentation(self) -> None:
        image = np.full((4, 6, 3), 42, np.uint8)
        with (
            patch("webcam_mods.entry.BackgroundEffect") as background,
            patch("webcam_mods.effects.cv2.imread", return_value=image) as read,
        ):
            background.return_value.side_effect = lambda frame: frame
            effect = self.effect(Profile(effect="blur"))
            effect(self.frame)
            effect.update(Profile(effect="color", color=80))
            effect(self.frame)
            effect.update(Profile(effect="image", image_path="bg.jpg"))
            read.assert_called_once_with("bg.jpg")
            effect(self.frame)
            background.assert_called_once()
            configure = background.return_value.configure
            self.assertEqual(
                [call.args[:2] for call in configure.call_args_list[:1]],
                [("color_bg", (80, 80, 80))],
            )
            self.assertEqual(configure.call_args_list[1].args[0], "swap_bg")
            self.assertIs(configure.call_args_list[1].args[1], image)
            effect.update(Profile(effect="image", image_path="bg.jpg", smoothing=True))
            effect(self.frame)
            self.assertEqual(background.call_count, 2)
            background.return_value.close.assert_called_once()
            effect.update(Profile())
            effect(self.frame)
            self.assertEqual(background.return_value.close.call_count, 2)
            read.assert_called_once()

    def test_tracking_toggles_without_restart(self) -> None:
        with patch("webcam_mods.effects.TrackingEffect") as tracking:
            tracking.return_value.side_effect = lambda frame, region: frame[:24, :32]
            effect = self.effect(Profile())
            self.assertEqual(effect(self.frame).shape, (48, 64, 3))
            effect.update(Profile(track=True))
            self.assertEqual(effect(self.frame).shape, (24, 32, 3))
            tracking.assert_called_once()
            effect.update(Profile(brightness=5))
            result = effect(self.frame)
            self.assertEqual(result.shape, (48, 64, 3))
            self.assertTrue(np.all(result == 15))
            tracking.return_value.close.assert_called_once()

    def test_failed_update_warns_and_keeps_processing(self) -> None:
        warnings: list[str] = []
        with patch(
            "webcam_mods.entry.BackgroundEffect", side_effect=RuntimeError("no model")
        ):
            effect = self.effect(Profile(brightness=5), on_warning=warnings.append)
            # spotlight leaves the room readable, so undoing it exposes nothing
            effect.update(Profile(effect="spotlight", brightness=5))
            result = effect(self.frame)
        self.assertTrue(np.all(result == 15))
        self.assertEqual(warnings, ["Could not apply settings: no model"])
        self.assertEqual(effect.profile, Profile(brightness=5))

    def test_failed_update_restores_every_setting(self) -> None:
        old, warnings = Profile(effect="color", color=80), []
        segmenter = Mock()
        segmenter.predict.side_effect = lambda frame: np.zeros(
            frame.shape[:2], np.float32
        )
        with patch(
            "webcam_mods.mods.person_segmentation.MediaPipeSegmenter",
            return_value=segmenter,
        ):
            effect = self.effect(old, on_warning=warnings.append)
            expected = effect(self.frame)
            assert expected is not None
            # the background changes before gesture reactions fail to start
            with patch(
                "webcam_mods.effects.Reactions", side_effect=RuntimeError("no hands")
            ):
                effect.update(Profile(effect="color", color=200, reactions=True))
                np.testing.assert_array_equal(effect(self.frame), expected)
            # a segmentation switch closes the old model before the new one fails;
            # the room must stay hidden
            with patch(
                "webcam_mods.mods.person_segmentation.VisionSegmenter",
                side_effect=RuntimeError("no vision"),
            ):
                effect.update(Profile(effect="color", color=80, segmentation="vision"))
                np.testing.assert_array_equal(effect(self.frame), expected)
        self.assertEqual(
            warnings,
            [
                "Could not apply settings: no hands",
                "Could not apply settings: no vision",
            ],
        )
        self.assertEqual(effect.profile, old)

    def test_model_that_cannot_load_undoes_the_update(self) -> None:
        for name, target in (
            ("reactions", "webcam_mods.mods.gestures.model_path"),
            ("eye_contact", "webcam_mods.mods.face_landmarks.model_path"),
            ("track", "webcam_mods.mods.mp_face.FaceDetector.predict"),
        ):
            value = {"eye_contact": 50}.get(name, True)
            with (
                self.subTest(name=name),
                patch(target, side_effect=RuntimeError("offline")),
            ):
                warnings: list[str] = []
                effect = self.effect(Profile(brightness=5), on_warning=warnings.append)
                effect(self.frame)
                effect.update(Profile(brightness=30, **{name: value}))
                self.assertTrue(np.all(effect(self.frame) == 15))
                self.assertEqual(warnings, ["Could not apply settings: offline"])
                # later edits still apply
                effect.update(Profile(brightness=7))
                self.assertTrue(np.all(effect(self.frame) == 17))
                # settings the session started with still fail loudly
                with self.assertRaisesRegex(RuntimeError, "offline"):
                    self.effect(Profile(**{name: value}))(self.frame)

    def test_failing_to_hide_the_room_ends_the_session(self) -> None:
        predict = "webcam_mods.mods.person_segmentation.MediaPipeSegmenter.predict"
        for looping in (False, True):
            with (
                self.subTest(looping=looping),
                patch(predict, side_effect=RuntimeError("offline")),
            ):
                effect = self.effect(Profile())
                effect.record("record")
                effect(self.frame)
                if looping:
                    effect.record("replay")
                effect.update(Profile(effect="blur"))
                if looping:
                    effect(self.frame)
                    effect.update(Profile(effect="blur", brightness=5))
                    effect(self.frame)
                    effect.record("stop")
                with self.assertRaisesRegex(RuntimeError, "offline"):
                    effect(self.frame)

    def test_background_that_fails_to_load_ends_the_session(self) -> None:
        for looping in (False, True):
            with self.subTest(looping=looping):
                warnings: list[str] = []
                effect = self.effect(Profile(), on_warning=warnings.append)
                effect.record("record")
                effect(self.frame)
                if looping:
                    effect.record("replay")
                effect.update(Profile(effect="blur"))
                with (
                    patch(
                        "webcam_mods.entry.BackgroundEffect",
                        side_effect=RuntimeError("no model"),
                    ),
                    self.assertRaisesRegex(
                        RuntimeError, "room does not show.*no model"
                    ),
                ):
                    effect(self.frame)
                self.assertEqual(warnings, [])

    def test_spotlight_and_unblurred_rooms_do_not_count_as_hidden(self) -> None:
        # both leave the room readable, so going back to them would show it
        segmenter = Mock()
        segmenter.predict.side_effect = lambda frame: np.zeros(
            frame.shape[:2], np.float32
        )
        for old in (Profile(effect="spotlight"), Profile(effect="blur", blur_kernel=1)):
            with (
                self.subTest(effect=old.effect),
                patch(
                    "webcam_mods.mods.person_segmentation.MediaPipeSegmenter",
                    return_value=segmenter,
                ),
                patch(
                    "webcam_mods.mods.mp_face.FaceDetector.predict",
                    side_effect=RuntimeError("offline"),
                ),
            ):
                effect = self.effect(old)
                effect(self.frame)
                effect.update(Profile(effect="color", color=80, track=True))
                with self.assertRaisesRegex(RuntimeError, "offline"):
                    effect(self.frame)

    def test_edits_during_a_loop_are_undone_to_settings_that_worked(self) -> None:
        warnings: list[str] = []
        undone: list[tuple[Profile, Profile]] = []
        effect = self.effect(
            Profile(),
            on_warning=warnings.append,
            on_undone=lambda *profiles: undone.append(profiles),
        )
        effect.record("record")
        effect(self.frame)
        effect.record("replay")
        with patch(
            "webcam_mods.mods.gestures.model_path", side_effect=RuntimeError("offline")
        ):
            for profile in (
                Profile(reactions=True),
                Profile(reactions=True, brightness=5),
            ):
                effect.update(profile)
                effect(self.frame)
            effect.record("stop")
            np.testing.assert_array_equal(effect(self.frame), self.frame)
        self.assertEqual(effect.profile, Profile())
        self.assertEqual(warnings, ["Could not apply settings: offline"])
        self.assertEqual(undone, [(profile, Profile())])

    def test_edits_waiting_behind_a_refused_one_still_apply(self) -> None:
        warnings: list[str] = []
        effect = self.effect(Profile(), on_warning=warnings.append)
        effect(self.frame)

        def stalled(*_: object) -> str:
            # the user moves on while the download hangs; the app still sends all
            effect.update(Profile(reactions=True, brightness=5))
            raise RuntimeError("offline")

        with patch("webcam_mods.mods.gestures.model_path", side_effect=stalled):
            effect.update(Profile(reactions=True))
            effect(self.frame)
            self.assertTrue(np.all(effect(self.frame) == 15))
        self.assertEqual(effect.profile, Profile(brightness=5))
        self.assertEqual(warnings, ["Could not apply settings: offline"])

    def test_waiting_edit_that_hides_the_room_is_not_dropped(self) -> None:
        warnings: list[str] = []
        effect = self.effect(Profile(), on_warning=warnings.append)
        effect(self.frame)

        def stalled(*_: object) -> None:
            # a kernel of 1 blurs nothing; the user raises it while the model loads
            effect.update(Profile(effect="blur", blur_kernel=31))
            raise RuntimeError("offline")

        with patch(
            "webcam_mods.mods.person_segmentation.MediaPipeSegmenter.predict",
            side_effect=stalled,
        ):
            effect.update(Profile(effect="blur", blur_kernel=1))
            with self.assertRaisesRegex(RuntimeError, "room does not show.*offline"):
                effect(self.frame)
        self.assertEqual(warnings, [])

    def test_failed_restore_reports_the_first_error(self) -> None:
        effect = self.effect(Profile())
        effect(self.frame)
        effect.update(Profile(brightness=5))
        with patch.object(
            effect, "_apply", side_effect=[RuntimeError("no hands"), ValueError("gone")]
        ):
            with self.assertRaisesRegex(RuntimeError, "no hands"):
                effect(self.frame)

    def test_established_settings_still_fail_loudly(self) -> None:
        effect = self.effect(Profile())
        effect.update(Profile(brightness=5))
        effect(self.frame)
        with patch.object(effect, "color", side_effect=RuntimeError("broken")):
            with self.assertRaisesRegex(RuntimeError, "broken"):
                effect(self.frame)

    def test_unreadable_background_ends_the_session_when_the_room_shows(self) -> None:
        bad = Profile(effect="image", image_path="/missing/bg.jpg")
        for looping in (False, True):
            for old in (
                Profile(),
                Profile(effect="spotlight"),
                Profile(effect="blur", blur_kernel=1),
            ):
                with (
                    self.subTest(looping=looping, effect=old.effect),
                    patch("webcam_mods.entry.BackgroundEffect") as background,
                ):
                    background.return_value.side_effect = lambda frame: frame
                    background.return_value.mask = None
                    warnings: list[str] = []
                    effect = self.effect(old, on_warning=warnings.append)
                    effect.record("record")
                    effect(self.frame)
                    if looping:
                        effect.record("replay")
                    # a bad logo in the same edit must not get the edit refused
                    effect.update(replace(bad, logo_path="/missing/logo.png"))
                    with self.assertRaisesRegex(
                        RuntimeError, "room does not show.*could not be read"
                    ):
                        effect(self.frame)
                    self.assertEqual(warnings, [])

    def test_unreadable_background_keeps_one_that_hides_the_room(self) -> None:
        bad = Profile(effect="image", image_path="/missing/bg.jpg")
        warnings: list[str] = []
        with patch("webcam_mods.entry.BackgroundEffect") as background:
            background.return_value.side_effect = lambda frame: frame // 2
            background.return_value.mask = None
            effect = self.effect(Profile(effect="blur"), on_warning=warnings.append)
            effect(self.frame)
            with self.assertRaisesRegex(ValueError, "could not be read"):
                effect.update(bad)
            self.assertTrue(np.all(effect(self.frame) == 5))
            # a waiting edit that shows the room gives way to the background in use
            effect.update(Profile())
            effect.update(bad)
            self.assertTrue(np.all(effect(self.frame) == 5))
            self.assertEqual(effect.profile, Profile(effect="blur"))
            self.assertEqual(len(warnings), 1)
            self.assertIn("could not be read", warnings[0])
            # a waiting background is kept over a file that cannot be read
            effect.update(Profile())
            effect(self.frame)
            effect.update(Profile(effect="color"))
            with self.assertRaisesRegex(ValueError, "could not be read"):
                effect.update(bad)
            self.assertTrue(np.all(effect(self.frame) == 5))
            self.assertEqual(effect.profile, Profile(effect="color"))

    def test_unreadable_background_while_the_room_is_coming_back(self) -> None:
        with patch("webcam_mods.entry.BackgroundEffect") as background:
            background.return_value.side_effect = lambda frame: frame
            background.return_value.mask = None
            effect = self.effect(Profile(effect="blur"))
            effect(self.frame)
            # the file is chosen on another thread while the blur is being removed
            background.return_value.close.side_effect = lambda: effect.update(
                Profile(effect="image", image_path="/missing/bg.jpg")
            )
            effect.update(Profile())
            effect(self.frame)
            with self.assertRaisesRegex(RuntimeError, "room does not show"):
                effect(self.frame)

            # a good background chosen meanwhile is kept instead
            def choose_color_then_bad_file() -> None:
                background.return_value.close.side_effect = None
                effect.update(Profile(effect="color"))
                with self.assertRaisesRegex(ValueError, "could not be read"):
                    effect.update(Profile(effect="image", image_path="/missing/bg.jpg"))

            background.return_value.close.side_effect = None
            effect = self.effect(Profile(effect="blur"))
            effect(self.frame)
            background.return_value.close.side_effect = choose_color_then_bad_file
            effect.update(Profile())
            effect(self.frame)
            effect(self.frame)
            self.assertEqual(effect.profile, Profile(effect="color"))

    def test_background_file_that_becomes_unreadable(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        image, video = Path(directory.name, "bg.png"), Path(directory.name, "bg.avi")
        cv2.imwrite(str(image), np.full((48, 64, 3), 99, np.uint8))
        writer = cv2.VideoWriter(
            str(video), cv2.VideoWriter.fourcc(*"MJPG"), 10, (64, 48)
        )
        for _ in range(3):
            writer.write(np.full((48, 64, 3), 99, np.uint8))
        writer.release()
        segmenter = Mock()
        segmenter.predict.side_effect = lambda frame: np.zeros(
            frame.shape[:2], np.float32
        )
        with patch(
            "webcam_mods.mods.person_segmentation.MediaPipeSegmenter",
            return_value=segmenter,
        ):
            for path in (image, video):
                with self.subTest(path=path.name):
                    chosen = Profile(effect="image", image_path=str(path))
                    effect = self.effect(chosen)
                    before = effect(self.frame)
                    assert before is not None
                    self.assertGreater(before.min(), 80)
                    path.unlink()
                    # the background in use stays, also through later edits
                    effect.update(replace(chosen, brightness=1))
                    self.assertGreater(effect(self.frame).min(), 80)
                    with self.assertRaisesRegex(ValueError, "could not be read"):
                        effect.update(replace(chosen, image_path="/missing/bg.jpg"))
                    self.assertGreater(effect(self.frame).min(), 80)

        # gone between choosing it and the next frame
        effect = self.effect(Profile())
        effect(self.frame)
        with patch("webcam_mods.effects._read_background", return_value=None):
            effect.update(Profile(effect="image", image_path=str(video)))
        with self.assertRaisesRegex(RuntimeError, "room does not show"):
            effect(self.frame)

    def test_unreadable_look_or_logo_does_not_leave_the_room_visible(self) -> None:
        files = (
            {"logo_path": "/missing/logo.png"},
            {"look": "custom", "look_path": "/missing/look.cube"},
        )
        bubble = Profile(source="screen", screen_region=(0, 0, 64, 48), presenter=True)
        for file in files:
            for old, new in (
                (Profile(), Profile(effect="blur")),
                (Profile(effect="spotlight"), Profile(effect="color")),
                (bubble, replace(bubble, presenter_style="cutout")),
            ):
                with (
                    self.subTest(file=file, effect=new.effect, source=new.source),
                    patch("webcam_mods.entry.BackgroundEffect") as background,
                    patch("webcam_mods.mods.person_segmentation.PersonEffects"),
                ):
                    background.return_value.side_effect = lambda frame: frame
                    background.return_value.mask = None
                    undone = Mock()
                    effect = self.effect(old, on_undone=undone)
                    effect(self.frame)
                    effect.update(replace(new, **file))
                    with self.assertRaisesRegex(
                        RuntimeError, "room does not show.*(look|logo)"
                    ):
                        effect(self.frame)
                    undone.assert_not_called()

    def test_missing_look_file_at_strength_zero_does_not_block_edits(self) -> None:
        off = Profile(look="custom", look_path="/missing/look.cube", look_strength=0)
        undone = Mock()
        effect = self.effect(off, on_undone=undone)
        effect(self.frame)
        effect.update(replace(off, brightness=5))
        self.assertTrue(np.all(effect(self.frame) == 15))
        undone.assert_not_called()
        with self.assertRaisesRegex(ValueError, "look file"):
            effect.update(replace(off, look_strength=50))
        self.assertTrue(np.all(effect(self.frame) == 15))

    def test_refused_file_is_reported_as_undone(self) -> None:
        color = Profile(effect="color")
        with patch("webcam_mods.entry.BackgroundEffect") as background:
            background.return_value.side_effect = lambda frame: frame
            background.return_value.mask = None
            for old, file in (
                (Profile(), {"logo_path": "/missing/logo.png"}),
                (color, {"logo_path": "/missing/logo.png"}),
                (color, {"look": "custom", "look_path": "/missing/look.cube"}),
                (color, {"effect": "image", "image_path": "/missing/bg.jpg"}),
            ):
                with self.subTest(effect=old.effect, file=file):
                    undone = Mock()
                    effect = self.effect(old, on_undone=undone)
                    effect(self.frame)
                    # an accepted edit still waiting is what the refusal goes back to
                    waiting = replace(old, brightness=5)
                    effect.update(waiting)
                    refused = replace(waiting, **file)
                    with self.assertRaises(ValueError):
                        effect.update(refused)
                    undone.assert_called_once_with(refused, waiting)
                    effect(self.frame)
                    self.assertEqual(effect.profile, waiting)

    def test_shared_screens_ignore_the_background_file(self) -> None:
        screen = Profile(
            source="screen",
            screen_region=(0, 0, 64, 48),
            effect="image",
            image_path="/missing/bg.jpg",
        )
        effect = self.effect(screen)
        effect(self.frame)
        effect.update(replace(screen, brightness=5))
        self.assertTrue(np.all(effect(self.frame) == 15))

    def test_latest_update_wins_and_closed_effect_rejects_updates(self) -> None:
        effect = self.effect(Profile())
        effect.update(Profile(brightness=1))
        effect.update(Profile(brightness=2))
        self.assertTrue(np.all(effect(self.frame) == 12))
        effect.close()
        with self.assertRaisesRegex(RuntimeError, "closed"):
            effect.update(Profile())


if __name__ == "__main__":
    unittest.main()
