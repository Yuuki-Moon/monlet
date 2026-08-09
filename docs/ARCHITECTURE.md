# ARCHITECTURE.md

> Module boundaries and data flow. Updated **when the shape changes**, not when
> code changes.
>
> **Status: M5, AI-verified only (2026-08-09), not yet run by the user
> against real hardware.** `display/` (M4) and a working, live-verified
> `capture/` (M4.5, Path A only — see below) both exist. `monletd`
> (`daemon.py`/`daemon_cli.py`) and the Unix-socket IPC (`ipc.py`) now exist
> too, but **`on` still creates the virtual monitor eagerly and
> immediately** — the client-aware create-on-connect model this file used
> to sketch for M6 needs a real client to design against and is NOT what M5
> built. `monlet first-light` (M4.5) still exists unchanged, standalone,
> bypassing `monletd` entirely, on purpose — kept as the simplest possible
> path for hand-verification, now that a second, daemon-based path exists
> alongside it. The tray, the auth seam, and QR pairing are still planned,
> not built. Anything not yet implemented is marked *(not built)*.

---

## The one-paragraph version

Three separate processes talk over a Unix domain socket. The **daemon** owns the
virtual monitor and the web server and never imports Qt. The **CLI** and the
**tray** are thin clients that send it commands. Every external command the
daemon runs goes through a single `runner` module, which is what lets the test
suite fake `kscreen-doctor` instead of running it for real.

---

## Three processes, and why

```
   monlet (CLI)          monlet-tray (Qt)
        |                       |
        |   Unix domain socket  |
        +-----------+-----------+
                    |
                monletd (daemon)
                    |
        +-----------+-----------+
        |                       |
   display/ seam           capture/ seam
        |                       |
 krfb-virtualmonitor      websockify + noVNC
 kscreen-doctor                  |
        |                        |
   virtual output  ------>  browser on tablet
```

| Process | Imports Qt? | Job |
|---|---|---|
| `monletd` | **Never** | Owns the virtual screen and the web server |
| `monlet-tray` | Yes | Tray icon and menu, nothing else |
| `monlet` | No | CLI; sends commands and exits |

**Why split:** if the tray were part of the daemon, `--recover` over SSH would
need a graphical session — which defeats the entire purpose of the recovery
command. Separation is what makes recovery reliable.

**Consequences that are easy to get wrong:**
- Killing the tray (`pkill`) must **not** stop the daemon. Only the tray's
  **Exit** menu item does that.
- The daemon must be fully controllable over SSH with no graphical session.
- `--recover` must work with the daemon dead, and must not import Qt.

---

## The `runner` module — the most important structural decision

**Every external command in the entire project goes through
`src/monlet/runner.py`.** Nothing calls `subprocess` directly.

This exists for exactly one reason: **the test suite must never touch the real
display.** Tests substitute a fake runner that records what *would* have been
executed and returns canned output.

```
  calling code  ->  runner.run([...])  ->  subprocess   (production)
                                       \-> FakeRunner   (tests)
```

`docs/BRIEF.md` §6.8 calls this "the single most important structural decision
in the codebase". It is written first, in M2, because everything else depends on
being able to fake it.

**Rule: if a module calls `subprocess` directly, that is a bug.**

---

## The four seams — and only four

A *seam* is a boundary: one small interface, one file per implementation, one
registry function that picks one. Not a plugin loader, not dependency injection,
not an event bus. See BRIEF §5.11.

| Seam | Why it earns its place | Status |
|---|---|---|
| `display/` | KDE now, VM planned, other DEs possible | **built — M4** |
| `capture/` | Path A vs Path B was a live decision | **built (Path A only) — M4.5** |
| Auth (PIN check) | Explicitly meant to be swappable later | *(not built — M6)* |
| Config | One place values are read | *(stub — M2)* |

**Adding a fifth seam requires an explicit decision recorded in
`docs/DECISIONS.md`.** Everything else — daemon, CLI, tray, web server, QR
rendering — is written **concretely with no abstraction** until a real second
case appears.

### `display/` *(M4, not built)*

```
src/monlet/display/
├── base.py          # the interface — one small abstract class
├── registry.py      # detect environment, pick a backend
├── kde_wayland.py   # THE ONLY ONE IMPLEMENTED
├── kde_x11.py       # stub: clear "not supported" error
├── gnome_wayland.py # stub
└── wlroots.py       # stub
```

