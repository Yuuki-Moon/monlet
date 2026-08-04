# PRIOR-ART.md — why this exists when other tools already do something similar

> Salvaged from the pre-M2 `NEXT-STEPS.md`, which was otherwise obsolete once
> M1 finished. Kept because **M11 requires a README section answering "why not
> just use Deskreen or KDE Connect?"** and this is the only place that answer
> is written down with sources.

---

## Am I reinventing the wheel?

Partly. The honest answer is more useful than a reassuring one.

### Deskreen already does most of the pitch

Deskreen is free and open source, makes any device with a web browser a second
screen over Wi-Fi/LAN, and runs on Linux, Windows and macOS. QR code, browser
client, nothing installed on the tablet — that is monlet's elevator pitch almost
word for word.

> Sources: <https://github.com/pavlobu/deskreen> · <https://deskreen.com>

### But there is a gap, and it is exactly this project's

To **extend** rather than **mirror** a screen, Deskreen requires a physical
**Display Dummy Plug** — a small hardware device plugged into HDMI or
DisplayPort so the computer believes a monitor is attached. Deskreen's developer
specifically wanted a dummy-plug-free solution and could not work out how to do
it.

That is what monlet solves. `krfb-virtualmonitor` creates the fake monitor *in
software*. No hardware, no purchase.

### The closer competitor is already inside KDE

KDE Connect has a `virtualmonitor` plugin that uses other KDE Connect devices as
external displays. It uses `krfb-virtualmonitor` to create the display and
requests that a URL be opened on the other device — **the same underlying tool
monlet uses.**

> Source: <https://invent.kde.org/network/kdeconnect-kde/-/tree/master/plugins/virtualmonitor>

Two things separate it from monlet: it needs KDE Connect paired on the tablet
rather than just a browser, and it has a rough history — including a "server not
found" failure where the bug reporter had to locate the bug in the source
themselves, and users who found the button in the UI and could not work out how
to use it.

### The verdict

**The premise is not new. This specific combination is:** software-only extend
+ plain browser client + CLI-first with a recovery command. Nobody is sitting
exactly there.

### Where the gap is widest: upcycling an old device

The browser-only requirement looks like a minor convenience until the client is
an **old** tablet or phone being given a second life as a permanent second
screen. Then it becomes the whole argument:

- **KDE Connect** needs its app installed and paired. Old devices are frequently
  stuck on an OS version that current app builds no longer support — so the
  requirement is not "install an app", it is "own a device new enough to run
  it". A browser has no such floor.
- **Deskreen** would work as a client here, but still needs the dummy plug on
  the host to extend rather than mirror.

An old device is also the case where monlet's measured ~15 fps stops being a
compromise — nobody is watching video on a decade-old tablet. It only has to
render a terminal or a documentation page, which it can do indefinitely while
sitting on a charger.

See `docs/DECISIONS.md` D17. It adds no new requirements; it explains why
several existing ones are non-negotiable.

### What the user actually concluded (M1 Block 0, verified)

From `RESEARCH.md`:

- Deskreen mirroring quality: workable
- Deskreen software-only extend: **not possible**
- KDE Connect requires an app on the client, which does not meet the
  requirement of "just a browser"
- **"I'm building this because the existing tools are unable to do what I
  need."**

That sentence is the project's justification, and it was written before any code
existed.

---

## The kill condition — decided in advance

Written down before there was anything to be emotionally invested in.

> **If Path B turns out to be required *and* the screencast portal prompts for
> permission on every single launch, the zero-friction premise is dead** — the
> result would nag on every use, which is the exact thing this project exists to
> avoid.

**Status after M1: not triggered.** Path A cleared the bar (~15 fps, usable for
reading code), so the portal question never arose. Path B — and therefore this
kill condition — is only back on the table if video support ever becomes a real
requirement. See `RESEARCH.md` "Block E".

Knowing the exit condition in advance is what separates a project that gets
finished from one abandoned guiltily six weeks in.

---

## A note on the estimates

`docs/ROADMAP.md` estimates ~27–39 sessions. Treat that as a shape, not a
promise. M4 and M6 are most likely to overrun, because they are where
`krfb-virtualmonitor` either cooperates or does not.

**If the estimates turn out wrong, update the roadmap rather than quietly
falling behind it.** An honest plan beats a flattering one, and the roadmap has
a table for exactly this.
