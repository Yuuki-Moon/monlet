# Project Brief: Wireless Virtual Second Monitor for KDE Plasma

> **This file lives at `docs/BRIEF.md` in the project root.** Don't paste it into
> a prompt — reference it with `@docs/BRIEF.md`. See `START-HERE.md` for the
> short kickoff prompts that point at this file.

## 0. Read this first — who you are working with

I am a **hobbyist coder with below-average experience and no formal training.**
This is the single most important constraint in this document, and it outranks
cleverness, performance, and feature completeness.

Concretely, this means:

- Every file must be short enough to read in one sitting. **Hard cap: 250 lines
  per file.** If a file exceeds this, split it.
- Prefer boring, obvious code over idiomatic-but-dense code. No metaclasses, no
  decorators I'd have to look up, no clever one-liners, no monkey-patching.
- Every non-obvious line gets a comment explaining *why*, not *what*.
- When you introduce a concept I probably don't know (IPC, D-Bus, PipeWire,
  polkit, systemd units), **explain it in two or three plain sentences before
  using it.**
- If two approaches exist and one is 20% better but 200% harder to understand,
  **choose the easier one and tell me what I gave up.**
- Never generate more than one module at a time. I need to read and understand
  each piece before we move on.

---

## 1. What we are building

A zero-friction utility for Linux/KDE Plasma that turns a phone or tablet's web
browser into a **wireless secondary monitor** over the local network.

You drag a window onto the virtual screen on your PC; it shows up on your tablet.
That's it.

**Explicitly in scope:**
- Viewport only — the tablet **displays**, it does not control. No mouse or
  keyboard input from the client back to the PC.
- No audio, at all. Do not implement it even if trivial.
- LAN only. Same Wi-Fi network. No VPN, no internet relay, no NAT traversal.
- One client device per virtual screen.
- Primary use case: **reading code / having a terminal or docs open.**
  Secondary: occasional YouTube playback (nice-to-have, not a blocker).
- **Named use case — upcycling an old device.** Giving an old tablet or phone a
  permanent second life as a dedicated wireless second screen, left on a stand
  and a charger. This adds **no new requirements** — it is the case that
  justifies several already on the list (browser-only client, stable URL,
  remembered device, wake lock, the 15 fps floor). See `docs/DECISIONS.md` D17.
  Do not build device profiles or a kiosk mode for it.

**Explicitly out of scope (do not build, do not design for):**
- Audio, input injection, remote/internet access, multi-user, NVIDIA support,
  config profiles, mobile native apps.

**Structure for, but do not implement:**
- Multiple simultaneous virtual screens (design the data structures so a second
  screen is an easy addition later, but ship with exactly one).
- Adaptive bitrate / quality switching (pick one sensible fixed setting for MVP,
  but put it behind a config value rather than hardcoding it inline).
- Additional auth mechanisms beyond the PIN (keep the auth check in its own
  module so it can be swapped).

---

## 2. Target system (assume all of this is true)

| Property | Value |
|---|---|
| Desktop | KDE Plasma 6 |
| Session | **Wayland only** — settled by M1, not a preference. `krfb-virtualmonitor` refuses to start on X11 (`Virtual Monitors are only supported on Wayland`). Do not write X11 code. |
| GPU | AMD. No NVIDIA support required. Intel only if free. |
| Physical monitors | **At least one is always connected.** Possibly several. This is never a truly headless machine. |
| Session state | A normal user is always logged in with a live Plasma session. |
| Distros to support | Debian-based, Fedora-based, Arch-based |
| Architectures | x86_64 mandatory. ARM as a bonus if free. RISC-V only if trivial. |
| Client devices | Phones and tablets, modern mobile browsers |

---

## 3. Pre-loaded research — do NOT re-derive this

I already did this research. **Read it and trust it.** Do not spend tokens
re-discovering these facts.

Where my `RESEARCH.md` (from my own hands-on testing) contradicts anything in
this section, **my measurements win** — this section is desk research, that one
is my actual machine. Say out loud when they disagree.

> **M1 is done, and it settled several of the open questions below.** Read
> `RESEARCH.md` alongside this section. In particular: §3.3's framerate risk and
> §3.4's Path A/B choice are **resolved** (Path A, ~15 fps, video unwatchable),
> §3.5's X11 path is **dead** (krfb-virtualmonitor refuses to run on X11), and
> §3.6's details were **confirmed accurate**. `RESEARCH.md` also documents
> several pitfalls this section never anticipated — an 8-char VNC password cap,
> the VNC port listening on `0.0.0.0`, and the real cause of the invisible
> cursor.

### 3.1 DE-agnostic is off the table

There is no universal Wayland protocol for *creating* a virtual monitor. Each
compositor does it privately and incompatibly:

- **GNOME/Mutter** has its own headless backend and virtual-monitor flags, and
  exposes virtual monitors as PipeWire streams via a private D-Bus API.
- **wlroots** compositors (Sway, etc.) use `wlr-output-management`, which is a
  wlroots-specific experimental protocol, not a Wayland standard.
- **KDE/KWin is not wlroots-based**, so wlroots tooling — including `wayvnc` —
  does not work on KDE at all.

**Decision: lock to KDE Plasma. Do not attempt DE-agnosticism.** Do not add
abstraction layers "in case we support GNOME later." We won't.

### 3.2 The KDE building blocks

- **`krfb-virtualmonitor`** (from the `krfb` package) creates a virtual monitor
  on KDE Plasma and serves it over VNC. Requires a running Plasma session.
  Signature: `krfb-virtualmonitor --resolution WxH --name NAME --password PASS --port PORT`.
  `--password` and `--port` are required arguments even if you don't use its VNC.
- **`kscreen-doctor`** (from the `kscreen` package) adjusts the resolution,
  refresh rate, scale, and position of that virtual output after creation.
  `kscreen-doctor -o` lists outputs; `kscreen-doctor -o -j` gives JSON.
