# Launch kit: Webcam Mods

Written 2026-12-26 for release 0.4.1. Nothing here has been posted. Goal: more people reaching the [product page](https://latentbyte.com/products/webcam-mods) and trying the preview command.

## Who wants this

- **Mac users who want blur, a replaced background or face framing in call apps that don't build it in**, as long as the app accepts a virtual camera. They search "Snap Camera alternative", "Camo alternative" and "virtual camera Mac". AlternativeTo and Mac app lists answer those searches.
- **Terminal users** who want a camera effect they can start from a script. The macOS projects our searches turned up describe themselves as apps, so lead with the command line.
- **Linux users.** They have asked the same thing for years ([Fedora forum, 2022](https://discussion.fedoraproject.org/t/webcam-background-removal/64872)). See "Linux waits" below.

## Do this first: Sunday, December 27

**Real-camera check, 10 minutes.** Release 0.4.1 has never been run with a real camera, and every place below sends strangers to it. Run it from the checkout, so an older installed copy is neither used nor changed.

```sh
cd ~/projects/webcam-mods
just run doctor
just run bg-blur --output preview --no-controls
just run bg-blur --no-controls
```

Run these one at a time. Pick your camera by number if asked. Escape closes the preview, and Ctrl-C stops the last command.

Pass means: the preview shows you with a blurred background, and with the last command running a real call app shows the same picture when you pick OBS Virtual Camera. Write down the app and the macOS version. If it fails, post nothing and send the output to an agent.

This does not test the Homebrew install. A second Mac with Apple silicon would, if you have one.

## Then, in this order

| # | Place | When (US Eastern) | Your time | File |
| --- | --- | --- | --- | --- |
| 1 | open-source-mac-os-apps list on GitHub | Mon Dec 28, any time | 3 min | [github-lists.md](github-lists.md) |
| 2 | awesome-mac list on GitHub | Mon Dec 28, any time | 3 min | [github-lists.md](github-lists.md) |
| 3 | r/coolgithubprojects | Wed Jan 13, morning | 4 min | [reddit-coolgithubprojects.md](reddit-coolgithubprojects.md) |
| 4 | AlternativeTo | Sun Jan 17, any time | 8 min | [alternativeto.md](alternativeto.md) |
| 5 | Show HN, **write it yourself** | Wed Jan 20, morning | 30 min to write, then 2 hours of replies | [write-it-yourself.md](write-it-yourself.md) |
| 6 | r/commandline, **write it yourself** | Wed Jan 27, morning | 20 min to write, then replies | [write-it-yourself.md](write-it-yourself.md) |
| 7 | Terminal Trove | Sat Jan 30, any time | 8 min | [terminal-trove.md](terminal-trove.md) |

The writing times are estimates.

**If you do only one, do number 1.** The list has 52,500 stars and 1,450 apps, and none of them mentions a webcam or virtual camera. It merged 273 pull requests in the last 30 days and has 334 open. The entry stays up after the day you add it. awesome-mac is bigger (121,800 stars) and merged more than 330 in the same 30 days, often the newest ones, but 3,339 requests are open there and it already lists another virtual camera.

## Before every post

- Open the live rules first. Reddit blocks automated reads, so its rules here come from dated copies. If the live page differs, it wins.
- Post only when you can answer comments for the next couple of hours. Never ask for votes.
- These drafts were written by an AI agent. Change them until they sound like you.
- This repository is public, so anyone can read this folder.

## Say these limits plainly

- On a Mac it needs Apple silicon, macOS 13 or newer, and OBS 30 or newer for its virtual camera. OBS does not have to stay open.
- On macOS 13 and 14 the Homebrew install is slow, because Homebrew has no ready-made Python 3.14 or uv there.
- The menu bar app is self-signed, not notarized by Apple. The Homebrew cask clears the quarantine flag so it can open.
- There is no published list of tested call apps. After the check you can name the one you used.
- Linux needs a v4l2loopback device you load yourself. Windows is unverified.
- Default picture size is 640x480.

## Linux waits

The Linux build has not been accepted with a real camera and a real v4l2loopback device. Linux forums are the best audience for the idea and the worst place to learn it is broken, so all of them are left out for now. Someone with a Linux desktop and a webcam can clear this in about 15 minutes with the README steps. Then these open up:

- [!linux@lemmy.ml](https://lemmy.ml/c/linux), 69,900 subscribers. Rules read live: "Posts must be relevant to operating systems running the Linux kernel." The site also says "No Ads / Spamming", so one post, with the source link.
- [v4l2loopback wiki](https://github.com/v4l2loopback/v4l2loopback/wiki), which has a list of examples and says "feel free to add new examples".
- r/linux, only if you already take part there. A copy checked 2026-12-13 says "No more than ten percent of your posts should be your own content".
- The comments on [FOSS Linux's Ubuntu webcam guide](https://www.fosslinux.com/46258/webcam-software-ubuntu-linux.htm), updated June 2026. It asks readers for their setup.

## Which post worked

Links to the product page carry `utm_source`. In the site analytics, filter the page to `/products/webcam-mods` and read the sources:

| Place | `utm_source` or referrer |
| --- | --- |
| GitHub lists | referrer `github.com` (the list entries use the plain address) |
| r/coolgithubprojects | `reddit_coolgithub` |
| AlternativeTo | referrer `alternativeto.net` |
| Show HN | referrer `news.ycombinator.com`, if you link the page in your text |
| r/commandline | `reddit_commandline` |
| Terminal Trove | referrer `terminaltrove.com` |

The repository's [traffic page](https://github.com/hamidzr/webcam-mods/graphs/traffic) shows visits that go straight to GitHub, for the last 14 days only. It had 73 stars on 2026-12-26.

## Images

| File | Use |
| --- | --- |
| [commands-1600x900.png](images/commands-1600x900.png) | Reddit, Terminal Trove, AlternativeTo |
| [app-window-1600x1455.png](images/app-window-1600x1455.png) | AlternativeTo |
| [face-tracking-1441x513.png](images/face-tracking-1441x513.png) | Spare, for replies about framing |
| [icon-512x512.png](images/icon-512x512.png) | AlternativeTo |

The pictures are real program output made from a public-domain NASA portrait, not from a camera. Say so if asked. NASA portraits must not suggest that the person endorses a product, so a capture of yourself from the camera check would be better everywhere. A short GIF of you running the command would be better still.

## Left out, and why

| Place | Rule or reason | Read |
| --- | --- | --- |
| r/opensource | Rules reported in late October bar projects made with AI help and ask for about three contributors | [News report](https://winbuzzer.com/2026/10/27/reddits-open-source-forum-bans-ai-assisted-projects-xcxwbn/), not the rules page |
| r/macapps | One app per developer every 30 days, and that slot is in use. It also wants a trust signal such as 100 GitHub stars; this has 73. Apps below that bar can go in its monthly App Pile; check first whether that counts toward the 30 days | [Copy, 2026-11-19](https://agentagency.si/subreddits/r/macapps) |
| Product Hunt | No free date in January, and a terminal command plus an OBS setup is a weak fit there | Judgement |
| Lobsters | Invite only, and new users "are not allowed to submit self-promo" | [Live](https://lobste.rs/about), 2026-12-26 |
| awesome-cli-apps-in-a-csv | Takes new tools, but merged nothing in the last 30 days and has 587 open requests | GitHub, 2026-12-26 |
| OBS forum and r/obs | This is not an OBS plugin, and I could not read either rules page | Not read |
| Fedora forum thread | Last reply seen is from 2022, and Linux waits | Live, 2026-12-26 |
