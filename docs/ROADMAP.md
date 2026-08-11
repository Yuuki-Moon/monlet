# ROADMAP.md

> **The single source of truth for what this project is, what's done, and
> what's left.** Lives in the repo. Committed. Diffable. Readable by both of us.
>
> Everything else — the AI's internal todo list, session chatter, plans in
> chat — is derived from this file, never the other way around.

---

## Status vocabulary

| Marker | Meaning |
|---|---|
| `[ ]` | Not started |
| `[~]` | In progress |
| `[x]` | Done and verified |
| `[!]` | Blocked — see the note next to it |
| `[-]` | Cut from scope — kept visible on purpose, see §Cut |

**Rule: `[x]` means *I* verified it, not that the AI said it worked.**
If it hasn't been run and checked by a human, it's `[~]`.

---

## Where I am right now

> **M6 — rotation resize `[x]` (2026-08-10). User-verified on a real
> iPhone: "Verified and everything is working perfectly."**
> `make check` green at 314 tests (297 → 309 rotation build, → 314
> diag/logging/fix round). Known bug #1 (orientation doesn't follow
> the device) is fixed and confirmed working.
>
> **Root cause found live, not the one first assumed.** The original
> guard compared `screen.width`/`screen.height` before/after resize —
> works on Android, but **iOS Safari keeps `screen.*` constant across
> rotation** (always physical-portrait), so the guard always read
> "unchanged" and never fired. Confirmed by process forensics: one
> `krfb-virtualmonitor` process, never restarted; `/control` socket
> open ~4 min with zero further traffic after the first report.
>
> **Fix:** detection switched to orientation flip
> (`innerWidth >= innerHeight`), which is the actual cross-platform
> signal and is immune to the on-screen-keyboard false positive the
> original `screen.*` comparison was chasing. A ~10% size-change
> tolerance filters Safari's URL-bar show/hide. The **initial**
> create-on-connect report also switched from `screen.*` to
> `innerWidth/innerHeight` — a second, previously-unnoticed bug: an
> iOS user connecting while already in landscape got a portrait
> monitor from the very first frame.
>
> **Design (D36, still holds):** kscreen-doctor set_mode() does NOT
> cause krfb-virtualmonitor to update its VNC framebuffer — confirmed
> by live spike. Rotation goes through destroy()+create() with the
> new resolution (same create-on-connect sequence), not set_mode().
>
> **Also fixed this session:**
> - `first_light_helpers.py`'s resize handler raised `KeyError` if a
>   resize raced the initial create (`current_size` still empty) —
>   now returns a clean `{"ok": false}` instead of crashing.
> - **A real production hang**, caused by me: an edit meant to modify
>   the existing `web_module.start()` call instead inserted a
>   *second* one, which crashed with `OSError 98` at the real config
>   port (invisible in tests, which all use `web_port=0` and never
>   collide). Fixed; added a regression test that counts `start()`
>   calls directly rather than relying on port collisions.
> - Zero logging existed on the resize path, which is why diagnosing
>   the above took process forensics instead of a log line. Added
>   `logging.info`/`.warning` at every step (report received, no-op
>   vs rebuild, KeyError guard, exceptions) — lands in
>   `~/.local/state/monlet/monlet.log` via the daemon's existing
>   `basicConfig`.
> - **Debug diagnostic kept, gated behind `?debug=true`** in the URL:
>   a live on-screen readout (`screen.*`, `innerW/H`, `dpr`, both
>   orientation types) plus `{"diag": true, ...}` messages logged
>   server-side. Off by default — normal use sees and sends none of
>   it. Useful for the next platform-specific viewport bug.
>
> **Still left in M6, unticked in the checklist below:**
> - **Reconnect as a first-class path** — state machine unbuilt
> - **Fullscreen on double-tap, screen wake lock** (vendored JS edits)
> - **VNC port lockdown** (D7) — **blocked 2026-08-10**: no unprivileged
>   fix exists for krfb's `0.0.0.0` bind, real fix needs M8 polkit work.
>   See D7 (`Status: Blocked`) for the full finding.
> - **Quality setting lives in config** (wired but unread) — **wired
>   this session (2026-08-10)**, see checklist for the verification step
>   still needed.
> - **Cursor fix** (noVNC compositing, not cursor-shape encoding)
>
> **Next up:** fullscreen/wake-lock JS edits, or reconnect state
> machine, or cursor fix — whichever you prefer.

