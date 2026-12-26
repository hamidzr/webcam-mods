set shell := ["bash", "-euo", "pipefail", "-c"]
set positional-arguments

extra := if os() == "macos" { "macos" } else if os() == "linux" { "linux" } else { "" }
extra_flags := if extra == "" { "" } else { "--extra " + extra }
uv_flags := env_var_or_default("UV_FLAGS", "")
uv_run := "uv run --locked --python 3.14 " + extra_flags + " " + uv_flags

# list recipes
default:
    @just --list

# install locked development dependencies and platform extras
deps:
    uv sync --locked --python 3.14 {{ extra_flags }} {{ uv_flags }}

alias get-deps := deps

# run the live checkout without changing the installed PATH snapshot
[group('dev')]
run *args:
    {{ uv_run }} webcam_mods "$@"

# download and verify models ahead of first use
[group('dev')]
models:
    {{ uv_run }} python -m webcam_mods.models

# build wheel and source distributions through uv
[group('build')]
build:
    uv build --python 3.14

# install a wheel snapshot into the user-level uv tool environment
install:
    #!/usr/bin/env bash
    set -euo pipefail
    stage=$(mktemp -d)
    trap 'rm -rf "$stage"' EXIT
    uv build --python 3.14 --wheel --out-dir "$stage"
    wheels=("$stage"/webcam_mods-*.whl)
    package="${wheels[0]}"
    if [[ -n '{{ extra }}' ]]; then
        package+="[{{ extra }}]"
    fi
    # wheel metadata does not carry uv's project-only overrides either
    echo "evdev; sys_platform == 'never'" > "$stage/overrides.txt"
    install_args=(--python 3.14 --force --reinstall --overrides "$stage/overrides.txt")
    # wheel metadata does not carry uv's project-only source override
    if [[ $(uname -s) == Darwin && $(uname -m) == arm64 ]]; then
        install_args+=(--with "$PWD/vendor/mediapipe/mediapipe-1.0.1+git32d0e5b.metal-py3-none-macosx_11_0_arm64.whl")
    fi
    uv tool install "${install_args[@]}" "$package"
    echo 'Installed webcam_mods snapshot. Live checkout: just run --help'

# format with black
fmt:
    {{ uv_run }} black src tests scripts

alias format := fmt
alias fix := fmt

# non-mutating static analysis, matching the existing Makefile checks
check:
    {{ uv_run }} python -m compileall -q src tests scripts
    {{ uv_run }} flake8 --select=E9,F63,F7,F821 src tests scripts
    {{ uv_run }} black --check src tests scripts
    {{ uv_run }} mypy

alias lint := check

# run unit tests (headless)
test:
    {{ uv_run }} python -m unittest discover -s tests

# save repeatable headless pipeline outputs under dist/e2e
[group('dev')]
e2e:
    {{ uv_run }} python tests/test_pipeline.py --artifacts dist/e2e

# run check and test
[group('dev')]
verify: check test

# regenerate macos/AppIcon.icns from assets/icon.svg (needs rsvg-convert)
[group('macos')]
menu-icon:
    macos/build-icon.sh

# build native menu against the installed Python snapshot (macOS only)
[group('macos')]
menu-build:
    macos/build-menu-app.sh

# verify native transport/model behavior without opening a camera
[group('macos')]
menu-check: menu-build
    "dist/Webcam Mods.app/Contents/MacOS/WebcamMods" --self-test
    plutil -lint "dist/Webcam Mods.app/Contents/Info.plist"
    codesign --verify --strict "dist/Webcam Mods.app"

# signed menu app zip for the Homebrew cask; needs the Latent Byte signing keychain
[group('release')]
dist-app:
    scripts/dist-menu-app.sh

# print the tap formula (CLI) for a pushed tag, e.g. just brew-formula 0.4.0
[group('release')]
brew-formula version:
    scripts/homebrew-formula.sh "{{ version }}"

# print the tap cask for the menu app zip from dist-app
[group('release')]
brew-cask version zip:
    scripts/homebrew-cask.sh "{{ version }}" "{{ zip }}"

# render the main window in sample states to PNGs, offscreen, without a camera
[group('macos')]
menu-snapshot dir="dist/snapshots" image="tests/fixtures/astronaut.png": menu-build
    "dist/Webcam Mods.app/Contents/MacOS/WebcamMods" --snapshot "{{ dir }}" "{{ image }}"

# install the native shell alongside the user-level Python runtime
[group('macos')]
menu-install: install
    macos/build-menu-app.sh --output "$HOME/Applications/Webcam Mods.app"
