# Webcam Mods

Face tracking, background blur/replacement, crop, brightness and bounded replay
for a virtual camera. Python 3.14 processing runs on macOS and Linux. macOS also
has an optional native menu bar app. Windows adapters exist but current Windows
installation and hardware behavior are unverified.

![Original camera picture, the same picture with the background blurred, and with the background replaced by a home office](docs/screenshots/background-effects.webp)

![Square camera picture beside the 16:9 output that face tracking frames around the face](docs/screenshots/face-tracking.webp)

Product page: [Webcam Mods on Latent Byte](https://latentbyte.com/products/webcam-mods?utm_source=webcam-mods&utm_medium=github&utm_campaign=website).

## Install

| System | Install | Camera your call app sees |
| --- | --- | --- |
| Mac with Apple silicon, macOS 13 or newer | Homebrew | OBS Virtual Camera |
| Linux, x86-64 or arm64 | from source | v4l2loopback device |
| Intel Mac | not supported | |
| Windows | not verified | |

### macOS

1. Install with [Homebrew](https://brew.sh):

   ```sh
   brew install latentbyte/tap/webcam-mods
   brew install --cask latentbyte/tap/webcam-mods-app  # optional menu bar app
   ```

2. See it work in a preview window, before setting up OBS. Allow camera access
   when macOS asks; the command waits a minute for your answer. Escape closes
   the window.

   ```sh
   webcam_mods bg-blur --output preview --no-controls
   ```

3. Add the virtual camera, once. Install OBS 30 or newer
   (`brew install --cask obs`), open it, click Start Virtual Camera and allow its
   camera extension when macOS asks: System Settings > General > Login Items &
   Extensions > Camera Extensions, or Privacy & Security > Security on macOS 13
   and 14. Then click Stop Virtual Camera and quit OBS.
   OBS does not need to run after this.

4. Start the effect and leave the terminal open:

   ```sh
   webcam_mods bg-blur --no-controls
   ```

   Without `--no-controls`, macOS may also ask to let the terminal watch the
   keyboard. Only the crop shortcuts need that.

5. In your call app's video settings, pick **OBS Virtual Camera**. Restart the
   call app if it is not listed.

Also for your Mac: [Combo Switcher](https://latentbyte.com/products/combo-switcher?utm_source=webcam-mods&utm_medium=github&utm_campaign=crosslink), our keyboard-first window switcher and app launcher. It is free for 14 days with no account, then $20 once for up to 3 Macs.

### Linux

1. Install [uv](https://docs.astral.sh/uv/), then build from source. uv downloads
   Python 3.14 if you do not have it. The first line is for Debian and Ubuntu;
   desktop systems usually have those libraries. Get `just` through uv as shown:
   the package in Ubuntu 24.04 is too old.

   ```sh
   sudo apt install git libgl1 libegl1 libgles2
   uv tool install rust-just
   git clone https://github.com/hamidzr/webcam-mods
   cd webcam-mods
   just install
   ```

   If `just` or `webcam_mods` is not found, run `uv tool update-shell` and open a
   new terminal.

2. See it work in a preview window. Escape closes it.

   ```sh
   webcam_mods bg-blur --output preview
   ```

3. Add the virtual camera. On Debian and Ubuntu the module is in
   `v4l2loopback-dkms`. Load it again after each reboot:

   ```sh
   sudo modprobe v4l2loopback devices=1 exclusive_caps=1 video_nr=10 card_label="v4l2-cam"
   ```

4. Run `webcam_mods bg-blur`, leave the terminal open, and pick **v4l2-cam** in
   your call app.

The app does not unload modules or stop other programs that use the device.

### If something does not work

Commands that cannot open the camera or the virtual camera print the fix and exit
non-zero. `webcam_mods doctor` checks the whole setup: camera access, OBS Virtual
Camera or v4l2loopback, platform bindings and the model cache, with one fix line
per failure. Both need version 0.4.1 or newer. If `webcam_mods doctor` answers
"No such command", you have 0.4.0: check the steps above by hand.

`just install` also works on a Mac with Apple silicon and macOS 15 or newer. It installs a snapshot that
runs outside the checkout; rerun it after source changes. See
[installation details](docs/installation.md) for PATH and development setup.

## Use

```sh
webcam_mods bg-blur --brighten 20
webcam_mods track-face --blur
webcam_mods bg-swap --img-path /path/to/background.jpg
webcam_mods crop-cam --output preview
webcam_mods list-cameras --capture-backend avfoundation
webcam_mods doctor
```

Common options work before or after commands; command-side values override root
values. Use `webcam_mods COMMAND --help` for the complete option set.
`--no-controls` disables keyboard and stdin controls. Camera capture needs Camera
permission for the launching application. macOS terminal runs offer a numbered
camera picker unless an explicit index or `VIDEO_IN` is set; noninteractive runs
never prompt. OBS output, closed-lid built-in cameras and unavailable inputs are
excluded. Indices belong to the chosen backend.

Capture defaults to `auto`: AVFoundation on macOS with installed bindings,
otherwise OpenCV. Auto retains OpenCV indices and maps the selected identity into
native capture; explicit `avfoundation` uses its filtered native indices. Startup
errors never silently switch cameras or backends. Requested resolution/FPS must
be supported together by the camera.

`--output preview` opens a bare window containing the final output frame; close
it or press Escape to stop. `--output virtual-cam` is default. `gui` remains a
legacy preview alias. [Quality settings](docs/quality-settings.md) describe
independent capture/output dimensions and FPS. [Repeat mode](docs/frame-delivery.md)
keeps delivery cadence independent of processing by repeating the latest frame:

```sh
webcam_mods bg-blur --repeat-frames --processing-fps 15 --output-fps 30
```

## macOS menu and profiles

See [native menu guide](docs/macos-menu.md) for building/installing the optional
SwiftUI app, saved profiles and local session control. Profiles retain native camera
identity and allow independent capture/output dimensions and FPS. Explicit Start/Stop owns
one Python worker session. Existing CLI commands remain available.

## Effects and controls

Background modes use MediaPipe by default; optional `--segmentation-backend vision`
and `--processing-backend coreimage` select native macOS implementations. OpenCV
blur is box blur; Core Image blur is Gaussian. These are behavioral choices,
not a demonstrated general performance advantage. `--segmentation-backend chroma`
keys a green screen instead of detecting the person (profiles can set any key
color). `--mask-smoothing` enables motion-aware segmentation smoothing; it
remains opt-in.

`--mirror` (or `MIRROR=true`) flips camera input left to right before crop,
tracking and effects. Receivers see the mirrored view; background images and
loading pictures stay unmirrored. The native app exposes this as Mirror video.

Face tracking follows the nearest compatible face after initially choosing the
largest. This is geometric continuity, not identity recognition. Defaults target
40% face height, horizontal center, vertical position 42%, and at most 2x digital
zoom within source bounds. Output aspect ratio is preserved. Tuning:

```sh
webcam_mods track-face --face-height 0.35 --max-zoom 1.5 --target-y 0.4
```

`--pan-deadzone` and `--zoom-deadzone` suppress small movements;
`--pan-seconds` and `--zoom-seconds` set independent response time constants.
`--lost-after` holds framing before widening/reselection. Legacy `--x-padding`
/ `--y-padding` replace face-height framing with minimum crop-to-face ratios.
Tracking disables interactive crop/replay controls.

For prepared camera modes, Ctrl+arrows move crop, Ctrl+Shift+arrows resize it,
and Alt+arrows adjust padding. Stdin accepts `record`, `stop`, `replay` and `reset`.
Empty replay is rejected. Recording defaults to a 256 MiB memory cap, adjustable
with `--recording-limit-mb`. Crop/padding persists atomically in
`~/.webcam-mods.conf`; saved launch profiles are separate.

## Screen sharing

```sh
webcam_mods share-screen --width 1280 --height 720 --output preview --no-controls
webcam_mods share-screen --select area --output virtual-cam --no-controls
```

Explicit coordinates use `--left`, `--top`, `--width`, `--height`; negative
coordinates support other displays. macOS `--select area|screen|visible` requires
`select-region` on PATH (a separate helper, not bundled). Selection
cannot combine with coordinates. Area selection fits output aspect ratio; a
click-through border follows later crop changes. `--no-border` hides it.
Screen runs use fresh crop state, MSS capture and the same output/control path.
Grant Screen Recording permission to the launching application. The macOS app
shares a display from Source > Screen without `select-region`; saved profiles keep
the area for `profile-run`. Show camera adds the camera over the screen as a round
bubble or a cutout of the person.

## Configuration and models

CLI startup settings resolve once: CLI > environment > defaults. Invalid values
fail before devices open; help remains available. [env.example](env.example)
lists supported names. Booleans accept true/false or 1/0. Input/output default to
640x480/30. Native capture ignores OpenCV's `IN_FORMAT` FOURCC.

MediaPipe uses checksum-verified models under `~/.cache/webcam-mods/models`,
honoring `XDG_CACHE_HOME`. `just models` downloads them ahead of use. macOS ARM64
uses the bundled Metal-enabled wheel; [vendor provenance](vendor/mediapipe/README.md)
describes rebuilding it. Other platforms use the official release.

On macOS ARM64, CPU and Metal are compared on first use of each model/frame shape.
Three warmed comparisons include input conversion and result readback; GPU must
be over 5% faster in every round. Probe failures use CPU. Successful decisions
persist with hardware/software identity and expiry; warm launches skip probes.
Cold calibration runs all three warmed CPU/Metal comparisons in one isolated
worker per model, avoiding repeated Python imports. Runtime-specific cache files
keep checkout and installed-tool calibrations separate. Other platforms use CPU.
`uv run scripts/benchmark_startup.py --compare-legacy` measures cold calibration
against the former six-worker approach using cached models and synthetic input,
without opening a camera or changing calibration caches.

Interactive sessions open output before capture/model startup. Both preview and
virtual camera receive TV color bars until the first processed frame. Loading
frames are picture-only; status text stays in the terminal or app window. Choose
animated TV static with `--signal-pattern noise` (or `SIGNAL_PATTERN=noise`);
native profiles expose Loading picture in Advanced.
Color bars are cached; static refreshes at most 8 times/second and stops when
live video arrives. Bounded capture/export runs contain only live frames.

## Develop and verify

```sh
just deps
just run --help
just check
just test
just e2e
just verify
```

`check` runs Flake8, Black and strict mypy; `test` runs headless regression tests.
E2E uses real models and deterministic image input through the production loop,
writing PNG output and metrics under `dist/e2e`. It needs no camera, OBS or display.
Native app opens a settings window with processed video preview, PNG snapshots,
a recorded loop that can stand in for the camera, a desk view that straightens a
whiteboard or page, experimental eye-contact correction, gesture reactions, lip
color and blush, and camera hardware exposure, focus and anti-flicker where the
camera supports them. Preview-only
mode tests without OBS; the menu bar provides status, Start/Stop, Pause video, profile switching and Open window.
Native app setup and checks: [macOS app guide](docs/macos-menu.md).

These checks establish processing and lifecycle behavior. They do not establish
conferencing reception, 720p effects/output, realistic moving-person quality or
power consumption. Those checks are deferred. Historical benchmarks retain exact
workload context in [macOS backends](docs/macos-backends.md).

[Developer documentation](docs/README.md) contains architecture, current state and
the [backlog](TODO.md). Report bugs through [GitHub Issues](https://github.com/hamidzr/webcam-mods/issues/new).
Historical demos: [January 2022](https://youtu.be/FfD7lu_A1Dw),
[earlier demo](https://youtu.be/idp7ei-pF40); they are not current acceptance evidence.

## Support

Webcam Mods is free. If it saves you time, you can [support us](https://latentbyte.com/support-us?app=webcam-mods&utm_source=webcam-mods&utm_medium=github&utm_campaign=support) with a tip.

## Credits

- [MediaPipe](https://github.com/google/mediapipe), face/person models.
- [Linux-Fake-Background-Webcam](https://github.com/fangfufu/Linux-Fake-Background-Webcam), mask/on-demand inspiration.
- [pyvirtualcam](https://github.com/letmaik/pyvirtualcam), virtual camera output.
