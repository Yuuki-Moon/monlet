# DECISIONS.md

> One entry per decision: **what was decided, why, and what was rejected.**
>
> This is the file that buys trust across sessions. When a future session asks
> "why is this done the weird way?", the answer must be here — not in a lost
> conversation.
>
> **Append, never rewrite.** If a decision is reversed, add a new entry that
> supersedes the old one and mark the old one as superseded. Deleting history
> here defeats the point.

Format: `## D<n> — <title>` · Date · Status · Decision · Why · Rejected · Source

---

## D1 — X11 support dropped entirely

- **Date:** 2026-08-04 · **Status:** Settled (M1)
- **Decision:** Target **Wayland only**. Do not write X11 code.
- **Why:** `krfb-virtualmonitor` exits immediately on X11 with
  `Virtual Monitors are only supported on Wayland`. This is a deliberate check
  in the binary, not a bug or a degraded mode.
- **Rejected:** `docs/BRIEF.md` §2 originally said "Wayland preferred; I'll use
  X11 if it's simpler." There is no X11 path at all, so the clause is moot.
- **Source:** `RESEARCH.md`, X11 test run. Verified by direct error message
  (found in `journalctl --user` — the binary prints nothing to stdout/stderr).
- **Note:** X11 could theoretically return via a completely different capture
  mechanism (BRIEF §3.5's `xrandr` + `x11vnc`), but that is out of scope.

## D2 — Path A confirmed; Path B research (Block E) cut

- **Date:** 2026-08-04 · **Status:** Settled (M1)
- **Decision:** Ship **Path A** — `krfb-virtualmonitor` → VNC → `websockify` →
  noVNC in the browser. Video is explicitly out of scope on Path A.
- **Why:** Measured ~15 fps: scrolling "has a low framerate but feels fine",
  window dragging "choppy but usable". That clears the brief's own 15 fps floor
  for the primary use case (reading code). Path A is also software all the way
  down, which is what makes the VM requirement (D11) achievable.
- **Rejected:** Path B (PipeWire + GStreamer). Better video, far more moving
  parts. Not justified when video was only ever a nice-to-have.
- **Honest caveat:** the result is **borderline, not a clean win**. It sits in
  the ambiguous middle of BRIEF §5.7a's decision table rather than comfortably
  above the floor. Video playback is "stuttery / unwatchable".
- **Reopen if:** video support ever becomes a real requirement. Block E must
  then be run before committing to Path B.
- **Source:** `RESEARCH.md`, Wayland test run, Block D.

## D3 — Cursor moved from "open risk" to scoped M6 task

- **Date:** 2026-08-04 · **Status:** Root-caused, patch applied in M4.5,
  **RESOLVED 2026-08-09 — cause 3 (operator error), not a code bug. See the
  second 2026-08-09 addendum below for the actual test that proved it.**
- **Decision:** Fix the invisible cursor by making vendored noVNC **not request
  cursor-shape pseudo-encoding**, so the server composites the cursor into the
  frames instead.
- **Why:** noVNC requests cursor *shape* and renders it as a **CSS cursor**. A
  CSS cursor only draws where a real hovering pointer exists — a touch-only
  tablet has none, so nothing appears. libvncserver has a soft-cursor fallback
  that composites the cursor into the framebuffer when shape is not requested.
- **Verified:** with `gvnccapture` (which never negotiates cursor-shape), the
  cursor **is** present in captured frames and tracks the real mouse position.
  So the server-side path is real — for `gvnccapture` specifically.
- **NOT verified at the time this decision was written:** that noVNC itself
  behaves identically once modified, rather than gtk-vnc's separate client
  implementation. Flagged then as a low-risk M6 task. **It was not
  low-risk — see below.**
- **Tradeoff accepted:** loses the pointer-*shaped* cursor (I-beam, resize
  handles) in favour of a plain composited arrow. For a viewport-only tool that
  is arguably correct anyway — the client cannot act on those affordances.
  **Moot until the cursor shows up at all.**
- **Still open:** permanent change to vendored noVNC, or a runtime toggle?
  Decide when M6 starts.
- **Correction on record:** an earlier `RESEARCH.md` claimed the fix was
  "client-side drawing from reported coordinates". **That was a guess and it was
  wrong** — noVNC never requests cursor *position* at all. It sat in the docs
  until actually tested. See D14.
- **Source:** `RESEARCH.md`, "Cursor — root cause and verified fix".

### Addendum, 2026-08-09 — the fix does not work with real noVNC. Root cause still unknown.

The user ran `monlet first-light` for real (tablet browser, not
`gvnccapture`) and the cursor did not appear. This is the exact gap the
original decision flagged and treated as low-risk: "doesn't prove noVNC's
own connection-negotiation code path behaves identically." It was not
low-risk. The patch itself is confirmed correctly applied — read
`src/monlet/capture/novnc/core/rfb.js` directly, no
`pseudoEncodingCursor`/`pseudoEncodingVMwareCursor` in the `encs.push(...)`
list around line 2236-2266 — so the client genuinely never requests shape.
The fix not working is not a patch-application bug.

**Not yet diagnosed which of three causes this is:**

1. **The server isn't compositing at all.** The `gvnccapture` proof was
   against `krfb 26.04.3-1.1` in M1 (still the installed version, checked
   2026-08-09) — if libvncserver's soft-cursor path needs something
   `gvnccapture` provides that noVNC doesn't, the cursor may simply not be
   in the pixels for any WebSocket client. Would mean this decision's core
   premise is wrong, not just its untested assumption.
2. **The server composites, but noVNC still ends up requesting shape (or
   something equivalent) through a path other than the two deleted lines**
   — e.g. a later `SetEncodings` call, or a different negotiation flag.
3. **The cursor IS in the pixels and this is operator error, not a bug** —
   the virtual monitor only shows a cursor when the mouse is physically
   over it (it's a separate output to the side of the real one). Cheapest
   thing to rule out first, costs nothing to check.

**Diagnostic plan (unstarted, blocked on live access to a real desktop —
see `.opencode/skills/display-safety/SKILL.md`, this cannot run from a
test or without a snapshot first):**

1. Rule out cause 3 for free: with `first-light` running and the tablet
   connected, deliberately drag the mouse off the real screen's edge onto
   the virtual monitor's screen space, watch the tablet. If the cursor
   appears, there is no bug — just needs a note in the checklist about
   where to look.
2. If step 1 shows nothing: re-run M1's exact `gvnccapture` experiment
   against a live `first-light` session — snapshot with `kscreen-doctor -o`
   first, per the display-safety rule, two captures with the mouse parked
   in different spots on the virtual screen. Cursor present in the PNG →
   cause 2 (a noVNC negotiation problem — inspect the actual WebSocket
   traffic for what encodings get sent). Cursor absent → cause 1 (the
   server-side premise itself is wrong — this decision needs a much larger
   rewrite, possibly investigating `PointerPos` or accepting no cursor is
   achievable this way).
3. Whatever the cause turns out to be, correct this entry and
   `RESEARCH.md`'s "Cursor — root cause and verified fix" section in place
   — both currently read more confidently than the evidence now supports,
   which is exactly what D14 exists to catch.

### Addendum, 2026-08-09 (later same day) — RESOLVED. Cause 3, operator
### error. The cursor works correctly. No code change needed.

This session had live desktop access (the previous addendum's blocker), so
the diagnostic plan above finally ran for real. Ran `monlet first-light`,
snapshotted first per the display-safety rule.

**Step 1 (cause 3, ruled in instead of out):** with the mouse moved
physically off the real screen's right edge onto the virtual monitor's
coordinate space (`1920,0`, per `RESEARCH.md`'s measured default
placement), `gvnccapture` against the raw VNC port showed a clear cursor
arrow that was **absent** in a baseline capture taken with the mouse
elsewhere. This alone matches gtk-vnc's known-working case from M1 and
doesn't yet distinguish cause 2 from cause 3 — so step 2 (a **real** noVNC
client) is what actually settles it.

**Step 2, the decisive test:** opened the exact URL `first-light` prints
in Firefox — a genuine noVNC browser client, the same code path a tablet
uses, no `gvnccapture` involved. Because the virtual monitor's captured
desktop necessarily includes the Firefox window showing that same
captured desktop, the result is a recursive "hall of mirrors" — the noVNC
canvas contains a smaller copy of itself, several levels deep. **The mouse
cursor arrow was visible baked into the canvas pixels at every recursion
level**, each one smaller and fainter than the last, all at the same
relative on-screen position. A single screenshot's OS-level cursor overlay
would only appear once, at the outermost level — seeing it repeated at
every nested level is proof the cursor is genuinely part of the streamed
VNC framebuffer content, not an artifact of how the screenshot was taken.

**Conclusion: cause 3.** The D3 patch works exactly as designed. noVNC
never requests cursor-shape, libvncserver composites a soft cursor into
the frames, and that cursor is visible to any real client — the earlier
"no cursor" report was the mouse simply not being over the virtual
monitor's off-screen coordinate space when the user looked. No further
code change is needed for M4.5. The "still open" question above
(permanent vendored-noVNC change vs. a runtime toggle) remains open for
M6, but is no longer blocking anything.

**Also exercised as part of the same session, not this bug but adjacent:**
the background-workspace test (the other open M4.5 checklist item) —
a test window (mpv, a moving test pattern) dragged onto the virtual
monitor and pinned "on all desktops" via a KWin script (`onAllDesktops =
true`; this is the *correct* way to do it — a plain desktop switch hides
non-pinned windows entirely, which is what tripped up the same test in
M1) kept updating and stayed visible in the VNC stream after switching to
a second virtual desktop and back. Two raw-framebuffer captures taken 3
seconds apart while on the other desktop differed by ~3,440 pixels,
confirming the virtual monitor's framebuffer is not frozen while the real
desktop is elsewhere. This was done via Firefox-as-client (no tablet
needed) and is a genuine answer to that checklist item too — see
`docs/ROADMAP.md`'s M4.5 section for the tick.

**Process notes, not cursor-related, worth keeping on record:** twice
during this session `monlet first-light`'s Python process died from a
tool/shell timeout (not a code bug — an artifact of how the background
process was launched in this environment) and left `krfb-virtualmonitor`
and `websockify` orphaned both times. `monlet --recover` cleaned up both
occurrences correctly, restoring the display byte-identical to the
pre-test snapshot each time — two more genuine, unplanned live exercises
of `--recover` against exactly its target failure mode, on top of the one
recorded in the M4.5 session log two entries above. A clean SIGINT-based
teardown was also exercised once and worked without incident.

## D4 — `--recover` scope reduced for the common case

- **Date:** 2026-08-04 · **Status:** Settled (M1), affects M3
- **Decision:** Keep `--recover`, but stop assuming active display restoration is
  always required.
- **Why:** KWin tears down the virtual output on its own within ~1 second when
  `krfb-virtualmonitor` dies — **including on `SIGKILL`**, where zero cleanup
  code in the target runs. Display state was byte-identical to baseline
  afterwards.
- **Still needed for:** orphaned `websockify`, a stuck daemon, a corrupt or
  partially-written snapshot file. **None of those have been tested** — they
  need M3's code to exist before they can be broken on purpose.
- **Source:** `RESEARCH.md`, Block F.

## D5 — Signal `krfb-virtualmonitor` with SIGTERM, never SIGINT

- **Date:** 2026-08-04 · **Status:** Settled (M1), affects M3/M4/M5
- **Decision:** Normal stop uses **SIGTERM**.
- **Why:** `SIGINT` is explicitly ignored — confirmed via the `SigIgn` bitmap in
  `/proc/<pid>/status`. `kill -INT` had zero effect. Both `SIGTERM` and
  `SIGKILL` work and both result in full cleanup.
- **Caveat:** tested on a detached/backgrounded process. A real terminal's
  Ctrl+C might behave differently via the terminal driver; not fully isolated.
- **Source:** `RESEARCH.md`, Block C.

## D6 — Harness is opencode, not Claude Code

- **Date:** 2026-08-04 · **Status:** Settled
- **Decision:** The model is Claude; the **harness is opencode**. Use
  `AGENTS.md`, `.opencode/plugins/*.ts`, and `.opencode/skills/*/SKILL.md`.
- **Why:** BRIEF §6 was originally written for `CLAUDE.md`, `.claude/rules/`,
  and `.claude/settings.json` hooks. Leaving it wrong would have fed every
  future session bad instructions about its own tooling. §6 has been rewritten.
- **Consequence:** the pre-M2 `START-HERE.md` was deleted rather than moved — it
  referenced `/rewind`, `/btw`, `/rename` and `claude --resume`, none of which
  exist here. Its still-useful parts are in `docs/SESSION-PROMPTS.md`.

## D7 — Security: the raw VNC port must be firewalled

- **Date:** 2026-08-04 · **Status:** **Blocked — no unprivileged fix exists
  within M6 scope. Deferred to M8 (polkit).** Recording the finding made
  2026-08-10 so the next session does not re-research it.
- **Original decision (2026-08-04):** M6 must ensure the raw VNC port is
  reachable only from `localhost`, or firewall it explicitly.
- **Why that turned out to need a correction:** the original wording assumed
  a fix was reachable inside M6 without first confirming how. Re-checked
  2026-08-10 — `krfb-virtualmonitor` has **no bind-address option** (checked
  `--help-all` twice, RESEARCH.md:309 and D22): only `--port` exists. `ss
  -tlnp` confirms it listens on `0.0.0.0` and `[::]`. The raw VNC port is
  therefore reachable from the whole LAN, protected only by an 8-char-capped
  VNC password — **completely bypassing the app's PIN/token auth**, which
  only guards the noVNC web page.
- **Why no in-process fix is possible:** the project has no way to make
  krfb bind to `127.0.0.1` itself, and the bridge already connects to it
  via `127.0.0.1` on websockify's own *target* side
  (`src/monlet/capture/bridge.py:69`) — that does nothing to stop a LAN
  peer from speaking raw VNC to krfb's own socket independently. The only
  remaining lever is an OS firewall rule, which needs root/polkit —
  explicitly M8 scope per D22.
- **During M1 testing this was safe only by accident** (ufw happened to block it).
- **What M6 does instead (unchanged):** print `messages.d7_warning()`
  naming the real port and the VNC password's weakness, every run. Not a
  fix — a truthful warning while the real fix waits for M8's polkit
  plumbing. M8's firewall item (ROADMAP M8 "Automatic firewall port-opening,
  with restore on exit") will need to *also* close the VNC port to the LAN
  on top of whatever it does for the web port — that is now the single
  place D7 actually gets resolved.
- **Source:** `RESEARCH.md`, Surprises. Re-checked 2026-08-10 against D22.

## D8 — VNC password is an internal implementation detail

- **Date:** 2026-08-04 · **Status:** Settled, affects M6
- **Decision:** Generate the VNC password randomly, never show it to the user,
  never let it resemble the user-facing PIN.
- **Why:** VNC passwords are **silently capped at 8 characters** — libvncserver's
  classic auth is DES-based and truncates longer passwords with no error. It is
  inherently weak and must not be confused with the app's own PIN/device-token
  layer (BRIEF §5.6), which is a different secret with different strength.
- **Source:** `RESEARCH.md`, Surprises.

## D9 — Language: Python

- **Date:** 2026-08-04 · **Status:** Settled (M2)
- **Decision:** Python 3.11+, per the brief's original recommendation.
- **Why:** maintainability by a self-described beginner is the project's top
  constraint. Nearly all the real work is orchestrating existing binaries, which
  `subprocess` expresses clearly.
- **Accepted downside:** not a single static binary, so packaging is more work.
- **Measured environment:** Python 3.14.6, with **PEP 668 active**
  (`EXTERNALLY-MANAGED` present) — a venv is mandatory, not optional.

## D10 — Dependencies via `.venv` + `pip`, not system packages

- **Date:** 2026-08-04 · **Status:** Settled (M2)
- **Decision:** One `.venv` with pinned `pip` dependencies.
- **Why:** PEP 668 already makes this close to mandatory on the dev machine, and
  the project targets three distro families whose package names, versions and
  availability all differ — already proven by `segno` being **absent from Arch's
  repos entirely**. A venv behaves identically everywhere.
- **Rejected:** system packages (inconsistent across distros), `pipx`/`uv` (extra
  tooling to install and explain for no gain here).

## D11 — QR library: `segno`

- **Date:** 2026-08-04 · **Status:** Settled (M2)
- **Decision:** `segno`.
- **Why:** pure Python, zero C dependencies, renders ASCII QR directly in the
  terminal. Being missing from Arch's repos stops mattering once a venv is the
  plan.
- **Rejected:** shelling out to `qrencode`. It is already installed system-wide,
  but it would add an **external binary** for M8's bootstrapper to track per
  distro, to solve a problem `segno` solves with nothing extra.

## D12 — Tray toolkit: PySide6, not PyQt6

- **Date:** 2026-08-04 · **Status:** Settled (M2), used in M9
- **Decision:** **PySide6**.
- **Why:** functionally equivalent to PyQt6 for a tray icon and menu; both are
  already installed on the dev machine. The deciding factor is **licence** —
  PySide6 is Qt's own LGPL binding, PyQt6 is Riverbank's GPL/commercial dual
  licence. PySide6 avoids forcing the project's licence via the tray dependency.
- **Watch item:** PySide6 6.11.1 declares `requires_python <3.15,>=3.10`. The
  dev machine runs 3.14.6 — one minor release from the ceiling. A distro bump to
  Python 3.15 will break tray installs until Qt ships support. Pin and re-check
  at M9.

## D13 — Project licence: GPL-3.0-or-later

- **Date:** 2026-08-04 · **Status:** Settled (M2)
- **Decision:** **GPL-3.0-or-later**, full FSF text in `/LICENSE`
  (sha256 `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986`).
- **Why:** the stated requirements were "free, anyone can modify, and if you use
  it you must use the same licence" — that is **strong copyleft**, which is the
  GPL family. `-or-later` avoids being stranded if GPL-4 ever arrives.
- **Compatibility verified** against every dependency before choosing:

  | Component | Licence | How used | Compatible |
  |---|---|---|---|
  | noVNC | MPL-2.0 | vendored **and modified** (D3) | Yes |
  | websockify | LGPL-3.0-or-later | subprocess | Yes |
  | krfb / krfb-virtualmonitor | LGPL-2.0-or-later | subprocess | Yes |
  | libkscreen / kscreen-doctor | LGPL (KDE) | subprocess | Yes |
  | PySide6 | LGPL-3.0 | imported (tray) | Yes |
  | segno, aiohttp, pytest, ruff | MIT / Apache-ish | imported | Yes |

- **The one that needed real checking was noVNC**, because M6 modifies it.
  MPL-2.0 allows relicensing a combined work under a "Secondary License"
  (which includes GPL) **unless** files carry the Exhibit B "Incompatible With
  Secondary Licenses" notice. Every `.js` under `/usr/share/webapps/novnc/` was
  grepped: **no file carries that notice** — the only match is the boilerplate
  inside the licence text itself. GPL-3.0 is therefore clear.
- **⚠️ Binding consequence for contributors:** MPL-2.0 is **file-level**
  copyleft and it survives. Vendored noVNC files stay MPL-2.0 inside this GPL
  project, and the M6 cursor modifications to `rfb.js` must **keep the MPL
  header** and be published under MPL-2.0. **Do not strip licence headers from
  vendored files.**
- **Rejected:** AGPL-3.0-or-later. It closes the "used over a network without
  distribution" gap, which superficially fits a tool that serves a web page.
  Rejected because the network user here is the owner's own tablet on their own
  LAN, and AGPL deters contributors and some distro packagers for no real gain.
  MIT/Apache were never candidates — permissive licences fail the "derivatives
  must stay free" requirement.

## D14 — Wrong facts on disk get corrected in place, out loud

- **Date:** 2026-08-04 · **Status:** Standing policy
- **Decision:** When something already written down turns out to be wrong,
  **correct the file and say so explicitly** — do not silently patch it.
- **Why:** this has already happened once. A plausible-sounding but unverified
  claim about the cursor fix (D3) sat in `RESEARCH.md` until it was actually
  tested. **Wrong facts on disk are worse than no facts, because the next
  session trusts them.**
- **Also applies to the AI's own claims mid-session.** Three risks raised during
  M2 planning (aiohttp lacking Python 3.14 wheels; PySide6 lacking 3.14 support;
  the file-size guard being unable to block writes) were **checked and found
  wrong**, and were corrected before any code was written.

## D15 — PII scrubbed before the first commit

- **Date:** 2026-08-04 · **Status:** Done (M2)
- **Decision:** Scrub machine-identifying information from `RESEARCH.md` and
  `docs/m1/research-checklist.md` **before commit #1**, and enforce it
  afterwards with `.opencode/plugins/privacy-guard.ts`.
- **Why:** git history is permanent, and a private repo that later goes public
  exposes its whole history at once. `docs/BRIEF.md` §6.9 forbids rewriting
  history on `main`, so the only safe moment was before the first commit.
- **Scrubbed:** LAN IP → `192.168.X.X`; `/home/<user>` → `~`; hostname →
  `cachyos-desktop`; test VNC password → `CHANGEME` (kept at exactly 8 chars so
  the D8 finding still reads correctly).
- **Kept deliberately:** distro, Plasma version, GPU model, package names — all
  load-bearing technical facts with no privacy value.
- **Root cause addressed:** `docs/m1/pre-flight-research.sh` **generated** the
  leak (it writes hostname, LAN IP and `$HOME` into its output). It now carries
  a prominent scrub warning, because M10 will run it again on a second machine.
- **Git identity:** repo-local `user.name` is set to `Yuuki-Moon` rather than
  the global real name; the email was already a GitHub noreply address.

## D16 — Display and capture seams are NOT created in M2

- **Date:** 2026-08-04 · **Status:** Settled (M2)
- **Decision:** `src/monlet/display/` and `src/monlet/capture/` are **not**
  created during M2. Display structure lands in M4, capture in M6.
- **Why:** `docs/ROADMAP.md` assigns them to those milestones. Creating them now
  would invent scope, and empty stubs that look like working code are exactly
  what BRIEF §5.11 rule 3 forbids ("a stub containing speculative logic is worse
  than no stub").
- **Note:** BRIEF Phase 2b is vaguer than the roadmap here and could be read as
  requiring them in M2. **The roadmap wins.** Flagged rather than resolved
  silently.

## D17 — Upcycling an old device is a named, first-class use case

- **Date:** 2026-08-04 · **Status:** Settled (M2). Adds no new scope.
- **Decision:** Treat "**give an old tablet or phone a permanent second life as
  a dedicated wireless second screen**" as an explicitly named use case, ranking
  just behind "reading code / docs on a second screen".
- **Why it matters:** it is the case where this project's existing constraints
  turn from limitations into advantages. A device too slow to be a usable tablet
  is still perfectly capable of decoding a stream in a browser and displaying a
  static terminal, propped on a charger indefinitely.
- **It does not add requirements — it explains several that already exist:**

  | Existing requirement | Why upcycling depends on it |
  |---|---|
  | Browser client, nothing installed (BRIEF §1) | Old devices often cannot run current app-store builds, or are stuck on an OS nobody targets any more. A browser does not age out. **This is the strongest argument against the KDE Connect approach.** |
  | Stable URL and port across restarts (§5.9) | Bookmark it once on the old device and never touch it again. |
  | Remembered device, no QR/PIN (§5.6) | An always-on screen must not demand a pairing ritual after every PC restart. |
  | Screen Wake Lock (§5.9) | An old tablet dimming every 30 seconds makes a second monitor useless. |
  | 15 fps floor (§5.7a) | Old hardware will sit near the floor, not the goal. The floor was set correctly. |
  | One remembered device at a time (§5.6) | A dedicated device *is* "the last device used", permanently. The simple model fits exactly. |

- **What it does NOT justify building:** no device profiles, no per-device
  settings, no "kiosk mode", no low-power stream variant. Those are speculative
  generality (BRIEF §5.11) unless a real need appears. The use case is satisfied
  entirely by requirements already on the list.
- **Watch item for M6/M7:** old devices run old browsers. Screen Wake Lock and
  parts of noVNC may be unavailable on a sufficiently old client. **Untested and
  unknown** — degrade gracefully rather than failing hard, and do not assume a
  current browser. Worth testing against the oldest device actually available
  before v1.0.

## D18 — Snapshot records `WAYLAND_DISPLAY`, not just the display layout

- **Date:** 2026-08-04 · **Status:** Settled (M3)
- **Decision:** `state.Snapshot` gained a `wayland_display: str | None` field,
  captured from `os.environ.get("WAYLAND_DISPLAY")` at `state.capture()` time.
  `recover.py` passes it as an explicit `env={"WAYLAND_DISPLAY": ...}` override
  to every `kscreen-doctor` call it makes, instead of relying on the calling
  shell's own environment.
- **Why:** found by the user's own live M3 verification, not by inspection.
  `kscreen-doctor` (a Qt app) needs `WAYLAND_DISPLAY` to reach the KWin
  compositor. A plain SSH session has `XDG_RUNTIME_DIR` set but **not**
  `WAYLAND_DISPLAY` — confirmed directly: the command aborted with a Qt
  xcb-platform-plugin error until `WAYLAND_DISPLAY=wayland-0` was exported by
  hand. Since `--recover`'s whole purpose is working over exactly this kind of
  bare SSH session (see M3's "done when"), this was a real gap, not a
  hypothetical one.
- **Why record it at capture time instead of detecting it during recovery:**
  `capture()` only ever runs during a live, working desktop session — the one
  moment the correct value is knowable with certainty. Recovery may run much
  later, possibly with the desktop session in a worse state. Recording once and
  reusing avoids guessing (e.g. scanning `$XDG_RUNTIME_DIR` for `wayland-*`
  sockets) at exactly the moment things are already broken. It also sidesteps
  ambiguity if a machine ever has multiple concurrent Wayland sessions: the
  recorded session is unambiguously "the one `monlet` was watching," not a
  guess.
- **Backward compatible:** old snapshots without the field parse fine
  (`raw.get("wayland_display")`, not `raw["wayland_display"]`) and `--recover`
  falls back to the current shell's own environment when the field is `None` —
  identical to the pre-fix behavior, no regression.
- **Verified, twice, live, by the user:** first the *manual* workaround
  (`set -x WAYLAND_DISPLAY wayland-0` before `monlet --recover`) — real SSH
  session, real broken display, physical screen confirmed by eye restored.
  Then, after the fix landed, the *automated* version was re-run in a **fresh**
  SSH session that had never had `WAYLAND_DISPLAY` exported by hand (checked
  with `echo $WAYLAND_DISPLAY` printing nothing beforehand, specifically so a
  leftover value from the first rehearsal couldn't make the old, unfixed
  behavior look like a pass) — snapshot taken, display broken, `monlet
  --recover` run with no manual export, physical screen confirmed restored.
  Both the manual and automated paths are now confirmed live, not just
  unit-tested.
- **Also noted, not yet built:** two related gaps found in the same session,
  recorded in `docs/ROADMAP.md`'s M5 and M7 sections rather than here — `on`
  must snapshot on every run (not just once), and the QR screen must print the
  `--recover` command so a user mid-emergency doesn't need to know it exists.

## D19 — The display seam has SIX methods, not the eight BRIEF §5.10 specified

- **Date:** 2026-08-05 · **Status:** Settled (M4)
- **Decision:** `display/base.py` defines `is_available()`, `create()`,
  `destroy()`, `get_output_name()`, `set_mode()`, `set_position()`.
  **`snapshot()` and `restore()` are deliberately absent.**
- **Why:** `state.py` already captures and restores display snapshots. It is
  what `--recover` uses, and it is the most heavily verified code in the
  project — the user broke their own display over SSH twice and watched it
  come back (D18). Adding the same job to the seam would mean **two code paths
  for one job**, and since every backend would capture state the same way, all
  implementations would be identical. BRIEF §5.10 itself says that a method
  which is the same everywhere is the signal an abstraction is wrong.
- **Rejected:** keeping all eight and having `snapshot()` delegate to
  `state.capture()`. Only ~4 lines per backend, but it adds indirection to the
  emergency path for no gain, and invites a future session to "improve" the
  backend copy while `--recover` keeps using the other one.
- **Consequence:** `create()` calls `state.capture()`/`state.write()` directly.
  The ordering — snapshot BEFORE any mutation — is enforced by
  `tests/test_snapshot_ordering.py`.
- **Also settled here:** `port` and `password` are **constructor** arguments,
  not `create()` arguments. They configure the VNC server for the session
  rather than one creation, and keeping them out of `create()` means the
  GNOME/wlroots stubs never see VNC details they have no use for. `create()`
  keeps its documented `(width, height)` signature.
- **Docs corrected in place** per D14: `docs/BRIEF.md` §5.10 and
  `docs/ARCHITECTURE.md` both said eight. Both now say six and say why.
- **Live-verified 2026-08-05, not just unit-tested.** The user ran
  `scripts/m4-verify.py` for ten full create → resize → move → destroy cycles
  against their real display. Six methods were sufficient for all of it, and
  the display was byte-identical afterwards. The interface did not need
  widening under real use, which is the actual test of whether the reduction
  was right — a smaller interface that turned out to be missing something
  would have shown up here.

## D20 — The leak test exempts comments, and allowlists the recovery path

- **Date:** 2026-08-05 · **Status:** Settled (M4)
- **Decision:** `tests/test_leak.py` enforces "no KDE strings outside
  `display/kde_*.py`" with two narrowings:
  1. **Only code is checked.** Comments and docstrings are stripped using
     Python's own tokenizer before searching.
  2. **`state.py` and `recover.py` are allowlisted by name** — a literal
     two-item set, not a pattern.
- **Why the rule needed narrowing at all:** as written in BRIEF §5.10 it was
  **never compatible with M3**, which shipped before the seam existed. M3's
  `state.py` and `recover.py` run `kscreen-doctor` directly and are verified
  working. A rule that fails on day one gets deleted rather than obeyed, so it
  was made precise instead.
- **Why comments are exempt:** the rule exists to prevent *coupling*. A comment
  explaining why the stop signal must be SIGTERM and not SIGINT (D5) is
  measured knowledge; deleting it to satisfy a grep would make the codebase
  worse. The product's own tagline ("for KDE Plasma") is likewise a true
  description shown to users, not a dependency.
- **Why the recovery path is exempt — the important one:** `--recover` must
  work on a bare SSH shell with no graphical session. `display/registry.py`
  chooses a backend by reading `XDG_CURRENT_DESKTOP`, which **is not set in
  that shell** — exactly like `WAYLAND_DISPLAY` in D18, a bug found by
  breaking a real display and SSH-ing in from a phone. Routing recovery
  through the registry would reintroduce that class of failure at the precise
  moment everything is already broken. **The emergency path stays deliberately
  dumb and direct.**
- **Rejected:** moving `state.py`/`recover.py`'s calls behind the seam. It
  would satisfy the letter of the rule while making the most safety-critical
  code in the project one indirection deeper and dependent on environment
  detection.
- **Guarded against rot:** a test asserts the allowlist is exactly those two
  files, and another asserts they still exist. Growing it means editing a test,
  which means saying so out loud.
- **Verified not vacuous:** a real `kscreen-doctor` call was planted in
  `cli.py` and the test caught it; prose mentions do not trigger it.

## D21 — `runner.spawn()`, separate from `runner.run()`

- **Date:** 2026-08-05 · **Status:** Settled (M4)
- **Decision:** Add `Runner.spawn()`, returning a `Spawned` handle with `pid`,
  `is_running()` and `terminate()`. `run()` is unchanged.
- **Why:** `run()` waits for the command to finish, which is right for
  `kscreen-doctor` and useless for `krfb-virtualmonitor` — that one runs until
  stopped, and waiting would hang forever. The PID must also be captured,
  because it goes into the snapshot so `--recover` can kill the process from a
  different shell days later.
- **`terminate()` sends SIGTERM, escalating to SIGKILL on timeout.** Never
  SIGINT: it is explicitly ignored (D5). SIGKILL is safe as a fallback because
  RESEARCH.md measured that KWin tears the virtual output down itself even
  then, leaving the display byte-identical to baseline.
- **`start_new_session=True`:** `monlet on` detaches and the user closes the
  terminal. Without its own session the child would get that terminal's
  SIGHUP and the virtual monitor would vanish.
- **Test lesson worth recording.** The first version of the SIGTERM test only
  checked that the process *died*, and passed against a deliberately injected
  SIGINT bug — because `terminate()` escalates to SIGKILL, so it dies either
  way. It also raced the shell's `trap` setup. The test now asserts on **which
  signal actually arrived**. A test that cannot fail is worse than no test,
  and this one could not fail.
- **File split:** `result.py`, `spawn.py` and `fake_runner.py` were split out
  of `runner.py` to stay under the 200-line cap. `runner.py` re-exports
  everything, so no existing import changed.
- **Live-verified 2026-08-05.** Ten real `krfb-virtualmonitor` processes were
  spawned and stopped via `scripts/m4-verify.py`. All ten terminated cleanly
  with SIGTERM — the SIGKILL escalation never had to fire — and none were left
  running afterwards. `start_new_session=True` caused no problems in a normal
  foreground run; its actual purpose (surviving a closed terminal) is still
  untested and gets its real exercise in M5, when `on` detaches for real.

## D22 — First Light: aiohttp over `websockify --web`, D7 accepted as a known gap for M4.5

- **Date:** 2026-08-09 · **Status:** Settled (M4.5)
- **Decision:** The web server serving the vendored noVNC page is a small
  `aiohttp` app (`capture/web.py`), started as a separate process from the
  `websockify` bridge (`capture/bridge.py`) — not `websockify --web=DIR`,
  which can serve static files and bridge WebSockets from one process.
- **Why aiohttp, two processes, not one:** `websockify --web` would have
  meant zero new code for M4.5 — a real option, verified to work: measured
  by hand that it's in `websockify 0.13.0-3`'s `--help`, and the client
  page defaults to connecting back to whatever host/port served it, so no
  JS edits would be needed either way. Chose aiohttp instead because it is
  already a declared dependency, explicitly earmarked for M6's real web
  server (PIN pairing, device tokens, client-size reporting) — building the
  M6 shape now means nothing gets thrown away later, at the cost of one
  extra process and a small amount of code this milestone didn't strictly
  need. Recorded as a real tradeoff, not a default: `websockify --web`
  remains a legitimate simpler option if M6 turns out not to need a real
  app framework after all.
- **D7 (raw VNC port has no bind-address option, listens on `0.0.0.0`) is
  NOT fixed by First Light.** `krfb-virtualmonitor --help-all` still shows
  only `--port`, confirmed again this session — no `--bind`/`--listen`
  option exists. Considered three options: (1) warn loudly and proceed,
  (2) read-only-check the firewall and refuse to start if the port looks
  open, (3) add a firewall rule automatically. Chose (1). Automatic
  firewall changes need sudo/polkit, which is explicitly M8 scope — doing
  it from a milestone whose whole point is a throwaway end-to-end test
  would be mutating system state well outside this module's job. Firewall
  *detection* across ufw/firewalld/nftables is its own rabbit hole, and a
  false "you're exposed" that blocks startup on a machine that's actually
  fine would be worse than a warning. `first_light.d7_warning()` prints
  the real port number and names the VNC password (D8) as the only thing
  protecting it. The real fix — binding the port to localhost only, or an
  equivalent — stays scoped to M6, as RESEARCH.md already flagged when D7
  was first written.
- **No `capture/base.py` or `capture/registry.py` built.**
  `docs/ARCHITECTURE.md` (written before M4.5) sketched a `base.py` +
  `registry.py` + `vnc_novnc.py` shape mirroring `display/`'s. Not built:
  there is exactly one capture implementation (Path A) and no second one
  planned soon enough to justify an abstraction for it — BRIEF §5.11 rule
  3 says a stub with speculative logic is worse than no stub. The
  `capture/` directory boundary that actually matters is already enforced
  by `tests/test_leak_capture.py`, independent of whether an ABC exists
  inside it. `docs/ARCHITECTURE.md` corrected to match (D14).
- **Live-verified 2026-08-09**, end-to-end against the real desktop (not
  just the test suite — `python -m monlet first-light`, then real
  `kscreen-doctor -o`, `curl`, and `ss -tln` checks, then a real SIGINT).
  See the M4.5 commit 7 message for the full transcript. Also, by
  accident: a backgrounded shell job got killed mid-session by a tool
  timeout, orphaning a real `krfb-virtualmonitor` and `websockify` (saved
  by `start_new_session=True`, D21, from also dying). `monlet --recover`
  cleaned it up for real — killed both strays, restored the real output,
  disabled the leftover virtual one, display ended up byte-identical to
  the pre-test baseline. Confirms `--recover` handles exactly the failure
  mode First Light can produce, not just the ones it was written against
  in M3.

## D23 — The leak test could not see inside f-strings; fixed

- **Date:** 2026-08-09 · **Status:** Settled (M4.5)
- **What was wrong:** `tests/conftest.py`'s `code_without_comments()` (the
  detector behind both `test_leak.py` and `test_leak_capture.py`, D20)
  only ever collected `tokenize.STRING` and `tokenize.NAME` tokens. On
  Python 3.12+ — this project runs 3.14 — PEP 701 tokenizes an f-string's
  literal text as `FSTRING_MIDDLE`, a token type that did not exist before
  3.12 and that the detector never looked at. A seam-specific string
  (`"krfb-virtualmonitor"`, `"websockify"`, etc.) hidden inside an
  f-string anywhere outside its home directory was therefore invisible to
  both leak tests. This was never exploited by real code before now, but
  it was never actually checked either — the test suite going green never
  proved it.
- **How it was found:** writing `first_light.d7_warning()`, which needed
  to name the VNC bridge in a message built with an f-string. Before
  fixing the message's wording, checked whether the leak test would even
  catch it if left in — and confirmed by hand that it would not: a
  throwaway file containing an f-string leak, run through the unfixed
  detector, passed when it should have failed.
- **Fix:** `code_without_comments()` now also collects `FSTRING_MIDDLE`
  tokens, guarded with `getattr(tokenize, "FSTRING_MIDDLE", None)` since
  the project's own `requires-python` floor (3.11) predates the token's
  existence — on an older interpreter, f-strings still tokenize as plain
  `STRING` and the extra check is simply never needed.
  `first_light.d7_warning()` was also reworded to not name the real
  process at all ("the virtual monitor's VNC server"), since that name
  belongs only inside `display/kde_*.py`.
- **Re-verified after the fix**, not just before: the same throwaway leak
  file now correctly fails the detector. Deleted; never committed.
- **File split, incidental to the fix:** `tests/conftest.py` was sitting
  exactly at the 200-line cap already, so the leak-test machinery
  (`code_without_comments`, `find_leaks`, `python_files_outside`, `SRC`)
  moved to `tests/leak_detector.py` rather than growing `conftest.py`
  past it. No behavior change beyond the fix itself; `test_leak.py` and
  `test_leak_capture.py` now import directly from the new file instead of
  through `conftest.py`.
- **Per D14 (wrong facts on disk get corrected in place, out loud):** this
  is exactly that situation — the leak test's own doc comments claimed a
  guarantee ("no KDE-specific string may appear outside display/") that
  the implementation did not fully deliver for one whole class of Python
  syntax. Recorded here rather than silently patched, because the same
  gap could plausibly recur wherever the detector is next extended.

## D24 — Firewall silently blocked the web port; unconditional hint added, auto-open stays out of scope

- **Date:** 2026-08-09 · **Status:** Settled (M4.5, small piece pulled
  forward from M7 — see below)
- **What was found:** with `first-light` running, a real tablet could not
  connect at all — not a cursor problem, the page never loaded. `ss -tlnp`
  showed the web server (port 7842), `websockify` (6080), and the raw VNC
  port (5905) all correctly listening on `0.0.0.0`, so the server side was
  never the issue. The machine's `ufw` was active with a **default-drop
  input policy** (`DEFAULT_INPUT_POLICY="DROP"` in `/etc/default/ufw`) and
  `/etc/ufw/user.rules` only explicitly allowed `22`, `1714:1764` (KDE
  Connect), `5901`, and `6080` — port `7842` was never opened. `6080` was
  open only by accident, left over from earlier ad-hoc testing in a
  previous session, not because anything in the codebase or docs opened it
  on purpose. Running `sudo ufw allow 7842/tcp` fixed the connection
  immediately; the user then confirmed the cursor works correctly (closing
  out D3, see its second 2026-08-09 addendum) from the same real device.
- **This is the opposite problem to D7, not the same one.** D7 is the raw
  VNC port being reachable from the whole LAN when it should be more
  restricted (a security risk). This is the web page's own port being
  *unreachable* when it needs to be open for the tool to work at all (a
  usability blocker). Worth keeping distinct so a future fix for one does
  not get assumed to cover the other.
- **Decision:** print an unconditional, fixed hint alongside the printed
  URL — `first_light.firewall_hint()` — naming the real port and an
  example `ufw` command, *every run*, not just when a connection times
  out. **Deliberately no firewall-type detection** (ufw vs. firewalld vs.
  nftables, or whether the port is actually blocked) — D22 already
  weighed exactly this question for the VNC port and rejected auto
  detection as its own rabbit hole, and a false "you're fine, don't
  worry about it" would be worse than a hint that's sometimes unneeded.
- **This pulls one line of M7's checklist forward, on purpose, flagged
  here rather than silently done.** `docs/ROADMAP.md` M7 already listed
  "Firewall diagnostic: nothing connects in N seconds → message naming
  the port and the likely firewall command" as a planned item, and
  `docs/BRIEF.md` §5.9 names this exact feature ("Specific firewall
  diagnostics") as low-cost and worth doing. The user hit this live,
  during M4.5, and the fix is small enough (one pure function + one
  `print()`, no new module, mirrors the existing `d7_warning()` pattern)
  that finishing it now was cheaper than leaving a known dead end in
  place until M7. The *timed* version — wait N seconds, detect no
  connection, print then — is NOT built; this prints unconditionally,
  every run, which is simpler and sufficient for now.
- **What stays explicitly out of scope, for M8:** automatically opening
  the port and restoring the previous firewall state on exit. This needs
  sudo/polkit — `docs/BRIEF.md` §3.7's named-action `.policy` pattern, not
  a raw `pkexec <command>` — which is M8's job (the dependency
  bootstrapper, the only other milestone that already needs this same
  privilege-escalation plumbing). Doing it here would mean mutating
  system firewall state from a milestone (M4.5) whose whole point is a
  throwaway end-to-end test, and building real polkit-authorized system
  mutation ahead of the milestone that actually owns that concern.
- **Tests first, per the working agreement:** `test_firewall_hint_names_the_web_port_and_a_command`
  in `tests/test_first_light.py` was written and shown failing (function
  didn't exist yet) before `firewall_hint()` was implemented.
  `make check` green afterward (198 tests, was 197).
- **Source:** live testing this session, `/etc/default/ufw`,
  `/etc/ufw/user.rules`, `ss -tlnp` output.

## D25 — `--recover` orphaned the daemon itself; `_run-daemon` added to STRAY_PROCESS_PATTERNS

- **Date:** 2026-08-09 · **Status:** Settled (M5)
- **Decision:** `recover.py`'s `STRAY_PROCESS_PATTERNS` now includes
  `"_run-daemon"` alongside `"krfb-virtualmonitor"` and `"websockify"`.
- **Why, found LIVE, not by inspection:** running `monlet on` for real
  (`.venv/bin/python -m monlet on`, a genuine `krfb-virtualmonitor` +
  `websockify` + daemon process trio), then `monlet --recover`, showed the
  daemon process (`python -m monlet _run-daemon`) survived. `--recover`
  correctly killed the RECORDED pid (the backend's `krfb-virtualmonitor`
  process, from the snapshot) and the two known stray process names — but
  the daemon itself is neither: it never mutates the display directly (so
  `state.py` never records its pid, only the backend's), and it wasn't in
  the stray-name list because that list predates M5. Result: `monlet
  status` kept reporting "running" with a URL, for a screen that
  `--recover` had just torn down and restored — silently wrong, exactly
  the kind of thing this project's whole safety story exists to prevent.
- **Confirmed fixed, live, same session:** repeated the exact sequence
  (`on` → confirm three real processes exist via `pgrep` → `--recover`)
  with the fix in place. All three processes gone, `kscreen-doctor -o -j`
  byte-identical to the pre-test baseline, socket file cleanly absent
  after a subsequent graceful `off`. Also confirmed the stale-socket-file
  recovery path in `ipc.bind_or_detect_stale()` handles the file
  `--recover` leaves behind (it kills the process, not the socket file) —
  a fresh `monlet on` bound past it without manual cleanup.
- **Rejected:** recording the daemon's own pid in the snapshot the same
  way `krfb-virtualmonitor`'s is recorded. Considered, but the daemon
  isn't a display-mutating process and `state.Snapshot.pids` exists
  specifically for those (`state.py`'s own docstring) — adding a second,
  differently-sourced pid to the same field would blur what the field
  means for a marginal simplification. A process-name pattern was already
  the established mechanism for `krfb-virtualmonitor`/`websockify`
  precisely because it can't rely on a recorded pid (docs/BRIEF.md §5.3
  step 2's own wording: "plus any stray ... processes matching our naming
  convention") — this is the same case, so it gets the same treatment.
- **Test-first:** `test_kills_a_stray_orphaned_daemon_too` in
  `tests/test_recover.py` was written and shown failing before the fix.
  `make check` green afterward, 223 tests (was 222).
- **Source:** live testing this session — real `krfb-virtualmonitor`,
  `websockify`, and daemon processes, real `--recover`, real
  `kscreen-doctor -o -j` diffs against a pre-test snapshot. Not simulated.

## D26 — ASCII QR code pulled forward from M7 into M6

- **Date:** 2026-08-09 · **Status:** Settled, implemented, **not yet
  user-verified against a real tablet**
- **Decision:** `monlet on` and `first-light` both print an ASCII QR code
  of the plain connection URL, using `segno` (already a pinned dependency,
  `pyproject.toml`, chosen in D11). New module: `src/monlet/qr.py`, one
  function, `render(url) -> str`.
- **Why pulled forward:** the user asked directly — typing a LAN URL on a
  tablet's on-screen keyboard every session was annoying enough to fix
  immediately, rather than wait for M7's terminal-UX milestone where QR
  rendering was originally scoped. Same shape as D24 pulling the firewall
  hint forward from M7 into M4.5 for the same kind of reason: a real
  annoyance found (or in this case, named) during actual use outweighs
  strict milestone ordering.
- **Deliberately NOT done here:** the QR code does **not** embed a PIN or
  device token (`docs/BRIEF.md` §5.6) — that auth seam does not exist yet.
  It encodes exactly the same plain URL the tool already prints as text, so
  scanning it saves typing and nothing else; it grants no more access than
  the URL already did, and the security posture (D7, D8) is unchanged.
  M7's remaining QR-related item — the PIN embedded as a token in the
  QR-encoded URL — stays blocked on that future auth-seam session.
- **`compact=True`:** halves the code's rendered height (two QR module rows
  packed into one line of half-block glyphs) so a normal terminal window
  shows the whole code without scrolling.
- **Test-first:** `tests/test_qr.py` written before `qr.py` existed,
  confirmed it would fail (`ModuleNotFoundError`), then implemented.
  `make check` green afterward, 226 tests (was 223).
- **Source:** direct user request this session, not a live tablet scan yet
  — the rendered output was checked by eye in a terminal
  (`.venv/bin/python -c "from monlet import qr; print(qr.render(...))"`),
  not against a real phone camera. Flagged as unverified rather than
  assumed to work.

## D27 — Sizing math for create-on-connect: rounding and what devicePixelRatio means

- **Date:** 2026-08-09 · **Status:** Settled, implemented, **not yet
  user-verified against a real tablet**
- **Decision:** `src/monlet/sizing.py` owns the two judgment calls that
  `docs/BRIEF.md` §5.5 leaves open.
  1. **Rounding rule:** "round to a sane mode" = round to the nearest
     multiple of 8, floored at 8 so a degenerate report never produces a
     0-pixel dimension. 8 was chosen over nearest-even (too coarse a
     guarantee — nothing about evenness makes a mode "sane" for an encoder)
     and over a fixed list of common resolutions (a judgment call about the
     list, and it would distort unusual but real aspect ratios like 3:2).
  2. **What devicePixelRatio means:** a browser's `screen.width`/`height`
     are CSS (layout) pixels; physical pixels = CSS × DPR. The aspect ratio
     is identical either way, but the physical size is what decides how many
     pixels the screen can actually display. So `target_resolution()`
     converts to physical pixels, keeps the physical aspect ratio, and never
     produces a monitor whose long edge exceeds EITHER the device's own
     physical long edge OR `max_long_edge` (1920) — whichever is smaller.
     Result: a small tablet gets a small monitor (never overshoots its own
     screen), a 4K tablet gets capped at 1920, and DPR is honored rather
     than silently dropped.
  A missing, zero, or negative client report returns the configured fallback
  unchanged — those defaults are already sane, so no rounding mangles them.
- **Why this shape:** BRIEF §5.5 says both things ("round to a sane mode",
  "cap the long edge at 1920") but not the algorithm. The two-sided cap
  (device edge vs. configured cap) is the literal reading of "never encode
  more pixels than a tablet can show" — encoding 1920-wide frames for a
  physical 800×480 screen would waste bandwidth scaling down at the client.
- **Rejected:** nearest-even rounding; snapping to a fixed resolution list;
  ignoring DPR entirely; always scaling up to 1920 regardless of screen
  size.
- **Test-first:** `tests/test_sizing.py` written before `sizing.py` existed,
  confirmed it would fail (`ImportError: cannot import name 'sizing'`), then
  implemented. `make check` green afterward, 262 tests (was 252).
- **Source:** this session's plan, agreed with the user before writing tests
  — the rounding rule was the one open question put to the user, chosen over
   the two alternatives. Not yet verified against a real tablet's reported
   screen size.

## D28 — create-on-connect control channel: WebSocket over POST, message schema, auth reuse

- **Date:** 2026-08-09 · **Status:** Settled, implemented, **not yet
  user-verified against a real tablet**
- **Decision:** `src/monlet/capture/control.py` implements the "small
  control channel" from `docs/BRIEF.md` §5.5 as a WebSocket route,
  `GET /control`. The browser opens it after authenticating on
  `/vnc_lite.html` and sends exactly one JSON message:
  `{"width": int, "height": int, "devicePixelRatio": float}`. The server
  validates it, calls an injected `on_client_report` callback, and sends
  its return value back, then closes the WebSocket.
  - **Why WebSocket over POST:** the WebSocket is the natural channel for
    the browser-to-daemon size report — it carries auth cookies and JSON
    natively. The same connection can later be kept open (not yet wired)
    to give the daemon a live "browser is still here" signal for the
    reconnect-timeout logic (`docs/BRIEF.md` §5.7). Today it closes after
    the reply, because the daemon's reconnect handling (session 2 of
    create-on-connect) doesn't exist yet.
  - **Auth reuse:** the route calls `pairing.is_authenticated()` — the same
    cookie-then-PIN check extracted from `make_handler()` in this session —
    rather than inventing a second scheme. Two copies of the same security
    check are how these things quietly drift apart.
  - **Opt-in only:** `capture/web.py`'s `start()` gains an optional
    `on_client_report` keyword argument (default `None`). The `/control`
    route is only registered when it's provided. Every existing caller
    (`first_light.py`, `daemon_cli.py`, all current tests) passes nothing
    and is completely unaffected — zero call-site churn, zero behavior
    change for anything that exists today.
  - **Schema validation:** width/height must be positive integers;
    devicePixelRatio must be positive. Malformed messages get
    `{"ok": false, "error": "..."}` and never reach the callback. A
    callback that raises also gets caught and sent back as an error —
    one bad client/bad callback must never crash the server.
  - **Deliberately NOT built yet:** `vnc_lite.html` (the vendored file)
    has no JS to open `/control`; `first_light.py`'s `run()` still creates
    the monitor eagerly; `daemon.py`'s state machine is still the M5 flat
    structure. Those are the next session's work, not this one's — per the
    agreed scope. This module is fully testable (and fully tested) in
    isolation with nothing in the current flow affected.
- **Rejected:** a plain HTTP POST endpoint (would require a page
  reload/redirect to reach `vnc_lite.html` after the size report); polling
  for a file or flag (unnecessary complexity for a realtime need).
- **Test-first:** 8 new tests across `tests/test_capture_control.py` and
  `tests/test_capture_control_errors.py` written before `control.py`
  existed, confirmed failing (`TypeError: start() got an unexpected keyword
  argument 'on_client_report'`), then implemented. All existing pairing/web
  tests pass unchanged — the `is_authenticated()` extraction is a pure
  refactor. `make check` green at 270 tests (was 262).
- **Source:** this session, scoped and schema agreed with the user before
  writing code. The WebSocket-vs-POST question was the one open design
  decision; the message schema was locked in from BRIEF §5.5's text
  ("screen dimensions and devicePixelRatio"). Not yet verified against a
  real tablet's WebSocket connection.

## D29 — Disconnect signal: keep `/control` open on opt-in, `on_disconnect()` takes no arguments

- **Date:** 2026-08-10 · **Status:** Settled, implemented, **not yet
  user-verified against a real tablet**
- **Decision:** `src/monlet/capture/control.py`'s `make_handler()` gains a
  second optional callback, `on_disconnect: Callable[[], None] | None =
  None`. When `None` (every existing caller), behaviour is byte-for-byte
  what D28 shipped: the socket closes right after the size-report reply.
  When provided, the socket is kept open after the reply — `async for` over
  the `WebSocketResponse` blocks until aiohttp reports a close/error, then
  `on_disconnect()` fires exactly once. `capture/web.py`'s `start()` grew a
  matching `on_disconnect=None` passthrough. `vnc_lite.html` was edited to
  match: it no longer calls `ws.close()` itself after parsing the reply,
  and the socket is stored in a module-scoped `controlSocket` variable
  instead of a function-local one so there's an explicit reference keeping
  it alive after `reportScreenSize()` returns.
  - **This is the signal only, not the state machine.** `first_light.py`
    still tears the monitor down unconditionally on `stop_event`, and
    nothing calls `on_disconnect` from the real `on`/`first-light` flow yet
    — no caller passes it. `docs/BRIEF.md` §5.7's actual behaviour (keep
    the monitor alive on disconnect, tear down only after
    `config.reconnect_timeout`, allow a fresh create-on-connect afterward)
    needs `first_light.py` rewritten into an actual connect/disconnect/
    reconnect loop. That is deliberately a separate, larger session — D28
    made the same call for the same reason (get a small, fully-tested piece
    in before touching the bigger control flow it feeds).
  - **Why `on_disconnect()` takes no arguments:** the only thing anything
    downstream needs to know right now is "the client is gone" — not
    whether the tab was closed cleanly or the connection just died. Adding
    a `clean: bool` parameter would mean handling aiohttp's close-code
    distinctions for a case nothing consumes yet; simpler to add later if
    something actually needs it than to guess the shape now.
  - **Why the client-side edit couldn't wait for a future session:**
    keeping the *server's* end of the socket open is not enough on its own
    — `vnc_lite.html` was closing its own end immediately after reading the
    reply (`ws.close()` right in `onmessage`), so `on_disconnect` would
    have fired right after every single connection, which carries no
    information. The fix is genuinely small (delete one `ws.close()` call,
    keep a reference so the object isn't a GC candidate) and has no
    dependency on the fullscreen/wake-lock JS work still queued for later
    in M6 — so it shipped alongside the server-side change rather than
    leaving a signal nothing exercises end-to-end.
  - **Old daemons / network errors still fall through cleanly:** the
    `onerror` path (WebSocket never connected at all — old daemon with no
    `/control` route, or a network blip) still closes and resolves exactly
    as before; only the success path changed.
- **Rejected:** a heartbeat message sent periodically over the open socket,
  to detect a silently-dead TCP connection (phone yanked out of Wi-Fi range
  mid-sleep) faster than TCP's own timeouts would. Deferred, not ruled out
  — `async for` in `control.py` already ignores any message that isn't a
  close/error, so a heartbeat can be added later without touching this
  session's code again. Not worth the added client-side timer and message
  schema before the state machine that would consume it exists.
- **Test-first:** 4 new tests in `tests/test_capture_control_disconnect.py`
  (split from `test_capture_control.py`/`test_capture_control_errors.py`,
  already at 165/147 lines with no room under the 200-line cap), written
  before the `on_disconnect` parameter existed, confirmed failing
  (`TypeError: start() got an unexpected keyword argument 'on_disconnect'`),
  then implemented. All 8 existing `test_capture_control*.py` tests pass
  unchanged — confirms the opt-in adds zero behavior change for every
  caller that doesn't ask for it. `make check` green at 274 tests (was 270).
- **Source:** this session, scoped with the user before writing code —
  three explicit design questions (heartbeat vs. keep-open, what happens
  after a reconnect timeout expires, and how big this session's slice
  should be) answered before any file was touched. The client-side JS
  question (does the fix require touching `vnc_lite.html` this session)
  came up mid-plan once the server-only approach was found to be
  insufficient on its own, and was resolved the same way. Not yet verified
  against a real tablet — the earliest that's meaningfully testable is once
  a future session wires `on_disconnect` into `first_light.py`'s actual
  control flow, since today nothing real calls it.

## D30 — Fire `on_ready` before the client-wait; send bridge port in `/control` reply

- **Date:** 2026-08-10 · **Status:** Settled, implemented, live-verified
  on real hardware
- **Decision:** `first_light.run()` now fires `on_ready(url, pin)` — and
  prints the URL, QR, and PIN — immediately after `web_module.start()`,
  before entering the `client_ready.wait()` block. The bridge port (always
  known up front from the `bridge_port` parameter) is passed through
  `web.start()` → `control.make_handler()` and appended to the `/control`
  size-report reply as `bridgePort`. `vnc_lite.html` reads it from the
  reply (option c from the plan-mode session) and prefers it over the URL
  query-param `port=` — the query param is a fallback for old daemons or
  unreachable `/control`.
  - **Why this existed — chicken-and-egg:** commit d47162c (D27/D28, "M6:
    create-on-connect") placed `on_ready(url, pin)` and the URL/QR/PIN
    prints inside the `try:` block that fires only after a client connects
    and the bridge starts. But the printed URL is how a client finds the
    server — nothing could ever connect, so `monlet on` always timed out
    and `monlet first-light` printed only the D7 warning. A pure code-
    review wouldn't catch this because the ordering looks right on the
    page; it only surfaces when you actually type `monlet on` and wait.
  - **Why bridge port in the reply:** option (a) — start websockify
    eagerly before client connect — is extra work and a process whose
    port isn't needed until the client reports its size. Option (b) —
    hardcode it in the URL query string — works but duplicates the value.
    Option (c) — the `/control` reply already exists as a channel, the
    client already reads it, and it keeps a single source of truth
    (`bridge_port` from daemon_cli.py).
  - **`cli_commands.cmd_status` display order fixed alongside this:**
    `ready` is now checked before `error`, since after a connect-timeout
    both can be set at once (ready fires at server start, error fires after
    the timeout — correct, not contradictory). `cmd_on`'s `_wait_until_ready`
    already checked `ready or error` and prints the URL on ready, so the
    only display problem was in `cmd_status`.
- **Rejected:** leaving the chicken-and-egg loop in place and "just
  printing the URL differently" — the daemon's `on_ready` callback is how
  the CLI/DaemonThread learn the URL over IPC, not stdout scraping.
- **Test-first:** two new tests written first, shown failing:
  `test_status_reports_the_url_and_pin_before_a_client_connects`
  (daemon reports ready before timeout) and
  `test_bridge_port_appears_in_the_reply_when_provided` (bridgePort in
  /control reply). Committed failing, then implemented. All 274 existing
  tests pass unchanged (count steady: two old daemon tests merged into
  one, two new tests added).
- **Live-verified 2026-08-10:** `monlet on` prints URL/QR/PIN and exits 0
  immediately; `monlet status` reports running with URL; `monlet
  first-light` prints URL/QR/PIN/D7/firewall-hint and waits for client.
- **Source:** live-testing session (2026-08-10). The bug was found by
  literally running `monlet on` on real hardware, not from code review.

## D31 — Wait on `stop_event` as well as `client_ready` during the client-wait

- **Date:** 2026-08-10 · **Status:** Settled, implemented, live-verified
  on real hardware
- **Decision:** `first_light.run()`'s two-condition client-wait at
  `client_ready` now also waits on `stop_event`, using `asyncio.wait(...
  FIRST_COMPLETED)` with cancellation of the loser. Three outcomes:
  1. `stop_event` first → return cleanly (nothing was created, `finally:`
     still runs teardown)
  2. `client_ready` first → normal create-on-connect path (unchanged
     from D27/D28)
  3. neither in `connect_timeout` → `raise TimeoutError` (unchanged)
  - **Root cause found and fixed:** commit d47162c (D27/D28) added the
    `await asyncio.wait_for(client_ready.wait(), timeout=...)` client-wait
    and the separate `await stop_event.wait()` post-create, but `stop_event`
    was never part of the PRE-create wait. When `off` arrived before any
    client, `daemon.serve()`'s `await stop_event.wait()` returned, entered
    the `finally:` block, and `await first_light_task` hung for the
    remaining `connect_timeout` (300s in the real daemon). The CLI printed
    "Stopped." because the IPC reply went out (stop_event was set), but
    the daemon process lived on — not a permanent hang, but a 300s one
    that was observed three times across two sessions.
  - **The exact shape matches D30's bug:** both trace to the same
    create-on-connect rewrite (d47162c) adding a blocking client-wait
    without revisiting what else needed to stay responsive during it.
  - **`cmd_off`'s "Stopped." print is still optimistic** (prints as soon
    as the daemon acknowledges, not after it actually exits). Recorded as
    a deferred item — with the 300s block gone, the gap is ~0.2s and
    almost never matters, but `daemon.py`'s docstring over-promises ("a
    promise the screen is really gone") until this is tightened.
  - **Correction to an earlier "fact" I reported:** I said yesterday that
    the daemon's socket file was removed while the process lived on and
    called that contradictory. That was wrong — `_remove_socket_file()`
    ran *after* `await first_light_task` in serve()'s finally block, so
    it had NOT run yet. What I was reading was a different daemon's stale
    state. The real story is the straightforward 300s block above.
- **Rejected:** a dedicated pre-connect "shutting down" flag on `_State`
  — the `stop_event` is already the shutdown signal and checking it in
  the wait is the simplest change with no new state.
- **Test-first:** `tests/test_first_light_shutdown.py` with 3 tests
  written first, shown failing (the timing test blocked for 5s), then
  all 3 passing after the fix. 3 pre-existing tests updated (they were
  pre-setting stop_event as a "don't hang" trick and expecting
  TimeoutError; with the fix, pre-set stop_event means "return cleanly").
  `make check` green at 277 tests (was 274, +3 new, 0 lost).
- **Live-verified 2026-08-10:** `monlet on` → `status` → bare `monlet`
  (toggle-off) → process is gone, `"monletd stopped"` logged 0.2s after
  start, display byte-identical to baseline. `monlet off` again prints
  "not running" as expected.
- **Source:** live-testing session (2026-08-10). The bug was found by
  literally running `monlet on` and `monlet off` on real hardware and
  noticing the daemon PID was still alive. Isolated reproduction in
  Python confirmed the mechanism; the fix was validated in isolation
  before touching the real daemon code.

## D32 — Wait for stream_ready before replying to /control (bridge race)

- **Date:** 2026-08-10 · **Status:** Settled, implemented, **user-verified
  against a real phone 2026-08-10**
- **Decision:** The `/control` handler (`capture/control.py`) now awaits
  a `stream_ready` asyncio.Event before sending the size-report reply.
  `first_light.py` creates the event at start, passes it through
  `web.start()` → `control.make_handler()`, and sets it immediately after
  `bridge_module.start()` returns. If `stream_ready` never fires (e.g.
  `backend.create()` hung), the handler replies with an error after
  `stream_ready_timeout` (15s default) rather than leaving the browser
  hanging.
  `stream_ready` defaults to `None` — every caller that does not pass it
  gets the old immediate-reply behaviour, zero change.
  - **Root cause:** commit d47162c (D27/D28) wired `/control` to reply
    immediately after `on_client_report()` returned — but in the real
    flow, `first_light.run()` was still inside `backend.create()` (which
    polls for the output to appear, up to 10s) and had not yet called
    `bridge_module.start()`. The browser, receiving the reply instantly,
    tried to connect RFB on port 6080 before websockify existed.
    Connection refused, shown as a noVNC error, fixed by a manual refresh.
  - **Why the test suite didn't catch this:** every test uses
    `FakeBridgeModule`, whose `start()` returns instantly — the race is
    invisible to the test suite by construction. This class of bug
    (timing between a real system process and a browser) can only be
    caught by real-hardware testing.
  - **Deliberately NOT a sleep/retry on the browser side:** retrying the
    RFB connection from JS masks the underlying issue and turns a
    well-understood wait into a polling loop that also masks OTHER
    misbehaviour. A single, controlled server-side await with a timeout
    is simpler and the root cause is one place.
- **Rejected:** a client-side retry loop on the RFB connection;
  moving `backend.create()`/`bridge_module.start()` into the `/control`
  handler itself (would tangle the display seam into `capture/`); polling
  with a fixed sleep (the bridge start takes variable time depending on
  `krfb-virtualmonitor`'s own polling).
- **Test-first:** 3 new tests in `tests/test_capture_control_ordering.py`
  written and committed failing (`TypeError: unexpected keyword argument
  'stream_ready'`), then implemented. All 280 existing tests pass.
- **Source:** live-testing session (2026-08-10). The user reported "the
  VNC only worked after I entered the page and refreshed it manually"
  — the exact symptom predicted by the race mechanism. The same pattern
  as D30/D31: the create-on-connect rewrite (d47162c) broke timing that
  only real hardware could expose.

## Note — orientation / rotation

- **User request (2026-08-10):** when the tablet rotates, the virtual
  monitor should resize to match — portrait phone → portrait monitor,
  rotate → landscape monitor.
- **Recorded as required, not yet planned.** `sizing.target_resolution()`
  currently preserves whatever aspect ratio the client reports at connect
  time (which is the *current* orientation). A rotation sends a new
  `screen.width`/`screen.height` via the already-open `/control`
  WebSocket — the pieces exist, but the resize-on-rotate state machine
  (and its interaction with the still-unbuilt reconnect state machine)
  need their own design session.
- **Design question deferred:** should rotation signals travel back over
  the `/control` WebSocket (it stays open after the size report when
  `on_disconnect` is set), or should the browser report each rotation as
  a    fresh `/control` message? The former is already wired (the socket
  stays open), but neither server nor client acts on anything after the
  first report.

## D33 — PIN entry form must round-trip every URL param it was given

- **Date:** 2026-08-10 · **Status:** Settled, implemented, **user-verified
  on a real phone**
- **Problem:** An HTML GET form (`<form method="get">`) replaces the
  entire query string — params not re-submitted as hidden fields are
  silently dropped. `vnc_lite.html` reads `scale` and `view_only` from
  the URL with a `false` default:

  ```js
  rfb.scaleViewport = readQueryVariable('scale', false);
  rfb.viewOnly      = readQueryVariable('view_only', false);
  ```

  Dropping `scale` renders the full framebuffer 1:1 inside a phone-sized
  div — the empty top-left corner of the desktop, i.e. a grey screen.
  Dropping `view_only` silently breaks the viewport-only guarantee
  (AGENTS.md).
- **First fix attempt was wrong.** The prior commit (3719454) embedded
  `vnc_password` as a hidden field, aiming at the password parameter.
  Verified with curl that the password was in the form, but the grey
  screen persisted — so password was never the cause. The commit was
  reverted.
- **Decision:** The PIN form round-trips every connection param from the
  request's own query string as hidden `<input>` fields, from a **fixed
  allowlist** (`port`, `password`, `view_only`, `scale`, `host`, `path`).
  HTML-escaped so a hostile query param cannot inject arbitrary form
  fields.
- **Discovery method, not guesswork.** The cause was identified by
  fetching the form with curl and reading what `vnc_lite.html` does with
  each parameter. Three earlier explanations (auth problem, bridge race
  re-manifestation, unfired `stream_ready`) were all wrong and were
  stated as facts — a procedural failure. The AGENTS.md "never say you
  know what you haven't measured" rule now applies with real force.

## D34 — Bare hand-typed URL has no params for the form to round-trip

- **Date:** 2026-08-10 · **Status:** Settled, implemented, **user-verified
  on a real phone**
- **Problem:** D33 only fixed the case where the incoming URL already had
  params (e.g. a scanned QR). Typing `192.168.X.X:7842/vnc_lite.html` by
  hand carries none — nothing to round-trip, so the form was still empty.
  Submitting only `?pin=<n>` meant `password` → `undefined` (noVNC calls
  `prompt()`, invisible on mobile), `scale` → `false` (grey screen),
  `view_only` → `false` (input not suppressed).
- **Decision:** `pairing.make_handler()` takes `vnc_password` and
  `bridge_port` — the **server** knows these; the user typing a bare
  address cannot be expected to. The form falls back to these plus
  `view_only=true`/`scale=true`. Request query params still win in
  `_hidden_fields()`, so a QR-scanned URL that happens to hit the PIN
  page (e.g. wrong PIN) keeps exactly what it arrived with.
- **Measured before claiming.** Curl against the running server: bare
  URL → form now has 5 hidden fields (before: 0). Submitting the form →
  real noVNC page (before: form served again for a bare URL, grey screen
  on the real page).

## D35 — `status` must stop reporting "ready" once serving has stopped

- **Date:** 2026-08-10 · **Status:** Settled, implemented, **live-verified**
- **Problem (measured on the real machine):** Daemon PID alive 4h04m.
  `monlet status` → exit 0, "monlet is running", plus a QR code. `ss
  -ltn` → nothing listening on 7842. From the daemon's own log: started
  13:53:34, no client connected, `connect_timeout` (300s default) fired,
  `first_light.run()` returned and tore the web server down — but
  `state.ready` was set once by `on_ready()` and never cleared.
- **Compounding factor:** `cmd_status` checks `ready` **before** `error`
  (D30's ordering), so the stored `"No client connected within 300s."`
  message was unreachable. The user was told everything was fine and
  handed a QR code pointing at a dead port.
- **Decision:** `_State.serving_stopped()` clears `ready`/`url`/`pin`.
  `error` is deliberately kept — whoever stopped us may have set it, and
  it is the only remaining explanation for why there is nothing to show.
  Called in a `finally` block in `run_first_light()` so no future branch
  can resurrect this bug by forgetting a single call site.
- `cmd_status`'s else branch (not ready, no error) no longer asserts
  "monlet is starting..." — the state is now genuinely ambiguous
  (starting up, or already stopped) since the ready flag clears on both
  paths.
- Also discovered while investigating: `config.load()` is a TODO that
  returns defaults unconditionally — a user-proposed `connect_timeout =
  5` in `~/.config/monlet/config.toml` was silently ignored. Plan for
   fixing this is in `docs/PLANS/config-load-toml.md`.

## D36 — Rotation resize: destroy+create, not set_mode()

- **Date:** 2026-08-10 · **Status:** Settled, implemented, **not yet
  user-verified against a real tablet**
- **Spike result:** `kscreen-doctor set_mode()` resizes the KDE output
  correctly, but krfb-virtualmonitor does NOT update its VNC framebuffer
  size on live resize, and does NOT report the new size even on a fresh
  VNC connection after set_mode().  The VNC framebuffer is locked at
  whatever `krfb-virtualmonitor --resolution WxH` was given at startup.
  Nothing short of killing the process and starting a new one with the
  new resolution will change it.
- **Decision:** Rotation goes through `backend.destroy()` +
  `backend.create(new_w, new_h)` — the same create-on-connect sequence,
  re-run on rotation.  `backend.set_mode()` exists and works, but it is
  not used for rotation (its callers remain `scripts/m4-verify.py` and
  unit tests only).
- **Flow:**
  1. Client detects rotation (debounced `resize` event, 300ms, only
     fires when `screen.width`/`screen.height` actually changed).
  2. Client sends a new size report over the already-open `/control`
     WebSocket (the same socket from the initial create-on-connect report).
  3. Server (`capture/control.py`) dispatches to `on_resize()`.
  4. Server (`first_light_helpers.make_resize_handler()`) compares new
     resolution to current; if unchanged, no-op.
  5. If changed: `bridge.stop()` → `backend.destroy()` →
     `backend.create(new_w, new_h)` → `bridge.start()` → reply
     `{"ok": true, "bridgePort": <port>}`.
  6. Client receives reply, calls `location.reload()` to pick up the
     new VNC framebuffer size with a fresh RFB connection.
- **Why a page reload and not a noVNC reconnect:** `rfb.resizeSession`
  depends on the VNC server supporting `SetDesktopSize` from clients,
  which krfb-virtualmonitor does not (confirmed by the spike — the
  framebuffer size never changes regardless of what kscreen-doctor does).
  Creating a new `RFB(...)` object on the same page without reloading
  is possible but adds JS complexity for zero functional difference —
  the VNC re-handshake carries the same cost either way.
- **Mutability for cross-callback state:** `bridge_handle` and
  `current_size` are mutable containers (list and dict) so both
  `run()` and the resize handler (called from the aiohttp server)
  share the same objects.  Python closures cannot rebind variables in
  the enclosing scope, so a one-element list is the simplest pattern.
- **Tests:** 12 new tests — 7 in `test_capture_control_resize.py`
  (server-side /control message dispatch) + 5 in
  `test_first_light_helpers_resize.py` (destroy+create orchestration).
  All use the same real-backend + fake-runner pattern as the rest of
  the suite.
- **Rejected:** wiring `on_disconnect` beyond the no-op lambda — the
  reconnect state machine is deliberately a separate, larger session
  (D29).  `on_disconnect` is passed only to keep the /control socket
  open for resize messages.
- **What the ROADMAP's "orientation / rotation" note (2026-08-10) now
  resolves:** the design question of whether rotation signals travel
  back over the /control WebSocket or as a fresh connection — answered
  as the former, since the socket already stays open.  The question of
  interaction with the reconnect state machine — answered as "they
  share an open socket but rotation works even without the reconnect
  machine being built, because a page reload is a fresh connect
  regardless."

## D37 — Rotation root cause was screen.* not swapping on iOS, not the D36 design

- **Date:** 2026-08-10 · **Status:** Settled, implemented, **user-verified
  on a real iPhone** ("Verified and everithing is working perfectly")
- **The D36 destroy+create design was correct.** The bug that prevented
  rotation from working on the first attempt was one layer up: client-side
  detection never fired at all, so the server-side destroy+create machinery
  (D36) was never reached.
- **Root cause:** the original detection compared `screen.width`/
  `screen.height` before and after a `resize` event. This works on Android,
  where `screen.*` swaps with orientation. **iOS Safari keeps `screen.*`
  constant across rotation** — it always reports the device's physical
  portrait dimensions, regardless of current orientation. The guard
  therefore always evaluated "unchanged" and silently returned, and no
  resize report was ever sent.
- **Confirmed by process forensics, not guesswork:** `state.json` still
  showed the original `888x1920` size; exactly one `krfb-virtualmonitor`
  process (never restarted, meaning destroy+create never ran); the
  `/control` WebSocket stayed open ~4 minutes with zero further traffic
  after the initial size report.
- **Fix:** detection switched from raw dimension comparison to orientation
  flip — `window.innerWidth >= window.innerHeight ? 'landscape' :
  'portrait'`. `innerWidth`/`innerHeight` (the visible viewport) DO change
  correctly on rotation on both iOS and Android, unlike `screen.*` on iOS.
  A ~10% size-change tolerance was added alongside the orientation check so
  Safari's URL bar showing/hiding (which shrinks `innerHeight` without
  changing orientation) doesn't trigger a rebuild. The original
  false-positive concern the `screen.*` comparison was meant to solve — an
  on-screen keyboard opening — is still filtered, because a keyboard does
  not flip orientation either.
- **Second bug found by the same investigation:** the *initial*
  create-on-connect report (`reportScreenSize()` in `vnc_lite.html`) also
  used `screen.*`. On iOS this meant connecting while already in landscape
  produced a portrait monitor from the very first frame — a bug distinct
  from rotation, previously unnoticed because manual testing had only ever
  connected in portrait. Fixed by switching the initial report to
  `innerWidth`/`innerHeight` as well.
- **Third bug found:** `first_light_helpers.make_resize_handler()`'s
  handler read `current_size["width"]` with bracket access. `current_size`
  starts as `{}` and is only populated after the first `create()`; a
  resize arriving before that (a real race — the /control route is live
  the moment the web server starts) raised `KeyError`, silently swallowed
  by `control.py`'s exception handler into an unhelpful `{"ok": false,
  "error": "'width'"}`. Fixed with `.get()` plus an explicit guard that
  replies `{"ok": false, "error": "monitor not yet created"}` instead.
- **Fourth bug, a regression I introduced while fixing this and shipped
  once already:** an edit meant to modify the existing
  `web_module.start()` call in `first_light.py` instead inserted a
  *second* call. The first bound the real config port (7842) successfully;
  the second crashed with `OSError 98 (address already in use)` before the
  `try/finally` block, so the first server's port was never released and
  the daemon hung mid-startup. **Invisible to the entire test suite**
  because every test passes `web_port=0` (OS picks a free ephemeral port
  per call), so duplicate calls never collided in tests — only the fixed
  real port. Root-caused via `ps`/`ss` process forensics after the user
  reported `monlet on` hanging in production. Fixed; added
  `test_web_server_is_started_exactly_once`, which counts `start()` calls
  directly via monkeypatch rather than relying on port collisions, so this
  exact shape of regression cannot recur silently.
- **Logging added, previously absent entirely.** Neither `control.py` nor
  `first_light_helpers.py` logged anything on the resize path, which is
  why diagnosing the above took `ps`/`ss`/`state.json` forensics instead
  of `tail -f monlet.log`. Added `logging.info`/`.warning` at every
  decision point (report received, no-op vs rebuild, race guard, bridge
  restart, exceptions) via the daemon's existing `basicConfig` — lands in
  `~/.local/state/monlet/monlet.log`.
- **Diagnostic tooling kept, not removed, gated behind `?debug=true`:** a
  live on-screen readout (`screen.*`, `innerWidth/innerHeight`, `dpr`,
  both `screen.orientation.type` and the computed `innerWidth`-based
  orientation) plus `{"diag": true, ...}` messages sent to `/control` on
  every `resize`/`orientationchange` and logged server-side. `diag`
  messages are never dispatched to `on_resize` regardless of what fields
  they carry (tested explicitly, including a diag message shaped like a
  real resize report). Off by default; normal use sees and sends none of
  it. Kept per explicit user request as a debug feature for the next
  platform-specific viewport quirk, rather than deleted after this
  session the way a throwaway diagnostic normally would be.
- **Tests:** 4 new — `test_capture_control_diag.py` (3: diag logged +
  acked without triggering `on_resize`; diag with resize-shaped fields
  still doesn't resize; diag then a real resize still works) and
  `test_first_light_helpers_resize.py`
  `test_race_resize_before_initial_create_returns_error_not_crash` (1).
  Plus the exactly-once regression test above. `make check`: 310 → 314.
- **What this changes about D36:** nothing in the server-side design.
  D36's destroy+create decision, the mutable `bridge_handle`/
  `current_size` containers, and the page-reload-over-noVNC-reconnect
  choice all held up unmodified once the client actually reached them.

## D38 — Bug #2 fix: restore window placement around rotation's destroy+create

- **Date:** 2026-08-11 · **Status:** Settled, implemented, **fixed
  (QUuid erratum below) and user-verified live on a real rotation.**
- **Bug:** on rotation, `make_resize_handler()`
  (`src/monlet/first_light_helpers.py:159-169`) calls
  `backend.destroy()` then `backend.create()`. KWin reassigns any window
  on the destroyed output to the primary; `create()` registers a new
  output with a new UUID; nothing restores placement, so the user has to
  drag windows back by hand (ROADMAP Known bug #2).
- **D36 stays unmodified.** `krfb-virtualmonitor`'s VNC framebuffer is
  still locked at its startup `--resolution`, so `set_mode()` is still
  not viable for rotation (re-confirmed by re-reading D36). The fix lives
  *around* the destroy+create pair, not by replacing it.
- **Spike result, two read-only KWin scripts loaded via D-Bus
  `org.kde.KWin /Scripting` then unloaded (no window moved, no monitor
  mutated, only `console.info` read back from `journalctl --user`):**
  - `workspace.sendClientToScreen` exists and is a native function
    (`typeof === "function"`, `.toString() === "function() { [native
    code] }"`). The exact arg signature was not exercised by the spike
    (that would have moved a real window, beyond the agreed read-only
    scope); the conventional call shape
    `workspace.sendClientToScreen(window, target_output)` is what the
    implementation will use, and the fix's first live run against a
    real virtual monitor is the verification step for that assumption.
  - `workspace.screenOrder` is an array of output objects, each with
    `.name`. `window.output` is the same kind of object with `.name`.
    Both `.name` properties match kscreen-doctor's output name (e.g.
    `"HDMI-A-1"` here; `"Virtual-monlet"` for a monlet monitor). So
    `backend.get_output_name()` is the join key across the Python and
    KWin-script sides.
  - `window.internalId` **is a stable identifier surviving the
    destroy+create gap, but is NOT a JS string — see the QUuid erratum
    below, found live 2026-08-11.** The spike's `JSON.stringify()`
    output looked like `"{f33396bc-f303-4c9a-ae21-e994c4c893d9}"`, which
    is why this decision originally (wrongly) called it "a stable UUID
    string". It is the record-and-re-find key for capture/restore either
    way — the erratum only changes how it must be compared.
  - `window.moveableAcrossScreens === true` filters out plasmashell
    panels and desktop (`false` for those, `true` for normal app
    windows). `window.normalWindow === true` is also available as a
    secondary filter; we use both, since either could plausibly change
    semantics in a future KWin. Plasmashell and desktop windows must
    never be moved by monlet — only windows the user explicitly dragged
    onto the virtual monitor.
- **Decision — one-shot KWin scripts, two per rotation:**
  1. `capture_placement(runner, output_name)` writes a temp `.js`, runs
     it via `loadScript` + `Script.run()` + `unloadScript`. The script
     filters `workspace.windowList()` for
     `w.moveableAcrossScreens && w.normalWindow && w.output &&
     w.output.name === output_name`, logs each `internalId` tagged
     `monlet-spike:`-style, returns the list parsed from
     `journalctl --user --since "<timestamp>"`. Synchronous: KWin
     executes the script's body before `run()` returns.
  2. After `backend.create()` finishes and `kde_outputs` confirms the
     new output is registered, `restore_placement(runner, output_name,
     internal_ids)` writes a second `.js`, runs it, unloads. The script
     finds the target output in `workspace.screenOrder` by
     `.name === output_name`, iterates `workspace.windowList()` filtering
     by `internalId` membership, and calls
     `workspace.sendClientToScreen(w, target_output)` for each. Errors
     per-window logged-and-continued so one rotten window can't abort
     the rest.
- **Why one-shot scripts, not a long-lived one:** a persistent script
  would be a piece of monlet living inside KWin's own process, with new
  failure modes (KWin crashes, the script lingers, `--recover` has to
  know to unload it, etc.). One-shot scripts only exist while a rotation
  is in progress; nothing persists after monlet exits, and `--recover`
  doesn't need a new cleanup path. The cost is two D-Bus round-trips per
  rotation, which is negligible against the ~1s poll for the new output
  to appear. The working agreement ("boring, obvious code") rules out a
  persistent listener here.
- **Why the failure mode is `warn and continue`, not `abort`:** a
  rotation that works but leaves windows on the primary monitor is
  annoying (the current bug); a rotation that fails entirely because the
  restore step threw would be *worse*. `restore_placement` failures log
  via `logging.warning` and let the resize succeed. Same for
  `capture_placement`: if it can't read KWin for any reason, the
  rotation proceeds without restore (`internal_ids == []`).
- **Module place and leak-test boundary:** the new file lives at
  `src/monlet/display/kde_windows.py` (named after the existing
  `kde_outputs.py` convention, NOT `kwin_windows.py` — `kwin` is in
  `KDE_STRINGS` so importing `kwin_windows` from outside `display/`
  would trip `tests/test_leak.py` even though the file itself lives in
  the exempt seam). `qdbus6` and `kwin` strings stay inside `display/`
  where the leak test exempts them. All real external commands
  (`qdbus6 ...`, `journalctl`, `mktemp`/temp-file writes) go through
  `runner.py` per project rule; `FakeRunner` substitutes in tests.
- **What the spike DID NOT verify, and how the implementation handles
  that honestly:**
  - The exact arg signature of `workspace.sendClientToScreen`. The fix
    uses the conventional `(window, output)` shape; if the live test
    shows it expects `(window, screenIndex)` or
    `(window, outputName)`, the fix is a one-line change at the call
    site. We do NOT design around the unverified signature beyond that.
  - Whether `sendClientToScreen` is a no-op when the window is already
    on the target output. The implementation only calls it for windows
    whose `output.name !== output_name` (detected via re-read in the
    restore script), so a no-op-behavior dependency never arises.
- **Tests, actual (adjusted from the plan quoted below during
  implementation — see erratum for why file names changed):**
  `tests/test_kde_windows.py` (orchestration, against `FakeRunner`) +
  `tests/test_kde_script_templates.py` (pure `build_*_script` text
  assertions, split out purely for the 250-line cap):
  1. `capture_placement` issues exactly
     `["qdbus6", "org.kde.KWin", "/Scripting", "...loadScript", <path>]`,
     `["qdbus6", ..., "...Script.run"]`, `"...unloadScript"`, plus reads
     the journal back. Returns a list parsed from the journal's tagged
     lines.
  2. `restore_placement` issues the same loadScript/run/unload trio.
  3. `make_resize_handler`'s resize path *calls* capture before
     `backend.destroy()` and *calls* restore after `backend.create()`
     returns — tested via a fake `kde_windows` module injected into
     `first_light_helpers` (same monkeypatch shape
     `test_first_light_run.py::test_web_server_is_started_exactly_once`
     already uses).
  4. If `capture_placement`/`restore_placement` raise or the external
     commands fail, the resize still proceeds (warn-and-continue).
  5. (Added in the erratum fix) both `build_*_script` outputs contain
     `String(w.internalId)` — script-text-only assertions, explicitly
     documented as unable to catch the underlying Qt type bug (see
     erratum).
- **Verification step (yours, not mine):** after the implementation
  is in, start `monlet on`, drag a window onto the virtual monitor,
  rotate the tablet. Before the fix the window snaps back to the
  primary; after the fix it should stay on the virtual monitor through
  the rotation. Bug #2 stays `[~]` until you see that.
- **Source:** two read-only spikes against the live KWin 6.7.3 session
  (this session, 2026-08-11), plus RESEARCH.md's existing KWin
  teardown note (`KWin tears the virtual output down on its own within
  ~1 second` — the window-reassign side of that same mechanism is what
  causes bug #2 in the first place).

### Erratum (2026-08-11, same day): the QUuid gotcha — first live test moved nothing

The first implementation of this decision shipped, `make check` passed
at 326 tests, and the user's first live rotation test **still failed** —
windows still snapped back to the primary, exactly as before the fix.
This is a wrong-fact-on-disk correction per the working agreement: the
decision above originally called `internalId` "a stable UUID string".
It is not a string. Recorded here rather than silently rewritten above,
so the next session can see both what was believed and what broke.

- **Diagnosis, from real logs, not guesswork:**
  `journalctl --user` showed two successful `monlet-cap-*` captures,
  each correctly finding the one window on the virtual output
  (`{b653370e-078c-43a4-9052-19905f0b7aea}`). `~/.local/state/monlet/
  monlet.log` showed `resize complete` for both rotations. But there
  were **zero** `monlet-restore:` lines anywhere, and zero warnings —
  `restore_placement` ran to completion and did nothing, silently.
- **Root cause:** `KWin::EffectWindow::internalId()` returns a
  **`QUuid`** (confirmed via `libkwin.so.6` symbols —
  `_ZNK4KWin14EffectWindow10internalIdEv`, `QUuid` registered as a
  Qt metatype), not a JS string. KWin's script engine exposes it as a
  QUuid wrapper object. So:
  - `JSON.stringify({internalId: w.internalId})` — Qt coerces the
    QUuid to its canonical string form during serialization. Capture's
    journal output therefore looked completely correct.
  - `IDS.indexOf(w.internalId)` — compares the live QUuid object
    against the JS strings captured earlier via `===`. A QUuid is
    never `===` to a string, so `indexOf` always returned `-1` and
    every window was silently skipped. No exception, no log line —
    the per-window `try/catch` never fired because nothing failed;
    the comparison just never matched.
  - **Why the spike didn't catch this:** the read-only spike only
    logged `window.internalId` through `JSON.stringify`, which hid the
    type — the same coercion that made capture's output look right
    masked the type mismatch that broke restore. A spike that only
    reads and logs cannot distinguish "is a string" from "coerces to a
    string when logged".
- **Why the test suite didn't catch this either — a real gap, not a
  process failure:** every test against this code uses `FakeRunner`,
  which replays canned Python strings for whatever `runner.run()`
  would have returned. It never executes JS, so it cannot represent
  "a value that is a QUuid inside KWin's engine but prints like a
  string." This is a structural limit of the fake, not a missed test
  case — no unit test written against `FakeRunner` could have caught
  it. Stated here so a future session does not assume more test
  coverage exists in this area than actually does.
- **Fix:** `String(w.internalId)` on **both** sides — the capture
  script now records `String(w.internalId)` explicitly instead of
  relying on `JSON.stringify`'s implicit coercion, and the restore
  script compares `IDS.indexOf(String(w.internalId))`. Both sides are
  now string-vs-string by construction rather than by accident.
- **Also added, because a second silent failure must not be possible
  again:** both KWin scripts now log a summary line every run
  (`captured=N/skipped=N` for capture; `matched=N moved=N already=N
  errors=N` for restore), and `kde_windows.py` now logs
  `logging.info` at the start of both `capture_placement` and
  `restore_placement` (previously only failures were logged, which is
  exactly why `monlet.log` had nothing to say when restore quietly
  did nothing).
- **File split, corrected from the original plan:** the tests-first
  plan above named a single `tests/test_kwin_windows.py`. The actual
  module is `kde_windows.py` (not `kwin_windows.py` — importing a name
  containing `kwin` from outside `display/` trips `tests/test_leak.py`,
  since `kwin` is in `KDE_STRINGS`). The script templates and their
  pure-function tests were further split into
  `kde_script_templates.py` / `tests/test_kde_script_templates.py`
  purely to stay under the 250-line cap once summary logging was
  added — same file-cap reasoning as `kde_windows.py`'s original split.
- **User re-verified live, 2026-08-11, same day.** `journalctl --user`
  showed two rotations:
  `monlet-restore: summary matched=1 moved=1 already=0 errors=0`
  followed by
  `monlet-restore: summary matched=1 moved=0 already=1 errors=0`.
  This confirms three things at once: the QUuid fix works (the window
  was matched and moved), the no-op guard works (the second rotation
  correctly skipped a window already on the target output, rather than
  calling `sendClientToScreen` redundantly), and — the one thing this
  whole decision carried as an open assumption from the very first
  spike — **`workspace.sendClientToScreen(window, target_output)` is
  now PROVEN to be the correct call shape**, not merely conventional.
  `moved=1, errors=0` is direct evidence the call succeeded: had the
  signature been wrong, the per-window `try/catch` would have logged
  `monlet-restore: per-window error: ...` instead. Bug #2 is `[x]` in
  ROADMAP.md, user-verified, not just implemented.
