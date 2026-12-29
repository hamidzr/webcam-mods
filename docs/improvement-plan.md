# Improvement plan

Updated 2026-12-26. Preserve Python processing, existing CLI commands, macOS/Linux
adapters and OBS output. Prefer bounded changes supported by concrete defects.

## First effect and frame cost round (2026-12-27)

Scope: install to first working effect, permission and camera errors, CPU cost of the
CLI frame path. Synthetic frames and fake cameras only; no camera, virtual camera or
window was opened.

| # | Finding | Lens | Impact / effort / risk | Evidence | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | A model that cannot download (offline first run) logs the same error at frame rate and sends an error picture until Ctrl+C | ui-ux | high / S / low | `src/webcam_mods/loopback.py` `produce` catches `SetupError` | done 268a22d |
| 2 | macOS first run gives 10 s to answer the camera permission prompt, then quits | conversion | high / S / low | `src/webcam_mods/macos/capture.py` `setup` waits `self.timeout` | done b26e7cd |
| 3 | A camera that opens badly (busy, no frame, unsupported size) ends in a Python traceback; `AVFoundation startup failed` drops the reason | ui-ux | medium / S / low | `src/webcam_mods/entry.py` `_run` handles only `SetupError` | done 56d72db |
| 4 | The background blend is 5.1 of 12.4 ms CPU per 720p `bg-blur` frame; `cv2.blendLinear` does it in about 1.2 ms | speed | medium / S / low | `src/webcam_mods/mods/person_segmentation.py` `apply_alpha_mask`; synthetic 720p frame, Apple silicon | done 2658811 |

Result for 4, CPU per frame before and after on synthetic 720p input (Apple M4 Max):
blur 12.3 to 7.3 ms, solid color 15.8 to 6.4, image 13.9 to 8.8, spotlight 13.1 to
7.6. Blended pixels differ from the old output by at most 1 level.

Review (independent, approve with riders), all taken: a model download with a bad
checksum still refetched on every frame (4d2c1ff); stopping during the permission
prompt was reported as a failure, a stop just before camera setup was lost, and the
one-line error dropped cleanup notes and the traceback (d22f708).

Release review for 0.4.2, all taken: the one-line error was still preceded by a full
traceback on stderr, which the tests did not see; an OpenCV camera lost a stop that
came just before setup; a stop at the very end of the permission wait was reported as
an unanswered prompt. A second review found that pausing with the presenter camera
could leave a stop behind, so resuming stayed on the loading picture; fixed.

Left, low: `FrameProducer.close()` can do the same to a camera object that a Python
caller reuses. The CLI, menu app and scripts open a new one for every run.

Hand test: `bg-blur` ran with a real camera on 2026-12-28 and worked. Not recorded
separately: the first camera permission prompt, answered after more than 10 seconds,
and a camera held by another app.

Below the cutline:

1. The README shows `bg-blur` for the first preview, which downloads its model at that
   moment and needs network. Recommended: leave it; the failure now says so.

## New visitor install round (2026-12-26)

Scope: published install steps followed as a new person. Linux in a clean arm64 Debian
container with a synthetic camera; macOS by replaying the 0.4.0 formula steps and
reading code. Not run: a real camera, v4l2loopback, OBS, a call app, x86-64 Linux.

| # | Finding | Lens | Evidence | Status |
| --- | --- | --- | --- | --- |
| 1 | `just install` failed on Linux without a C compiler and kernel headers: `evdev` has no wheels | conversion | `pyproject.toml`, `justfile`; `tests/test_linux_install.py` | done |
| 2 | A run never said which camera to pick in the call app | conversion | `src/webcam_mods/doctor.py` `output_hint`; `tests/test_doctor.py` | done |
| 3 | Without an X display every camera command ended in a pynput traceback | ui-ux | `src/webcam_mods/uses/interactive_controls.py`; `tests/test_additional_improvements.py` | done |
| 4 | README had no clone step, no order and no preview-first check, and sent Homebrew 0.4.0 users to a `doctor` command they do not have | conversion | `README.md` | done |
| 5 | The justfile needs just 1.27; Ubuntu 24.04 packages 1.21, which stops at `Unknown attribute group` | conversion | `README.md`, `docs/installation.md` | done |
| 6 | The OBS extension fix named a settings page that macOS 13 and 14 do not have | conversion | `src/webcam_mods/doctor.py` `obs_disabled_fix`, `README.md` | done |

