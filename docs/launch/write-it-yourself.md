# Show HN and r/commandline: facts, not drafts

Both places ban AI-written posts. An AI agent wrote this file, so **do not paste any sentence from it**. Write the title, the text and every reply yourself.

## Show HN

- **When:** Wed Jan 20, morning US Eastern, only if you can answer for two hours
- **Where:** https://news.ycombinator.com/submit
- **Link:** `https://github.com/hamidzr/webcam-mods`. Show HN says "Don't post landing pages".
- **Image:** none
- **Rules, read live 2026-12-26:** [Guidelines](https://news.ycombinator.com/newsguidelines.html): "Please don't put generated text in HN posts." and "Don't post generated text or AI-edited text." [Show HN](https://news.ycombinator.com/showhn.html): it must be something you worked on personally, people must be able to try it, and "Please don't ask friends to upvote or comment." The title starts with "Show HN".
- A new version number alone is not enough for a Show HN. "A major overhaul is probably ok."
- **Posted before:** the repository was submitted in March 2024 as a Linux face-tracking camera and got 2 points. The Mac app, Homebrew install and background effects make a fair second try.

## r/commandline

- **When:** Wed Jan 27, morning US Eastern
- **Where:** https://www.reddit.com/r/commandline/submit
- **Link:** `https://latentbyte.com/products/webcam-mods?utm_source=reddit_commandline&utm_medium=post`, plus the GitHub address
- **Image:** a recording of your own terminal, or `images/commands-1600x900.png`
- **First:** agree to the rules once on the new Reddit site, or the post is removed. The sidebar says so.
- **Rules** ([copy, 2026-12-24](https://rankhog.com/subreddits/commandline); check the [live page](https://www.reddit.com/r/commandline/about/rules)):
  - "Post text or titles generated with AI are strictly prohibited."
  - If AI wrote part of the code, the post needs a note such as "This software's code is partially AI-generated". Low-quality or unreviewed AI projects are banned.
  - The project must be older than 30 days. The repository dates from April 2020.
  - Say what kind of software it is and which other tools do something similar. Names are below.

## What only you can write

- Why you started it in 2020 and which calls you use it on
- What happened in your camera check: the app, the Mac, what looked wrong
- How much of the code AI agents wrote. Expect the question and answer it straight.

## Facts you can use, checked 2026-12-26

- Commands: `bg-blur`, `bg-swap --img-path FILE`, `track-face --blur`, `crop-cam`, `share-screen`, `doctor`. Add `--output preview` for a window with no virtual camera.
- Settings come from flags, then environment variables, then defaults. Saved profiles run from the command line. The running program reads `record`, `stop`, `replay` and `reset` on standard input, but not with `--no-controls` or during face tracking.
- Models: MediaPipe, with Apple Vision as an option on Macs. They are downloaded once and checked against fixed checksums. No code uploads video.
- On Apple silicon it times GPU against CPU on first use of each model and uses the GPU only if it is over 5% faster in every round.
- Output: OBS Virtual Camera on macOS, v4l2loopback on Linux.
- Python 3.14, with an optional SwiftUI menu bar app. GPL-2.0. Free, with an optional tip.
- Install on a Mac: `brew install latentbyte/tap/webcam-mods`

## Say the limits before someone else does

- Needs OBS installed on a Mac. Apple silicon only, macOS 13 or newer.
- Slow Homebrew install on macOS 13 and 14.
- Menu bar app is self-signed, not notarized.
- Linux has not been tested with a real camera on 0.4.1. If that is still true on the day, say it in the post.
- Default 640x480. Quality at 720p, with moving hair or in low light, has not been measured.

## Similar tools, for the comparison

- Linux: [Linux-Fake-Background-Webcam](https://github.com/fangfufu/Linux-Fake-Background-Webcam) (1,705 stars; blurs and replaces backgrounds, and works on demand; Webcam Mods credits it for that idea), [Webcamoid](https://alternativeto.net/software/webcamoid/)
- Mac: [PrismCam Studio](https://github.com/prismcam-studio/prismcam-studio) (GPLv3, its own virtual camera, macOS 14 or newer; very new, first published December 2026), and the background effects built into macOS
- Both: OBS with a background removal plugin
