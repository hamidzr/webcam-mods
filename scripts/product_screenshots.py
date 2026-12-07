"""Render product page before/after images from the bundled person fixture.

Runs the real effect pipeline (MediaPipe face detection and person
segmentation) on tests/fixtures/astronaut.png, with no camera or display, and
writes WebP panels to docs/screenshots by default. --app-frame also saves the
replaced-background frame, for `just menu-snapshot <dir> <frame>` to show in
the app window.

    uv run python scripts/product_screenshots.py [out_dir] [--app-frame PATH]
"""

import argparse
from pathlib import Path

import cv2
import numpy as np

from webcam_mods.effects import ProfileEffect
from webcam_mods.profiles import Profile
from webcam_mods.settings import StartupSettings
from webcam_mods.utils.video import Frame

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "tests" / "fixtures" / "astronaut.png"
BACKGROUND = ROOT / "macos" / "Backgrounds" / "warm-study.jpg"
GAP = 16
# light page gray between panels
GAP_COLOR = (245, 245, 245)
# tracking settles over a few frames, as on a live camera
SETTLE_FRAMES = 90


def run(profile: Profile, frame: Frame, width: int, height: int) -> Frame:
    settings = StartupSettings(
        in_width=frame.shape[1],
        in_height=frame.shape[0],
        out_width=width,
        out_height=height,
    )
    effect = ProfileEffect(profile, settings)
    try:
        output = None
        for _ in range(SETTLE_FRAMES if profile.track else 1):
            output = effect(frame.copy())
        if output is None:
            raise RuntimeError(f"no output for {profile.effect}")
        return output
    finally:
        effect.close()


def side_by_side(panels: list[Frame]) -> Frame:
    height = max(panel.shape[0] for panel in panels)
    gap = np.full((height, GAP, 3), GAP_COLOR, np.uint8)
    parts: list[Frame] = []
    for panel in panels:
        if parts:
            parts.append(gap)
        parts.append(panel)
    return np.concatenate(parts, axis=1)


def save(path: Path, image: Frame) -> None:
    if not cv2.imwrite(str(path), image, [cv2.IMWRITE_WEBP_QUALITY, 88]):
        raise OSError(f"failed to write {path}")
    print(f"{path} {image.shape[1]}x{image.shape[0]} {path.stat().st_size} bytes")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "out", nargs="?", type=Path, default=ROOT / "docs" / "screenshots"
    )
    parser.add_argument("--app-frame", type=Path)
    args = parser.parse_args()
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    camera = cv2.imread(str(FIXTURE))
    if camera is None:
        raise OSError(f"failed to read {FIXTURE}")
    size = camera.shape[0]

    blurred = run(Profile(effect="blur", blur_kernel=41), camera, size, size)
    # same background position as the app snapshot's image background state
    replaced = run(
        Profile(effect="image", image_path=str(BACKGROUND), image_x=0.3),
        camera,
        size,
        size,
    )
    if args.app_frame and not cv2.imwrite(str(args.app_frame), replaced):
        raise OSError(f"failed to write {args.app_frame}")
    save(out / "background-effects.webp", side_by_side([camera, blurred, replaced]))

    # square camera in, 16:9 call picture out, framed around the face
    width, height = 912, 513
    tracked = run(
        Profile(effect="blur", blur_kernel=41, track=True), camera, width, height
    )
    before = cv2.resize(camera, (height, height), interpolation=cv2.INTER_AREA)
    save(out / "face-tracking.webp", side_by_side([before, tracked]))


if __name__ == "__main__":
    main()