Below the cutline: Homebrew still serves 0.4.0, so none of the first-run errors,
`doctor` or the camera hint reach Homebrew users until the next release.

## Preview and effect state round (2026-12-23)

Scope: reproducible user-visible bugs in preview and effect state, device and error
handling. Checked with synthetic frames and fake cameras only: `just check`, 769
tests, the native self-test, 26 live effect settings and 676 switches between them
against a fresh session, 196 presenter switches, and a camera that is missing, dies,
returns nothing or is unplugged during a pause. Three independent reviews of the diff.

| # | Finding | Lens | Evidence | Status |
| --- | --- | --- | --- | --- |
| 1 | A live update that failed was half applied: a failed segmentation switch showed the raw room, and turning on reactions, eye contact or tracking with the model download failing ended the session | reliability, privacy | `src/webcam_mods/effects.py` `_apply_pending`, `_process`; `tests/test_live_updates.py`, `tests/test_presenter.py` | done aeb932f, 7e0c821, dd58191 |
| 2 | A snapshot just after Resume video saved the loading picture | reliability | `src/webcam_mods/control.py` `deliver_live`; `tests/test_record_snapshot.py`, `tests/test_pause.py` | done 0970d5b, e094afc |
| 3 | Camera view had no picture while a loop played, and ignored edits made meanwhile | ui-ux | `src/webcam_mods/effects.py` `__call__`; `tests/test_preview_views.py` | done c99647b, 7e0c821 |
| 4 | Worker warnings vanished on the next running status, and an old error hid a worker crash | ui-ux | `macos/MenuBar/WebcamMods.swift` `consume`, `workerCrashed`; native self-test | done bc5f9c2, 25714d5, 54538b3 |
| 5 | Recorded time counted a pause: about 0.6 s of video around a 1 s pause showed 1.6 s | ui-ux | `src/webcam_mods/mods/record_replay.py`; `tests/test_record_snapshot.py` | done 86e03f5 |
| 6 | A refused setting stayed on in the app, so every later edit resent it and was undone too | ui-ux | `src/webcam_mods/control.py` `undone`; `macos/MenuBar/WebcamMods.swift` `undo`; `tests/test_live_updates.py`, native self-test | done 85b3566, cf044d6 |
| 7 | Going back to spotlight or an unblurred background after a failure counted as hiding the room | privacy | `src/webcam_mods/effects.py` `_hides_room`; `tests/test_live_updates.py` | done 7af1178 |
| 8 | A background that failed while loading was undone with a warning, which put the plain room back in calls | privacy | `src/webcam_mods/effects.py` `_end_if_exposed`; `tests/test_live_updates.py` | done e572da7 |
| 9 | Undoing a refused blur at strength 1 also dropped a stronger blur sent while its model loaded | privacy | `src/webcam_mods/effects.py` `_drop_from_pending`; `tests/test_live_updates.py` | done 808d0b5 |
| 10 | Choosing a background file that cannot be read was refused and the camera kept running with the room visible; owner decision: end the session, unless a background that hides the room is already on | privacy | `src/webcam_mods/effects.py` `update`; `tests/test_live_updates.py` | done 8dc2223 |
| 11 | An edit made in about the first second after Start was refused, so a background chosen then was lost and the room showed | privacy | `src/webcam_mods/control.py` `update`, `effect_ready`; `tests/test_live_updates.py` | done 67279d5, 4d3b3df |
| 12 | A look or logo file that could not be read also refused the background chosen with it, so the room stayed visible | privacy | `src/webcam_mods/effects.py` `update`; `tests/test_live_updates.py` | done 0d6fcfe |
| 13 | A refused file stayed selected in the app, so every later edit was refused too | ui-ux | `src/webcam_mods/effects.py` `update`; `tests/test_live_updates.py`, native self-test | done 0d6fcfe |

