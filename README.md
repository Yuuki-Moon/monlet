# monlet

Turn a phone or tablet's web browser into a **wireless second monitor** for
KDE Plasma, over your local network.

You drag a window onto the virtual screen on your PC; it shows up on your
tablet. No app to install on the tablet — just a browser.

> **Status: early development. Not usable yet.**
> See [`docs/ROADMAP.md`](docs/ROADMAP.md) for exactly what works and what
> doesn't. Nothing here is ready for anyone else to run.

---

## What it is

- **Viewport only.** The tablet displays; it does not control. No mouse or
  keyboard input travels back to the PC.
- **LAN only.** Same Wi-Fi network. No internet relay, no VPN, no NAT traversal.
- **No audio.** Deliberately, permanently out of scope.
- **One client device** per virtual screen.

Primary use case: keeping code, a terminal, or documentation open on a second
screen.

### Upcycling an old device

A specific case worth calling out: **giving an old tablet or phone a permanent
second life as a dedicated wireless second screen.** A device too slow to be a
usable tablet any more is still perfectly good at displaying a static terminal
or a documentation page — it only has to decode a video stream in a browser, and
it can stay propped up next to the monitor on a charger indefinitely.

Several design choices exist specifically to make that work:

- **Nothing to install on the client** — old devices often can't run current app
  store builds, or are stuck on an OS version nobody ships for any more. A
  browser is the lowest common denominator and it doesn't age out.
- **Stable URL and port across restarts** — bookmark it once on the old device.
- **Remembered device** — it reconnects by opening the same page, with no QR
  scan and no PIN, even after the PC restarts.
- **Screen Wake Lock** — an old tablet dimming every 30 seconds makes a second
  monitor useless.
- **~15 fps is fine for this** — the target is reading code and docs, not video.

The natural end state is that you open the bookmark once, leave the device on a
stand, and it just works from then on.

## Support this project 💛

monlet is free, and always will be. If it saved you the price of a HDMI dummy
plug (or an old tablet from a drawer), consider tossing a coffee's worth of
support this way — no pressure at all, just a nice thing to do.

- ☕ **Ko-fi:** <!-- TODO: ko-fi.com/<you> -->
- 🇧🇷 **Pix (Brazil only):** <!-- TODO: your Pix key or QR code -->

## Requirements

| | |
|---|---|
| Desktop | KDE Plasma 6 |
| Session | **Wayland only** — `krfb-virtualmonitor` refuses to start on X11 |
| GPU | AMD or Intel. NVIDIA is not supported. |
| Client | Any device with a modern browser |

The Wayland requirement is not a preference. It was measured — see
[`RESEARCH.md`](RESEARCH.md).

## Why not just use Deskreen or KDE Connect?

Short answer: Deskreen needs a physical HDMI dummy plug to *extend* rather than
mirror, and KDE Connect needs its app paired on the tablet instead of just a
browser. The longer, sourced answer is in [`docs/PRIOR-ART.md`](docs/PRIOR-ART.md).

## Documentation

| File | What's in it |
|---|---|
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | The source of truth: what's done, what's next |
| [`docs/BRIEF.md`](docs/BRIEF.md) | The full specification |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | Every significant decision and why |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | Module boundaries and data flow |
| [`RESEARCH.md`](RESEARCH.md) | Hands-on measurements from real hardware |

## Continuing development on another machine

Everything the project needs is in this repo — nothing else to sync by hand.
The one thing that can never live in a file, on principle, is your GitHub
login.

```
git clone https://github.com/Yuuki-Moon/monlet.git
cd monlet
gh auth login   # one-time per machine; never stored in the repo
make doctor     # checks the machine is ready, builds the venv if missing
make check      # format, lint, test — should be green
```

`make doctor` is read-only aside from building `.venv/` (identical to `make
venv`). It never runs `sudo` and never installs a system package on its own —
if something's missing it prints the exact command to run yourself.

## License

**GPL-3.0-or-later.** See [`LICENSE`](LICENSE).

Free to use, free to modify, and derivative works must stay under the same
licence.

One caveat for contributors: this project vendors [noVNC](https://novnc.com),
which is **MPL-2.0**. Those files keep their MPL-2.0 headers and stay MPL-2.0
even inside this GPL project. Do not strip the licence header from any vendored
file. See `docs/DECISIONS.md` for the full reasoning.