- **`krdp` is NOT usable here.** It mirrors an existing screen and does not
  support headless/virtual sessions. Do not use it.

### 3.3 The critical known risk — VERIFY THIS BEFORE ARCHITECTING

Two independent reports to be aware of:

1. **Framerate cap:** At least one user reports `krfb-virtualmonitor`'s built-in
   VNC output appears locked to a very low framerate regardless of resolution or
   compression settings, suggesting a hardcoded limit rather than a bandwidth
   issue. If true, the simple VNC path is fine for reading code but bad for video.
2. **Capture layer mismatch:** `krfb-virtualmonitor` outputs exist at the
   **Wayland compositor level, not the DRM/KMS level.** Capture tools defaulting
   to KMS capture (e.g. Sunshine) cannot see them and must be switched to KWin
   capture mode. Any capture approach we choose must go through KWin/portal, not
   KMS.

**This risk determines the whole architecture, so it gets resolved first.**
See Phase 0.

### 3.4 Two candidate streaming paths

**Path A — Simple (preferred if framerate is acceptable):**
```
krfb-virtualmonitor  →  its own VNC port  →  websockify  →  noVNC in browser
```
Almost no custom code. noVNC is a mature HTML5 VNC client; websockify bridges
raw TCP VNC to WebSockets. This is maximum "don't reinvent the wheel."

**Path B — Fallback (if Path A framerate is unusable):**
```
krfb-virtualmonitor (output creation only, ignore its VNC)
  →  xdg-desktop-portal-kde ScreenCast → PipeWire
  →  GStreamer (pipewiresrc → encode)
  →  MJPEG-over-HTTP or WebRTC to browser
```
More code, better video, more moving parts. Note the portal normally shows a
user-approval dialog; the ScreenCast portal interface supports a persist mode
and restore token (v4+) to avoid re-prompting every launch — investigate this if
we go down Path B.

### 3.5 X11 path (only if we choose X11)

The X11 approach is unrelated to everything above: generate a modeline with
`gtf`, register it with `xrandr --newmode` / `--addmode`, assign it to an unused
output, then capture with `x11vnc`. **EDID injection and modelines are X11-only
techniques — never apply them to a Wayland session.**

### 3.6 Concrete details found in the wild — save yourself the debugging

These come from someone who actually got this working. Trust them over guesses,
but verify against my `RESEARCH.md`.

**`kscreen-doctor` mode syntax has two different formats and mixing them fails:**
- `addCustomMode` takes **dots**: `output.NAME.addCustomMode.1920.1080.60000.full`
  — note the refresh rate is in **mHz**, so 60 Hz is `60000`.
- `.mode.` takes the **conventional format**: `output.NAME.mode.1920x1080@60`
- **`addCustomMode` only registers a mode — it does not switch to it.** You
  always need a `.mode.` call afterwards.

**KDE needs a moment.** After launching `krfb-virtualmonitor`, wait a few seconds
before the output is registered and addressable by `kscreen-doctor`. Don't
race it — poll for the output name rather than sleeping blindly, but expect a
delay of a couple of seconds.

**If we use a systemd unit, it MUST be a user service, never a system service.**
A system service has no access to `$WAYLAND_DISPLAY` or `$XDG_RUNTIME_DIR`, so
`krfb-virtualmonitor` cannot connect to KWin at all. This is a hard constraint
on the M10 packaging design.

**Fractional scaling** for non-integer scale values requires "Allow fractional
scaling" to be enabled in System Settings → Display & Monitor. Relevant if
tablet sizing ever wants a 1.5 scale.

### 3.7 Privilege escalation

`pkexec` is the right tool, but **ship a proper polkit `.policy` XML file**
declaring a named action, rather than calling `pkexec apt install foo` with a
shell string. Raw `pkexec <arbitrary command>` is the pattern implicated in past
polkit privilege-escalation CVEs (notably CVE-2021-4034 / PwnKit), and a named
policy action is auditable and reviewable.

Concretely: our installer helper is **one fixed script at a fixed path**, the
`.policy` file authorizes exactly that script, and the wizard triggers it via
`pkexec /path/to/our-installer`. Nothing user-controlled is ever interpolated
into a pkexec command line.

---

## 4. Recommended tech stack (confirm with me before proceeding)

**Language: Python 3.11+.**

Rationale, given that maintainability-by-a-beginner is the top constraint:
- By far the most readable option; I can actually maintain it.
- KDE already ships Qt, so the tray icon costs us little.
- All of the real work is orchestrating existing binaries — Python's
  `subprocess` is the clearest way to express that.
- Downside I'm accepting: not a single static binary, so packaging is slightly
  more work. Acceptable for a personal tool.

Suggested libraries (keep this list as small as you can justify):
- `argparse` (stdlib) — CLI
- `asyncio` (stdlib) — daemon event loop
- `aiohttp` — the small web server serving the client page
- `segno` — pure-Python QR code, renders ASCII directly in the terminal, zero
  C dependencies
- `PyQt6` or `PySide6` — **tray process only**, in a separate process
- External binaries orchestrated via subprocess: `krfb-virtualmonitor`,
  `kscreen-doctor`, `websockify`, and (Path B only) `gst-launch-1.0`

**Tell me if you disagree with this stack and why, before writing any code.**

---

## 5. Architecture requirements

### 5.1 Three processes, not one

This is important and non-negotiable:

- **`monletd` — the daemon.** No GUI, no Qt import, ever. Runs the virtual
  screen and the web server. Must be fully controllable over SSH/TTY.
- **`monlet-tray` — the tray icon.** A thin Qt process that talks to the daemon
  over a Unix domain socket. Can be killed or absent without affecting the daemon.
- **`monlet` — the CLI.** Sends commands to the daemon over the same socket.

Why: if the tray were part of the daemon, `--recover` over SSH would need a
graphical session to work — which defeats the entire purpose of the recovery
command. Keeping them separate is what makes recovery reliable.

### 5.2 Commands

