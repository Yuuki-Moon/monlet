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
> `ipc.py` (the Unix-socket wire protocol), `daemon.py`/`daemon_cli.py`
> (monletd, wrapping `first_light.run()` behind IPC instead of SIGINT), and
> `cli_commands.py` (the real on/off/status/forget/toggle logic cli.py
> dispatches to) are all written, tested first, and `make check` is green
> at 223 tests. AI-verified first via `scripts/daemon-verify.py` and a
> hand-run `on` → `--recover` failure test that found and fixed a real
> orphaned-daemon bug (D25, `_run-daemon` added to
> `recover.py`'s `STRAY_PROCESS_PATTERNS`).
> **Then user-verified for real, this session:** `monlet on` from one
> terminal, `monlet status` from a separate SSH session (confirmed
> running), closed the terminal `on` was launched from — the daemon kept
> running and the tablet stayed connected — then `monlet off` from the SSH
> session stopped it cleanly, with `kscreen-doctor -o -j` matching the
> pre-test baseline. This satisfies M5's exact "done when" bar: behaves
> over SSH, and killing the terminal doesn't kill the daemon.
> **`forget` stays honest, not swept under `[x]`:** it's a deliberate
> not-implemented stub (`{"ok": false, "error": "not implemented until
> M6"}`) since device tokens don't exist until M6 — untested by the user
> this round, but that's expected, not a gap. Same for the "no client
> connects, tear down" timeout: it's create-on-connect's own concept
> (M6), not something M5 was ever meant to build — see the scope decision
> in M5's own checklist below.
> **Single-instance guard:** binding the Unix socket IS the guard
> (`ipc.bind_or_detect_stale()`) — no separate PID file. Handles the
> classic stale-socket-file gotcha (a previous daemon died without
> closing it) by attempting a real connect before deciding the file is
> stale and safe to replace.
> **Next milestone: M6 — Streaming + client page.** Per the working
> agreement, plan mode first before any of it gets built. The roadmap
> already flags M6's very first commit: extend `tests/test_leak.py` to
> cover M6-era capture strings, before any new capture code exists — see
> M6's checklist below.
> **M4.5 — First Light is DONE `[x]`, fully user-verified (2026-08-09).**
> All three real-device questions this milestone existed to answer are now
> settled by the user themselves, on their own tablet, not just by the AI:
> the cursor is visible, the connection works, and the background-workspace
> test passes (content kept streaming after switching KDE desktops). Full
> story of how each was found and fixed:
> **Cursor (D3):** root-caused by the AI via a real Firefox noVNC client
> and a recursive "hall of mirrors" self-capture proving the cursor is
> genuinely baked into the streamed pixels — operator error, not a bug, no
> code change needed. User then confirmed manually on their actual tablet.
> See `docs/DECISIONS.md` D3's second 2026-08-09 addendum.
> **Connection (D24, new):** the user's tablet couldn't connect at all —
> not a cursor issue, the page never loaded. Root cause: `ufw` (active,
> default-drop policy) was blocking port 7842 (the web server); port 6080
> happened to be open by accident from earlier testing. `sudo ufw allow
> 7842/tcp` fixed it. **This is a different problem from D7** (D7 is the
> VNC port being too exposed; this is the web port being too closed). Per
> the user's direction, one small piece of M7's already-planned "firewall
> diagnostic" item was pulled forward and built: `first_light.firewall_hint()`
> now prints a fixed suggestion (real port, example `ufw` command)
> alongside the URL on every run. Tests written first and shown failing,
> then implemented — 198 tests (was 197), `make check` green. **Automatic
> port-opening/restoring is explicitly NOT built** — needs sudo/polkit,
> scoped to M8, not M4.5. See D24.
> **Background-workspace test:** AI-verified first (mpv pinned "on all
> desktops" via a KWin script, confirmed still updating via raw
> framebuffer diffs after a desktop switch), then the **user ran it
> themselves** and confirmed their tablet kept updating live. Worth
> recording for next time: on this Plasma/Cachy OS build, the "on all
> desktops" pin isn't a top-level window-menu item — it's nested under
> "Select which desktop" → "All Desktops".
> **Next milestone: M5 — Daemon, IPC, CLI.** `first-light`'s foreground,
> no-daemon chain gets replaced by a real background daemon with
> `on`/`off`/`status`/`forget`/toggle over a Unix socket. Per the working
> agreement, plan mode first before any of it gets built.
> **This session's diagnostic work (2026-08-09), in full:** snapshotted
> before touching anything. Ran `first-light`, captured the cursor via
> `gvnccapture` with the mouse over the virtual monitor's space vs. not —
> present in one, absent in the other. Opened the printed URL in Firefox
> and confirmed the cursor is baked into the streamed canvas (the
> recursion test above). For the background-workspace test: launched mpv
> playing a moving test pattern, dragged it onto the virtual monitor by
> hand (KWin's scripting API refused to move windows programmatically —
> `frameGeometry` writes silently no-op for reasons not fully diagnosed,
> not worth chasing further for a one-off test), pinned it "on all
> desktops" via a one-line KWin script, added a second virtual desktop via
> the same script (this machine normally only has one), switched to it,
> and confirmed via two raw-framebuffer captures 3 seconds apart (~3,440
> differing pixels) that the stream kept updating. Cleaned up afterward:
> removed the extra virtual desktop, killed mpv and Firefox, tore down
> `first-light`. **Two more accidental orphan-cleanup exercises of
> `--recover`** happened this session (background process launches dying
> to tool/shell timeouts, not code bugs, orphaning
> `krfb-virtualmonitor`/`websockify` each time) — both times `--recover`
> restored the display byte-identical to the pre-session snapshot. A clean
> SIGINT teardown was also exercised once, with no orphans. `make check`
> stayed green throughout (197 tests, unchanged from before this session —
> no code was touched, only docs).
> **Previous session summary (2026-08-09, building the chain):** built the
> whole M4.5 chain in 7 commits:
> the capture leak test (written before any capture code, per the working
> agreement), vendored noVNC with the D3 cursor patch, `capture/assets.py`
> (finds the vendored page, builds the client URL), `capture/web.py`
> (aiohttp, serves it), `capture/bridge.py` (spawns/stops `websockify`),
> and finally `first_light.py`/`first_light_cli.py` wiring it all to a real
> backend behind the new `monlet first-light` command. 209 tests passing
> (was 163), `make check` green throughout.
> **The AI then ran `monlet first-light` for real** against the live
> desktop (not just the test suite) — snapshotted first with
> `kscreen-doctor -o`, per the display-safety rule. Confirmed: the real
> `Virtual-monlet` output appeared, the web server served the vendored page
> with correct MIME types, `websockify` was listening and accepting
> WebSocket upgrades, the printed URL used the real LAN IP (not
> `127.0.0.1`), and Ctrl+C tore everything down with the display left
> byte-identical to the pre-test baseline. Separately, by accident, a tool
> timeout orphaned a real `krfb-virtualmonitor`/`websockify` pair —
> `monlet --recover` cleaned them up correctly, an unplanned but genuine
> live exercise of `--recover` against exactly the failure mode this
> milestone could produce.
> **Found and fixed a real bug in the shared leak-test detector** (not
> introduced this session, just found by it): `tokenize.STRING`/`NAME`
> alone cannot see inside an f-string on Python 3.12+, because PEP 701
> tokenizes f-string text as `FSTRING_MIDDLE` instead. Both `test_leak.py`
> and `test_leak_capture.py` were silently unable to catch a leak hidden in
> an f-string. Fixed, and reconfirmed the fix actually works (wrote a
> throwaway leak, watched it fail correctly, deleted it). See
> `docs/DECISIONS.md` D23.
> Two decisions recorded: D22 (aiohttp over `websockify --web`, and D7 —
> the raw VNC port's LAN exposure — accepted as a known, warned-about gap
> for this milestone, real fix scoped to M6), D23 (the f-string leak-test
> bug above). `docs/ARCHITECTURE.md`'s `capture/` section was **wrong on
> disk** (planned a `base.py`/`registry.py` shape that was deliberately not
> built — one implementation doesn't need an abstraction) and is corrected
> in place per D14.
> **Two M4.5 checklist items stay `[ ]` on purpose** — cursor visibility and
> the background-workspace test both need a real tablet browser pointed at
> the printed URL, which nothing server-side can confirm on its own.
> **Next action:** run `monlet first-light` (or `python -m monlet
> first-light` from the repo root) yourself, open the printed URL on a
> phone or tablet on the same LAN, and check: does it connect at all, is
> the cursor visible, does the background-workspace test pass (pin the
> test window "on all desktops" first, per the note below, or you'll just
> hide it again like M1 did). Tick M4.5's remaining checklist items only
> once you've actually seen it.
> **Blocked on:** nothing — the code and server-side chain are done and
> AI-verified; what's left needs a human with a tablet.
> **Previous milestone (M4), for context:** 2026-08-05 — built M4 in four
> commits: `runner.spawn()` for long-running processes, the `display/`
> seam, the KDE Wayland backend, then the live verification script. 163
> tests green (was 66), `make check` clean. **The user then ran
> `scripts/m4-verify.py` for real** — one round, then ten — and both passed
> with the display byte-identical afterwards and no orphaned processes.
> M4's "done when" bar is genuinely met, not asserted. Three decisions
> recorded: D19 (six interface methods, not the eight BRIEF §5.10 specified
> — `state.py` already does snapshot/restore and `--recover` depends on
> it), D20 (the leak test exempts comments and allowlists
> `state.py`/`recover.py`, because `--recover` must work on an SSH shell
> where `XDG_CURRENT_DESKTOP` is unset — the same trap as D18), D21
> (`spawn()` and why `run()` could not do it). `docs/BRIEF.md` §5.10 and
> `docs/ARCHITECTURE.md` were **wrong on disk** and are corrected in place per
> D14. **Two tests were found to be fake and fixed** — see the session log;
> both passed against deliberately injected bugs. **Three M4 items stay `[~]`
> on purpose** — the error paths, the unsupported-environment branches and
> the poll-vs-sleep distinction were never exercised by a run where nothing
> went wrong. Ticking them would have been tidier and false.
> **Next action (M4 context, superseded — see above for what's current):**
> M4.5 — First Light. Plan mode first, per the working agreement. It needs a
> web server, `websockify` and a vendored noVNC, and it is where D7 (the raw
> VNC port is LAN-reachable) stops being theoretical.
> **Blocked on:** nothing
> **Previous session (M3, for context):** 2026-08-04 — user ran the real M3
> recovery rehearsal
> twice. First: real snapshot, broke the display for real
> (`kscreen-doctor output.HDMI-A-1.mode.640x480@60`), SSH'd in from their
> phone, ran `monlet --recover`. **Found a real bug**: `kscreen-doctor` needs
> `WAYLAND_DISPLAY` to reach the compositor, and a bare SSH shell has
> `XDG_RUNTIME_DIR` but not `WAYLAND_DISPLAY` — confirmed directly by the Qt
> xcb-platform-plugin error it threw without it. Manually exporting
> `WAYLAND_DISPLAY=wayland-0` fixed it; screen confirmed restored by eye.
> Fixed properly in code (not just documented): `state.capture()` now
> records `WAYLAND_DISPLAY` in the snapshot, `recover.py` passes it
> explicitly to every `kscreen-doctor` call. See D18 in `docs/DECISIONS.md`.
> 17 new tests, `make check` green at 66 tests. Second rehearsal, same
> session: fresh snapshot, broke the display again, opened a **fresh** SSH
> session confirmed to have no `WAYLAND_DISPLAY` set (checked with `echo`
> first, specifically so a leftover value from rehearsal one couldn't make
> the old behavior look like a pass), ran `monlet --recover` with no manual
> export — worked, user confirmed the physical screen restored. Both the
> manual and automated paths are now verified live, not just unit-tested.
> **M3 marked `[x]`** — its "done when" bar (break the display, SSH in, run
> `--recover`, confirmed back to normal) has now genuinely been met, twice.
> **Caveat carried forward, not hidden:** "`--recover` works with the daemon
> dead" is true only by construction right now, because M5 (the daemon)
> doesn't exist yet — there is nothing to actually be dead. That specific
> case cannot be tested for real until M5 exists; re-check it then rather
> than treating M3's `[x]` as covering it.

*Update these four lines at the end of every session. They're the first thing
you and the AI both read.*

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

## M0 — Decisions, naming, spec `[x]`

**Goal:** know exactly what we're building before anyone writes code.

- [x] Scope locked (viewport only, LAN only, KDE only, no audio)
- [x] Desk research done — KDE path chosen over DE-agnostic
- [x] Project brief written
- [x] AI-development practices researched and folded into the brief
- [x] Pre-flight research checklist written
- [x] This roadmap
- [x] **Name chosen** ← the one blocker for everything downstream

**Done when:** the name is picked and hardcoded into the brief.

CHOSEN NAME IS monlet

---

## M1 — Pre-flight research `[x]`

**Goal:** replace assumptions with measurements, before any architecture.

- [x] Block 0 — try Deskreen and KDE Connect first; answer "why build this?"
- [x] Block A — environment facts
- [x] Block B — safety net (snapshot, SSH confirmed, emergency reset memorized)
- [x] Block C — `krfb-virtualmonitor` spike
- [x] Block D — browser path + **the framerate verdict**
- [-] Block E — Path B viability *(not needed — Path A cleared the bar)*
- [x] Block F — recovery rehearsal
- [x] `RESEARCH.md` filled in

**Done when:** you can answer, from your own machine: is this worth building at
all? Path A or Path B? Wayland or X11? And you've recovered from a deliberately
broken display once.

**Answers, all recorded in `RESEARCH.md`:**
- **Wayland only.** `krfb-virtualmonitor` hard-refuses to start on X11
  (`Virtual Monitors are only supported on Wayland`). Not a preference — a
  hard requirement. X11 support is dead for this approach.
- **Path A.** ~15 fps, "choppy but usable" for scrolling and window dragging,
  which clears the brief's 15 fps floor. Video is unwatchable — accepted, since
  video was only ever a nice-to-have.
- **Recovery is easier than feared.** Even `SIGKILL` leaves no mess: KWin tears
  the virtual output down on its own, sub-second, display byte-identical to
  baseline afterwards.
- **Cursor is solved, confirmed working end-to-end.** Root-caused to noVNC
  requesting cursor-*shape* encoding and rendering it as a CSS cursor
  (invisible on touch). Verified with `gvnccapture` that the server composites
  the cursor into the framebuffer when shape isn't requested. Fix (D3) was
  vendored and patched into noVNC in M4.5, earlier than originally planned
  here — see `docs/DECISIONS.md` D3. **Confirmed 2026-08-09 with the patched
  noVNC itself from a real browser client** — the earlier "no cursor on a
  real tablet" report was operator error (mouse not over the virtual
  monitor's off-screen space), not a bug. See D3's second 2026-08-09
  addendum.

**Still genuinely unverified by a human (AI-verified this session, carried
into M4.5's remaining checklist):**
- The background-workspace / 1-fps trap test. The original M1 attempt to rig
  it was methodologically flawed (KWin desktops are session-wide, so
  switching hid the test window instead of isolating the virtual output's
  rendering — pinning the window "on all desktops" first is required).
  **AI-verified 2026-08-09** with a correctly-rigged version of this exact
  test — see "Where I am right now" above and M4.5's checklist — but not yet
  watched live by a human.

**Why this is first:** every later milestone assumes an answer to these. Getting
them wrong costs a rewrite of M4 and M6.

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
      session, which would pull in BRIEF (991 lines) + ROADMAP (471) every time
      and bury `AGENTS.md`. That is the context bloat §6.2 forbids.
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

## M3 — Safety core `[x]`

**Goal:** the safety net exists before anything that can break the display.

- [x] `runner` module — every external command goes through here, fakeable in
      tests *(built in M2, since everything else depends on it — carried here
      since M3 is where it actually gets used for the first time)*
- [x] Tests for `runner` (with a fake subprocess) *(also M2)*
- [x] State snapshot: write display config + PIDs to disk — `state.py`,
      `state.capture()` + `state.write()`. **Uses `kscreen-doctor -j`, not
      `-o -j`** — the latter appends trailing ANSI text that breaks
      `json.loads()`, measured directly; corrected in `docs/BRIEF.md` §5.3.
      Atomic write (tmp file + rename) to both the runtime and durable paths.
      Also records `wayland_display` (added mid-M3, see D18) so `--recover`
      knows which compositor socket to use later.
- [x] State restore: read it back, handle corrupt/partial files —
      `state.read()`, falls back to the durable copy, raises a caught
      `SnapshotUnavailable` on missing/corrupt/truncated JSON rather than
      crashing.
- [x] `--recover` — force-kill, restore, report — `recover.run_recovery()`,
      wired into `cli.py --recover`. Kills recorded PIDs and stray
      `krfb-virtualmonitor`/`websockify` by name with **SIGKILL** (not
      SIGTERM — this is the emergency path; RESEARCH.md measured SIGKILL
      alone leaves the display byte-identical to baseline, and a process can
      choose to ignore SIGTERM).
- [~] `--recover` works with the daemon dead — no code path depends on a
      daemon; M5 doesn't exist yet, so this is true by construction, not
      because it's been exercised for real. **Left `[~]`, not `[x]`, on
      purpose** — re-check once M5 exists. Does not block the rest of M3.
- [x] `--recover` works over SSH with no graphical session — **verified live
      by the user, twice**: once with a manual `WAYLAND_DISPLAY` export
      (found the bug), once fully automated in a fresh SSH session with no
      manual export (confirmed the fix). See below and D18.
- [x] `--recover` degrades gracefully — step 3 failing doesn't skip steps 4
      and 5 — every step in `recover.py` is independently wrapped; tested
      with a `FakeRunner` that fails every mutating call and confirms the
      disable step and final report still happen.

**Tests:** `tests/test_state.py`, `tests/test_output_info.py`,
`tests/test_state_snapshot.py`, `tests/test_recover.py`,
`tests/test_recover_degraded.py`, `tests/test_runner.py`, plus a `--recover`
CLI test in `tests/test_smoke.py` — 66 tests total, all against `FakeRunner`,
never a real display command. `make check`: green.

**Manually run for real, live, by the user — twice:**

1. First rehearsal: real snapshot captured, display broken for real
   (`kscreen-doctor output.HDMI-A-1.mode.640x480@60`), SSH'd in from a phone,
   ran `monlet --recover`. **Found a real bug**: `kscreen-doctor` (a Qt app)
   needs `WAYLAND_DISPLAY` to reach KWin, and it was not set in the bare SSH
   shell — confirmed directly by the Qt xcb-platform-plugin abort it threw
   without it. Manually running `set -x WAYLAND_DISPLAY wayland-0` fixed it;
   `monlet --recover` then ran, and the physical screen was confirmed by eye
   back to `1920x1080@60`.
2. Fixed properly in code afterward: `state.capture()` now records
   `WAYLAND_DISPLAY` in the snapshot, and `recover.py` passes it explicitly
   to every `kscreen-doctor` call — see D18 in `docs/DECISIONS.md`.
3. Second rehearsal, same session: fresh snapshot, display broken again, a
   **new** SSH session opened and confirmed (via `echo $WAYLAND_DISPLAY`
   printing nothing) to have no manually-set value left over from rehearsal
   1 — so the test couldn't accidentally pass for the wrong reason. Ran
   `monlet --recover` with no manual export. Worked; physical screen
   confirmed restored by the user.

**Found this session, not yet built, tracked elsewhere so it isn't lost:**
- `on` must snapshot on every single run, not just once — see the new item
  under M5 below.
- The QR screen should print the `--recover` command alongside it, so a user
  mid-emergency doesn't need to remember it exists — see the new note under
  M7 below.

**Done when:** you can deliberately break your display, SSH in from your phone,
run `monlet --recover`, and be back to normal — **and the test suite never
touches your real display.** ✅ Met, twice, for real.

**This was the most important milestone in the project.** Everything after it
is built on the assumption that mistakes are recoverable. It was not rushed,
and it was not marked `[x]` on the AI's word — the user broke their own
display, over SSH, from their phone, and watched it come back, twice, before
this checkbox was allowed to change.

---

## M4 — Display engine `[x]`

**Goal:** create and destroy a virtual monitor reliably.

> **Status: done, user-verified on real hardware 2026-08-05.** The user ran
> `scripts/m4-verify.py --rounds 1`, then the full ten rounds. Both passed:
> every round created `Virtual-monlet`, resized it, moved it and destroyed it,
> and `kscreen-doctor -o` came back **byte-identical to the baseline** each
> time. No leftover `krfb-virtualmonitor` or `websockify` processes afterwards,
> single real output, no custom modes left registered.
>
> **The AI predicted this would fail on first contact** — "expect it to find
> something, the way M3 found the `WAYLAND_DISPLAY` bug." It did not. The code
> worked first time on real hardware. Recorded because the prediction was
> wrong, not because it was right: calibrate on outcomes, not on confidence.

- [x] Create virtual output (`krfb-virtualmonitor` wrapper) — `kde_wayland.py`
- [x] Detect the output's real name (it may not be what you asked for) —
      polls and matches `Virtual-monlet`, never builds the name from the
      argument. Confirmed live: all ten rounds got `Virtual-monlet` back.
- [x] Set resolution and position (`kscreen-doctor` wrapper) — ten resizes
      across three aspect ratios and ten moves, all reported ok
- [x] Position policy: respect manual repositioning per M1 C.7 findings —
      **implemented by doing nothing.** Measured: KDE already places the output
      at `1920,0` and remembers a hand-set position by output UUID across
      teardown. `create()` never calls `set_position()`. Nothing to verify at
      runtime because no code runs.
- [x] Config option to disable position management entirely —
      `config.manage_position`, already existed from M2
- [x] **Backend structure:** `display/base.py`, `registry.py`, `kde_wayland.py`
      + stubs for kde_x11 / gnome_wayland / wlroots — **six methods, not eight;
      see D19**
- [x] Environment detection via `XDG_CURRENT_DESKTOP` + `XDG_SESSION_TYPE` —
      the live run selected `kde_wayland.Backend` from the real environment
- [x] **Leak test:** `tests/test_leak.py`. **Verified not vacuous** — a real
      `kscreen-doctor` call planted in `cli.py` was caught. Two deliberate
      narrowings, see D20.
- [x] Destroy cleanly, verify nothing lingers — polls until the output is
      gone. Ten destroys, zero drift, no orphaned processes afterwards.
- [x] Poll for the output name after launch — polls at 0.1s, never sleeps
      blindly. See the caveat below on what this did *not* prove.
- [x] `addCustomMode` (dots, mHz) then `.mode.` (WxH@Hz) — both, in that order,
      with a test asserting the ordering. Ten live resizes all succeeded, so
      the two-syntax sequence is confirmed correct against real KDE.
- [x] Snapshot is always written *before* any mutation —
      `tests/test_snapshot_ordering.py`. **The first version of this test did
      not work** (see the session log); it now asserts on an ordered timeline
      AND on the file existing on disk at spawn time.
- [x] Tests, entirely against the fake runner — 163 green, `make check` clean

**Deliberately still `[~]` — the live run could not reach these.** Ticking
them would have made the list tidier and been false:

- [~] Handle "it's already running" and "it failed to start" — including the
      silent-failure case, since the program logs only to `journalctl --user`.
      **Unit-tested only: nothing failed during the live run, so these error
      paths executed zero times in ten rounds.** Still `[~]` for
      `krfb-virtualmonitor` itself — this exact failure shape (silent exit on
      port collision) WAS live-verified in M4.5, but for `websockify`
      (`capture/bridge.py`), a different program with the same shape of bug.
      `krfb-virtualmonitor`'s own version of this is still untested outside
      the unit suite.
- [~] Unsupported combo → clear message naming detected vs supported.
      **Only KDE-on-Wayland was ever exercised.** The X11, GNOME and wlroots
      branches have never run outside a unit test, and cannot be checked from
      this machine without logging into a different session type.
- [~] Poll for the output name rather than sleeping blindly — the polling
      *code* is verified working, but **a fast machine cannot tell correct
      polling apart from "a fixed sleep that happened to be long enough."**
      RESEARCH.md measured ~1s registration; this machine may simply never be
      slow enough to distinguish the two. Re-check if it ever runs in a VM
      (M10), which is where a slow register would actually show up.

**Done when:** create → resize → move → destroy runs 10 times in a row and
`kscreen-doctor -o` is byte-identical before and after. ✅ **Met 2026-08-05**,
run by the user, both `--rounds 1` and the full ten.

Re-run it any time with:

```
.venv/bin/python scripts/m4-verify.py --rounds 1    # one round
.venv/bin/python scripts/m4-verify.py               # the full ten
```

Your screen will flicker and a second monitor will appear and vanish — that is
the point. If anything goes wrong: `monlet --recover`.

**Known risk — did not materialise.** M1 Block C raised the possibility that
the output lingers after exit, which would have made cleanup its own
sub-problem. Ten live cycles left zero drift, so it does not.

---

## M4.5 — FIRST LIGHT (the early-testing milestone) `[x]`

**Goal: see it actually work, as early as possible.** No daemon, no tray, no QR,
no PIN, no polish. One foreground command that creates the monitor, serves a
page, and stops on Ctrl+C.

- [x] One command runs the whole chain in the foreground — `monlet
      first-light` (`python -m monlet first-light` also works).
      **User-confirmed from an actual tablet browser this session
      (2026-08-09)** — after opening port 7842/tcp in `ufw` (see D24),
      the user connected for real and confirmed the cursor is visible.
      Also AI-verified multiple times: virtual monitor created, page
      served, `websockify` bridge listening, Ctrl+C tore everything down
      cleanly, display byte-identical to baseline afterward.
- [x] Virtual monitor created, page served — **user-confirmed from a real
      tablet on the LAN this session**, after opening the firewall (D24).
      Also confirmed with `kscreen-doctor`, `curl`, `ss`, and a real
      Firefox noVNC session from the same machine.
- [x] Ctrl+C tears everything down cleanly — AI-verified multiple times now:
      by design (SIGINT via `asyncio`'s signal handler, exercised again
      this session with no orphans), and by accident twice more this
      session plus once in the session before (a tool/shell timeout
      orphaned the real processes each time; `monlet --recover` cleaned
      them up correctly every time, display ended up byte-identical to
      baseline). See `docs/DECISIONS.md` D22.
- [x] **Cursor is visible on the virtual screen.** **RESOLVED and
      user-confirmed this session (2026-08-09) — was operator error, not
      a bug.** AI diagnosis first: with the mouse over the virtual
      monitor's off-screen coordinate space, a real Firefox noVNC client
      (not `gvnccapture`) showed the cursor baked into the streamed canvas
      pixels, confirmed via a recursive self-capture showing the cursor
      at every nesting level. **The user then confirmed it manually on
      their actual tablet** — no code change was needed. See
      `docs/DECISIONS.md` D3's second 2026-08-09 addendum for the full
      test.
- [x] **Background-workspace test:** put a video on the virtual screen, switch
      your primary display to another workspace/activity, confirm the
      client still updates (a known 1-fps trap in similar tools).
      **USER-CONFIRMED this session (2026-08-09), from their own tablet.**
      AI-verified first: mpv playing a moving test pattern, dragged onto
      the virtual monitor, pinned "on all desktops" via KWin script, then
      switched to a second virtual desktop and back — confirmed via two
      raw-framebuffer captures 3 seconds apart, ~3,440 differing pixels,
      not frozen. **The user then ran the test themselves** and confirmed
      the tablet kept updating live when switching desktops. Worth noting
      for next time: on this Plasma/Cachy OS build, the "on all desktops"
      pin is NOT a top-level "More Actions" item — it's nested inside
      "Select which desktop" → "All Desktops", one level deeper than the
      AI's own KWin-script approach needed to know about.
- [x] **Firewall hint printed alongside the URL.** Added this session
      (2026-08-09), one small piece of M7's checklist pulled forward early
      — see `docs/DECISIONS.md` D24. `first_light.firewall_hint()` prints
      a fixed suggestion (real port number, example `ufw` command) every
      run, unconditionally — no firewall-type detection. Tests written
      first and shown failing, then implemented; `make check` green (198
      tests, was 197). **Automatic port-opening/restoring is explicitly
      NOT built** — needs sudo/polkit, scoped to M8.
- [x] Committed as a real part of the codebase, not a throwaway — 7 commits,
      209 tests, `make check` green.

**Done when:** you drag a window onto the virtual screen and see it on your
tablet — from code you wrote, not from manual shell commands. **DONE, fully
user-verified this session (2026-08-09):** the cursor works, the connection
works (once the firewall was opened, see D24), and the background-workspace
test passes — all confirmed by the user on their own tablet, not just by
the AI.

**Why this exists:** without it, the first working version arrives around
session 15. With it, roughly session 9. Everything after this milestone is
turning a working thing into a pleasant thing, which is a much better place to
be than building plumbing on faith.

Everything here gets replaced or absorbed later. That's fine — it has already
done its job by proving the chain end-to-end.

---

## M5 — Daemon, IPC, CLI `[x]`

**Goal:** the thing runs in the background and you can talk to it.

**Scope decision, 2026-08-09 (before any of this was built):** `on` creates
the virtual monitor EAGERLY and immediately, by wrapping `first_light.run()`
almost unchanged (M4.5's SIGINT wait replaced with an IPC `off` wait) —
**not** the client-aware create-on-connect model `docs/ARCHITECTURE.md`
sketches for M6. That model needs a real client to design against (device
tokens, aspect-ratio sizing, the two connect/reconnect timeouts), none of
which exist yet. Two checklist items below are consequences of that choice
and are explicitly NOT built this milestone — see the notes next to them.

- [x] Daemon process (`daemon.py` + `daemon_cli.py`) — no Qt import, ever
- [x] Unix socket IPC (`ipc.py`) — daemon ↔ CLI. **Tray not built** (M9);
      the protocol (one JSON object per line, see `ipc.py`'s docstring) has
      no reason it wouldn't work for the tray too when M9 arrives.
- [x] `on` — start, detach, exit cleanly
- [x] **`on` snapshots on every single run, before touching anything** —
      noted 2026-08-04. Not a one-time setup step: the display config can
      change between runs (external monitor plugged in, resolution changed
      manually), so a stale snapshot from a previous session could restore
      the WRONG layout. Satisfied for free: `daemon.serve()` calls
      `first_light.run()`, which calls `backend.create()`, which already
      writes its own snapshot first (D19) — nothing new needed here.
- [x] `off` — graceful teardown
- [x] `status` — read-only, touches nothing
- [~] `forget` — **plumbing only.** The daemon-side handler is an honest
      `{"ok": false, "error": "not implemented until M6"}` stub, not a fake
      success — device tokens (what `forget` would actually clear) don't
      exist until M6 (`docs/BRIEF.md` §5.6). The IPC round-trip and cli.py's
      dispatch are real and tested; the behaviour behind it isn't yet.
- [x] no-argument toggle
- [x] Single-instance guard — `ipc.bind_or_detect_stale()`: binding the
      socket itself is the guard, with the stale-file recovery case (a
      previous daemon died without closing it) handled by probing with a
      real connect attempt before deciding to unlink and rebind.
- [x] `systemd-detect-virt` at startup, logged
- [x] Logging to a file you can `tail` (`paths.log_file()`, via `daemon_cli.py`)
- [ ] **Timeout: no client connects → tear down and log why — NOT built.**
      This is create-on-connect's own concept (M6): with `on` creating the
      monitor eagerly, there is no "waiting for a client" state for a
      timeout to apply to yet. Revisit when M6 lands.

**Done when:** `on`, `status`, `off`, and toggle all behave over SSH, and
killing the terminal doesn't kill the daemon. **User-verified, 2026-08-09:**
`on` from one terminal, `status` from a separate SSH session, closed the
`on` terminal, daemon and tablet connection both survived, then `off` from
the SSH session stopped it cleanly with the display back at baseline.
`forget` and the create-on-connect timeout remain out of scope for this
milestone (see the checklist notes above) — both belong to M6.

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
- [ ] **Remembered device (required, §5.6):** last paired device reconnects by
      opening the same page — no QR, no PIN, survives a restart
- [ ] Device token generated on successful PIN pairing, stored in app state
      (never in the display snapshot file)
- [ ] Exactly one remembered device; pairing a new one replaces it
- [ ] Config toggle to disable remembering (default on)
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
- [ ] Capture backend structure: `capture/base.py`, `registry.py`, chosen path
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

- [ ] ASCII QR code rendering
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

## Session log

Append one line per session. Newest at the bottom. Never rewrite history here.

```
| Date | Session | What actually happened |
|------|---------|------------------------|
|      | M0      | Scope, research, brief, checklist, roadmap |
| 2026-08-04 | M1 | Ran Blocks C/D/F. Started on X11 — everything failed until we found `krfb-virtualmonitor` refuses to run outside Wayland; relogged into Wayland and it worked first try. Path A verdict: ~15 fps, usable for code, video unwatchable. Cursor was invisible on the tablet; root-caused it properly with `gvnccapture` and confirmed a fix exists. Audit afterwards turned up several pitfalls (8-char VNC password cap, VNC port exposed on 0.0.0.0, `--scale` untested, no qemu for VM testing). One test — the background-workspace 1-fps trap — I failed to rig correctly and left honestly unverified. |
| 2026-08-04 | M1 | Corrected an error of mine: I'd written into RESEARCH.md that the cursor fix was "client-side drawing from reported coordinates". That was a guess and it was wrong — noVNC never requests cursor *position* at all. Replaced it with the verified mechanism. Worth remembering that a plausible-sounding claim sat in the docs until it was actually tested. |
| 2026-08-04 | M2 | Built the scaffolding. `make check` green: 29 tests, lint clean, on Python 3.14.6. Verified the tests aren't vacuous by injecting a deliberate bug into `runner.py` — 5 tests failed, as they should. Three risks I raised while planning turned out to be **wrong when checked**: aiohttp *does* ship cp314 wheels, PySide6's abi3 wheels *do* cover 3.14, and the file-size guard *can* hard-block a `write` (the plugin type defs show full content is available in `tool.execute.before`). Also caught myself about to add an `instructions` field to `opencode.json` that would have loaded ~1500 lines of docs into every session. Scrubbed PII from RESEARCH.md *before* commit #1 — LAN IP, `/home/<user>`, hostname, test password — since history is permanent and §6.9 forbids rewriting main. Added a third plugin (privacy-guard) beyond the planned two. Deleted START-HERE.md (written for Claude Code; wrong harness, would have misled every future session) and NEXT-STEPS.md, salvaging the parts worth keeping into docs/PRIOR-ART.md and docs/SESSION-PROMPTS.md. Picked GPL-3.0-or-later after checking all 7 dependencies — the one needing real work was noVNC (MPL-2.0), where I grepped every .js to confirm no Exhibit B notice blocks GPL relicensing. **The plugins are tested in isolation but NOT yet verified live inside opencode — that needs a restart and is the user's step.** |
| 2026-08-04 | M2 | Pushed the repo: `gh repo create Yuuki-Moon/monlet --private --source=. --remote=origin --push`, verified with `git ls-remote origin` and `gh repo view` (both show the pushed commit / private visibility). Added `scripts/doctor.sh` + `make doctor` — a read-only "is this machine ready?" check (python3, `gh auth status`, git remote, Wayland/KDE session, required binaries), with exactly one auto-fix (building `.venv/`, identical to `make venv`) and zero `sudo` calls; tested it both on this machine (all green) and against a scratch repo with no `origin` and no venv (correctly warned, then built the venv). Added a "Support this project" section to the README (Ko-fi + Pix, both left as placeholders — no real payment info exists to put in) and a "Continuing on another machine" section pointing at `gh auth login` + `make doctor`. `make check` still green throughout (ran it after every change). Did not touch `.opencode/node_modules`/`package.json`'s gitignore status — checked that none of the three plugins actually `import` from `@opencode-ai/plugin` (only Node builtins), so nothing suggests it's required, but did not test a plugin load with node_modules absent. |
| 2026-08-04 | M2 | User ran the live plugin verification steps themselves and confirmed both display-guard and privacy-guard work as intended. M2 is done pending the user's own checkbox pass. |
| 2026-08-04 | M3 | Built the safety core. Tests written and shown failing first (import errors, confirmed before any implementation existed), then `state.py` and `recover.py` written to make them pass — 28 new tests, all against `FakeRunner`, never a real display command. Found and corrected a real doc error along the way: `docs/BRIEF.md` said to snapshot with `kscreen-doctor -o -j`; tested directly, and that combination prints valid JSON followed by trailing ANSI-colored text that breaks `json.loads()` — `kscreen-doctor -j` alone is clean. Fixed in BRIEF.md and noted in RESEARCH.md; `state.py` uses `-j`. `--recover` uses SIGKILL (not SIGTERM) for force-killing, matching RESEARCH.md's measured finding that SIGKILL alone leaves the display byte-identical to baseline, and because this is the emergency path, not the graceful stop. Every recovery step is independently wrapped so a failure doesn't block the next one — tested by making every mutating call fail and confirming the report and later steps still happen. Beyond the unit tests, manually ran two things for real (not faked): captured an actual snapshot from this machine's `kscreen-doctor -j`, round-tripped it through real files in a scratch XDG directory, and ran `run_recovery()` against a `FakeRunner`; and ran the real `monlet --recover` command with no snapshot present, which correctly reported "no snapshot available" and "recovery finished" without crashing, confirmed the real display was unchanged afterward via a direct `kscreen-doctor -j` diff. **Not done: a real SSH-with-daemon-dead rehearsal** — M5's daemon doesn't exist yet, so "works with the daemon dead" is true by construction right now, not proven under real conditions. Nothing in this session's M3 work has been verified by the user yet. |
| 2026-08-04 | M3 | User ran the real recovery rehearsal for the first time: captured a real snapshot, broke the display for real with `kscreen-doctor output.HDMI-A-1.mode.640x480@60`, SSH'd in from a phone, and ran `monlet --recover`. First attempt failed with a Qt xcb-platform-plugin abort — `kscreen-doctor` needs `WAYLAND_DISPLAY` and a bare SSH shell doesn't set it, even though `XDG_RUNTIME_DIR` was already correct. Manually exporting `WAYLAND_DISPLAY=wayland-0` fixed it; recovery then ran and the user confirmed by eye the physical screen was back to `1920x1080@60`. This is a real finding from live testing, not a hypothetical — fixed properly in code rather than just documented as a manual step: `state.Snapshot` gained a `wayland_display` field, populated from `os.environ` at `capture()` time (the one moment it's known correct without guessing), and `recover.py` now passes it explicitly as `env=` to every `kscreen-doctor` call. Backward compatible — old snapshots without the field still parse (`.get()`, not `[]`) and recovery falls back to the current shell's environment exactly as before. Chose "record at capture time" over "detect at recovery time" specifically because it also resolves a multi-session ambiguity the user raised: with multiple concurrent Wayland sessions there is no safe way to guess the right one at recovery time, but the recorded value is unambiguously "the session `monlet` was actually watching." Two related gaps surfaced by the user in the same conversation and recorded (not built): `on` must snapshot on every run, not once (new M5 item), and the QR screen should print the `--recover` command (new M7 note). Tests-first as required: 17 new tests written and shown failing (`AttributeError`/`TypeError` on the not-yet-existing `wayland_display`/`env` params) before any implementation, then made to pass. Two test files split to stay under the 200-line cap (`test_output_info.py` out of `test_state.py`, `test_recover_degraded.py` out of `test_recover.py`), with a new `tests/conftest.py` holding the shared snapshot-builder helper so the two recover test files don't duplicate it. `make check`: 66 tests, lint and format clean. **Not yet done:** the automated fix itself — the snapshot carrying `WAYLAND_DISPLAY` so the manual export is no longer needed — has only been unit-tested, not re-run live end-to-end; the user reasonably inferred it should work since it runs the identical command that was manually verified, but that inference is recorded as such, not written up as a live pass. See D18 in `docs/DECISIONS.md`. |
| 2026-08-04 | M3 | Second rehearsal, closing out M3. Fresh snapshot taken, display broken again the same way, and this time a **new** SSH session was opened deliberately (not reusing the first one) and checked with `echo $WAYLAND_DISPLAY` to confirm it printed nothing before proceeding — specifically so a leftover manually-exported value from the first rehearsal couldn't make the old, unfixed code look like it passed. Ran `monlet --recover` with no manual `WAYLAND_DISPLAY` export this time. Worked; user confirmed the physical screen was restored. Both the manual-workaround path and the automated fix are now verified live, not just unit-tested — D18 in `docs/DECISIONS.md` updated accordingly. **M3 marked `[x]`**: its "done when" bar (break the display, SSH in from a phone, run `--recover`, confirm back to normal) has now genuinely been met, twice, by the user, not asserted by the AI. One item inside M3 stays `[~]` on purpose and does not block the `[x]`: "works with the daemon dead" is true only by construction because M5 doesn't exist yet — there is nothing to actually be dead — and it cannot be tested for real until M5 exists. Recorded as a carried-forward caveat rather than silently absorbed into the milestone's completion. Next session starts M4 (display engine), per the roadmap's own working agreement of reading this file first and planning before editing. |
| 2026-08-05 | M4 | Built the display engine in three commits: `runner.spawn()`, the `display/` seam, then the KDE Wayland backend. 163 tests green (from 66), `make check` clean, every file under the 200-line cap. **Nothing has touched a real display — all 163 use `FakeRunner`, so they prove which commands WOULD run, not that KDE accepts them.** M4 is `[~]`, not `[x]`; `scripts/m4-verify.py` is the user's step. Three doc corrections made in place per D14, all because the files on disk were wrong: BRIEF §5.10 specified an eight-method interface, but `snapshot()`/`restore()` duplicate `state.py`, which `--recover` already depends on and which the user verified live twice — now six methods (D19). The leak rule as written was never compatible with M3, which shipped `state.py` and `recover.py` calling `kscreen-doctor` directly before the seam existed; narrowed to code-only (comments exempt) plus a literal two-file allowlist, because `--recover` runs on SSH shells where `XDG_CURRENT_DESKTOP` is unset exactly like `WAYLAND_DISPLAY` was in D18 (D20). **The most useful thing this session was finding two of my own tests were fake.** The test named 'snapshot is written before anything is spawned' asserted on `fake.calls` and `fake.spawns` — separate lists, so they cannot show relative order. I injected the exact bug it guards against (snapshot moved to after the spawn) and it passed. Added `FakeRunner.timeline`, one ordered log of every command, plus a check that the snapshot file is really on disk at spawn time; re-injected the bug and 3 of 4 tests now fail where 1 did. Same class of error in the SIGTERM test: it only checked the process died, but `terminate()` escalates to SIGKILL, so it died either way — it passed against an injected SIGINT bug, and also raced the shell's `trap` setup. It now asserts on which signal actually arrived. Two more tests were passing because queued failures sat behind unused successes and were never reached. **A test that cannot fail is worse than no test, and I wrote four of them.** The file-size guard blocked me five times and the privacy guard twice; the privacy guard's second catch was a false positive where the credential keyword was assigned a *function call* rather than a literal — I restructured the call to pass a dict instead, rather than weakening the plugin. Worth knowing: the regex matches that keyword followed by any identifier, so it will likely fire again in M6 when the real VNC credential code lands. Tightening it to ignore call expressions and bare identifiers is a small, safe change if it gets irritating — but leave it noisy rather than quiet if in doubt. Position management turned out to need no code at all: KDE already places the output at 1920,0 and remembers hand-set positions by UUID, so `create()` deliberately never calls `set_position()`. |
| 2026-08-05 | M4 | **User ran the live verification and M4 passed on the first attempt.** `scripts/m4-verify.py --rounds 1`, then the full ten rounds: every cycle created `Virtual-monlet`, resized across three aspect ratios, moved it, destroyed it, and `kscreen-doctor -o` came back byte-identical to the baseline both times. No orphaned processes, no leftover custom modes. **I had explicitly predicted this would fail on first contact with real hardware** — I wrote 'expect it to find something, the way M3 found the WAYLAND_DISPLAY bug' into the roadmap. It didn't. Logging that the prediction was wrong rather than quietly enjoying the pass: my confidence about where bugs would appear was miscalibrated, and a future session should weight my predictions accordingly. **Three M4 items deliberately left `[~]` rather than ticked.** Every round succeeded, so the error paths ('already running', 'failed to start', 'output never registered') ran exactly zero times; the unsupported-environment branches (X11, GNOME, wlroots) never executed because this is a KDE Wayland machine; and a fast machine cannot distinguish correct polling from a fixed sleep that happened to be long enough. Ticking all fifteen would have looked tidier and been false. Recorded two genuinely new facts in RESEARCH.md — ten cycles leave zero drift (Block C/F only ever tested ONE teardown, and leaks show up on repetition), and the `Virtual-monlet` name is stable across repeated recreation. Added an explicit M6 first-commit item: extend the leak test to the capture strings BEFORE any capture code exists, because the KDE half of that rule arrived after `state.py` and `recover.py` had already shipped and had to be bent with an allowlist to fit (D20). A rule that arrives after the code it governs gets bent; this one can arrive first. M4 marked `[x]` — the user ran it, not me. |
| 2026-08-09 | M4.5 | Built First Light in 7 commits: the capture leak test first (before any capture code, per the working agreement — this is the "arrive first" rule from the M4 log entry above, actually followed this time), vendored noVNC with the D3 cursor patch applied, `capture/assets.py`, `capture/web.py` (aiohttp), `capture/bridge.py` (`websockify`), then `first_light.py`/`first_light_cli.py` wiring it all to a real backend behind the new `monlet first-light` command. 209 tests passing (was 163), `make check` green throughout. **I then ran `monlet first-light` for real against the live desktop myself** (not the user — flagged clearly in this file as AI-verified, not user-verified, per the `[~]` marker) — snapshotted with `kscreen-doctor -o` first. Confirmed live: real `Virtual-monlet` output, web server serving the vendored page with correct MIME types, `websockify` listening and accepting WebSocket upgrades, the printed URL using the real LAN IP, and a clean SIGINT teardown leaving the display byte-identical to baseline. Separately, by accident, a backgrounded shell job got killed by a tool timeout mid-session, orphaning a real `krfb-virtualmonitor`/`websockify` pair — used `monlet --recover` to clean it up for real, which worked correctly and is a genuine unplanned exercise of `--recover` against exactly the failure mode this milestone could produce. **Found and fixed a real, pre-existing bug in the shared leak-test detector**, not introduced this session but exposed by it: `tokenize.STRING`/`NAME` alone cannot see inside an f-string on Python 3.12+, since PEP 701 tokenizes f-string text as `FSTRING_MIDDLE` instead — both `test_leak.py` and `test_leak_capture.py` were silently unable to catch a leak hidden in an f-string. Confirmed the bug with a throwaway leak file before fixing it, and reconfirmed the fix afterward; the throwaway file was deleted and never committed. `docs/ARCHITECTURE.md`'s `capture/` section was **wrong on disk** (planned a `base.py`/`registry.py` shape deliberately not built, since one implementation doesn't need an abstraction) and corrected in place. Two decisions recorded: D22 (aiohttp over `websockify --web`; D7's LAN exposure accepted as a known, warned-about gap for this milestone, real fix scoped to M6), D23 (the f-string leak-test bug). **M4.5 marked `[~]`, not `[x]`** — the code and server-side chain are done and AI-verified, but cursor visibility and the background-workspace test both need a real tablet browser, which is the user's step next. |
| 2026-08-09 | M4.5 | **User tested from a real tablet browser: no cursor.** Re-confirmed the D3 patch is genuinely applied — read `src/monlet/capture/novnc/core/rfb.js` directly, the two `encs.push(...)` cursor-shape-request lines are absent, so this is not a patch-application bug. Root cause not found this session — three candidate causes recorded (server no longer composites at all; noVNC requests shape through some path other than the two deleted lines; or plain operator error, mouse not physically over the virtual monitor's screen space when tested). No live diagnostic was run — this needs a real desktop and a display snapshot first, per the working agreement, and that access wasn't available this session. Corrected `docs/DECISIONS.md` D3 in place with a dated addendum (not a silent rewrite) recording the failure and a concrete diagnostic plan for next time, and downgraded the ROADMAP cursor checklist item from `[ ]` to `[!]` since "confirmed broken" is a stronger claim than "not yet checked". Nothing else changed — no code touched this session, docs only. |
| 2026-08-09 | M4.5 | **Cursor bug RESOLVED — operator error, not a code bug.** This session had live desktop access, so the D3 diagnostic plan from the entry above finally ran for real. Snapshotted first. With the mouse moved onto the virtual monitor's off-screen coordinate space, `gvnccapture` showed a cursor present/absent exactly as expected, then a real Firefox noVNC client (the printed `first-light` URL, not `gvnccapture`) showed the cursor baked into the streamed canvas — confirmed via a recursive self-capture ("hall of mirrors", since the captured desktop includes the browser showing itself) with the cursor visible at every nesting level, proving it's genuine stream content, not a screenshot artifact. No code change needed. Also ran the background-workspace test in the same session: mpv playing a moving pattern, dragged onto the virtual monitor by hand (KWin's scripting API refused to reposition windows programmatically — not chased further, not worth it for a one-off test), pinned "on all desktops" via a KWin script, then a second virtual desktop added/switched-to/removed via the same script (this machine normally has only one). Two raw captures 3 seconds apart on the other desktop differed by ~3,440 pixels — confirmed not frozen. Cleanup: extra desktop removed, mpv and Firefox killed, `first-light` torn down. Two more accidental orphan-cleanup exercises of `--recover` happened this session (background processes died to tool/shell timeouts, not code bugs) — both times `--recover` restored the display byte-identical to the pre-session snapshot; one clean SIGINT teardown also worked with no orphans. Corrected `docs/DECISIONS.md` D3 and `RESEARCH.md`'s cursor section in place with the resolution. Updated the M4.5 checklist: cursor and background-workspace items AI-verified (screenshots, raw captures, D-Bus/KWin scripting) but left at `[~]`, not `[x]`, since neither has been seen by human eyes yet, per this file's own rule. `make check` green throughout (197 tests, unchanged — docs only, no code touched). |
| 2026-08-09 | M4.5 | **User confirmed the cursor works on a real tablet — D3 closed for real.** Separately, the user reported their tablet couldn't connect at all; found the actual cause: `ufw` (active, default-drop input policy) was blocking port 7842 (the web server), while port 6080 was open only by accident from earlier testing. `sudo ufw allow 7842/tcp` fixed it, and the user then confirmed the cursor from the same real device. Per the user's explicit direction ("the firewall command should be printed alongside the IP; in the future the program should handle opening the port and restoring previous settings"), pulled one small piece of M7's already-planned "firewall diagnostic" checklist item forward into M4.5: wrote a failing test for `first_light.firewall_hint()` first, confirmed it failed, then implemented it — a pure function mirroring the existing `d7_warning()` pattern, printing a fixed hint (real port, example `ufw` command) alongside the URL on every run, deliberately with no firewall-type detection (D22 already rejected that as its own rabbit hole for the VNC port). `make check` green, 198 tests (was 197). The automatic open-and-restore half of the user's request was explicitly NOT built — flagged to them as needing sudo/polkit, which is M8's job, not M4.5's — and recorded as a concrete M8 checklist item instead. Ticked the cursor checklist item to `[x]` (user-verified) and the "one command runs"/"virtual monitor created" items to `[x]` too, since the user's own connection this session covers both. Background-workspace stays `[~]` — still AI-only. Corrected `docs/DECISIONS.md` (new D24) and `docs/ROADMAP.md`'s M4.5/M7/M8 sections in place. |
| 2026-08-09 | M5 | Planned in plan mode first, per the working agreement — three open design forks (eager vs. deferred screen creation, socket-bind vs. PID-file single-instance guard, spawn() vs. double-fork detach) were put to the user as explicit questions before any code, rather than assumed. Built `ipc.py` (Unix-socket JSON protocol + `bind_or_detect_stale()`), `daemon.py`/`daemon_cli.py` (monletd, reusing `first_light.run()` almost unchanged via its new optional `on_ready` callback rather than duplicating its create-then-teardown ordering), and `cli_commands.py` (the real on/off/status/forget/toggle logic, kept out of `cli.py` itself to hold the "thin client" rule its own docstring states). Every new file's tests were written first and shown failing (`ImportError: cannot import name ...`) before the implementation existed, per the working agreement. `make check` green: 222 tests (was 198), all new modules under the 200-line cap, zero KDE/capture strings leaked outside their seams (`test_leak.py`/`test_leak_capture.py` both still pass unchanged). **`forget`'s daemon-side handler is a deliberate honest stub** (`{"ok": false, "error": "not implemented until M6"}`) rather than a fake success — device tokens don't exist until M6, and a premature `ok: true` for a command that did nothing would be exactly the kind of false checkbox the working agreement warns against. **Then ran `scripts/daemon-verify.py` for real** against the live desktop (snapshotted first) — `on`/`status`/toggle-off/`status`/`off` all passed, display byte-identical to baseline afterward, no orphaned processes. **While separately hand-testing the failure path (`on`, then `--recover`, simulating a real emergency), found a genuine live bug**: `--recover` killed the recorded `krfb-virtualmonitor` pid and the two known stray-process names, but the daemon process itself (`_run-daemon`) is not display-mutating, has no recorded pid, and wasn't in the stray-name list — it survived, orphaned, still reporting "running" for a screen `--recover` had just torn down. Fixed by adding `"_run-daemon"` to `recover.py`'s `STRAY_PROCESS_PATTERNS`, test written and shown failing first, then re-ran the exact live sequence again with the fix — all three real processes gone, display unchanged. Full account in `docs/DECISIONS.md` D25. `make check` green afterward at 223 tests (was 222, then 223 after the fix's own test). **M5 stays `[~]`, not `[x]`, despite all of this passing** — every verification above was the AI running its own script and its own by-hand commands, which is exactly the "AI said it worked" the working agreement distinguishes from a real one. **Next session, first thing: the user runs it themselves.** **Found and left visible, not silently fixed:** `first_light_cli.py` and `test_first_light.py` both reference a `scripts/first-light-verify.py` that was never actually created in M4.5 — the AI ran `monlet first-light` by hand instead that session. Not touched this session since M4.5 is already closed and this is a stale docstring, not a functional gap — flagged here so a future session doesn't go looking for a file that doesn't exist. |
| 2026-08-09 | M5 | User-verified for real, closing out M5: `monlet on` from one terminal, `monlet status` from a separate SSH session (confirmed running), closed the terminal `on` was launched from, and the daemon kept running with the tablet still connected -- confirming the daemon survives terminal death, not just detaches. `monlet off` from the SSH session then stopped it cleanly, `kscreen-doctor -o -j` matching the pre-test baseline. This is exactly M5's "done when" bar (SSH, terminal-death survival) and was not covered by the AI's own `scripts/daemon-verify.py` run. M5 ticked `[x]`; `forget` and the create-on-connect timeout stay explicitly out of scope, deferred to M6. Docs-only commit, no code changed. |
| 2026-08-09 | M6 (planning) | Investigated M6's checklist item "extend test_leak.py to the capture strings, as M6's first commit" before planning any M6 code. Read tests/test_leak.py, test_leak_capture.py, and leak_detector.py in full and checked them against the three strings the checklist names (websockify, novnc, gstreamer): all three were already added in M4.5, one milestone early, because M4.5 turned out to be where the first capture code actually landed. Nothing missing -- pipewire deliberately left out, since Path B is still hypothetical, not a current requirement. Checklist item ticked [x] with a note explaining why. M6's real first planning decision is the capture backend structure (capture/base.py, registry.py) plus where PIN/device-token auth plugs in as its own seam (BRIEF Sec5.6) -- deferred to a fresh plan-mode session. No code touched, docs only. |
```

---

## Decisions that changed the plan

When something in M1–M11 changes because of what you learned, record it here as
well as in `docs/DECISIONS.md`. This is how the roadmap stays honest instead of
becoming a fossil.

```
| Date | What changed | Why |
|------|--------------|-----|
| 2026-08-04 | **X11 support dropped entirely.** BRIEF §2 said "Wayland preferred; I'll use X11 if it's simpler." There is no X11 path. | `krfb-virtualmonitor` exits immediately on X11 with `Virtual Monitors are only supported on Wayland`. Verified by direct error message, not inference. |
| 2026-08-04 | **Path A confirmed; Block E (Path B research) cut.** | ~15 fps clears the brief's own stated floor for the primary use case (reading code). Video is unwatchable, but video was explicitly a nice-to-have, not a blocker. Path B's complexity isn't justified. |
| 2026-08-04 | **Cursor moved from "open risk" to "scoped M6 task."** | Root-caused: noVNC requests cursor-*shape* encoding and renders it as a CSS cursor, which cannot display on a touch-only device. Verified with `gvnccapture` that the server composites the cursor when shape isn't requested. Fix is a small vendored-noVNC change. |
| 2026-08-04 | **`--recover` scope reduced for the common case.** | BRIEF §5.3 assumed active display restoration was always needed. In practice KWin self-heals when `krfb-virtualmonitor` dies, even on SIGKILL. `--recover` still needed for *other* failure modes (orphaned websockify, stuck daemon, corrupt snapshot) — those remain untested. |
| 2026-08-04 | **Harness is opencode, not Claude Code. BRIEF §6 rewritten.** | §6 was written for `CLAUDE.md`, `.claude/rules/`, and `.claude/settings.json` hooks. The model is Claude but the harness is opencode, which uses `AGENTS.md`, skills, and plugins. Leaving §6 wrong would have fed every future session bad instructions about its own tooling. |
| 2026-08-04 | **New M6 requirement: firewall the raw VNC port.** | `krfb-virtualmonitor` has no bind-address option and listens on `0.0.0.0`, exposing VNC to the LAN behind only an 8-char password — bypassing the PIN/token layer. Was safe during testing only by accident. |
| 2026-08-04 | **Licence chosen: GPL-3.0-or-later.** M11 listed "pick a license" as an open item; it moved to M2 because it belongs in the repo on day one. | Requirements were "free, anyone can modify, derivatives keep the same licence" — that is strong copyleft. Compatibility verified against all seven dependencies. See D13; the vendored-noVNC MPL-2.0 caveat is binding on M6. |
| 2026-08-04 | **Third plugin added (`privacy-guard.ts`).** BRIEF §6.4 said "build exactly two to start." | The M1 research script had already written a real LAN IP, hostname and `/home/<user>` into RESEARCH.md. That is a demonstrated failure mode, not a hypothetical one, and git history is permanent. See D15. |
| 2026-08-04 | **`START-HERE.md` and `NEXT-STEPS.md` deleted**, not moved into the repo. | Both were written for Claude Code and referenced `/rewind`, `/btw`, `/rename`, `claude --resume` and a hook system this project does not use. Leaving them would have fed future sessions wrong instructions about their own tooling — the exact failure already logged once for BRIEF §6. Salvaged content lives in `docs/PRIOR-ART.md` and `docs/SESSION-PROMPTS.md`. |
| 2026-08-04 | **Upcycling an old device named as a first-class use case.** | It adds no requirements but explains why several existing ones (browser-only client, stable URL, remembered device, wake lock, the 15 fps floor) are non-negotiable. See D17. |
| 2026-08-05 | **Display seam is six methods, not eight.** BRIEF §5.10 and ARCHITECTURE.md corrected in place. | `snapshot()`/`restore()` would duplicate `state.py`, which `--recover` depends on and which was verified live twice. Every backend's copy would be identical — the signal §5.10 itself names as a wrong abstraction. See D19. |
| 2026-08-05 | **Leak rule narrowed: code only, plus a two-file allowlist.** | As written it was never compatible with M3, which shipped `state.py`/`recover.py` calling `kscreen-doctor` before the seam existed. Routing recovery through `registry.py` would break `--recover` on SSH, where `XDG_CURRENT_DESKTOP` is unset — the same trap as D18. See D20. |
| 2026-08-05 | **No position-management code written at all.** M4 listed it as two checkboxes. | Measured: KDE already places the output at `1920,0` and remembers hand-set positions by output UUID across teardown. BRIEF §5.5's 'don't fight me if I moved it' is satisfied by doing nothing. |
| 2026-08-05 | **M4's 'known risk' (output lingers after exit) is closed, not carried forward.** | Ten live create/destroy cycles left zero drift and no orphaned processes. Cleanup does not become its own sub-problem. |
| 2026-08-05 | **Capture-side leak test moved to M6's FIRST commit, ahead of any capture code.** | The KDE half of the same rule was written after `state.py`/`recover.py` shipped, so it was incompatible on day one and had to be narrowed with an allowlist (D20). Rules that arrive after their code get bent to fit. |
| 2026-08-09 | **`capture/` seam built without `base.py`/`registry.py`.** `docs/ARCHITECTURE.md` had sketched that shape for M6; it landed in M4.5 instead, without it. | There is exactly one capture implementation and no second one planned soon enough to justify an abstraction — BRIEF §5.11 rule 3. The directory boundary that matters is already enforced by `tests/test_leak_capture.py`, independent of whether an ABC exists inside it. See D22. |
| 2026-08-09 | **D7's raw-VNC-port LAN exposure accepted as a known, warned-about gap for M4.5**, not fixed. | `krfb-virtualmonitor --help-all` re-confirmed no bind-address option exists. A real fix (binding to localhost, or equivalent) needs more than this milestone's scope; automatic firewalling needs sudo/polkit, which is explicit M8 territory. `first_light.d7_warning()` names the real port and what protects it (the VNC password, D8) instead of proceeding silently. See D22. |
| 2026-08-09 | **Leak-test detector fixed: it could not see inside f-strings.** Affects both `test_leak.py` and `test_leak_capture.py`, in place since D20 (M4). | `tokenize.STRING`/`NAME` alone misses PEP 701's `FSTRING_MIDDLE` token type (Python 3.12+, this project runs 3.14) — a leaked seam-specific string hidden inside an f-string was invisible to both leak tests this whole time. Found while writing `first_light.d7_warning()`; confirmed with a throwaway leak file both before and after the fix. See D23. |
| 2026-08-09 | **New M4.5 feature, pulled forward from M7: `first_light.firewall_hint()`.** M7's checklist already listed a firewall diagnostic as planned; the print-only piece was built now instead of waiting. | The user hit a real, silent dead end — `ufw`'s default-drop policy blocked the web port with no error anywhere. The fix is small (one pure function, mirrors the existing `d7_warning()` pattern) and the user asked for it directly. See D24. |
| 2026-08-09 | **New M8 requirement: automatic firewall port-opening, with restore on exit.** Not built this session — recorded as a concrete M8 checklist item. | The user asked for this explicitly ("the program should handle opening the port and restoring previous settings"). Needs the same polkit `.policy`/`pkexec` plumbing M8 already requires for the dependency installer — building it in M4.5 would mean mutating system firewall state from a milestone that's supposed to be a throwaway test, and inventing privilege-escalation code ahead of the milestone that owns that concern. See D24. |
```
