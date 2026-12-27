# Current state

Reviewed 2026-10-07. Python 3.14 only. Portable processing and macOS/Linux adapters
remain supported. Native macOS menu is optional; installed CLI works independently.

## Supported behavior

- Camera commands: crop-cam, bg-blur, bg-color, bg-swap, brighten, track-face,
  test-loop. Common options work before or after the command.
- Screen sharing: explicit region or macOS area/screen/visible picker, fresh crop
  state, optional outside border, preview or virtual-camera output. Profiles and
  the app can use a screen area as the source instead of a camera; the app picks a
  display and crops part of it with the preview crop box. A presenter overlay puts
  the camera over the screen as a round bubble or a person cutout in a corner.
- `doctor` checks camera access, OBS Virtual Camera extension (macOS) or the
  v4l2loopback module/device (Linux), platform bindings and model cache, printing one
  fix per failure. Virtual camera open failures print the same fix and exit 1 without a
  traceback; fixes follow the install method (Homebrew, uv tool, checkout).
  Camera startup and capture failures end with a one-line reason and no traceback.
  A model that cannot download ends the run with its fix.
- Per-run crop/padding, ordered bounded controls and 256 MiB default recording cap.
  Keyboard/stdin adapters start explicitly; import/help starts no listeners.
- Stable face selection/framing with bounded zoom and independent pan/zoom response.
- MediaPipe segmentation, optional Vision/Core Image and opt-in motion-aware smoothing.
- Opt-in horizontal mirror of camera input before crop and effects (CLI, env, profiles).
  Profiles add live vertical flip and restart-time 90/180/270 rotation; quarter turns
  swap default output size. The app offers output shape presets (16:9, 4:3, 1:1, 9:16).
- Independent capture/output sizing and FPS; optional repeat mode keeps latest-frame
  delivery independent of processing. See [frame delivery](frame-delivery.md).
- SQLite saved launch profiles shared by CLI and menu. Composition orders tracking,
  background transformation, then brightness. Tracking background inference runs at
  fixed output dimensions to avoid rebuilding models during zoom.
- Local JSONL helper manages one session through explicit Start/Stop and status.
  Effect settings apply live; capture/output shape changes restart. Native app opens a resizable
  main window with processed video preview, profiles, camera/effect selection,
  settings and errors. Preview-only output tests without OBS; virtual-camera
  output also supports preview. Preview uses a bounded latest JPEG in memory,
  up to 640x480/10 FPS, and pauses encoding when window hides or minimizes.
  Preview switches between output, camera (with face and framing guides drawn by
  the app) and segmentation mask views, and shows processed/sent FPS and effect time.
  Hold Compare to see the output framing without background or image effects.
  Color (exposure, contrast, saturation, warmth, tint, sharpness) applies live from
  profiles; Pick white sets warmth and tint from a clicked camera point. Low light
  gradually brightens dark pictures before segmentation; experimental Eye contact
  lifts irises toward a camera above the screen; Touch up smooths skin while eyes,
  brows and lips stay sharp; Makeup tints lips and cheeks in chosen colors;
  Denoise averages grain over still frames.
  Camera hardware sets exposure, focus and anti-flicker on cameras whose drivers
  publish them, and puts them back when the session ends. Gesture reactions turn a
  held thumbs up or down, peace or I-love-you sign into an animation over the
  picture, and two thumbs up into confetti.
  Solid backgrounds take any color, with a screen eyedropper; image backgrounds
  fill without stretching at a chosen position and can be looping videos. Green
  screen keying (any key color, tolerance, softness, spill) replaces person
  segmentation when chosen. Spotlight background dims
  the room and lifts the person using the segmentation mask. Looks (six built-in
  grades or a `.cube` LUT file) finish the picture with adjustable strength.
  Overlays (name caption with a second line, logo or watermark with size and
  opacity, each in a corner) draw last, unmirrored.
  Profiles store a manual crop edited by zoom, drag and pinch in the camera view;
  tracking stays inside it. Desk view straightens a desk, whiteboard or page from
  four corners dragged in the camera view, in place of crop and tracking. Framing preferences (face size, head height, max zoom,
  follow time, steadiness) are profile fields that apply live.
  Menu bar exposes status, Start/Stop, Pause video, profile switching, Open window
  and Quit; switching restarts only when camera or output shape changes. Pause
  (also Control-Option-P from any app) closes the camera and sends the loading
  picture while output stays open. The preview saves PNG snapshots and records a
  compressed in-memory loop that can replace the camera. Bounded settings
  scrolling and helper reconnection are available. Saved macOS camera identities
  prevent substitution after enumeration changes; independent profile output
  overrides inherit capture settings when absent. Local protocol accepts bounded
  strict JSON and recovers after malformed/oversized requests.
  Damaged profile rows are reported separately; valid profiles remain usable.
  CLI export/delete support backup and targeted recovery. Native inventory replies
  must match the latest request/backend before Start enables. Unsaved profile edits
  display a modified marker. See [menu guide](macos-menu.md).
