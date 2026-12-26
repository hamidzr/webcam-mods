# r/coolgithubprojects

**When:** Wed Jan 13, morning. **Your time:** 4 minutes, then replies.

**Where:** https://www.reddit.com/r/coolgithubprojects/submit

## Rules

- "Whether you want to share you own project or simply some cool findings, /r/coolgithubprojects is the right place." Projects must be hosted on GitHub. Suggested title format: "[Desc] - [Suggested title]". ([Archive, 2026-08-02](https://web.archive.org/web/20260802121714/https://old.reddit.com/r/coolgithubprojects/))
- Reposts are allowed after six months, if something new was added.
- No written rule about AI text was found ([copy](https://rankhog.com/subreddits/coolgithubprojects), rules last verified there 2026-10-07). Look at the [live rules](https://www.reddit.com/r/coolgithubprojects/about/rules) before you post.

## Paste

**Type:** image post with `images/commands-1600x900.png`, or your own capture.

**Title:**

```text
Blur, replace or auto-frame your webcam from the terminal, in any app that accepts a virtual camera - Webcam Mods
```

**Text, or first comment if the form takes no text with an image:**

```text
Webcam Mods is my open source tool that gives every call app the same camera effects, as long as the app accepts a virtual camera.

You run one command, leave the terminal open and pick the virtual camera in your call app:

webcam_mods bg-blur
webcam_mods bg-swap --img-path study.jpg
webcam_mods track-face --blur

To see it without setting up a virtual camera, add --output preview and it opens a window instead.

Video is processed on your machine. The only download it makes is the MediaPipe models, on first use.

What you should know first:
- Mac: Apple silicon, macOS 13 or newer. Calls need OBS installed for its virtual camera, but OBS doesn't have to stay open. On macOS 13 and 14 the Homebrew install is slow.
- Linux: it builds from source and uses v4l2loopback. I haven't tested that path with a real camera on this release, so reports are welcome.
- Windows: not verified.
- The default picture is 640x480. There's no list of tested call apps yet.

Free, GPL-2.0, Python. There's an optional menu bar app for Mac. It's self-signed, not notarized by Apple.

Code: https://github.com/hamidzr/webcam-mods
Install steps: https://latentbyte.com/products/webcam-mods?utm_source=reddit_coolgithub&utm_medium=post
```

## Likely questions

**macOS already has background blur. Why this?** If the system effects do what you need, use them: Portrait blur, backgrounds on newer macOS versions, and Center Stage framing on supported cameras. This adds a command you can script, saved profiles, framing with adjustable zoom on any camera the program can open, and green screen.

**Why does it need OBS?** It sends the picture to the camera extension that OBS installs, instead of shipping its own.

**How good is the edge around hair?** Look at the picture: there is a faint halo. Moving hair and hands have not been measured.

**Did AI write this?** Answer for yourself. The post was drafted by an AI agent.