| Command | Behaviour |
|---|---|
| `monlet` | Toggle: start if stopped, stop if running |
| `monlet on` | Start daemon in background, print QR + URL + PIN, detach, exit |
| `monlet off` | Graceful stop: tear down virtual output, clean up, exit |
| `monlet status` | Report state, PID, resolution, connected client. Read-only, touches nothing |
| `monlet forget` | Clear the remembered device (§5.6). Next connection needs the PIN again. |
| `monlet config` | Launch interactive wizard (also aliased `configure`, `--config`) |
| `monlet --recover` | Emergency: force-kill everything, restore original display config, print concise log. **Must work over SSH with no graphical session.** |

### 5.3 The recovery mechanism (design this carefully)

**Before touching anything**, the daemon writes a snapshot of the current
display configuration (`kscreen-doctor -j`, plus the list of PIDs it spawns)
to a fixed, predictable path — e.g. `/run/user/<uid>/monlet/state.json` with a
copy in `~/.local/state/monlet/`.

> **Correction, M3 (2026-08-04):** the original wording here said
> `kscreen-doctor -o -j`. Measured directly: that combination prints valid
> JSON followed by extra ANSI-colored plain-text output (`Output: 1 HDMI-A-1
> ...`), which breaks a naive `json.load()`. **`kscreen-doctor -j` alone**
> (without `-o`) prints clean JSON with identical content and no trailing
> text — use that form. See `RESEARCH.md` for the verification.

`--recover` then:
1. Reads the snapshot (and works even if the daemon is dead or the file is
   partially written — handle corrupt JSON gracefully).
2. Force-kills all recorded PIDs, plus any stray `krfb-virtualmonitor` /
   `websockify` processes matching our naming convention.
3. Restores the recorded display configuration via `kscreen-doctor`.
4. Removes the virtual output.
5. Prints a short, plain-text log of exactly what it did.

`--recover` must have **no dependencies on the daemon being alive**, must not
import Qt, and must degrade gracefully at every step — if step 3 fails it still
attempts steps 4 and 5.

### 5.4 The tray menu

The tray icon is **clickable and shows a dropdown menu — nothing else.** No
window opens, ever. Clicking the icon does not toggle anything; it only opens
the menu.

Exactly four items, in this order:

| Item | Action |
|---|---|
| **Toggle** | Start or stop the virtual screen. Label reflects live state ("Turn on" / "Turn off"). |
| **Settings** | Opens the configuration wizard in a terminal window. |
| **About & Help** | Opens a terminal window showing program info: version, what it does, the CLI commands, config file location, log location, and the `--recover` command. Read-only, informational. |
| **Exit** | **Closes the program completely** — stops the daemon, tears down the virtual output, cleans up, then quits the tray. |

Notes:
- **Exit is a full shutdown, not just closing the icon.** This resolves the
  question I'd left open earlier. If the daemon is running when Exit is clicked,
  it goes through the same graceful teardown path as `monlet off`.
- **Settings** and **About & Help** both need a terminal emulator. Detect one
  from the list found during pre-flight research; if none is available, fall
  back to a notification telling me the command to run manually. Never fail
  silently.
- The tray process is still separate from the daemon (§5.1). Killing the tray
  process by other means (e.g. `pkill`) must **not** stop the daemon — only the
  Exit menu item does that.

### 5.5 Resolution, aspect ratio, and positioning

**Create-on-connect.** This is a deliberate change from the obvious design, and
it's the better one:

1. `on` starts the web server, prints the QR and PIN, and detaches. **No virtual
   monitor exists yet.**
2. The browser connects, authenticates with the PIN, and reports its screen
   dimensions and `devicePixelRatio` over a small control channel.
3. **Only then** is the virtual monitor created — at a resolution matching the
   client's actual aspect ratio.
4. If no client connects before the timeout, the daemon exits and **no virtual
   monitor was ever created.**

Why this shape: the aspect ratio is correct from the first frame instead of
snapping after a resize, nothing is left orphaned if I never connect, and it
touches my display configuration as few times as possible — which is the whole
safety story of this project.

**This does not make `on` blocking.** `on` returns immediately and detaches; the
*daemon* is what waits in the background. If I run `on` and walk away, nothing
hangs and nothing is left behind.

**Sizing rules:**
- Target roughly Full HD in the client's aspect ratio — cap the long edge at
  1920 so we're not encoding more pixels than a tablet can show.
- Round to a sane mode rather than using odd client-reported numbers directly.
- Keep a configurable fallback resolution for the case where the client fails to
  report.

**Positioning — treat it like a real monitor.** Nice to have, not required:
- The virtual output should appear in **System Settings → Display & Monitor**
  and be draggable/configurable there like any physical monitor.
- Default placement: to the right of the primary display.
- **If I've manually repositioned it in System Settings, don't fight me.** If
  pre-flight research shows KDE remembers the position across teardown and
  recreation, respect that and only set a position on first creation. If KDE
  does *not* remember, store my last-known position in our config and reapply it.
- Add a config option to disable position management entirely, so I can let KDE
  own it.

### 5.6 Client access, PIN, and the remembered device

**Two ways in: the PIN for a new device, and silent auto-entry for the last one.**

**For a new device (the pairing path):**
- Terminal prints an ASCII QR code plus the fallback URL `http://<ip>:<port>`.
- A **4-digit PIN** is displayed alongside. It is regenerated every run.
- The QR-encoded URL includes the PIN as a token, so scanning skips typing it.
- Manual URL entry prompts for the PIN.

**For the device that connected last (the remembered path) — this is a
requirement, not a nicety:**

> I want to open the same page on my tablet and be connected, with no QR scan
> and no PIN, even though the program has been restarted and is showing a new
> PIN in the terminal.

How it works:

1. When a device pairs successfully with the PIN, the server generates a
   **long random device token**, stores it in its own state file, and sets it in
   the browser (a cookie on our own page is the simplest mechanism — we serve
   the page, so we can read it back).
