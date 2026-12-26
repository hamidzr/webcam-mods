# Two GitHub lists

**When:** Mon Dec 28, any time, after the camera check. **Your time:** 3 minutes each.

Both patches were made against the live files on 2026-12-26 and apply cleanly there. If `git apply` fails later, the list has changed around that spot: ask an agent for a fresh patch. Each block stops at the first step that fails. If only the last step fails, rerun just that `gh pr create` command from the same folder.

You can also reply "open both pull requests" and an agent will run these commands for you.

## 1. open-source-mac-os-apps

- **Rules** ([read 2026-12-26](https://github.com/serhii-londar/open-source-mac-os-apps/blob/master/CONTRIBUTING.md)): "Make an individual pull request for each suggestion." Edit `applications.json`, not the README. Alphabetical by title. The project needs a license, a recent commit and a clear English README. Webcam Mods has all three. Nothing there about AI text.
- **Checked:** no entry for Webcam Mods, and no other webcam app on the list.
- The maintainer sometimes merges by hand and marks the request "closed", so read the comment before you assume it was refused.

```sh
cd "$(mktemp -d)" &&
gh repo fork serhii-londar/open-source-mac-os-apps --clone -- --depth=1 &&
cd open-source-mac-os-apps &&
git checkout -b add-webcam-mods &&
git -C ~/projects/webcam-mods fetch -q origin &&
{ git -C ~/projects/webcam-mods show origin/agent/webcam-launch-kit:docs/launch/patches/open-source-mac-os-apps.patch || git -C ~/projects/webcam-mods show origin/master:docs/launch/patches/open-source-mac-os-apps.patch; } | git apply &&
git commit -am "Add Webcam Mods" &&
git push -u origin add-webcam-mods &&
gh pr create --repo serhii-londar/open-source-mac-os-apps --title "Add Webcam Mods" --body "Adds Webcam Mods to video and menubar. I'm the developer. It blurs or replaces the webcam background and keeps your face framed, for any call app that accepts OBS Virtual Camera. GPL-2.0, Python with a SwiftUI menu bar app. Needs Apple silicon, macOS 13 or newer, and OBS for the virtual camera."
```

## 2. awesome-mac

- **Rules** ([read 2026-12-26](https://github.com/jaywcjlove/awesome-mac/blob/master/docs/CONTRIBUTING.md)): one request per app, no duplicates, alphabetical order. "AI-assisted contributions are welcome". Entries go in the English, Chinese, Japanese and Korean lists.
- **Checked:** not listed yet. One other virtual camera (VanishCam) is in "Audio and Video Tools", so this goes there too.
- The Chinese, Japanese and Korean lines were written by an AI agent and no native speaker has read them.

```sh
cd "$(mktemp -d)" &&
gh repo fork jaywcjlove/awesome-mac --clone -- --depth=1 &&
cd awesome-mac &&
git checkout -b add-webcam-mods &&
git -C ~/projects/webcam-mods fetch -q origin &&
{ git -C ~/projects/webcam-mods show origin/agent/webcam-launch-kit:docs/launch/patches/awesome-mac.patch || git -C ~/projects/webcam-mods show origin/master:docs/launch/patches/awesome-mac.patch; } | git apply &&
git commit -am "Add Webcam Mods to Audio and Video Tools" &&
git push -u origin add-webcam-mods &&
gh pr create --repo jaywcjlove/awesome-mac --title "Add Webcam Mods to Audio and Video Tools (EN/ZH/JA/KO)" --body "Adds Webcam Mods, an open-source command-line tool and menu bar app for background blur, background replacement and face framing in call apps. I'm the developer. Free, GPL-2.0. Needs Apple silicon, macOS 13 or newer, and OBS for the virtual camera. The menu bar app is self-signed, not notarized. The translations were AI-assisted; corrections welcome."
```
