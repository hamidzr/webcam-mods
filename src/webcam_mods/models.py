"""Download the MediaPipe task models on first use."""

import hashlib
from http.client import HTTPException
import os
from pathlib import Path
import tempfile
import time
from urllib.request import urlopen

from webcam_mods.doctor import Check, SetupError, setup_error

# offline first runs would otherwise retry the download on every frame
RETRY_SECONDS = 30.0
_failures: dict[str, tuple[float, SetupError]] = {}

_MODELS = {
    "selfie_segmenter": (
        "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/1/selfie_segmenter.tflite",
        "191ac9529ae506ee0beefa6b2c945a172dab9d07d1e802a290a4e4038226658b",
    ),
    "blaze_face_full_range": (
        "https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_full_range/float16/1/blaze_face_full_range.tflite",
        "3698b18f063835bc609069ef052228fbe86d9c9a6dc8dcb7c7c2d69aed2b181b",
    ),
    "face_landmarker": (
        "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
    ),
    "gesture_recognizer": (
        "https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task",
        "97952348cf6a6a4915c2ea1496b4b37ebabc50cbbf80571435643c455f2b0482",
    ),
}


def cache_dir() -> Path:
    cache_root = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return cache_root / "webcam-mods" / "models"


def model_names() -> tuple[str, ...]:
    return tuple(_MODELS)


def cached_path(name: str) -> Path | None:
    """Return the verified cached model without downloading it."""
    url, expected_hash = _MODELS[name]
    path = cache_dir() / f"{name}{Path(url).suffix}"
    if path.is_file():
        with path.open("rb") as cached:
            if hashlib.file_digest(cached, "sha256").hexdigest() == expected_hash:
                return path
    return None


def model_path(name: str) -> Path:
    """Return a verified local model, downloading it once when absent."""
    cached = cached_path(name)
    if cached is not None:
        return cached
    failure = _failures.get(name)
    if failure is not None and time.monotonic() - failure[0] < RETRY_SECONDS:
        raise failure[1]
    url, expected_hash = _MODELS[name]
    path = cache_dir() / f"{name}{Path(url).suffix}"
    try:
        path = _download(name, url, expected_hash, path)
    except (OSError, HTTPException, ValueError) as error:
        reason = getattr(error, "reason", None) or error
        failed = setup_error(
            Check(
                "models",
                "fail",
                f"could not download the {name} model ({reason})",
                f"connect to the internet and retry; models download once into "
                f"{cache_dir()}",
            )
        )
        _failures[name] = (time.monotonic(), failed)
        raise failed from error
    _failures.pop(name, None)
    return path


def _download(name: str, url: str, expected_hash: str, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        with urlopen(url, timeout=30) as response:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
                temp_path = Path(temp.name)
                digest = hashlib.sha256()
                while content := response.read(64 * 1024):
                    digest.update(content)
                    temp.write(content)
                if digest.hexdigest() != expected_hash:
                    raise ValueError(f"Invalid checksum for MediaPipe model {name}")
        os.replace(temp_path, path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
    return path


if __name__ == "__main__":
    for model_name in _MODELS:
        print(model_path(model_name))