2. On any later connection, the browser presents that token. If it matches the
   stored one, **the client is admitted immediately** — no PIN prompt, no QR.
3. The terminal still prints a fresh QR and PIN every run, for pairing a
   *different* device. A returning known device simply bypasses it.
4. Because the URL and port are stable across restarts (§5.9), "the same page"
   really is the same page. **These two features depend on each other — a
   randomized port would break this entirely.**

**Rules that keep it simple:**

- **Exactly one remembered device at a time** — "the last device used". This
  matches the one-device-per-screen model and avoids any notion of a device
  list, which would be a whole feature on its own.
- **Pairing a new device with the PIN replaces the remembered one.** Simple,
  predictable, no management UI needed.
- **`monlet forget`** — a command that clears the remembered device, so the next
  connection needs the PIN again. Also expose it in the config wizard.
- **A config toggle to disable remembering entirely**, for when the tablet is
  shared or lent out. Default: on.
- Store the token in the app's own state directory, **not** in the display
  snapshot file — that file has to stay readable and rewritable by `--recover`
  in a broken-display emergency, and mixing auth state into it is asking for
  trouble.

**Interaction with create-on-connect (§5.5):** a remembered device connecting is
still "a client connected", so the virtual monitor is created at that moment as
normal. In practice this gives a nice flow — run the program, and if the tablet
already has the page open, the second screen simply appears.

**Be honest with me about the security tradeoff:** a token in a browser means
anyone holding that unlocked tablet can connect without the PIN. On a home LAN
with a personal tablet that is the right call and it's what I asked for. The
`forget` command and the config toggle are the mitigations. **Do not add
expiry, device fingerprinting, or a pairing-approval prompt** — those are the
kind of "safety" features that would make this annoying, which is the thing I'm
trying to avoid.

**Keep all of this — PIN check and token check both — in one small auth module**
so stronger auth can replace it later without touching anything else.

- **TLS: skip for MVP.** Plain HTTP. Leave a comment noting where TLS would be
  added. Do not build a certificate system.

### 5.7 Connection lifecycle

- **Before first connection:** web server up, no virtual monitor yet (§5.5).
- **On first connection:** create the virtual monitor sized to the client.
- **On disconnect:** keep the virtual monitor alive and keep serving the page —
  assume the same device is coming back after a Wi-Fi blip. Do not tear down on
  every dropped connection.
- **If no client connects within a configurable timeout:** exit cleanly and log
  why. Nothing was created, so nothing needs cleaning up.
- **If a connected client disappears and doesn't return within a longer
  timeout:** tear down the virtual monitor and log it. Make both timeouts
  configurable, with sensible defaults.

### 5.7a Performance target

**15 fps is acceptable. 30 fps is the goal. Above 30 is wasted effort — do not
optimize past it.**

This is a hard number for judging Path A vs Path B, and a hard ceiling on how
much complexity is worth spending. If Path A delivers 20 fps, ship Path A. If it
delivers 8, that's when Path B is justified. If something delivers 60, cap it and
spend the headroom on lower latency or lower CPU instead.

Latency target: under about 150 ms end-to-end. Above ~400 ms feels broken.

### 5.8 Dependency bootstrapping

- On startup, check for required binaries.
- If missing, detect `apt` / `dnf` / `pacman` and install via the polkit action
  described in §3.7 — GUI prompt, never a blocking terminal `sudo`.
- If polkit is unavailable (e.g. pure SSH session), **fall back to printing the
  exact command for me to run manually.** Never hang waiting for input that
  can't arrive.

### 5.9 Learned from other tools' failures

These come from real complaints against Deskreen, Weylus, spacedesk, and KDE
Connect's virtual monitor plugin. **Each is a specific thing to get right, not a
vague aspiration.**

| Feature | Why it's here | Cost |
|---|---|---|
| **Show the mouse cursor on the virtual screen** | A Deskreen user with a working extended screen reported not being able to see their cursor on it. For a viewport-only tool that's close to fatal — you move the mouse over there and lose it. Verify early that the capture path includes the cursor; if it doesn't, draw it client-side from reported coordinates. | Low–medium |
| **Reconnect that actually works** | The most damaging open bug against Deskreen (reported March 2026): after any accidental tab close or brief disconnect, the device gets permanently stuck and the session never recovers — the "re-initiate connection" button doesn't help either. Tablets sleep constantly. **Treat reconnect as a first-class path, not an error case, and test it by deliberately closing the tab.** | Medium |
| **Keep the tablet awake** | An old tablet dimming every 30 seconds makes a second monitor useless. Use the browser Screen Wake Lock API on the client page, with a config toggle. Nobody asks for this by name; everybody suffers it. | Very low |
| **Stable URL and port across restarts** | Users of these tools ask for a fixed connection address so they can bookmark it. Don't randomize the port; keep it in config. **The remembered-device feature (§5.6) depends on this** — a changing port breaks "just open the same page". | Very low |
| **Remember the last device** | A recurring request against these tools. **Now a hard requirement — see §5.6.** The last-used device reconnects by opening the same page, with no QR and no PIN, even after a restart. | Low–medium |
| **Specific firewall diagnostics** | Firewall blocking is the single most common "it doesn't work" cause across all of these, and Weylus's own docs warn that both the web server port *and* the websocket port need opening. If nothing connects within N seconds, print a message naming the port and the likely firewall command — not a generic timeout. | Low |
| **Quality adjustable without a full restart** | Deskreen has this and it's well liked. Quality already lives in config; expose it via `monlet config` if that's cheap. | Low |

**Known trap — test for it explicitly in M4.5.** A Deskreen user on Wayland found
that when the shared content wasn't being rendered on the visible workspace,
updates collapsed to roughly one frame per second. A virtual monitor's contents
may get the same treatment if the compositor decides nothing is watching. Put a
video on the virtual screen, switch your primary display to another activity or
workspace, and confirm the tablet still updates. If it doesn't, that's a
compositor-level problem to solve early, not a polish item.