Below the cutline:

1. Mask view shows "Waiting for video..." while a loop plays, and Compare labels the
   loop "Original" (read, not reproduced). Recommended: label both as the loop.
2. Camera view keeps its last picture while paused (read, not reproduced).
   Recommended: show the paused state there.
3. Camera hardware controls are sent once and not again after Resume video. Needs a
   real camera to know whether any model forgets them.
4. A background, logo or look file edited under the same path stays cached until
   another file is chosen. Recommended: compare the modification time.
5. If a background file is deleted while in use and the update that replaces it fails,
   the session ends with the first error, as the old file cannot be read again.

## Documented-command round (2026-12-12)

Scope: bugs and broken functionality first, plus a selling/conversion pass over the
public README. Checked: `just check`, `just test` (751 tests), `just run doctor`,
`just run list-cameras` for both backends, and every `webcam_mods ...` example in
README, docs and TODO replayed through `CliRunner` with `_run` patched (parse and
validation only, no camera or window opened).

| # | Finding | Lens | Evidence | Status |
| --- | --- | --- | --- | --- |
| 1 | README's `webcam_mods bg-swap /path/to/background.jpg` fails: `img_path` is a Typer option, so the documented positional path exits 2 with "Got unexpected extra argument(s)". `--img-path` works and is what the tests use. | ui-ux (conversion) | `README.md` usage block; `src/webcam_mods/entry.py:301`; `tests/test_cli.py:479`; replay of every doc example showed this as the only failure | done 80c5db2 |

Below the cutline:

1. The macOS app requests preview JPEGs at the negotiated output FPS
   (`previewInterval`, `macos/MenuBar/WebcamMods.swift:872`; `Controller`'s
   `deliver` publishes on every delivered frame), while [current state](current-state.md)
   describes the preview as "up to 640x480/10 FPS". Measuring which side is
   intended (throttle the encode or restate the doc) is an owner decision, so this
   is recorded, not changed.
2. `share-screen --select area|screen|visible` still needs the unpublished
   `select-region` helper on PATH (carried over from the first-run round).
3. Homebrew release verification on a clean Mac (carried over): that `doctor`
   labels the install Homebrew and camera grants survive `brew upgrade --cask`.
4. `RunSession._apply` lets a `Config.persist()` `OSError` escape into frame
   processing instead of reporting it as a rejected command. No repro on a
   writable home, so it stays below the line.

## First-run and install round (2026-12-05)

Scope: Homebrew install to first virtual camera, first-run errors, install docs.
Checked: the tap formula's build steps replayed on master source (locked deps,
vendored MediaPipe wheel, imports, `--help`), model download into an empty cache
(4 models, 13 s), `doctor` with no OBS and an empty cache, `just e2e`, and every
README command option.

| # | Finding | Lens | Evidence | Status |
| --- | --- | --- | --- | --- |
| 1 | macOS CI failed: the virtual camera failure test depended on host OBS | reliability | `tests/test_lifecycle.py`; fake `systemextensionsctl` with no OBS reproduced 1 of 742 failing | done a5f158e |
| 2 | `share-screen --select` without `select-region` told users to install it from the maintainer's private `~/scripts/compat` | ui-ux | `src/webcam_mods/input/screen.py` `sharing_helper` | done 5df1ac0 |

Below the cutline:

1. Homebrew is at 0.4.0, from before `doctor`, the install-aware setup errors and
   the offline model error, but the README tells users to run `webcam_mods doctor`.
   Recommended: cut 0.4.1 (tag, `just dist-app`, tap formula and cask).
2. `select-region` is not distributed, so `--select` only works for the maintainer.
   Recommended: publish or bundle the helper, or document `--select` as
   maintainer-only. The menu app's Source > Screen already works without it.