Interface, and it does **not** grow past these six methods:

`is_available()` · `create(width, height)` · `destroy()` · `get_output_name()` ·
`set_mode(w, h)` · `set_position(x, y)`

**Was eight — `snapshot()` and `restore(snapshot)` were removed in M4.**
`state.py` already does that job and `--recover` depends on it. Duplicating it
behind the seam would mean two code paths for one job, with every backend's
copy identical. See `docs/DECISIONS.md` D19.

`port` and `password` are **constructor** arguments, not `create()` arguments:
they configure the VNC server for the whole session, and keeping them out of
`create()` means the GNOME and wlroots stubs never see VNC details they have no
use for.

If a backend seems to need a ninth method, **that is a signal the abstraction is
wrong** — say so rather than widening the interface.

Detection reads `XDG_CURRENT_DESKTOP` and `XDG_SESSION_TYPE`. An unsupported
combination gives a clear message naming what was detected and what is
supported — never a stack trace.

### `capture/` *(M4.5, built — Path A only)*

```
src/monlet/capture/
├── novnc/       # vendored noVNC client, cursor-request patch applied (D3)
├── assets.py    # locates novnc/, builds the URL a tablet opens
├── web.py       # aiohttp: serves the vendored page
├── bridge.py    # spawns/stops websockify (VNC -> WebSocket)
```

**No `base.py` or `registry.py` here, unlike `display/`.** Originally
planned that way (see the file layout this replaces, in git history) but
not built: there is exactly one capture implementation, and BRIEF §5.11
rule 3 says a stub holding speculative logic is worse than no stub. The
directory boundary that actually matters — no `websockify`/`novnc`/
`gstreamer` string outside `capture/` — is already enforced by
`tests/test_leak_capture.py`, independent of whether an ABC exists inside
it. If a second capture path (Path B, PipeWire/GStreamer) ever becomes
real work rather than a hypothetical, extract the seam then, the same way
`display/`'s six-method interface was written against a real second case
(the stubs), not a hoped-for one. See `docs/DECISIONS.md` D22.

`src/monlet/first_light.py` and `first_light_cli.py` sit one level up from
both seams — deliberately, since they orchestrate `display/` and
`capture/` together, so neither seam is the right home for them. They
wire everything into the standalone `monlet first-light` command
described in `docs/ROADMAP.md`'s M4.5 section. `cli.py` dispatches to it
directly; nothing here goes through `monletd` yet.

---

## The leak test — what keeps the seams honest

> **No KDE-specific string — `kscreen-doctor`, `krfb-virtualmonitor`, `kwin`,
> `plasma` — may appear in CODE outside `display/kde_*.py`, except in
> `state.py` and `recover.py`.**
>
> Same rule for capture: no `websockify`, `novnc`, or `gstreamer` outside
> `capture/`.

`tests/test_leak.py` (KDE strings) and `tests/test_leak_capture.py`
(capture strings, **added in M4.5**) grep the source tree and fail if those
strings appear where they shouldn't. Together they're what stops the
abstraction rotting as the codebase grows. Both share one detector,
`tests/leak_detector.py`.

**Two deliberate narrowings**, because the rule as first written was never
compatible with M3, which shipped before the seam existed:

- **Comments and docstrings are exempt; only code counts.** The rule is about
  coupling. A comment explaining a measured quirk is worth keeping.
- **`state.py` and `recover.py` are allowlisted for KDE strings;
  `recover.py` alone for capture strings.** They are the `--recover` path,
  which must work on a bare SSH shell where `XDG_CURRENT_DESKTOP` is unset
  — the same trap as `WAYLAND_DISPLAY` in D18. Going through
  `display/registry.py` there would reintroduce that bug exactly when the
  display is already broken. See D19 and D20.

**The detector had a real, silent gap until M4.5 (D23):** it only checked
`tokenize.STRING`/`NAME` tokens, so a leaked string hidden inside an
f-string (tokenized as `FSTRING_MIDDLE` on Python 3.12+) was invisible to
both leak tests. Fixed; see D23 for the full account, including how it was
found and re-verified.

---

## Data flow: create-on-connect *(M6 target — NOT what M5 built)*