**Deliberately still out of scope**, even though people ask: USB/wired transport,
touch input, stylus support, audio.

### 5.10 Structure for future desktop and display-server support

We build **only** the KDE backend. But the *shape* of the code must make adding
another one a matter of writing one new file, not refactoring everything.

**Two independent axes, two registries:**

```
src/monlet/display/           # how the virtual monitor is created
├── base.py                   # the interface — one small abstract class
├── registry.py               # detect environment, pick a backend
├── kde_wayland.py            # THE ONLY ONE IMPLEMENTED
├── kde_x11.py                # stub: clear "not supported" error
├── gnome_wayland.py          # stub
└── wlroots.py                # stub

src/monlet/capture/           # how pixels reach the browser
├── base.py
├── registry.py
├── vnc_novnc.py              # Path A
└── pipewire_gstreamer.py     # Path B — stub unless research says otherwise
```

**The display backend interface — keep it exactly this small:**

`is_available()` · `create(width, height)` · `destroy()` · `get_output_name()` ·
`set_mode(w, h)` · `set_position(x, y)`

> **CORRECTED 2026-08-05 (M4), was eight methods.** This list originally ended
> with `snapshot()` and `restore(snapshot)`. They were removed when the seam
> was actually built: `state.py` already captures and restores snapshots, it is
> what `--recover` depends on, and it was verified live twice by breaking a
> real display over SSH. Putting it behind the seam as well would give one job
> two code paths, and every backend's copy would be identical — which the
> paragraph immediately below names as the signal that an abstraction is wrong.
> See `docs/DECISIONS.md` D19. Corrected in place per D14.

If a backend seems to need a method the others don't, that's a signal the
abstraction is wrong — **tell me rather than widening the interface.**

**Detection** reads `XDG_CURRENT_DESKTOP` and `XDG_SESSION_TYPE` and selects a
backend. An unsupported combination produces **a clear message naming what was
detected and what is supported** — never a stack trace.

**The rule that makes this real, and it's enforceable:**

> **No KDE-specific string — `kscreen-doctor`, `krfb-virtualmonitor`, `kwin`,
> `plasma` — may appear in CODE anywhere outside `display/kde_*.py`, except in
> `state.py` and `recover.py`.**

Write a test that greps the source tree for those strings and fails if they
appear elsewhere. That one test is what keeps the abstraction honest as the
codebase grows. **Added during M4** — `tests/test_leak.py`. Same rule for
capture: no `websockify`, `novnc`, or `gstreamer` outside `capture/`.

> **CORRECTED 2026-08-05 (M4). The rule as originally written was never
> compatible with M3**, which shipped before the seam existed. Two deliberate
> narrowings, both pinned by their own tests:
>
> 1. **Comments and docstrings are exempt; only code is checked.** The rule is
>    about *coupling*. A comment explaining why the stop signal must be SIGTERM
>    and not SIGINT (measured, D5) is knowledge worth keeping, and deleting it
>    to satisfy a grep would make the codebase worse. The test uses Python's
>    tokenizer to strip comments and docstrings, so it cannot be fooled by a
>    `#` inside a string.
> 2. **`state.py` and `recover.py` are allowlisted by name.** They are the
>    `--recover` path, which must work on a bare SSH shell where
>    `XDG_CURRENT_DESKTOP` is unset — exactly as `WAYLAND_DISPLAY` was in D18,
>    a bug found by breaking a real display over SSH. Routing recovery through
>    `display/registry.py` would reintroduce that whole class of failure at the
>    precise moment things are already broken. A literal two-item list, so any
>    *new* leaking file still fails. See D20.

**What this does not mean:** don't write speculative GNOME or Sway code, don't
add config options for backends that don't exist, and don't let the interface
grow past those six methods. The stubs exist to hold the shape open and give a
good error message. Nothing more.

**On display managers (SDDM, GDM):** not part of this abstraction. They only
matter for autostart and session handling, which is a packaging concern in M10.

### 5.11 How modular, exactly — the balance rule

I want this modular enough to grow, and simple enough that I can still read it.
Those pull against each other, so here is the tiebreaker.

**Build extension seams, not abstraction layers.**

A *seam* is a boundary: one small interface, one file per implementation, one
registry function that picks one. That's it. An *abstraction layer* is a plugin
loader, a dependency-injection container, config-driven wiring, an event bus, or
a base class with hooks nobody calls yet. **Seams are welcome. Layers are not.**

**The rules, in priority order:**

1. **Rule of three, with one exception.** Don't abstract until there are three
   real cases — *or* one real case plus a concrete planned one. KDE now plus VM
   support planned justifies the display seam. A hypothetical USB transport
   justifies nothing; write it concretely if it ever happens.
2. **The cost ceiling.** A seam is allowed if it costs at most one extra file
   and about ten lines of indirection. If introducing it makes any *existing*
   file harder to read, it has failed and you should say so.
3. **Stubs are one-liners.** A stub raises a clear "not supported on X" error
   and nothing else. A stub containing speculative logic is worse than no stub,
   because it looks like working code.
4. **No config options for things that don't exist.** No `backend:` setting with
   one valid value, no feature flags for unwritten features.
5. **Concrete first, extract later.** In a codebase this small, pulling a seam
   out of working code is easy. Removing a wrong abstraction is hard, because by
   then things depend on its shape. **When you're unsure, write it concretely
   and tell me where the seam would go.**
6. **Simplicity wins ties.** If a modularity choice and my ability to read the
   code conflict, my reading wins. Say what I gave up and move on.

**The complete list of seams. There are four, and adding a fifth needs my
approval:**

| Seam | Why it earns its place |
|---|---|
| `display/` | KDE now, VM planned, other DEs possible |
| `capture/` | Path A vs Path B is a live decision |
| Auth (the PIN check) | Explicitly meant to be swappable later |
| Config | One place values are read, so adding a setting is a one-line change |

