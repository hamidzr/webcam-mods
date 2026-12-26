"""Setup checks and install-aware fix text for first-run failures."""

from dataclasses import dataclass
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Literal

from webcam_mods.settings import StartupSettings

InstallMethod = Literal["brew", "checkout", "uv-tool"]
Status = Literal["ok", "note", "fail"]

OBS_EXTENSION_ID = "com.obsproject.obs-studio.mac-camera-extension"
LINUX_MODULES = ("v4l2", "inotify_simple")


class SetupError(RuntimeError):
    """A missing install piece; the message is the user-facing fix."""


class CameraAccessError(PermissionError, SetupError):
    """Camera permission denied or never answered."""


class CameraOpenError(FileNotFoundError, SetupError):
    """The selected camera could not be opened."""


@dataclass(frozen=True)
class Check:
    name: str
    status: Status
    detail: str
    fix: str = ""


def install_method() -> InstallMethod:
    """Classify how this interpreter got webcam_mods, for fix text."""
    if "Cellar" in Path(sys.prefix).resolve().parts:
        return "brew"
    # src layout: src/webcam_mods/doctor.py sits two levels below pyproject.toml
    if (Path(__file__).resolve().parents[2] / "pyproject.toml").is_file():
        return "checkout"
    return "uv-tool"


def extra_fix(extra: Literal["macos", "linux"]) -> str:
    method = install_method()
    if method == "brew":
        return "reinstall: brew reinstall latentbyte/tap/webcam-mods"
    if method == "checkout":
        return f"from the checkout run: uv sync --extra {extra}"
    return "reinstall from the webcam-mods checkout: just install"


def camera_access_fix() -> str:
    return (
        "allow it in System Settings > Privacy & Security > Camera, then "
        "restart the terminal or app"
    )


def camera_open_fix() -> str:
    return (
        "close other apps using the camera, or pick another with --input-device "
        "(webcam_mods list-cameras on macOS)"
    )


def message(check: Check) -> str:
    return f"{check.name}: {check.detail}; fix: {check.fix}"


def obs_fix() -> str:
    return (
        "install OBS 30+ (brew install --cask obs), open it, click Start Virtual "
        "Camera once to enable its camera extension, then quit OBS; "
        "or use --output preview"
    )


def obs_disabled_fix() -> str:
    return (
        "enable OBS Virtual Camera in System Settings > General > "
        "Login Items & Extensions > Camera Extensions "
        "(macOS 13 and 14: Privacy & Security > Security)"
    )


def loopback_fix(device: str) -> str:
    match = re.fullmatch(r"/dev/video(\d+)", device)
    video_nr = match.group(1) if match else "10"
    return (
        "load v4l2loopback (install v4l2loopback-dkms first if needed): "
        f"sudo modprobe v4l2loopback devices=1 exclusive_caps=1 video_nr={video_nr} "
        'card_label="v4l2-cam"'
    )


def loopback_device_fix(device: str) -> str:
    return (
        f"no device at {device}: set VIDEO_OUT or --output-device to the "
        f"v4l2loopback device, or {loopback_fix(device)}"
    )


def loopback_access_fix(device: str) -> str:
    return (
        f"no write access to {device}: sudo usermod -aG video $USER, "
        "then log out and back in"
    )


def loopback_loaded() -> bool:
    return Path("/sys/module/v4l2loopback").exists()