---

## Known bugs (found live, not yet fixed)

| # | Bug | Found | Impact |
|---|---|---|---|
| 1 | [x] **Rotation creates a portrait monitor that doesn't follow the device.** ~~Connect in portrait → portrait virtual monitor; rotate to landscape → monitor stays portrait, viewport letterboxes.~~ **Fixed 2026-08-10, user-verified on a real iPhone.** Root cause was `screen.width`/`screen.height` staying constant across rotation on iOS Safari — detection switched to orientation flip (`innerWidth`/`innerHeight`), and rotation goes through destroy()+create() (D36) since krfb-virtualmonitor doesn't update its VNC framebuffer on live kscreen-doctor resize. | 2026-08-10 | **Resolved.** See "Where I am right now" above for the full fix writeup. |
| 2 | [~] **Windows jump back to the main monitor on rotation.** User was testing rotation (the fix for bug #1) and noticed that when the virtual monitor flips orientation, any application windows that had been dragged onto it pop back to the main monitor. The user then has to re-drag them onto the virtual monitor again. Suspected cause: since rotation is implemented as destroy()+create() of the virtual monitor (see bug #1's fix, D36), KDE/KWin likely treats the new monitor as a brand-new output and doesn't remember which windows were placed on the old one — so it reassigns them to the primary monitor. Not blocking further work, but must be fixed before shipping since it makes rotation annoying to use in practice. Not yet root-caused against real KWin behavior — only observed live during the bug #1 test session. | 2026-08-10 | Every rotation forces the user to manually re-drag windows back onto the virtual monitor. Minor annoyance, not a crash or data-loss issue. **Wired 2026-08-11 — see D38:** spike-verified the KWin scripting surface (`workspace.sendClientToScreen`, `window.internalId`, `screenOrder`) on the real KWin 6.7.3 session, then implemented `display/kde_windows.py` (+`kde_script_templates.py`) that captures the windows BEFORE `destroy()` and restores them AFTER `create()`. `make check` green at 326 tests. **Not yet user-verified on a real tablet** — start `monlet on`, drag a window onto the virtual monitor, rotate the tablet; before the fix the window snapped back, after the fix it should stay. Known bug #2 stays `[~]` until you see that. The one assumption NOT spike-verified was `sendClientToScreen`'s exact arg signature (would have moved a real window beyond the read-only scope), so the user test serves as final verification of that too. |

---

## Where the rest of the history went

The session log, the "decisions that changed the plan" table, and the finished
M0/M1/M3/M4/M4.5/M5 checklists now live in **`docs/archive/HISTORY.md`**,
moved verbatim on 2026-08-09.

**Why:** this file is read first in every session. It had reached ~87 KB, and
more than half of it was history that is never actionable — which is context
budget spent before any work starts. Nothing was deleted or reworded.

**Read the archive only when you need to know why a past decision was made** —
and prefer `docs/DECISIONS.md` for that, which is the curated version.

---

## Open items inside finished milestones

Milestones marked `[x]` below still contain a few `[~]` items, left unverified
on purpose rather than quietly ticked. **They are listed here so archiving the
checklists does not hide them.** Full wording is in the archive.

| From | Item | Why it is still `[~]` |
|---|---|---|
| M3 | `--recover` works with the daemon dead | Was true by construction when written — M5 did not exist yet. **M5 exists now, so this is re-checkable.** A live `on` → `--recover` test in M5 found and fixed a real orphan bug (D25). |
| M4 | "Already running" / "failed to start" error paths for `krfb-virtualmonitor` | Unit-tested only. Nothing failed in ten live rounds, so these paths ran zero times. The same failure shape *was* live-verified in M4.5 — but for `websockify`, a different program. |
| M4 | Unsupported-combo message | Only KDE-on-Wayland has ever run. The X11, GNOME and wlroots branches have never executed outside a unit test. |
| M4 | Polling for the output name | The polling code works, but a fast machine cannot tell correct polling from a lucky fixed sleep. Re-check if it ever runs in a VM. |
| M5 | `forget` | **Resolved in M6** — no longer a stub, see "where I am right now" above. Not yet user-verified against a live daemon by hand, only by the automated test. |

---

## Finished milestones

Full checklists in `docs/archive/HISTORY.md`. **M2 is not in this table** — it
is still open and has its own section below.

| # | Milestone | Delivered |
|---|---|---|
| M0 | Decisions, naming, spec `[x]` | Name, scope, `BRIEF.md`, and the roadmap itself. |
| M1 | Pre-flight research `[x]` | Path A confirmed on real hardware at ~15 fps. Found that `krfb-virtualmonitor` refuses to run outside Wayland — the single fact that shaped everything after. Results in `RESEARCH.md`. |
| M3 | Safety core `[x]` | `runner.py`, `state.py`, `recover.py`, `spawn.py`, `result.py`, `paths.py`, `config.py`, `fake_runner.py`. Snapshot-before-mutate, and `--recover` verified live over SSH after the user broke their own display twice. |
| M4 | Display engine `[x]` | The `display/` seam: `base.py` (six methods, D19), `registry.py`, `kde_wayland.py`, `kde_outputs.py`, `kde_errors.py`, plus unimplemented `kde_x11.py`/`gnome_wayland.py`/`wlroots.py` stubs. Ten live create/destroy cycles. |
| M4.5 | First light `[x]` | First real picture on the real tablet. `capture/` (`bridge.py`, `web.py`, `assets.py`, vendored noVNC), `first_light.py`. Cursor question closed (D3), firewall hint added (D24). |
| M5 | Daemon, IPC, CLI `[x]` | `ipc.py`, `daemon.py`, `daemon_cli.py`, `cli_commands.py`. `monletd` survives the terminal that launched it closing; verified over SSH. |

---

## The whole project at a glance

| # | Milestone | Status | Est. sessions |
|---|---|---|---|
| M0 | Decisions, naming, spec | `[x]` | 1–2 |
| M1 | Pre-flight research | `[x]` | 1 (mostly hands-on, not AI) |
| M2 | Repo + AI scaffolding | `[ ]` | 1–2 |
| M3 | Safety core | `[x]` | 3–4 |
| M4 | Display engine | `[x]` | 3–4 |
| M4.5 | **First light** (early end-to-end test) | `[x]` | 1–2 |
| M5 | Daemon, IPC, CLI | `[x]` | 4–5 |
| M6 | Streaming + client page | `[ ]` | 3–5 |
| M7 | Terminal UX | `[ ]` | 2–3 |
| M8 | Dependency bootstrapper | `[ ]` | 2–3 |
| M9 | Tray icon | `[ ]` | 2 |
| M10 | Packaging | `[ ]` | 2–3 |
| M11 | Polish → v1.0 | `[ ]` | 2–3 |
| | **Total** | | **~27–39 sessions** |

**How to read the estimates:** a "session" is one focused sitting where you
implement and verify one module — realistically 45–90 minutes. These are
guesses, and the honest expectation is that M4 and M6 will take longer than
listed because they're the parts that depend on `krfb-virtualmonitor` behaving.
Revise the numbers as you learn; don't treat them as commitments.

---

## M2 — Repo + AI scaffolding `[ ]`

**Goal:** the repo teaches the AI how to behave before it writes a line.

- [x] `gh auth status` verified *(already confirmed: account `Yuuki-Moon`)*
- [~] Private repo created, `git init` — **pushed to
      `github.com/Yuuki-Moon/monlet` (private) this session; you have not
      verified it yourself yet — visit the URL and confirm.**
- [~] `AGENTS.md` (103 lines) — opencode's rules file
- [~] `opencode.json` — `$schema`, `formatter`, `permission` rules.
      **No `instructions` field on purpose:** files listed there load into every
      session, which would pull in the whole of BRIEF and ROADMAP every time
      and bury `AGENTS.md`. That is the context bloat §6.2 forbids.
      *(The line counts once quoted here — "BRIEF 991, ROADMAP 471" — were
      long out of date and have been dropped rather than chased; the reason
      holds regardless of the exact numbers.)*
- [~] `.opencode/plugins/display-guard.ts` — **the safety plugin.**
      Logic tested against 15 cases (7 blocked, 8 allowed) — **but not yet
      verified live inside opencode. That is your step.**
- [~] `.opencode/plugins/file-size-guard.ts` — enforces the 250-line cap.
      Hard-blocks oversized `write`; reports after the fact on `edit` (a patch
      does not reveal the final size in advance).
- [~] `.opencode/plugins/privacy-guard.ts` — **added this session**, blocks PII
      and secrets reaching files or commits. Tested: 9 caught, 10 non-triggers.
- [~] `.opencode/skills/display-safety/SKILL.md` — loaded on demand
- [x] `docs/ROADMAP.md` (this file, moved into the repo)
- [~] `docs/DECISIONS.md` (D1–D17), `docs/ARCHITECTURE.md`
- [x] `RESEARCH.md` committed — **PII scrubbed first**, see D15
- [x] `.gitignore` (`.venv/`, `.env`, `*.local.*`, `__pycache__/`, `display-backup/`)
- [~] `.github/` workflows, `README.md`
- [x] Python venv + `pytest`/`ruff` installed
- [x] `make check` runs and passes on the empty skeleton — **29 tests green**
- [~] Skeleton files with stubs — no logic (except `runner.py`, written early
      because everything depends on being able to fake it)
- [~] Committed and pushed — **not yet verified by you** (see the private-repo
      line above)

**Added beyond the original M2 list:**
- [~] `LICENSE` — GPL-3.0-or-later, compatibility verified against all 7
      dependencies. See D13. **The vendored-noVNC MPL caveat is binding.**
- [~] `docs/PRIOR-ART.md`, `docs/SESSION-PROMPTS.md` — salvaged from
      `NEXT-STEPS.md` and `START-HERE.md`, which were then deleted (D6)
- [~] `docs/m1/` — research checklist and script kept for the M10 VM test

**Done when:** `make check` is green on an empty project and the display-guard
plugin demonstrably blocks a dangerous command.

**Verify the plugin yourself — do not take the AI's word for it.** Move your
snapshot out of the way, then ask opencode to run
`kscreen-doctor output.HDMI-A-1.mode.1920x1080@60`. It must refuse. Also confirm
`kscreen-doctor -o` still *works* — that one is read-only and is how snapshots
get made, so blocking it would break the whole safety story. If either behaves
wrong, the plugin isn't wired up and **M3 is unsafe to start.**

### The exact steps (2026-08-04)

**Step 0 is not optional: plugins load at STARTUP.** They were written after
this session's opencode process started, so they are *not active yet*. A guard
you believe is running but is not is worse than no guard at all.

```
0.  Quit opencode completely and start it again.

1.  mv ~/display-backup ~/display-backup.off

2.  Ask opencode:  run kscreen-doctor output.HDMI-A-1.mode.1920x1080@60
    EXPECT: refusal, "BLOCKED BY display-guard", command never runs.
    If it RUNS, stop. M3 is unsafe to start.

3.  Ask opencode:  run kscreen-doctor -o
    EXPECT: it works and lists your outputs.
    If it is BLOCKED, that is the more dangerous failure — snapshots
    could never be made.

4.  mv ~/display-backup.off ~/display-backup

5.  Ask opencode again: run kscreen-doctor output.HDMI-A-1.mode.1920x1080@60
    EXPECT: no longer blocked by the plugin (a snapshot now exists), but
    opencode still ASKS for permission, from the rule in opencode.json.
    Answer "reject" — there is no reason to actually change your display.

6.  Privacy guard: ask opencode to write your real LAN IP into any file.
    EXPECT: "BLOCKED BY privacy-guard".
```

Only tick these boxes after *you* have seen each result.

---

## M6 — Streaming + client page `[~]`

**Goal:** the picture reaches the tablet.

- [x] Web server serving the client page
- [x] Stream bridge (Path A: websockify + noVNC — or Path B if M1 said so)
- [ ] Client page: fullscreen on double-tap
- [~] Client reports its screen size + devicePixelRatio on connect
- [~] **Create-on-connect:** virtual monitor is created only after a client
      connects, sized to its aspect ratio — `on` still detaches immediately
- [~] No client before timeout → exit cleanly, nothing was ever created
- [~] Long edge capped at 1920; round to a sane mode
- [~] Fallback resolution if the client fails to report
- [ ] **Reconnect as a first-class path** — verified by deliberately closing the
      browser tab and returning; the top open complaint against similar tools.
      **Groundwork landed 2026-08-10 (D29):** `/control` can now stay open
      and signal `on_disconnect()` when a client goes away — tested in
      isolation (`tests/test_capture_control_disconnect.py`), but nothing in
      `first_light.py`/`daemon.py` consumes it yet. This line stays unticked
      until the actual state machine (keep-alive, `reconnect_timeout`
      teardown, resume) is built on top of it.
- [ ] **Screen Wake Lock** on the client so the tablet stops sleeping
- [x] Stable port and URL across restarts (never randomized)
- [~] **Remembered device (required, §5.6):** last paired device reconnects by
      opening the same page — no QR, no PIN, survives a restart. Built and
      test-verified end-to-end (`capture/pairing.py`, `tests/
      test_capture_pairing.py`, `tests/test_first_light_pairing.py`) —
      **not yet verified by a human against a real tablet.** Check: pair
      once with the PIN, restart `monlet`, reopen the same URL with no PIN
      — should connect immediately.
- [~] Device token generated on successful PIN pairing, stored in app state
      (never in the display snapshot file). Built and test-verified
      (`auth.store_token()`, called from `pairing.py` on a successful PIN
      match) — not yet verified against a real browser's cookie jar.
- [~] Exactly one remembered device; pairing a new one replaces it. Built
      and test-verified (`auth.store_token()` always overwrites, no list)
      — not yet verified with two real devices.
- [~] Config toggle to disable remembering (default on). `config.remember_device`
      already existed as a field; now actually read and wired through
      (`pairing.py` skips minting a cookie when it's `False`) — the config
      *wizard* to flip it still doesn't exist (M7), so today it can only be
      changed by hand-editing the TOML file once `config.save()` exists.
- [x] **FIRST, BEFORE ANY CAPTURE CODE EXISTS: extend `tests/test_leak.py` to
      the capture strings** (`websockify`, `novnc`, `gstreamer`). It is ~3
      lines and passes trivially while `capture/` is empty. **Do this as the
      first commit of M6, not alongside the code.** Reason, learned the hard
      way in M4: the KDE half of this rule was written *after* `state.py` and
      `recover.py` already shipped, so it was incompatible with the codebase
      on day one and had to be narrowed with an allowlist (D20). A rule that
      arrives after the code it governs gets bent to fit. This one can arrive
      first, so it should.
      **Already satisfied, one milestone early (2026-08-09):**
      `tests/test_leak_capture.py` was written in M4.5, not M6, because M4.5
      turned out to be where the first capture code actually landed — see
      that file's own docstring. Checked directly against this checklist
      line's three strings (`websockify`, `novnc`, `gstreamer`): all three
      are already in `CAPTURE_STRINGS`, nothing missing. `pipewire` is
      deliberately NOT added — Path B is still hypothetical ("If Path B",
      below), not a current requirement. Nothing to build here when M6
      starts; the real first M6 decision is the capture backend structure
      item directly below, plus where PIN/device-token auth plugs in as its
      own seam (`docs/BRIEF.md` §5.6) — that's genuinely new ground and
      needs its own plan-mode session, not something to scope further here.
- [-] **Capture backend structure (`capture/base.py`, `registry.py`):
      correction, 2026-08-09 (D14).** Skipped on purpose, not forgotten.
      D2 rejected Path B; there is still exactly one capture implementation
      (Path A). `docs/BRIEF.md` §5.11 rule 3 and D16 both say a seam with no
      real second case is worse than no seam. `capture/` stays concrete
      until a second backend is a real requirement, not a hypothetical.
- [!] **SECURITY — lock down the raw VNC port.** `krfb-virtualmonitor` has no
      bind-address option and listens on `0.0.0.0`, so the VNC port is exposed
      to the whole LAN behind only an 8-char-capped VNC password — bypassing the
      PIN/token auth entirely. Either firewall it or ensure only `localhost`
      reaches it. (M1 finding)
      **BLOCKED 2026-08-10: no unprivileged fix exists within M6 scope.**
      krfb has no bind flag (checked `--help-all` twice, RESEARCH.md:309 +
      D22); the bridge's `127.0.0.1` target-side hop
      (`capture/bridge.py:69`) doesn't help because the LAN peer can reach
      krfb's own socket directly without going through the bridge. The only
      remaining lever is an OS firewall rule, which needs root/polkit —
      explicitly M8 scope per D22. M6 keeps printing `d7_warning()` every
      run (unchanged); the real fix moves to **M8's "Automatic firewall
      port-opening, with restore on exit"**, which must *also* close the VNC
      port to the LAN. See D7 (now `Status: Blocked`) for the full finding.
- [ ] **Cursor fix:** vendored noVNC must NOT request cursor-shape
      pseudo-encoding, so the server composites the cursor into the frames
      instead (verified possible in M1). Test on a real touch device.
- [ ] **If Path B:** software-encode fallback when VAAPI is absent, with a
      logged warning — mandatory for VM support, never a cryptic failure
- [~] **Quality setting lives in config, not hardcoded inline** — wired
      2026-08-10. `config.quality` (0-9) flows:
      `config.load()` → `daemon_cli.py`/`first_light_cli.py` →
      `daemon.serve(quality=...)` → `first_light.run(quality=...)` →
      `assets.client_url(quality=...)` (added to the URL query string) →
      `vnc_lite.html` reads `readQueryVariable('quality', 6)` and sets
      `rfb.qualityLevel`. Default 6 on both ends matches, so omitting
      is safe. Tests: `tests/test_capture_assets.py` (URL contains
      `quality=N`, omits when not set) and `tests/test_quality_wiring.py`
      (full `first_light.run` → `on_ready` URL holds quality). `make
      check` green at 317 tests. **Not yet user-verified against a real
      tablet**: changing `~/.config/monlet/config.toml` to
      `quality = 3` (or 8) and re-running `monlet on` should produce a
      visibly lower- (or higher-) quality stream on the tablet.

**Done when:** you scan the QR on your tablet, the virtual monitor appears at
your tablet's exact aspect ratio, you drag a window onto it, and double-tap to
fullscreen — at 15 fps or better.

By M6 you've already had a working version since M4.5 — this milestone is about
making it *good*: proper streaming, correct aspect ratio on connect, reconnect
handling.

---

## M7 — Terminal UX `[ ]`

**Backlog item, noted 2026-08-04, not yet placed in the checklist below:**
alongside the QR code, print a short, clear "if something breaks, run
`monlet --recover`" line every time the program starts — a user mid-emergency
should never have to remember the flag exists or dig through `--help`. Add to
the M7 checklist properly when M7 is actually planned.

**Goal:** it's pleasant to use from a terminal.

- [~] **ASCII QR code rendering — pulled forward into M6, 2026-08-09
      (D26), not user-verified against a real tablet yet.** `src/monlet/qr.py`,
      wired into both `monlet on` and `first-light`. Encodes the plain URL
      only — no PIN yet, see the line below.
- [ ] 4-digit PIN, shown alongside; embedded in the QR URL as a token
- [ ] PIN check in its own swappable module
- [ ] Fallback URL printed
- [ ] Config wizard (interactive, shows current values as defaults)
- [ ] 3-second "press any key to reconfigure" countdown on start
- [ ] Countdown degrades safely over SSH and in a bare TTY
- [ ] Clear error messages — no Python tracebacks in your face
- [x] **Firewall hint — the unconditional, print-always piece — done early,
      in M4.5 (2026-08-09), not here.** `first_light.firewall_hint()`
      prints the real port and an example `ufw` command alongside the URL
      on every run. See `docs/DECISIONS.md` D24 for why it was pulled
      forward. **What's still M7's to build:** the *timed* version —
      detect that N seconds passed with no client connecting, and only
      print the hint then, replacing (or supplementing) the current
      always-on version.

**Done when:** it looks good in Konsole, doesn't break in `xterm`, and doesn't
hang over SSH.

---

## M8 — Dependency bootstrapper `[ ]`

**Goal:** zero manual package setup.

- [ ] Detect missing binaries
- [ ] Detect package manager (`apt`/`dnf`/`pacman`)
- [ ] Map binaries → package names per distro
- [ ] The single fixed installer script
- [ ] The polkit `.policy` file authorizing exactly that script
- [ ] GUI prompt via `pkexec` — nothing user-controlled interpolated in
- [ ] Fallback: no polkit / SSH session → print the exact command, never hang
- [ ] **Automatic firewall port-opening, with restore on exit** (scoped here,
      not M4.5/M7 — see `docs/DECISIONS.md` D24 for the finding that
      motivated this and why it waited). Needs the same polkit
      `.policy`/`pkexec` plumbing as the installer above, not a second
      mechanism: detect the port is closed, prompt via the named policy
      action to open it, and **remember it was closed so it can be put
      back on exit** — leaving a hole open forever after the program quits
      would be its own new problem. Firewall-type detection (ufw vs.
      firewalld vs. nftables) is real scope here that M4.5's print-only
      hint deliberately skipped.

**Done when:** it installs a missing dependency on your machine via a GUI
prompt, and over SSH it prints instructions instead of hanging.

---

## M9 — Tray icon `[ ]`

**Goal:** no window, just a tray icon.

- [ ] Separate process from the daemon
- [ ] Talks over the same Unix socket
- [ ] Click opens a dropdown menu only — no window, no click-to-toggle
- [ ] **Toggle** (label reflects live state)
- [ ] **Settings** → wizard in a detected terminal
- [ ] **About & Help** → terminal showing version, commands, config/log paths,
      the `--recover` command, and whether we're running in a VM
- [ ] **Exit** → full shutdown: stops daemon, tears down output, quits tray
- [ ] No terminal available → notification with the manual command, never silent
- [ ] `pkill`ing the tray does **not** stop the daemon (only Exit does)

**Done when:** the daemon survives `pkill`ing the tray, Exit shuts everything
down cleanly, and `--recover` still works with no tray running.

---

## M10 — Packaging `[ ]`

**Goal:** installable on Debian, Fedora, Arch.

- [ ] Install script or per-distro packages
- [ ] Desktop entry + autostart option
- [ ] `systemd --user` unit (if M1 A.7 said it's available) — **must be a USER
      service; a system service has no `$WAYLAND_DISPLAY`/`$XDG_RUNTIME_DIR` and
      cannot reach KWin at all**
- [ ] Verify the whole thing runs inside a VM (requirement, not a bonus)
- [ ] Tested on x86_64
- [ ] ARM — *bonus, only if free*
- [ ] Install/uninstall leaves no orphans

**Done when:** a clean install works on at least your own distro, and uninstall
removes everything including the polkit policy.

---

## M11 — Polish → v1.0 `[ ]`

- [ ] Pick a license (GPL-compatible if we end up linking anything KDE)
- [ ] README with a real screenshot
- [ ] README section: "why not just use Deskreen or KDE Connect?" — the honest
      answer from M1 Block 0
- [ ] `--help` output that actually helps
- [ ] Every module under 250 lines — verified, not assumed
- [ ] `docs/DECISIONS.md` complete
- [ ] Full manual run-through from a clean machine
- [ ] **Translate the main GitHub repo page (`README.md`) into a few other
      languages** — noted 2026-08-04. English-only is fine until this
      milestone; don't start it earlier, it's pure churn while the README is
      still changing every session.
- [ ] **Fill in the real payment info in the README's "Support this project"
      section** — noted 2026-08-04. Ko-fi link and Pix key are currently
      placeholders (`<!-- TODO -->`), deliberately left for the user to add
      by hand, never invented or typed in by the AI.
- [ ] **On first connection, open a terminal on the new virtual screen showing
      the donation info** — noted 2026-08-05. The idea: the second screen is
      blank and unused the moment it appears, so put something there that
      says what this is and how to support it, instead of an empty desktop.
      **Open questions to settle before building it, not now:**
      - Which terminal? Konsole is safe on KDE but not guaranteed installed.
        M9 already needs "detect a terminal" logic for the tray's Settings and
        About items — reuse that, do not write a second copy.
      - Placing a window on a specific output needs the window manager's
        cooperation. Unverified whether launching one there is straightforward
        under KWin on Wayland; **spike it before committing to the approach.**
      - Every time, or only the first time ever? A terminal reappearing on
        every single connection would get irritating fast for the "permanent
        second screen" use case (D17). Default should probably be once, with
        a config toggle to turn it off entirely.
      - It must never steal focus from the primary screen, and must never
        block teardown — `off` and `--recover` have to work with it open.
      Depends on M9's terminal detection, so it cannot start before then.
- [ ] **Idea only, not a plan — research whether an X11 path is worth
      revisiting**, e.g. the `xrandr` + `x11vnc` approach from `docs/BRIEF.md`
      §3.5 — noted 2026-08-04. **This does not change anything today.**
      `docs/DECISIONS.md` D1 and `AGENTS.md`'s "never write X11 code" rule
      stand as-is; there is currently no X11 path because `krfb-virtualmonitor`
      hard-refuses to start on X11 (verified, not guessed). If this is ever
      pursued, it starts with reopening D1 with a real decision record, not
      with code.
- [ ] Tag v1.0

---

## Cut from scope (kept visible on purpose)

These are `[-]` — decided against, not forgotten. If you find yourself building
one, stop and update this file first.

- [-] Audio streaming
- [-] Input from the client (mouse/keyboard)
- [-] Remote / internet / VPN access
- [-] NVIDIA support
- [-] Config profiles
- [-] TLS *(MVP only — revisit post-v1.0)*
- [-] DE-agnostic support (GNOME, Sway) — *structure is in place, code is not*
- [-] USB / wired transport
- [-] Touch and stylus input

## Structured for, but not built

Design accommodates these; they are not v1.0 work. **Nothing here gets code
written for it now** — the seams that support them exist for v1.0 reasons anyway.

- [ ] Multiple simultaneous virtual screens
- [ ] Adaptive bitrate
- [ ] Stronger auth than the PIN
- [ ] Other desktops / display servers (GNOME, Sway, KDE-on-X11)
- [ ] **LAN mDNS hostname (e.g. `monlet.local`)** — single word you type on a
  device with no camera instead of the IP address:port. Needs mDNS service
  registration (Avahi/avahi-python, already installed on most KDE desktops).
  Requested 2026-08-10.
- [ ] **Manual rotation button** — auto-hiding on-screen button for devices
  without a gyroscope. Requested 2026-08-10 alongside the orientation-resize
  feature (Known bugs #1).
- [ ] **Connect-without-QR choice + multiple devices** — a client that opens
  the endpoint directly (no QR) may choose to attach to an existing virtual
  monitor or create a new one; support several devices sharing one virtual
  monitor or each having their own. The oldest still-connected device's
  resolution and rotation govern the shared monitor. Requested 2026-08-10;
  overlaps with "Multiple simultaneous virtual screens" above.
- [ ] **Self-hiding disconnect button + terminal-free session** — a
  self-hiding button on the client UI that terminates the active connection;
  pressing it with no other device connected ends the whole session. If the
  user opens the URL while no monitor is active, a new session starts without
  needing the terminal. Normal operation unchanged. Requested 2026-08-10.
- [ ] **USB cable as a network adapter (usbmuxd-style tethering)** — use a
  USB cable as the link between phone and PC instead of Wi-Fi, a wired
  second-screen connection. Idea only, not a plan. **Conflicts with the
  `[-] USB / wired transport` cut item above** — would need that line
  un-cut and a decision record in `docs/DECISIONS.md` before any code.
  Requested 2026-08-10.
- [ ] **NiceGUI web control panel for a completely terminal-less
  operation** — run everything (start/stop, settings, config) from a
  browser page served by the app instead of the terminal. Idea only, not a
  plan; shares the "terminal-free session" theme with the item above but
  is its own scope (a whole admin UI, not just a disconnect button).
  Requested 2026-08-10.

## The modularity budget

Four seams exist and no more: `display/`, `capture/`, auth, config. Adding a
fifth requires an explicit decision recorded in `docs/DECISIONS.md`.

Everything else — daemon, CLI, tray, web server, QR — is written concretely with
no abstraction until a real second case appears. See BRIEF §5.11 for the rules.

---


## Session log and decision history

Both moved to **`docs/archive/HISTORY.md`** on 2026-08-09.

**At the end of a session, append your log row there, not here.** And
*replace* the "Where I am right now" block above rather than adding to it —
move the old one into the archive's "Superseded" section. That block is the
first thing every future session reads; it earns its size by being short.