Everything else — the daemon, the CLI, the tray, the web server, the QR code —
is written **concretely, with no seam at all**, until there's a real second case.

### 5.12 Running inside a VM — a requirement, not a future feature

**Settled: the program must be able to run inside a virtual machine.** That
means the host desktop — KDE Plasma, this app, everything — is running in a
guest OS on a virtual GPU (virtio-gpu, QXL, VMware SVGA, VirtualBox).

**Your instinct is mostly right: little direct action is needed.** Here's the
reasoning, and the one place it does bite.

**Why creating the virtual monitor should just work.** `krfb-virtualmonitor`
outputs exist at the Wayland compositor level, not the DRM/KMS level (§3.3).
The compositor is inventing an output in software; it never asks the GPU to
drive a physical connector. A virtual GPU is therefore not obviously a problem
for the *creation* step. **This is a reasoned prediction, not a verified fact —
label it as such until it's tested.**

**Where it does bite: the capture path.** This is the real consequence and it's
worth taking seriously. Recent reporting on KRDP inside VMs is blunt about it:
KRDP is built around GPU-accelerated streaming, and a VM is the one place that
design has nothing to stand on — `vainfo | grep -i h264` comes back empty on a
guest, so there is no hardware encoder and nothing to stream with. The tell is
`lspci | grep -i vga` showing a QEMU, VMware, or VirtualBox adapter.

So:

1. **Path A (VNC → websockify → noVNC) is the VM-robust option.** It's software
   all the way down. This is another point in its favour beyond simplicity.
2. **If we end up on Path B, a software-encode fallback is mandatory, not
   optional.** Detect the absence of VAAPI and fall back to software encoding
   with a logged warning — never fail with a cryptic GStreamer error.
3. **Never make hardware encoding a hard dependency.** Not in the dependency
   check, not in the config defaults.

**Also expect lower performance.** There is an open KDE bug about graphics
performance in QEMU/KVM guests with virGL being poor on Wayland. Inside a VM,
the 15 fps floor may be all you get. That's acceptable — it's the floor I set —
but don't be surprised, and don't chase it.

**What to actually build for this: almost nothing.**

- Detect virtualization at startup (`systemd-detect-virt`) and log it. One line.
  It makes every future "why is this slow?" question answerable instantly.
- The software-encode fallback above, only if we're on Path B.
- Include VM detection in the `About & Help` output.

**What NOT to build:** no VM-specific backend, no VM config section, no separate
code path. If testing later shows a VM genuinely needs different display logic,
that's what the `display/` seam (§5.10) is for — but do not pre-emptively create
`display/vm_*.py`. This is exactly the speculative generality §5.11 forbids.

**Worth knowing about the other readings of "VM support," both out of scope:**
attaching the virtual monitor to a *guest* OS from the host is a different
feature entirely and would need a new design conversation; using a browser
inside a VM as the *client* already works and needs nothing.

---

## 6. Repo setup for reliable AI development

This section is about making **you** (the AI) consistent and trustworthy across
many sessions. For a project this size, spread across many sittings, this is
what decides whether the codebase stays coherent or slowly rots.

> **Harness note.** The model is Claude; the harness is **opencode**. These are
> different things and the distinction matters here, because opencode has its
> own files and its own enforcement mechanism. If you have prior knowledge of
> Claude Code's `CLAUDE.md`, `.claude/rules/`, or `.claude/settings.json`
> hooks — **that is not what this project uses.** Follow this section.

### 6.1 Three layers, and only one of them actually enforces

| Layer | File | Enforcement |
|---|---|---|
| Always-on rules | `AGENTS.md` | **Soft** — you read it and may still drift |
| On-demand detail | `.opencode/skills/<name>/SKILL.md` | **Soft**, loaded only when relevant |
| Hard rules | `.opencode/plugins/*.ts` | **Hard — runs regardless of what you decide** |

The key insight: instruction files are *context*, not configuration. You read
them and try to comply, but there's no guarantee — especially for vague or
conflicting instructions. **To make something impossible rather than
discouraged, it has to be a plugin.**

### 6.2 `AGENTS.md` — keep it ruthlessly small

`AGENTS.md` in the project root is opencode's rules file. It is loaded into
every session, so **target under 250 lines.** Longer files eat context and
reduce adherence. Anything needed only occasionally goes in `docs/` and is read
on demand.

Write instructions **concrete enough to verify**:
- ✅ "Files must be under 250 lines" — ❌ "Keep files small"
- ✅ "Run `make check` before every commit" — ❌ "Test your changes"
- ✅ "Display code lives in `src/monlet/display/`" — ❌ "Keep things organized"

`AGENTS.md` should contain **only**:
1. One-sentence project description
2. Hard constraints (KDE+Wayland only, viewport only, 250-line cap, my experience level)
3. Directory layout — one line per directory
4. The exact commands: run, test, lint, recover
5. The three or four "never do this" rules
6. A pointer to `docs/` for everything else

**Do not** put in it: pasted code, architecture essays, phase plans, or anything
stale in two weeks. If two rules contradict, you may follow either one — so keep
it internally consistent.

*(`/init` can generate a first draft of this file, but review it — it optimizes
for describing the code, not for enforcing my constraints.)*

### 6.3 Skills — detail that loads only when relevant

A skill is a folder with a `SKILL.md` inside:

```
.opencode/skills/display-safety/SKILL.md
```

```markdown
---
name: display-safety
description: Use when touching kscreen-doctor, krfb-virtualmonitor, or anything
  under src/monlet/display/. Covers snapshot-before-mutate rules and revert
  requirements.
---
(the detailed rules go here)
```

The `description` decides when it loads — write it as "Use when…" and put the
literal filenames and command names in it. This keeps always-on context small
while still having detailed rules exactly where they matter.

**`display-safety` is the important one.** For anything touching
`kscreen-doctor`, `krfb-virtualmonitor`, or `xrandr`:
- The snapshot must be written *before* any mutation, never after.
- Every mutation must have a corresponding, tested revert.
- No display-mutating command may ever run from a test.