- Persistent exact-shape delegate calibration cache, with hardware/software
  fingerprint, 30-day expiry and 128-entry bound. Probe failures use CPU without
  persisting failure. Cold calibration remains necessary for uncached shapes.

## Configuration and ownership

CLI startup settings resolve once: CLI > environment > defaults. See
[env.example](../env.example). Input/output default to 640x480/30. Crop/padding
retains `~/.webcam-mods.conf`; saved launch profiles use a separate SQLite store.
Native capture selects supported dimensions/FPS, retains its device configuration
lock, excludes OBS from input selection, and fails rather than silently switching
camera/backend. `auto` maps OpenCV camera identity to AVFoundation on macOS.

The processing worker owns capture/effect cleanup in repeat mode. Tracking resources
follow the same ownership contract. A ten-second shutdown timeout cannot safely
interrupt arbitrary native calls; the worker retains resources until processing
returns. The local controller refuses another session after such a timeout and retains
terminal error status even if cleanup finishes later. Status reports
`restart_required`; the helper must be replaced before another run.
The menu can terminate its helper during app shutdown after bounded graceful waits.

## Verification evidence

Headless tests cover CLI parsing, profile validation/persistence, local protocol,
session state/restarts, timeout ownership, frame validation, processing, recording,
pacing, native buffer handling and partial startup cleanup. `just verify` runs
static checks and the full suite. `just e2e` writes deterministic real-model
pipeline artifacts; it is not a camera or conferencing test.

Latest local checkpoint: 393 tests, Black, configured Flake8 and strict mypy pass.
Native compilation, model/transport tests with a real Python helper, plist and
signature checks pass, including native preview decoding and stale-frame cleanup.
The main window was inspected through UI automation: normal launch, wide and
narrow layouts, Advanced settings, fixed Start/Quit buttons, window reopening
and clean Quit passed without starting capture. Narrow windows stack preview
above settings instead of clipping controls. An isolated profile check
confirmed corruption warnings preserve valid selection, and brightness edits mark
the selected profile modified without saving. App Camera permission
behavior remains unverified.

2026-10-05 calibration measurement, local macOS ARM64: a materialized 640x480
astronaut fixture selected the segmentation delegate in 4.407751 seconds with
six subprocess probes. A fresh process reused that decision in 0.007089 seconds
with zero probes. Timings cover delegate selection only, excluding imports and
fixture loading. This establishes warm-start probe avoidance, not live FPS or power.

Historical hardware evidence, 2026-10-03, authorized Terminal:

- Three physical-camera -> Vision fast/OpenCV blur -> OBS producer cycles at
  640x480/30 delivered 29.88-29.95 FPS, with cleanup verified.
- Three auto/AVFoundation capture-only 1280x720/30 cycles retained format through
  five-second startup pauses and delivered 30.01-30.06 FPS.
- Screen and preview/OBS adapter smokes passed. Native buffer/model fixture tests
  and real-model headless processing passed.
- User accepted observed segmentation quality after motion-aware stabilization;
  dedicated hair/hand/low-light stress coverage and power remain unmeasured.

See [backend report](macos-backends.md) for older workloads and limits. No claim
of current native-menu camera permission or receiving-client acceptance follows
from these historical Terminal runs.

## Remaining limits

Conferencing reception and 720p effects/output (review item 2), and realistic
quality/latency/power measurements (item 6), are deferred by user. macOS OBS does
not expose reliable receiver count to this output adapter; automatic activation
is deferred. Linux real-device acceptance, current Windows behavior and remote
CI validation remain unverified. Menu app is locally ad hoc signed and depends
on an installed Python runtime; standalone distribution/notarization is future work.

Native saved IDs reach AVFoundation directly and are revalidated at acquisition.
Explicit OpenCV capture still opens a numeric index; a hotplug between identity
lookup and acquisition can change that index. Prefer native capture for stable
identity selection. Non-macOS profiles continue using numeric indices.

No hot input switching, window-following screen capture, remote HTTP endpoint,
custom camera extension or native-frame/zero-copy abstraction is implemented.
See [improvement plan](improvement-plan.md) and [backlog](../TODO.md).