def obs_extension_state() -> Literal["enabled", "disabled", "missing", "unknown"]:
    """Read the OBS camera extension state without opening the virtual camera."""
    try:
        listing = subprocess.run(
            ["systemextensionsctl", "list"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        ).stdout
    except OSError, subprocess.TimeoutExpired:
        return "unknown"
    lines = [line for line in listing.splitlines() if OBS_EXTENSION_ID in line]
    if not lines:
        return "missing"
    return (
        "enabled"
        if any("[activated enabled]" in line for line in lines)
        else "disabled"
    )


def _install_check() -> Check:
    from importlib.metadata import PackageNotFoundError, version

    try:
        installed = version("webcam-mods")
    except PackageNotFoundError:
        installed = "unknown version"
    label = {"brew": "Homebrew", "checkout": "source checkout", "uv-tool": "uv tool"}
    return Check("install", "ok", f"{label[install_method()]}, {installed}")


def _extras_check(platform: str) -> Check | None:
    if platform == "darwin":
        from webcam_mods.capture import NATIVE_MODULES

        modules: tuple[str, ...] = NATIVE_MODULES
        extra: Literal["macos", "linux"] = "macos"
    elif platform.startswith("linux"):
        modules, extra = LINUX_MODULES, "linux"
    else:
        return None
    missing = [name for name in modules if importlib.util.find_spec(name) is None]
    if missing:
        return Check(
            "platform extras",
            "fail",
            f"missing {', '.join(missing)}",
            extra_fix(extra),
        )
    return Check("platform extras", "ok", f"{extra} bindings present")


def _macos_camera_check() -> Check:
    try:
        import AVFoundation as av

        from webcam_mods.macos.capture import camera_inventory
    except ImportError:
        return Check("camera", "fail", "camera bindings missing", extra_fix("macos"))
    status = av.AVCaptureDevice.authorizationStatusForMediaType_(av.AVMediaTypeVideo)
    if status in (
        av.AVAuthorizationStatusDenied,
        av.AVAuthorizationStatusRestricted,
    ):
        return Check(
            "camera",
            "fail",
            "camera access denied for this terminal or app",
            camera_access_fix(),
        )
    cameras = [
        camera for camera in camera_inventory("auto") if camera.excluded_reason is None
    ]
    if not cameras:
        return Check(
            "camera",
            "fail",
            "no usable camera found",
            "connect a camera, or open the laptop lid",
        )
    names = ", ".join(camera.name for camera in cameras)
    if status == av.AVAuthorizationStatusNotDetermined:
        return Check("camera", "note", f"{names}; access is requested on first start")
    return Check("camera", "ok", names)


def _linux_camera_check(output_device: str) -> Check:
    devices = sorted(
        str(path) for path in Path("/dev").glob("video*") if str(path) != output_device
    )
    if not devices:
        return Check(
            "camera", "fail", "no /dev/video* input device", "connect a camera"
        )
    return Check("camera", "ok", ", ".join(devices))


def _macos_virtual_camera_check() -> Check:
    state = obs_extension_state()
    if state == "enabled":
        return Check("virtual camera", "ok", "OBS Virtual Camera extension enabled")
    if state == "disabled":
        return Check(
            "virtual camera",
            "fail",
            "OBS Virtual Camera extension is not enabled",
            obs_disabled_fix(),
        )
    if state == "missing":
        return Check(
            "virtual camera",
            "fail",
            "OBS Virtual Camera extension not installed",
            obs_fix(),
        )
    return Check(
        "virtual camera",
        "note",
        "could not read camera extensions; start a command to test OBS output",
    )


def _linux_virtual_camera_check(device: str) -> Check:
    if not loopback_loaded():
        return Check(
            "virtual camera",
            "fail",
            "v4l2loopback kernel module not loaded",
            loopback_fix(device),
        )
    if not os.path.exists(device):
        return Check(
            "virtual camera",
            "fail",
            f"{device} does not exist",
            loopback_device_fix(device),
        )
    if not os.access(device, os.W_OK):
        return Check(
            "virtual camera",
            "fail",
            f"{device} not writable",
            loopback_access_fix(device),
        )
    return Check("virtual camera", "ok", f"v4l2loopback at {device}")


def _models_check() -> Check:
    from webcam_mods.models import cache_dir, cached_path, model_names

    names = model_names()
    missing = [name for name in names if cached_path(name) is None]
    directory = cache_dir()
    parent = next(
        (path for path in (directory, *directory.parents) if path.exists()), None
    )
    if missing and (parent is None or not os.access(parent, os.W_OK)):
        return Check(
            "models",
            "fail",
            f"cannot write model cache {directory}",
            "set XDG_CACHE_HOME to a writable directory",
        )
    if missing:
        return Check(
            "models",
            "note",
            f"{len(names) - len(missing)} of {len(names)} cached; the rest "
            "download on first use (needs network)",
        )
    return Check("models", "ok", f"all {len(names)} cached in {directory}")


def run_checks(settings: StartupSettings, platform: str = sys.platform) -> list[Check]:
    checks = [_install_check()]
    extras = _extras_check(platform)
    if extras is not None:
        checks.append(extras)
    if platform == "darwin":
        checks += [_macos_camera_check(), _macos_virtual_camera_check()]
    elif platform.startswith("linux"):
        checks += [
            _linux_camera_check(settings.video_out),
            _linux_virtual_camera_check(settings.video_out),
        ]
    checks.append(_models_check())
    return checks


def format_checks(checks: list[Check]) -> list[str]:
    lines = []
    for check in checks:
        lines.append(f"{check.status:<5} {check.name}: {check.detail}")
        if check.fix:
            lines.append(f"      fix: {check.fix}")
    return lines


def loopback_label(device: str) -> str:
    """Name receiving apps list for a loopback device, else its path."""
    try:
        label = Path("/sys/class/video4linux", Path(device).name, "name").read_text()
    except OSError:
        return device
    return label.strip() or device


def output_hint(backend: str, device: str) -> str:
    """Say where the picture goes and what to do next once output is open."""
    if backend != "virtual-cam":
        return (
            "Preview window open; color bars or static show until your picture "
            "is ready. Press Escape in the window to stop."
        )
    return (
        f'Sending to "{loopback_label(device)}". Pick that camera in your call app; '
        "restart the app if it is not listed. Color bars or static show until your "
        "picture is ready. Press Ctrl+C here to stop."
    )


def setup_error(check: Check) -> SetupError:
    return SetupError(message(check))


def obs_open_error(error: Exception) -> SetupError:
    """Explain a failed OBS Virtual Camera open from the extension state."""
    state = obs_extension_state()
    if state == "missing":
        check = Check(
            "virtual camera", "fail", "OBS Virtual Camera not installed", obs_fix()
        )
    elif state == "disabled":
        check = Check(
            "virtual camera",
            "fail",
            "OBS Virtual Camera extension is not enabled",
            obs_disabled_fix(),
        )
    else:
        reason = " ".join(str(error).split()) or type(error).__name__
        check = Check(
            "virtual camera",
            "fail",
            f"OBS Virtual Camera could not start ({reason})",
            "quit OBS if its own Virtual Camera is running and retry; "
            f"if this repeats, {obs_fix()}",
        )
    return setup_error(check)