### 6.4 Plugins — the actual enforcement layer

Plugins live in `.opencode/plugins/*.ts` and load automatically. **Throwing an
error inside `tool.execute.before` blocks the tool call before it runs.** That
is the mechanism that makes a rule unbreakable rather than merely stated.

```ts
export const DisplayGuard = async ({ $ }) => ({
  "tool.execute.before": async (input, output) => {
    if (input.tool !== "bash") return
    const cmd = output.args.command
    // ...check, and throw to block
  },
})
```

Build exactly two to start. **Explain each in plain language as you write it —
I don't know what a plugin is yet.**

1. **Display guard** — the most valuable thing in this project. Block commands
   that *mutate* display state unless a snapshot exists on disk.
   - **Block:** `kscreen-doctor output.…`, `krfb-virtualmonitor`,
     `xrandr --newmode/--addmode/--output`
   - **Always allow:** `kscreen-doctor -o` and `-o -j` — read-only, and they're
     how the snapshot gets *made*. Blocking them defeats the whole purpose.
   - **Snapshot check:** accept either the app's own state file **or**
     `~/display-backup/`, which already exists from pre-flight research. This
     solves the chicken-and-egg problem before any app code exists.
   - **YOU MUST get this working and demonstrate it blocking a real command
     before writing any display code.**
2. **File size guard** (`tool.execute.after`) — fail loudly over 250 lines.
   Exempt vendored/generated files; noVNC's own files are not mine to shorten.

Keep `tool.execute.before` fast — it runs in front of every matching call.

Formatting is handled by opencode's built-in `formatter` config, not a plugin.
Blanket edit-blocking of the recovery module is handled by `permission` rules in
`opencode.json` if we want it.

### 6.5 Documents that carry knowledge between sessions

Your context resets. The repo is the memory. **Context window = RAM, filesystem
= disk.** Anything that matters gets written to disk.

| File | Contains | Updated |
|---|---|---|
| `docs/ROADMAP.md` | **The whole project. Source of truth.** | End of every session |
| `RESEARCH.md` | Findings, measurements, what failed | After every spike or surprise |
| `docs/DECISIONS.md` | One entry per decision: what, why, what we rejected | Whenever we choose |
| `docs/ARCHITECTURE.md` | Module boundaries and data flow | When the shape changes |

**`docs/DECISIONS.md` is what buys trust.** When a future session asks "why is
this done the weird way?", the answer must be in the repo, not in a lost
conversation.

### 6.6 Progress tracking — two layers, don't confuse them

**Layer 1 — `docs/ROADMAP.md`. Mine. The source of truth.** Committed, diffable,
survives everything. I read it to know where things stand; you read it to know
what you're allowed to work on.

**Layer 2 — your todo list.** Working memory for a single milestone. Not the
project plan, and I can't read it as a document.

**The protocol:**

1. **Start of every session:** read `docs/ROADMAP.md` first — before any code,
   before any exploration. **Do not start work on a milestone we haven't reached.**
2. **Beginning a milestone:** build your todo list from that milestone's
   checkboxes. One task per checkbox. Don't invent scope; propose roadmap
   changes first.
3. **During:** work the tasks. An explicit list up front is what stops steps
   being silently skipped in long sessions.
4. **End of every session, before I say goodbye:** tick what's genuinely done,
   update the "where I am right now" block, append one honest line to the
   session log — including if it went badly — and commit that with the code.
5. **Never tick a box I haven't verified.** Mark it `[~]` and tell me what to
   check. `[x]` is my word, not yours.
6. **If reality diverges from the roadmap, stop and update the roadmap before
   continuing.** A plan that quietly stops matching reality is worse than none.

**Estimates are not commitments.** If M4 is twice the listed size, say so.

### 6.7 Session protocol — how we actually work

**research → plan → execute → verify → commit**, with me as the gate at each step.

**Plan mode** (Tab, or `/plan`) makes you read-only — you explore and propose
without touching my source. Use it at the start of every module. I approve
before any edit.

**One module per session, then start a fresh session.** Long contexts degrade;
models attend poorly to the middle of a long window. Finish a module, commit,
update the roadmap, then start clean. Prefer a fresh session over compaction — a
file on disk beats a summary in context.

**`/undo` reverts changes made through the edit tools.** `/redo` reapplies them.

**⚠️ `/undo` will not save my display.** It tracks file edits, **not changes made
by Bash commands or external processes.** Every display change in this project
happens through Bash. So `/undo` undoes code, never display state. The only
things that restore my display are `--recover` and the snapshot file. **Say this
back to me in your own words when we start M3.**

### 6.8 Verification — the highest-leverage thing here

I can't read the code well enough to catch subtle bugs, so **tests are my only
real verification.** Non-negotiable for a project that can break my display.

Test-first order:
1. Write the tests first. No mock implementations that fake a pass.
2. Run them. **Confirm they fail. Show me the failure.**
3. Commit the failing tests as a checkpoint.
4. Implement until green. **Do not modify the tests to make them pass** — if a
   test is genuinely wrong, stop and tell me why.

**Critical:** display code must be tested through a **fake subprocess layer**, so
the suite never runs `kscreen-doctor` or `krfb-virtualmonitor` for real. Put
every external command behind one small `runner` module tests can substitute.
This is the single most important structural decision in the codebase.

Give me one command — `make check` — that runs format, lint, and tests.

**Show evidence, don't assert success.** Paste the command and its output. "It
works" is not evidence. It's the only way I can check work from a session I
wasn't watching closely.

**Adversarial review before marking a milestone done.** Use a subagent (the
`@explore` agent, or the Task tool) to review the diff against
`docs/ROADMAP.md`: is every listed item actually implemented, are the acceptance
criteria met, did anything outside scope change? **Report gaps affecting
correctness — not style preferences.** A reviewer that generates twenty nitpicks
will make me abandon the process. A fresh subagent is better at this than you,
because it didn't write the code.

