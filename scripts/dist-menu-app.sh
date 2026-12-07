#!/usr/bin/env bash
set -euo pipefail
# build the release menu app for the Homebrew cask: runs the Homebrew formula's Python,
# signed with the shared self-signed "Latent Byte" cert so camera grants survive upgrades
# usage: scripts/dist-menu-app.sh  -> dist/release/webcam-mods-app-<version>.zip
cd "$(dirname "$0")/.."

sign_cert="6b10ed2b5964b8c9afdd02b832dffce799548641"
bundle_id="com.latentbyte.webcammods"
brew_python="/opt/homebrew/opt/webcam-mods/libexec/bin/python"
# signs from a temp copy of ~/.ssh/lb-macos-signing.keychain-db (LB_SIGN_KEYCHAIN, LB_SIGN_PASS_FILE)
macos_sign="$HOME/projects/fleet/scripts/macos-sign.py"

version=$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml)
out="dist/release"
app="$out/WebcamMods.app"
zip="$out/webcam-mods-app-$version.zip"

if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
    echo "working tree has uncommitted changes; commit before a release build" >&2
    exit 1
fi

if [[ ! -x "$macos_sign" ]]; then
    echo "signing helper missing: $macos_sign (fleet repo)" >&2
    exit 1
fi

rm -rf "$app" "$zip"
mkdir -p "$out"
# self-test a copy that runs the checkout venv; the release copy records the Homebrew
# path, which need not exist on the build Mac
uv sync --locked --python 3.14 --extra macos >/dev/null
selftest="$out/selftest/WebcamMods.app"
rm -rf "$out/selftest"
sh macos/build-menu-app.sh --python "$PWD/.venv/bin/python" --output "$selftest" >/dev/null
"$selftest/Contents/MacOS/WebcamMods" --self-test >/dev/null
rm -rf "$out/selftest"
sh macos/build-menu-app.sh --python "$PWD/.venv/bin/python" --record-python "$brew_python" --output "$app" >/dev/null

"$macos_sign" codesign --identifier "$bundle_id" --cert "$sign_cert" "$app"

ditto -c -k --keepParent "$app" "$zip"
shasum -a 256 "$zip"
