"""Doctor checks and install-aware virtual camera errors without real devices."""

import importlib.util
from pathlib import Path
import sys
import tempfile
import types
from typing import Any
import unittest
from unittest.mock import MagicMock, Mock, patch

from typer.testing import CliRunner

from cli_fixtures import HeadlessCliTestCase

from webcam_mods import doctor, entry
from webcam_mods.doctor import Check, SetupError
from webcam_mods.output.pyvirtcam import PyVirtualCam
from webcam_mods.settings import StartupSettings
from webcam_mods.utils.config import Config


def _load_v4l2_output() -> types.ModuleType:
    monitor_module = types.ModuleType("webcam_mods.utils.file_monitor")
    monitor_module.MonitorFile = MagicMock()  # type: ignore[attr-defined]
    with patch.dict(
        sys.modules,
        {
            "webcam_mods.utils.file_monitor": monitor_module,
            "v4l2": types.ModuleType("v4l2"),
        },
    ):
        source = (
            Path(__file__).resolve().parents[1]
            / "src/webcam_mods/output/v4l2loopback.py"
        )
        spec = importlib.util.spec_from_file_location("_v4l2_doctor_test", source)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


def _fails(checks: list[Check]) -> list[Check]:
    return [check for check in checks if check.status == "fail"]


class InstallMethodTest(unittest.TestCase):
    def test_brew_prefix_is_detected_and_fixes_avoid_dev_tools(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            prefix = Path(root) / "Cellar/webcam-mods/0.4.0/libexec"
            prefix.mkdir(parents=True)
            with patch.object(doctor.sys, "prefix", str(prefix)):
                self.assertEqual(doctor.install_method(), "brew")
                for extra in ("macos", "linux"):
                    fix = doctor.extra_fix(extra)  # type: ignore[arg-type]
                    self.assertIn("brew reinstall", fix)
                    self.assertNotIn("uv sync", fix)
                    self.assertNotIn("just", fix)

    def test_source_checkout_suggests_uv_sync(self) -> None:
        self.assertEqual(doctor.install_method(), "checkout")
        self.assertIn("uv sync --extra linux", doctor.extra_fix("linux"))


class DoctorChecksTest(unittest.TestCase):
    settings = StartupSettings(video_out="/dev/video10")

    def setUp(self) -> None:
        self.enterContext(
            patch.object(
                doctor, "_models_check", return_value=Check("models", "ok", "")
            )
        )

    def test_missing_obs_extension_fails_with_one_fix(self) -> None:
        with (
            patch.object(
                doctor, "_macos_camera_check", return_value=Check("camera", "ok", "")
            ),
            patch.object(doctor, "obs_extension_state", return_value="missing"),
            patch.object(doctor.importlib.util, "find_spec", return_value=Mock()),
        ):
            failed = _fails(doctor.run_checks(self.settings, "darwin"))
        self.assertEqual([check.name for check in failed], ["virtual camera"])
        self.assertIn("Start Virtual Camera", failed[0].fix)

    def test_disabled_obs_extension_points_at_system_settings(self) -> None:
        with patch.object(doctor, "obs_extension_state", return_value="disabled"):
            check = doctor._macos_virtual_camera_check()
        self.assertEqual(check.status, "fail")
        self.assertIn("Camera Extensions", check.fix)

    def test_obs_extension_state_reads_extension_listing(self) -> None:
        line = (
            "*\t*\tTEAM\tcom.obsproject.obs-studio.mac-camera-extension (32)\t"
            "OBS Virtual Camera\t[activated {}]"
        )
        for listing, expected in (
            (line.format("enabled"), "enabled"),
            (line.format("waiting for user"), "disabled"),
            ("enabled\tactive\tteamID", "missing"),
        ):
            with patch.object(
                doctor.subprocess, "run", return_value=Mock(stdout=listing)
            ):
                self.assertEqual(doctor.obs_extension_state(), expected)
        with patch.object(doctor.subprocess, "run", side_effect=OSError):
            self.assertEqual(doctor.obs_extension_state(), "unknown")

    def test_missing_loopback_device_fails_with_one_fix(self) -> None:
        with (
            patch.object(doctor.importlib.util, "find_spec", return_value=Mock()),
            patch.object(doctor, "loopback_loaded", return_value=True),
            patch.object(doctor.os.path, "exists", return_value=False),
            patch.object(
                doctor,
                "_linux_camera_check",
                return_value=Check("camera", "ok", ""),
            ),
        ):
            failed = _fails(doctor.run_checks(self.settings, "linux"))
        self.assertEqual([check.name for check in failed], ["virtual camera"])
        self.assertIn("/dev/video10 does not exist", failed[0].detail)
        self.assertIn("--output-device", failed[0].fix)

    def test_unloaded_loopback_module_suggests_modprobe(self) -> None:
        with patch.object(doctor, "loopback_loaded", return_value=False):
            check = doctor._linux_virtual_camera_check("/dev/video7")
        self.assertEqual(check.status, "fail")
        self.assertIn("sudo modprobe v4l2loopback", check.fix)
        self.assertIn("video_nr=7", check.fix)

    def test_missing_linux_bindings_fail_with_install_fix(self) -> None:
        def find_spec(name: str) -> object | None:
            return None if name == "v4l2" else Mock()

        with (
            patch.object(doctor.importlib.util, "find_spec", side_effect=find_spec),
            patch.object(doctor, "loopback_loaded", return_value=True),
            patch.object(doctor.os.path, "exists", return_value=True),
            patch.object(doctor.os, "access", return_value=True),
            patch.object(
                doctor,
                "_linux_camera_check",
                return_value=Check("camera", "ok", ""),
            ),
        ):
            failed = _fails(doctor.run_checks(self.settings, "linux"))
        self.assertEqual([check.name for check in failed], ["platform extras"])
        self.assertEqual(failed[0].fix, doctor.extra_fix("linux"))

    def test_format_prints_one_fix_line_per_failure(self) -> None:
        lines = doctor.format_checks(
            [
                Check("camera", "ok", "FaceTime"),
                Check("virtual camera", "fail", "missing", "do this"),
            ]
        )
        self.assertEqual(
            lines,
            [
                "ok    camera: FaceTime",
                "fail  virtual camera: missing",
                "      fix: do this",
            ],
        )


class VirtualCameraErrorsTest(unittest.TestCase):
    def test_obs_open_failure_raises_fix_without_backend_text(self) -> None:
        output = PyVirtualCam(width=32, height=24, fps=30)
        with (
            patch(
                "webcam_mods.output.pyvirtcam.pyvirtualcam.Camera",
                side_effect=RuntimeError("'obs' backend: not installed"),
            ),
            patch.object(doctor, "obs_extension_state", return_value="missing"),
        ):
            with self.assertRaises(SetupError) as raised:
                output.setup()
        self.assertIn("OBS Virtual Camera not installed", str(raised.exception))
        self.assertIn(doctor.obs_fix(), str(raised.exception))
        self.assertFalse(output.is_setup())

    def test_missing_loopback_device_raises_fix(self) -> None:
        module = _load_v4l2_output()
        output = module.V4l2Cam(width=32, height=24, fps=30, device="/dev/video10")
        with (
            patch.object(module.os.path, "exists", return_value=False),
            patch.object(doctor, "loopback_loaded", return_value=False),
        ):
            with self.assertRaisesRegex(SetupError, "sudo modprobe v4l2loopback"):
                output.setup()

    def test_unwritable_loopback_device_raises_fix(self) -> None:
        module = _load_v4l2_output()
        output = module.V4l2Cam(width=32, height=24, fps=30, device="/dev/video10")
        with (
            patch.object(module.os.path, "exists", return_value=True),
            patch("builtins.open", side_effect=PermissionError),
        ):
            with self.assertRaisesRegex(SetupError, "usermod -aG video"):
                output.setup()


class CameraErrorsTest(unittest.TestCase):
    def test_unopenable_camera_names_device_and_fix(self) -> None:
        from webcam_mods.input.video_dev import Webcam

        camera = Webcam(settings=StartupSettings(video_in=2))
        with (
            patch("webcam_mods.input.video_dev.open_video_capture", return_value=None),
            patch.object(camera._stop, "wait", return_value=False),
        ):
            with self.assertRaises(doctor.CameraOpenError) as raised:
                camera.setup()
        self.assertIsInstance(raised.exception, FileNotFoundError)
        self.assertIn("device #2", str(raised.exception))
        self.assertIn("--input-device", str(raised.exception))

    def test_camera_access_error_stays_a_permission_error(self) -> None:
        error = doctor.CameraAccessError("camera: denied; fix: allow")
        self.assertIsInstance(error, PermissionError)
        self.assertIsInstance(error, SetupError)


class OutputHintTest(unittest.TestCase):
    def test_virtual_camera_hint_names_the_camera_to_pick(self) -> None:
        hint = doctor.output_hint("virtual-cam", "OBS Virtual Camera")
        self.assertIn('"OBS Virtual Camera"', hint)
        self.assertIn("Pick that camera in your call app", hint)

    def test_loopback_hint_uses_the_label_apps_list(self) -> None:
        with patch.object(doctor.Path, "read_text", return_value="v4l2-cam\n"):
            self.assertEqual(doctor.loopback_label("/dev/video10"), "v4l2-cam")
        with patch.object(doctor.Path, "read_text", side_effect=FileNotFoundError):
            self.assertEqual(doctor.loopback_label("/dev/video10"), "/dev/video10")

    def test_preview_hint_does_not_mention_call_apps(self) -> None:
        self.assertNotIn("call app", doctor.output_hint("preview", "/dev/video10"))


class DoctorCliTest(HeadlessCliTestCase):
    def test_run_says_once_which_camera_to_pick(self) -> None:
        def opened(*args: object, **kwargs: Any) -> None:
            for fps in (30, 24):
                kwargs["on_output_ready"](
                    {"width": 32, "height": 24, "fps": fps, "device": "Test output"}
                )

        with (
            patch.object(entry, "live_loop", side_effect=opened),
            patch("webcam_mods.session.Config", return_value=Config(path=None)),
        ):
            result = CliRunner().invoke(entry.app, ["--no-controls", "test-loop"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertEqual(result.output.count('Sending to "Test output"'), 1)

    def test_doctor_exits_nonzero_on_failure(self) -> None:
        checks = [
            Check("camera", "ok", "Test camera"),
            Check("virtual camera", "fail", "OBS missing", "install OBS"),
        ]
        with patch.object(doctor, "run_checks", return_value=checks):
            result = CliRunner().invoke(entry.app, ["doctor"])
        self.assertEqual(result.exit_code, 1, result.output)
        self.assertIn("fail  virtual camera: OBS missing", result.output)
        self.assertEqual(result.output.count("fix:"), 1)

    def test_doctor_exits_zero_when_all_pass(self) -> None:
        with patch.object(
            doctor, "run_checks", return_value=[Check("camera", "ok", "Test camera")]
        ):
            result = CliRunner().invoke(entry.app, ["doctor"])
        self.assertEqual(result.exit_code, 0, result.output)

    def test_bg_blur_without_virtual_camera_prints_fix_not_traceback(self) -> None:
        def unavailable(*args: object, **kwargs: object) -> None:
            raise doctor.setup_error(
                Check("virtual camera", "fail", "OBS missing", "install OBS")
            )

        with (
            patch("webcam_mods.mods.person_segmentation.PersonEffects") as effects,
            patch.object(entry, "live_loop", side_effect=unavailable),
            patch("webcam_mods.session.Config", return_value=Config(path=None)),
        ):
            result = CliRunner().invoke(entry.app, ["--no-controls", "bg-blur"])
        self.assertEqual(result.exit_code, 1, result.output)
        self.assertIsInstance(result.exception, SystemExit)
        self.assertIn("virtual camera: OBS missing; fix: install OBS", result.output)
        self.assertIn("webcam_mods doctor", result.output)
        self.assertNotIn("Traceback", result.output)
        effects.return_value.close.assert_called_once()

    def test_denied_camera_prints_fix_not_traceback(self) -> None:
        denied = doctor.CameraAccessError(
            doctor.message(
                Check("camera", "fail", "denied", doctor.camera_access_fix())
            )
        )
        with (
            patch.object(entry, "live_loop", side_effect=denied),
            patch("webcam_mods.session.Config", return_value=Config(path=None)),
        ):
            result = CliRunner().invoke(entry.app, ["--no-controls", "test-loop"])
        self.assertEqual(result.exit_code, 1, result.output)
        self.assertIn("Privacy & Security > Camera", result.output)
        self.assertNotIn("Traceback", result.output)

    def test_real_loop_reports_obs_fix_when_virtual_camera_fails(self) -> None:
        import numpy as np

        capture = Mock()
        capture.grab.return_value = np.full((24, 32, 4), 45, np.uint8)
        with (
            patch("webcam_mods.input.screen.mss", return_value=capture),
            patch("webcam_mods.loopback.platform.system", return_value="Darwin"),
            patch(
                "webcam_mods.output.pyvirtcam.pyvirtualcam.Camera",
                side_effect=RuntimeError("'obs' backend: not installed"),
            ),
            patch.object(doctor, "obs_extension_state", return_value="missing"),
            patch(
                "webcam_mods.session.Config",
                return_value=Config(path=None, width=32, height=24),
            ),
        ):
            result = CliRunner().invoke(
                entry.app,
                ["--no-controls", "share-screen", "--width", "32", "--height", "24"],
            )
        self.assertEqual(result.exit_code, 1, result.output)
        self.assertIn("OBS Virtual Camera not installed; fix:", result.output)
        self.assertNotIn("Traceback", result.output)


if __name__ == "__main__":
    unittest.main()