3. Not verified: a camera run on a Mac without OBS, and a fresh Linux install.

## Completed implementation and remaining acceptance

| Priority | Implemented work | Evidence / remaining acceptance |
| --- | --- | --- |
| 1 | Tracking cleanup ownership | Direct CLI timeout regression confirms detector, tracker and background stay owned until worker cleanup |
| 3 | Native macOS menu and local control | Native build, real-helper transport/model tests, plist and signature checks pass; standalone controls layout inspected; Camera permission remains unverified |
| 4 | Saved profiles and effect combinations | Validated SQLite persistence, CLI commands, composition-order and cleanup regressions pass |
| 5 | Predictable startup calibration | Persistent-cache and shape regressions pass; 640x480 fixture selection 4.408 s cold vs 0.007 s fresh-process cache hit |
| Documentation | Reconcile user/developer guidance | Current behavior, dated historical evidence and deferred items consolidated; installed commands checked |

The numbers retain the ordering from the project review. See [current state](current-state.md)
for implemented behavior and verified limits. The native menu is an optional
SwiftUI shell around the shared Python worker. It owns one explicit session;
effect settings apply live; capture and output shape changes restart the session.

## Latest follow-up round

- Saved macOS camera identities survive reordered enumeration; missing/excluded
  devices fail instead of falling back. Index-only legacy profiles still load.
- Profiles support independent output dimensions/FPS with capture inheritance.
- Local requests are bounded to 64 KiB and require strict finite JSON, validated
  IDs and unambiguous members; oversized/malformed input recovers safely.
- Native settings scroll within a bounded panel, offer a standalone controls
  window, and expose Reconnect only after the old helper exits.

## Profile recovery and reliability round

- Corrupt profile diagnostics remain separate from valid listings; CLI export/delete
  support backup, editing and targeted recovery.
- Timeout state stays terminal through late worker completion and explicitly
  reports that a helper restart is required.
- Native Start waits for current-backend inventory, rejects stale replies,
  identifies unsaved profile edits and displays backend package version.

## Deferred by user

- Item 2: conferencing-client reception and 1280x720 effects/output acceptance.
  Existing 720p capture-only evidence does not validate the complete output path.
- Item 6: realistic moving-person quality, latency and whole-pipeline power.
  Keep smoothing opt-in; fixture timings do not establish battery savings.
- Automatic battery/AC/Low Power Mode presets, pending whole-pipeline evidence.
- Remote CI validation. CI configuration exists; local success is separate evidence.
- Automatic receiver-triggered activation. OBS/pyvirtualcam provides no reliable
  portable receiver count on macOS; explicit Start/Stop remains supported.

## Later product decisions

- Camera/screen switching and window-following capture.
- Visual overlays, orientation controls, eye tracking, webcam stitching and animation.
- Native-frame/zero-copy experiments only after a measured workload justifies them.
- Linux real-device consumer monitoring and output parity acceptance.

An own signed virtual-camera extension remains excluded. OBS supplies the macOS
extension. No remote HTTP control endpoint is needed for the local menu.

## Completed foundation

- Immutable validated startup settings; shared options before/after commands.
- Per-run effects, crop state, bounded ordered controls and bounded record/replay.
- Typed frame/mask contracts, input validation and atomic crop persistence.
- Native AVFoundation capture with retained format lock and OBS-input exclusion.
- Optional Vision/Core Image, portable defaults and opt-in motion-aware smoothing.
- Bare final-frame preview and independent repeated-frame delivery.
- Interruptible capture retries and worker-owned deferred cleanup.
- Screen selection/border integration with fresh screen crop state.
- Locked Python 3.14 development, installed wheel snapshots and headless E2E checks.

Historical hardware evidence from 2026-10-03: three 640x480/30 physical-camera,
Vision fast/OpenCV blur, OBS producer cycles delivered 29.88-29.95 FPS with cleanup.
Three 1280x720/30 capture-only cycles retained format after five-second startup
pauses and delivered 30.01-30.06 FPS. Producer completion does not prove reception.