### 6.9 Commit discipline

- **One logical change per commit.** Small, reviewable diffs.
- Commit failing tests, then the implementation, as separate commits.
- Never bundle a refactor with a feature.
- Commit message says *why*, not just *what*.
- Never force-push, never rewrite history on `main`.

### 6.10 Honesty rules (these matter more than any of the above)

- **Never claim something works that you haven't run.** If you couldn't test it,
  say "untested — here's how to check it."
- **Never invent a flag, package name, or API you haven't verified.**
  `krfb-virtualmonitor` is poorly documented; if unsure of a flag, give me a
  command to check rather than guessing.
- **Report failures immediately.** If a spike disproves an assumption in §3,
  stop and tell me — do not route around it silently and keep building.
- **Distinguish "I verified this" from "I believe this."** Every time.
- **If you realize something you already wrote down was wrong, correct it in the
  file and say so out loud.** This has already happened once: a plausible but
  unverified claim about the cursor sat in `RESEARCH.md` until it was actually
  tested. Wrong facts on disk are worse than no facts, because the next session
  trusts them.
- If I ask for something that contradicts `docs/DECISIONS.md`, **point that out
  before doing it.**

## 7. Execution plan

Work through these phases **one at a time. Stop and wait for my approval at the
end of each.** Do not run ahead.

### Phase 0 — Name (do this first, alone, before anything else)

Propose **10 names**. I will pick one immediately. Everything afterward
hardcodes that name — binary name, package name, config paths, module names.
We are not doing a find-and-replace pass later.

Give me a one-line rationale each. Prefer short, typeable, unclaimed on PyPI/GitHub.

**Then stop.**

### Phase 1 — Read my research (I did this ahead of time)

**I have already run the feasibility spike myself and will paste you a filled-in
`RESEARCH.md`.** Do not re-run those commands. Do not re-derive the findings.

Your job in this phase is to read it and tell me:

1. **Path A or Path B**, based on my framerate results, and why.
2. **Wayland or X11** as the target, based on what actually worked.
3. Which of my findings **contradict the assumptions in §3** of this brief — say
   so explicitly rather than quietly working around them.
4. What's still genuinely unknown, and whether it blocks Phase 2 or can wait.
5. The concrete dependency list for my distro, from my installed/missing results.

If something critical is missing from my results, **ask me for that one specific
thing** and give me the exact command to run. Don't guess, and don't start
exploring my system on your own.

**Then stop.**

### Phase 2 — Architecture + skeleton + repo

Do this in two stops, not one.

**Phase 2a — architecture on paper.** Use plan mode. Propose directory layout
and module boundaries, one line per file. Cross-distro packaging strategy.
Show me. **Stop for approval before creating anything.**

**Phase 2b — create the repo.** Only after I approve 2a:
- `gh auth status`; then `git init` and create the **private** repo under my
  currently-authenticated account.
- **The AI-development scaffolding from §6, before any source code:**
  `AGENTS.md` (under 250 lines), `opencode.json`,
  `.opencode/plugins/display-guard.ts` and `file-size-guard.ts`,
  `.opencode/skills/display-safety/SKILL.md`, `docs/DECISIONS.md`, my
  `docs/ROADMAP.md` committed as-is, `docs/ARCHITECTURE.md`, and my
  `RESEARCH.md` committed as-is (don't rewrite what I measured).
- `.gitignore` — `.venv/`, `__pycache__/`, `.env`, `*.local.*`,
  `opencode.local.json`. **Never commit secrets or my display backups.**
- `.github/` workflows, `README.md`.
- The `runner` module that wraps all external commands — this one gets written
  early because everything else depends on being able to fake it in tests.
- Skeleton files: function stubs, type hints, docstrings, `TODO` markers.
  **No logic yet.**
- `make check` wired up and passing on the empty skeleton.
- Commit.

**Then stop.**

### Phase 3+ — Incremental implementation

Ask me which module to implement first. Then, **one module per session:**

1. Plan mode. Explain what the module does and why, in plain language, before
   any code. Wait for approval.
2. Write the tests. Run them. Show me that they fail. Commit them.
3. Write the implementation. Under 200 lines. Do not touch the tests.
4. Run `make check`. Show me it's green.
5. Give me **explicit copy-paste steps to verify the module myself** — what to
   run, what success looks like, what failure looks like.
6. Wait for me to confirm.
7. Update `docs/ROADMAP.md` (tick the box, refresh the "where I am right now"
   block, append to the session log) and `docs/DECISIONS.md` (if anything
   was decided). Commit.
8. `/clear`, then next module in a fresh session.

**Never implement two modules in one response.**

### Suggested implementation order

Recovery first — I want the safety net before anything that can break my display:

1. `recover` (works standalone, before anything can break)
2. State snapshot / restore
3. Virtual display create + destroy
4. Daemon lifecycle + Unix socket IPC
5. Web server + client page
6. QR + PIN + terminal output
7. Config wizard
8. Dependency bootstrapper + polkit policy
9. Tray icon
10. Packaging

---

## 8. Rules for every response

- **Read `docs/ROADMAP.md` before anything else in a new session.** It tells you
  where we are. Don't work ahead of it.

- **One module per response.** No exceptions.
- **Every code block gets test instructions.** What to run, what success looks
  like.
- **Explain unfamiliar concepts in two or three sentences before using them.**
- **Flag anything that could break my display before I run it,** with the exact
  recovery command ready.
- **If you're unsure whether something works on my setup, say so and give me a
  command to check** rather than guessing.
- **If I ask for something that will make the codebase harder to understand,
  push back** and offer the simpler alternative.
- **Say "I verified this" or "I believe this" — never blur the two.**
- Keep `RESEARCH.md` and `docs/DECISIONS.md` updated as we learn things — I want
  the reasoning preserved outside your context window, because your context
  window will not survive to the next session and the repo will.
