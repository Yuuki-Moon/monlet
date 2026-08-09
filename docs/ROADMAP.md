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

> **M5 — Daemon, IPC, CLI is DONE `[x]`, user-verified over SSH (2026-08-09).**
> **M6 is now IN PROGRESS `[~]`.** Six pieces have landed across this
> milestone so far, `make check` green at 252 tests (was 226), **none
> user-verified against a real tablet yet:**
>
> 1. **ASCII QR code** (D26) — `monlet on` and `first-light` both print one
>    alongside the plain URL, using `segno`. Encodes the plain URL only, no
>    PIN — that seam doesn't exist yet.
> 2. **M6's capture-backend-structure checklist line corrected** (`[-]`, D14)
>    — skipped on purpose, not forgotten. Still only one capture
>    implementation exists; building `base.py`/`registry.py` now would be an
>    abstraction with no second case, which `docs/BRIEF.md` §5.11 rule 3 and
>    D16 both forbid.
> 3. **`src/monlet/auth.py`** (new module, `docs/BRIEF.md` §5.6) — the PIN +
>    device-token primitives, in one small seam as required: `generate_pin`,
>    `generate_token`, `store_token`/`load_token`/`clear_token` (durable,
>    `paths.device_token_file()`, deliberately not the snapshot file — see
>    D8/D19), and constant-time `check_pin`/`check_token`. 15 new tests,
>    written first and shown failing before the module existed.
> 4. **`daemon.py`'s `forget` command now calls `auth.clear_token()`**
>    instead of returning the old "not implemented" stub — `monlet forget`
>    over a live daemon really clears the remembered device now. Test
>    rewritten first (`test_forget_clears_the_remembered_device`, shown
>    failing against the old stub before the fix), then the two-line change
>    in `daemon.py`'s `_dispatch()`. (*Corrected in place per D14: this item
>    originally said nothing yet checks a token on an incoming connection —
>    item 6 below, the `capture/pairing.py` wiring, is exactly that check,
>    so the stale cross-reference has been removed.*)
> 5. **PIN display alongside the QR code.** `auth.generate_pin()` is now
>    called once per run inside `first_light.run()` and printed next to the
>    QR, in both `first-light` and `monlet on` (threaded through
>    `on_ready(url, pin)` → `daemon.py`'s `_State`/`status` reply →
>    `cli_commands.cmd_on()`, since the CLI process never sees the detached
>    daemon's own stdout). (*Corrected in place per D14: this item
>    originally called the PIN "cosmetic only." Item 6 below makes it real
>    — `capture/pairing.py` now checks it. What's still true: a scanned QR
>    code carries the PIN in its URL and connects directly; a manually-typed
>    bare URL lands on the PIN-entry form instead.*) Test-first throughout;
>    each new test shown failing before its fix (wrong `on_ready` arity,
>    missing `pin` key, missing printed string). Splitting this out also
>    pushed two files over the 200-line cap: `first_light.py`'s
>    `d7_warning()`/`firewall_hint()` moved into a new `messages.py` (with
>    its tests in `tests/test_messages.py`), and `tests/test_first_light.py`'s
>    `run()`-orchestrator tests moved into a new `tests/test_first_light_run.py` —
>    both are file-organization splits only, no behavior changed by the split
>    itself.
>
> 6. **The PIN and cookie now actually gate access** — new
>    `src/monlet/capture/pairing.py`, the one place `capture/web.py` calls
>    into `auth.py` (per `auth.py`'s own docstring). `GET /vnc_lite.html`
>    checks, in order: a valid `monlet_device_token` cookie (remembered
>    device, admitted with no PIN) → a matching `pin` query param (fresh
>    pairing, mints and stores a new token if `remember_device` is on) →
>    neither (serves a small inline PIN-entry form instead of the real
>    page). `capture/web.py::start()` and `capture/assets.py::client_url()`
>    both gained required `pin`/`remember_device` parameters — no
>    defaults, same style as `CHANGEME_password` — threaded all the way
>    through `first_light.py::run()`, `daemon.py::serve()`,
>    `daemon_cli.py`, and `first_light_cli.py` (the latter two read
>    `config.load().remember_device`, which already existed as a config
>    field with nothing reading it until now). PIN generation in
>    `first_light.run()` moved earlier — before the web server starts,
>    since the gate needs it from the first request onward.
>    **Found and fixed a real, live bug while wiring this, not a test
>    artifact:** `auth.check_token(presented, stored)` crashed with
>    `TypeError` whenever `presented` was `None` — which is exactly what
>    `request.cookies.get()` returns on every normal request with no
>    cookie sent at all (the majority case, e.g. every first-ever visit).
>    The function only guarded `stored is None`, not `presented is None`.
>    Caught by a new test (`test_check_token_rejects_when_nothing_presented`)
>    before `pairing.py` was even finished, fixed in `auth.py` itself,
>    `docs/DECISIONS.md`-worthy but folded into this session rather than a
>    separate response since it's a one-line, obviously-correct fix to code
>    from an earlier session. Test-first throughout, including an
>    end-to-end test (`test_first_light_pairing.py`) that starts a real
>    `first_light.run()`, fetches the exact URL `on_ready` receives against
>    a live aiohttp server, and confirms it actually admits — not just that
>    a PIN-shaped string appears somewhere. **Still not built:** no HTTPS
>    anywhere in this project (LAN-only by design), so the cookie has no
>    `Secure` flag and travels in plain text, same trust model as the VNC
>    password already has (D8) — stated explicitly in `pairing.py`'s own
>    docstring, not hidden.
>
> **Next up, still M6:** create-on-connect (the virtual monitor is created
> only after a client connects and reports its screen size, not eagerly on
> `on`) — a genuinely large, separate architectural change (new daemon
> state machine, a new control-channel route, a vendored-`vnc_lite.html`
> edit needing its own decision record, connect/reconnect timeout logic,
> and sizing math), scoped but deliberately deferred to its own dedicated
> session rather than folded in here. After that: the client-side JS
> (reconnect, wake lock, fullscreen) and the VNC-port security lockdown
> (D7) are all still open, unticked, in the checklist below.

**The four things M6 needs to know from M5** — everything else about M5 is in
`docs/archive/HISTORY.md`:

1. **`forget` was a deliberate M5 stub**, not a bug and not an oversight. It
   returned `{"ok": false, "error": "not implemented until M6"}` because device
   tokens did not exist until M6 created them. **Now implemented for real**
   (this session) — it calls `auth.clear_token()`.
2. **"No client connects → tear down" was never M5's job.** It belongs to
   create-on-connect, which is an M6 concept. It is listed in M6's checklist
   below, correctly unticked.
3. **Binding the Unix socket IS the single-instance guard**
   (`ipc.bind_or_detect_stale()`). There is no PID file, on purpose. It already
   handles the stale-socket case by trying a real connect before deciding a
   leftover socket file is safe to replace. Do not add a second guard.
4. **M6's first commit is already done.** Extending `tests/test_leak.py` to the
   capture strings was M6's designated first task; M4.5 satisfied it. See M6's
   checklist.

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
- [~] `.opencode/plugins/file-size-guard.ts` — enforces the 200-line cap.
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

## M6 — Streaming + client page `[ ]`

**Goal:** the picture reaches the tablet.

- [ ] Web server serving the client page
- [ ] Stream bridge (Path A: websockify + noVNC — or Path B if M1 said so)
- [ ] Client page: fullscreen on double-tap
- [ ] Client reports its screen size + devicePixelRatio on connect
- [ ] **Create-on-connect:** virtual monitor is created only after a client
      connects, sized to its aspect ratio — `on` still detaches immediately
- [ ] No client before timeout → exit cleanly, nothing was ever created
- [ ] Long edge capped at 1920; round to a sane mode
- [ ] Fallback resolution if the client fails to report
- [ ] **Reconnect as a first-class path** — verified by deliberately closing the
      browser tab and returning; the top open complaint against similar tools
- [ ] **Screen Wake Lock** on the client so the tablet stops sleeping
- [ ] Stable port and URL across restarts (never randomized)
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
- [ ] **SECURITY — lock down the raw VNC port.** `krfb-virtualmonitor` has no
      bind-address option and listens on `0.0.0.0`, so the VNC port is exposed
      to the whole LAN behind only an 8-char-capped VNC password — bypassing the
      PIN/token auth entirely. Either firewall it or ensure only `localhost`
      reaches it. **This is a requirement, not polish.** (M1 finding)
- [ ] **Cursor fix:** vendored noVNC must NOT request cursor-shape
      pseudo-encoding, so the server composites the cursor into the frames
      instead (verified possible in M1). Test on a real touch device.
- [ ] **If Path B:** software-encode fallback when VAAPI is absent, with a
      logged warning — mandatory for VM support, never a cryptic failure
- [ ] Quality setting lives in config, not hardcoded inline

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
- [ ] Every module under 200 lines — verified, not assumed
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