The non-obvious part of the design, and the eventual goal. **`on` does not
create a virtual monitor until a client connects.**

```
1.  monlet on
      └─> daemon starts, web server up, QR + PIN printed, CLI detaches
          NO VIRTUAL MONITOR EXISTS YET

2.  browser connects
      └─> auth: device token (returning device) or PIN (new device)
      └─> client reports screen size + devicePixelRatio

3.  ONLY NOW: virtual monitor created, sized to the client's aspect ratio
      └─> snapshot written to disk BEFORE any display mutation

4.  no client before timeout?
      └─> daemon exits. Nothing was ever created, nothing to clean up.
```

**Why:** the aspect ratio is correct from the first frame instead of snapping
after a resize, nothing is orphaned if you never connect, and it touches the
display configuration as few times as possible — which is the whole safety story.

**What M5 actually built instead, explicitly, as a documented scope
decision (`docs/ROADMAP.md` M5):** `on` creates the virtual monitor
EAGERLY, immediately on start, at `config.fallback_width`/`fallback_height`
— by reusing `first_light.run()` (M4.5) almost unchanged behind
`daemon.serve()`. There is no client-connection step, no device token, no
timeout, because none of steps 2 and 4 above have anything real to hook
into yet. This diagram describes where M6 is headed, not the current
behaviour — read `daemon.py`'s own module docstring for what actually
runs today.

---

## State on disk

| Path | Contains | Notes |
|---|---|---|
| `~/.config/monlet/config.toml` | User settings | XDG config |
| `~/.local/state/monlet/monlet.log` | Log you can `tail` | XDG state |
| `~/.local/state/monlet/state.json` | Display snapshot + PIDs | Durable copy |
| `/run/user/<uid>/monlet/state.json` | Same, live | Cleared on reboot |
| `/run/user/<uid>/monlet/monlet.sock` | IPC socket | Daemon ↔ CLI ↔ tray |

**The device auth token is stored separately from the display snapshot.** The
snapshot file must stay readable and rewritable by `--recover` during a
broken-display emergency; mixing auth state into it is asking for trouble.

**Snapshot is always written *before* any mutation, never after.** This is
enforced by `.opencode/plugins/display-guard.ts` during development, and by the
`display-safety` skill's rules in code review.

---

## Recovery path

`monlet --recover` must work with the daemon dead, over SSH, with no graphical
session, and must not import Qt.

```
1. read snapshot          (handle corrupt / partial JSON gracefully)
2. force-kill recorded PIDs + stray krfb-virtualmonitor / websockify
3. restore display config via kscreen-doctor
4. remove the virtual output
5. print a short plain-text log of what it did
```

**It degrades at every step** — if step 3 fails it still attempts 4 and 5.

**Measured reality (M1, see D4):** KWin tears down the virtual output by itself
within ~1 second when `krfb-virtualmonitor` dies, *including on SIGKILL*. So for
that specific failure mode, steps 3 and 4 may be no-ops. `--recover` still
exists for the untested failure modes: orphaned `websockify`, a stuck daemon, a
corrupt snapshot.

---

## Hard environment constraints

These are measured facts (`RESEARCH.md`), not preferences:

- **Wayland only.** `krfb-virtualmonitor` refuses to start on X11.
- **The output name is never what you asked for.** `--name testscreen` produces
  an output called `Virtual-testscreen`. Poll `kscreen-doctor -o` and match a
  pattern; never construct the name from the argument.
- **Output names are not stable across session types.** The same physical
  monitor was `HDMI-A-0` on X11 and `HDMI-A-1` on Wayland. Never cache an output
  name across sessions.
- **Negative positions are rejected** by `kscreen-doctor`. A virtual monitor to
  the *left* of the primary requires moving the primary's origin instead.
- **Two mode syntaxes, both required.** `addCustomMode` takes dots and **mHz**
  (`...1920.1080.60000.full`); `.mode.` takes `1920x1080@60`. `addCustomMode`
  only *registers* a mode — a `.mode.` call must follow to switch to it.
- **Stop it with SIGTERM.** SIGINT is explicitly ignored.
- **If a systemd unit is ever used it MUST be a user service.** A system service
  has no `$WAYLAND_DISPLAY` or `$XDG_RUNTIME_DIR` and cannot reach KWin at all.
