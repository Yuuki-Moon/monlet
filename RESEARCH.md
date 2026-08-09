# RESEARCH.md — Pre-flight findings

Date: 2026-08-04
App name chosen: monlet

---

## Test Run blocks

Duplicate the block below for **every distro / VM combination you test**.
Give each one a descriptive header (e.g. "Test Run: Arch Linux (bare metal)",
"Test Run: Fedora KDE 40 (VM)"). Use `true`/`false` for the Virtual Machine
field — no checkboxes needed.

### Example — Test Run: <distro name / version>

- Virtual Machine: true/false
- Session type (wayland/x11):
- Plasma version:
- Distro / package manager:
- GPU / driver:
- `systemd-detect-virt` output:
- LAN IP:
- Firewall:
- Terminal emulators available:
- `systemd --user` works: yes / no
- Package names for missing pieces:
- **Block C — krfb-virtualmonitor**
  - Starts without error: yes / no —
  - Output name it actually creates:
  - Visible in System Settings: yes / no
  - kscreen-doctor can resize it: yes / no —
  - kscreen-doctor can reposition it: yes / no —
  - Windows can be dragged onto it: yes / no
  - Cleans itself up on exit: yes / no — leftovers:
  - KDE remembers manual position across restart: yes / no
  - Configurable in System Settings like a normal monitor: yes / partly / no
  - Works on X11: yes / no / not tested
- **Block D — Browser path**
  - Normal VNC client works: yes / no
  - noVNC in desktop browser works: yes / no
  - noVNC path on this system:
  - Phone connects: yes / no — firewall change needed:
  - Text scrolling:
  - Window dragging:
  - Video playback:
  - Rough fps (above or below 15? above or below 30?):
  - Rough latency:
  - Mouse cursor visible in the stream: yes / no
  - Still updates when primary display is on another workspace: yes / no
  - Reconnect after closing the tab: works / stuck
  - **VERDICT: Path A / Path B**
- Anything that behaved differently from other test runs:

---
### Test Run: cachyos-desktop (auto-generated 2026-08-04 14:07:59 -03)

- Virtual Machine: false
- Session type (wayland/x11): x11
- Plasma version: plasmashell 6.7.3 / kwin 6.7.3
- Distro / package manager:
```
NAME="CachyOS Linux"
PRETTY_NAME="CachyOS"
ID=cachyos
```
  detected: pacman
- GPU / driver:
```
03:00.0 VGA compatible controller: Advanced Micro Devices, Inc. [AMD/ATI] Navi 23 [Radeon RX 6600/6600 XT/6600M] (rev c7)
        Subsystem: Advanced Micro Devices, Inc. [AMD/ATI] Device 0e36
        Kernel driver in use: amdgpu
        Kernel modules: amdgpu
--
10:00.0 VGA compatible controller: Advanced Micro Devices, Inc. [AMD/ATI] Raphael (rev c6)
        Subsystem: ASRock Incorporation Device 364e
        Kernel driver in use: amdgpu
        Kernel modules: amdgpu
OpenGL renderer string: AMD Radeon RX 6600 (radeonsi, navi23, ACO, DRM 3.64, 7.1.6-1-cachyos)
OpenGL version string: 4.6 (Compatibility Profile) Mesa 26.1.6-arch3.1
```
- `systemd-detect-virt` output: none
- VGA device (lspci): 03:00.0 VGA compatible controller: Advanced Micro Devices, Inc. [AMD/ATI] Navi 23 [Radeon RX 6600/6600 XT/6600M] (rev c7)
10:00.0 VGA compatible controller: Advanced Micro Devices, Inc. [AMD/ATI] Raphael (rev c6)
- Hardware video encoding available (vainfo): vainfo not found — cannot determine
- LAN IP:
```
192.168.X.X
```
- Firewall: ufw service: active / enabled (rule details need root — run: sudo ufw status)
- Terminal emulators available: konsole,alacritty
- `systemd --user` works: running
- Display config backup (Block B.1): saved to ~/display-backup/ (before.txt, before.json, kscreen-config-backup/)
- Package names for missing pieces: see "Missing, and their package names" below
- **Block C — krfb-virtualmonitor** (manual — see research-checklist.md §Block C)
  - Starts without error: **NO** — fails immediately with exit code 1
  - Error (found in `journalctl --user`, not stdout/stderr — it prints nothing to the terminal at all): `Virtual Monitors are only supported on Wayland`
  - Output name it actually creates: n/a — never creates one on X11
  - Visible in System Settings: n/a
  - kscreen-doctor can resize it: n/a
  - kscreen-doctor can reposition it: n/a
  - Windows can be dragged onto it: n/a
  - Cleans itself up on exit: n/a — nothing was ever created, display untouched
  - KDE remembers manual position across restart: not tested (blocked by the above)
  - Configurable in System Settings like a normal monitor: n/a
  - Works on X11: **no — hard-refuses at startup, not a bug, a deliberate check in the binary**
- **Block D — Browser path** (manual — see research-checklist.md §Block D)
  - Not tested on X11 — blocked by Block C failing. See the Wayland Test Run below for the full Block D results.
- Anything that behaved differently from other test runs: **This whole test run is why a second "Test Run: cachyos-desktop-wayland" block exists below.** `krfb-virtualmonitor` will not run at all under X11 — confirmed by direct error message, not inferred. This settles `OPEN-QUESTIONS.md`'s "Wayland or X11 as the build target?" decisively: **Wayland only.** The brief's §2 table said "Wayland preferred; I will log into X11 if the X11 path is genuinely simpler" — there is no X11 path for this tool at all, so that clause is moot for `krfb-virtualmonitor`-based Path A. (X11 could theoretically still come back later for a completely different capture mechanism per BRIEF §3.5's `xrandr`+`x11vnc` approach, but that's out of scope unless revisited.)

---

### Test Run: cachyos-desktop-wayland (manual, 2026-08-04, same machine as above, Plasma (Wayland) session)

- Virtual Machine: false
- Session type (wayland/x11): **wayland** (confirmed via `$XDG_SESSION_TYPE`, `$WAYLAND_DISPLAY=wayland-0`, and `loginctl … -p Type` all agreeing)
- Plasma version: same as above (plasmashell 6.7.3 / kwin 6.7.3), same machine, just switched session type at SDDM
- Distro / package manager: same as above (CachyOS / pacman)
- GPU / driver: same as above (AMD Radeon RX 6600, amdgpu)
- `systemd-detect-virt` output: none (bare metal, same as above)
- LAN IP: 192.168.X.X
- Firewall: `ufw` active. Port 6080/tcp was **already open** (pre-existing rule labeled "iPad Screen noVNC" — from earlier unrelated experimentation). Port 5905 was **not** opened and didn't need to be, since the phone only ever talks to 6080 (websockify); the 6080→5905 hop is `localhost`-only and never crosses the firewall.
- Terminal emulators available: konsole, alacritty (same as X11 run)
- `systemd --user` works: yes
- Display config backup: `~/display-backup/before-wayland.{txt,json}` — single real output `HDMI-A-1`, 1920x1080@60, geometry `0,0 1920x1080`. **Note the real monitor's name changed from `HDMI-A-0` (under X11) to `HDMI-A-1` (under Wayland)** — output naming is not stable across session types on this machine, worth remembering if any config ever hardcodes an output name.
- Package: `krfb` package installed via `sudo pacman -S krfb` (after `sudo pacman -Fy` to sync the file DB, which was stale). Confirms brief's claim: `krfb-virtualmonitor` comes from the `krfb` package on Arch/CachyOS.
- **Block C — krfb-virtualmonitor**
  - Starts without error: **yes** — no error, process stays running (unlike X11, no immediate exit)
  - Output name it actually creates: **`Virtual-testscreen`** — NOT `testscreen` as passed to `--name`. Confirms the brief's warning that the requested name and the real output name differ.
  - Output registration speed: appeared in `kscreen-doctor -o` within **~1 second** of launch — faster than the brief's "expect a couple of seconds" warning, but polling (not blind-sleeping) is still the right approach since this could vary.
  - Default position: **automatically placed at `1920,0`** — i.e., immediately to the right of the primary monitor, matching BRIEF §5.5's desired default, with zero position-management code needed for the common case.
  - Visible in System Settings: **yes**, and fully configurable (user confirmed by eye — not greyed out, looked like a normal monitor entry)
  - kscreen-doctor can resize it: **yes** — tested both syntaxes from BRIEF §3.6:
    - `kscreen-doctor output.Virtual-testscreen.addCustomMode.1280.720.60000.full` → registers the mode, exit 0
    - `kscreen-doctor output.Virtual-testscreen.mode.1280x720@60` → switches to it, exit 0
    - Confirmed both are required — `addCustomMode` alone did not switch the active mode, exactly as documented.
  - kscreen-doctor can reposition it: **yes** — `kscreen-doctor output.Virtual-testscreen.position.0,1080` worked (moved below primary), exit 0. Note: **negative coordinates are rejected** — `position.-1920,500` failed with `applying config failed! Position of enabled output Virtual-testscreen is negative`. Positioning to the *left* of the origin isn't possible this way; would need to reposition the primary monitor's origin instead if a "virtual monitor to the left" layout is ever wanted.
  - Windows can be dragged onto it: **yes** — user confirmed mouse cursor travels seamlessly off the right edge onto the virtual screen's space, and window dragging onto it works, at the OS/compositor level.
  - Cleans itself up on exit: **yes — and thoroughly.** Tested three kill methods:
    1. `SIGINT` (Ctrl+C equivalent) sent via `kill -INT` to a backgrounded/nohup'd process: **had no effect** — process didn't die. Checked `/proc/<pid>/status`: `SigIgn` bitmap confirmed SIGINT is explicitly ignored by this process (likely because it wasn't attached to a real controlling terminal in this test setup — a real terminal's Ctrl+C might behave differently via the terminal driver, this wasn't fully isolated).
    2. `SIGTERM` (`kill -TERM`): **worked** — process died, and the virtual output disappeared from `kscreen-doctor -o` within ~2s, no leftovers.
    3. `SIGKILL` (`kill -KILL`, simulating a genuine unclean crash, no cleanup code in the target ever runs): **also worked** — virtual output vanished on its own, confirmed clean within 1 second, no leftover process, no leftover display config. **This is better than the brief anticipated** — cleanup does not depend on `krfb-virtualmonitor`'s own shutdown code running at all; KWin itself appears to tear down the virtual output as soon as the owning process's connection drops, regardless of how it died.
    - **Practical implication for M3/M4:** the daemon should signal `krfb-virtualmonitor` with **SIGTERM, not SIGINT**, for a normal stop. `--recover`'s job is easier than the brief assumed — it looks like just killing the process (any kill signal) is enough; a lingering virtual output past that point would be the unusual case, not the default.
  - KDE remembers manual position across restart: **YES — confirmed.** Sequence: launched with `--name testscreen`, manually repositioned to an unusual spot (`500,1080` — chosen since negative positions are rejected), killed with SIGTERM (output disappeared as above), relaunched with the **exact same** `--name testscreen`. On relaunch, `kscreen-doctor -o` showed it back at `500,1080` — KDE restored the manually-set position with no application code involved. Confirmed the position is tied to the output's UUID (same UUID, `f8cce4ab-...`, reappeared across the restart), not just the `--name` string.
    - **Practical implication for BRIEF §5.5:** per the brief's own instruction, since KDE remembers, the app should set a position only on **first creation** and leave it alone afterward — the "store and reapply my position" fallback code path is not needed for the common case.
  - Configurable in System Settings like a normal monitor: **yes** (per above)
  - Works on X11: **no — see the X11 Test Run above.** Confirmed a hard, deliberate refusal, not a bug.
- **Block D — Browser path**
  - Normal VNC client works: not separately tested with `vncviewer` this run (confirmed available at `/usr/bin/vncviewer`) — went straight to the websockify/noVNC bridge and it worked, so this was effectively covered downstream.
  - noVNC in desktop browser works: **yes** (verified `curl` got HTTP 200 on `vnc.html` locally; full end-to-end verified from the phone, see below)
  - noVNC path on this system: **`/usr/share/webapps/novnc`** (installed via the `novnc` package, version 1.6.0-1) — note this is **not** `/usr/share/novnc` as research-checklist.md's example command assumed; the real path has a `webapps/` prefix on this distro. `vnc.html` is at `/usr/share/webapps/novnc/vnc.html`.
  - Phone connects: **yes** — `http://192.168.X.X:6080/vnc.html`, password `CHANGEME` (an 8-char placeholder; the real test password is not recorded here), connected and displayed the virtual desktop. Firewall change needed: **none** — port 6080/tcp was already open from earlier unrelated tinkering (see Firewall note above). A clean-slate user would need to open 6080/tcp.
  - Text scrolling: **"has a low framerate but feels fine"** — user's own words. Usable for the primary use case (reading code).
  - Window dragging: **"more like 15ish fps, its choppy but usable"** — user's own words. Right at the brief's stated floor (15fps acceptable), not comfortably above it.
  - Video playback: **"stuttery / unwatchable"** — fails the brief's own "nice-to-have, not a blocker" bar for video. Confirms video is genuinely out of reach on Path A as currently configured (default krfb-virtualmonitor settings, no tuning attempted).
  - Rough fps: **at or below 15fps** based on the dragging test — at the boundary, not comfortably in the "15-30 acceptable" band.
  - Rough latency: **not measured numerically this run** (no stopwatch-photo test performed) — worth doing if Path A vs Path B stays a close call.
  - Mouse cursor visible in the stream: **NO in noVNC as configured out of the box** — but **root-caused and a fix has been verified**, see the dedicated "Cursor — root cause and verified fix" section below. Do not treat this as unsolved; it is understood and confirmed fixable.
  - Still updates when primary display is on another workspace: **not conclusively tested.** Attempted via a D-Bus-driven virtual-desktop switch (`org.kde.KWin.VirtualDesktopManager`), but KWin's virtual desktops are session-wide (shared across all outputs), so switching desktops hid the test video's window entirely rather than isolating "does the virtual output still render." Test setup was flawed, not the compositor — needs a retry with the video window explicitly pinned "on all desktops" first. **This is still an open unknown and should be treated as unverified**, not as a pass. The 1-fps trap described in BRIEF §5.9 has NOT been ruled out.
  - Reconnect after closing the tab: **works** — closed the tab, waited ~10s, reopened the URL, reconnected fine. This addresses the top complaint against Deskreen per BRIEF §5.9 — at least the basic case behaves.
  - **VERDICT: borderline — right at the Path A/B boundary, not a clean Path A win.** Scrolling and dragging are usable (~15fps, "choppy but usable"), which technically clears the brief's 15fps floor, but video is unwatchable and framerate is not comfortably above the floor the way a confident Path A verdict would look. Per BRIEF §5.7a's own decision table ("If it delivers 8, Path B is justified... if 20fps, ship Path A"), this result sits in the ambiguous middle rather than cleanly satisfying either threshold. **Recommend treating this as "Path A works for the primary use case (reading code) but video is explicitly out of scope on Path A," rather than either a clean Path A or an automatic trigger for Path B's extra complexity** — but this is a judgment call, not a fact, and is flagged for discussion rather than decided unilaterally here.
- Anything that behaved differently from other test runs: the X11 run above never got past Block C at all; this is the first run with real Block C/D data.

---

## Block F — Recovery rehearsal (cachyos-desktop-wayland, 2026-08-04)

- Recovery from SSH worked: **not literally re-tested this session** — SSH-from-phone access was independently confirmed working in an earlier session (per the user), and is unchanged. Chose not to repeat it live because of what was found instead (next line).
- **Bigger finding than a timed SSH recovery:** deliberately crashed `krfb-virtualmonitor` with `kill -KILL` (harshest possible signal — no cleanup code in the target process ever runs, simulating a genuinely unclean death, e.g. a killed terminal). Checked display state within 1 second: **already back to a single clean real output, byte-for-byte identical to the pre-test baseline** (`diff` against `~/display-backup/before-wayland.txt` showed zero differences). No leftover process, no leftover virtual output, no leftover display config drift.
- Time taken: recovery was **effectively instantaneous** (sub-second) for this specific failure mode — KWin itself tears down the virtual output as soon as the owning process dies, regardless of signal. This is a very different picture from the brief's assumption that `--recover` would need to actively "restore the recorded display configuration via kscreen-doctor" and "remove the virtual output" as separate, necessary steps — for *this* failure mode (the `krfb-virtualmonitor` process itself dying), those steps may turn out to be no-ops in practice.
- Manual steps that should be automated: none discovered *for this specific failure mode* — it appears to self-heal. **Important caveat:** this only tested "the `krfb-virtualmonitor` process dies." It does NOT test other failure modes `--recover` is meant to cover — e.g. the daemon process dying while `krfb-virtualmonitor` keeps running, a `websockify` process left orphaned, or a mid-write corrupt state-snapshot JSON file. Those still need their own rehearsal once M3's daemon and snapshot code exist to actually break.

---

## M4 verification — ten create/destroy cycles (cachyos-desktop-wayland, 2026-08-05)

Run by the user with `scripts/m4-verify.py`, from monlet's own code rather than
hand-typed shell commands. One round first, then the full ten. This is the M4
"done when" bar.

- **Ten full create → resize → move → destroy cycles leave ZERO drift.**
  `kscreen-doctor -o` was byte-identical to the pre-run baseline afterwards,
  and no `krfb-virtualmonitor` or `websockify` processes were left running.
  **This is new information, not a repeat of Block C/F**, which only ever
  tested a *single* teardown. Resource leaks and state drift characteristically
  show up on repetition rather than first use, so ten cycles is the measurement
  that actually rules them out. Custom modes registered by `addCustomMode`
  also left nothing behind — `Custom modes: None` afterwards.
- **The output name is stable across recreation.** All ten rounds produced
  `Virtual-monlet` for the same requested `--name monlet`. Block C established
  the `Virtual-<name>` prefix from one launch; this confirms it does not drift,
  gain a suffix, or collide with itself when created and destroyed repeatedly
  in quick succession. Code may rely on matching the exact expected name.
- **Both mode syntaxes work in sequence, live, ten times.** Thirty mode changes
  in total (`addCustomMode` in dots/mHz, then `.mode.` in WxH@Hz) across three
  aspect ratios: 1280x720, 1920x1080, 1024x768. All reported success.
- **A 1-second settle between rounds was sufficient.** Not tuned or measured
  precisely — it is deliberate slack, not a load-bearing delay, and it is not
  evidence about how fast teardown actually is.

**What this did NOT test, and must not be read as covering:** every round
succeeded, so no error path ran even once — "port already in use", "process
died at startup" and "output never registered" are still unit-tested only.
Nor does it say anything about the unsupported-environment branches (X11,
GNOME, wlroots), since this is a KDE Wayland machine. See the `[~]` items
kept open in `docs/ROADMAP.md` M4.

---

## Cursor — root cause and verified fix (cachyos-desktop-wayland, 2026-08-04)

**Correction notice:** an earlier version of this file (and an earlier statement made mid-session) claimed the fix was "client-side cursor drawing from reported coordinates." **That was wrong** — it was a guess based on the brief's suggestion, made before actually reading the noVNC/libvncserver source or testing anything. This section replaces that claim with what was actually verified.

### The mechanism, read from source (not guessed)

VNC has two independent cursor mechanisms, and they get confused easily:

- **Cursor *shape*** — a bitmap of what the cursor looks like. Pseudo-encodings `-239` (`pseudoEncodingCursor`) and `VMwareCursor`. If the client requests this, **the server stops drawing the cursor into the image at all** and hands the bitmap + hotspot to the client to render however it wants.
- **Cursor *position*** — just X/Y coordinates. Pseudo-encoding `rfbEncodingPointerPos` (`-232`, `rfbproto.h:514`). Separate from shape entirely.

**noVNC only ever requests shape** (confirmed by reading `/usr/share/webapps/novnc/core/rfb.js:2268-2271` — the code only pushes `pseudoEncodingCursor`/`pseudoEncodingVMwareCursor`, never `PointerPos`). It then renders that shape as a **CSS cursor**: `this._target.style.cursor = 'url(...)'` (`core/util/cursor.js:104`). A CSS cursor only ever draws at the position of an actual hovering pointer device. **A touch-only tablet has no such pointer, so nothing ever appears — not because the data isn't there, but because the rendering mechanism noVNC chose for it fundamentally doesn't work on touch.**

Meanwhile, libvncserver (the library `krfb-virtualmonitor` links) has a **soft-cursor fallback**: per `/usr/include/rfb/rfb.h` lines 617-623, when a client does **not** set `enableCursorShapeUpdates`, the server keeps `cursorX`/`cursorY` and (per the `underCursorBuffer` field at line 284-285) composites the cursor directly into the framebuffer pixels it sends. In that mode, the cursor is just part of the image — any client sees it, including a browser on a touch tablet, because there's no CSS involved at all.

### The empirical test (this is the part that's actually verified, not inferred)

Used `gvnccapture` (from the `gtk-vnc` package, already installed) — it connects to the raw VNC port and saves a screenshot **without ever requesting cursor-shape pseudo-encoding** (gtk-vnc's capture tool doesn't implement that negotiation), which is exactly the "client that doesn't ask for shape" case the soft-cursor fallback exists for.

Procedure:
1. Started `krfb-virtualmonitor` as in Block C, port 5905.
2. Parked the mouse at one screen position, captured with `gvnccapture 127.0.0.1:5 cursor-test-1.png` — **a mouse cursor arrow was visible in the saved image**, positioned correctly at the actual OS mouse location.
3. Moved the mouse to a clearly different position (screen center vs. bottom-right), captured again as `cursor-test-2.png` — **the cursor moved to the new position in the image**, ruling out a static rendering artifact and confirming it tracks the real cursor.

**Verdict: CONFIRMED.** libvncserver's soft-cursor compositing works on this exact `krfb-virtualmonitor` build. The cursor data is real and the server-side compositing path is real.

### What this means for the project

- **The fix: don't request cursor-shape pseudo-encoding in the client.** For the vendored noVNC, that's removing (or conditionally skipping) the two `encs.push(encodings.pseudoEncodingVMwareCursor)` / `encs.push(encodings.pseudoEncodingCursor)` lines at `rfb.js:2268-2271`. If the client never asks for shape, the server falls back to compositing it in, per the `gvnccapture` proof above.
- **Confirmed working against a real modified noVNC build, 2026-08-09** (M4.5, `docs/DECISIONS.md` D3's second 2026-08-09 addendum): a real browser (Firefox) opened the actual `monlet first-light` URL — the same code path a tablet uses, not `gvnccapture` — and the cursor was visible baked into the streamed canvas pixels, confirmed via a recursive self-capture that showed the cursor at every nesting level. An earlier report of "no cursor" on a real tablet was traced to the mouse not being physically over the virtual monitor's off-screen coordinate space, not a code problem. noVNC's own connection-negotiation path behaves identically to `gvnccapture`'s — the thing flagged below as unverified when this section was first written.
- **Tradeoff to be aware of:** disabling cursor-shape means giving up the *pointer-shaped* cursor (resize handles, text-select I-beam, etc.) in favor of a single composited arrow baked into the video frames. For a viewport-only "see my screen" tool, arguably the plain arrow is exactly what's wanted anyway — a resize-cursor icon would be showing you something you can't act on regardless, since the client can't send input back (BRIEF §1 scope).
- **A pending question this raises, not yet decided:** should this be a permanent behavior change to vendored noVNC, or a runtime toggle? Recommend deciding this explicitly in `docs/DECISIONS.md` once M6 starts, rather than silently baking in one choice.

---

## Already installed

**Update 2026-08-04 (Wayland session):** `krfb-virtualmonitor` below is no longer missing — installed via `sudo pacman -Fy && sudo pacman -S krfb`. Leaving the original auto-generated line as-is since it's an honest record of that moment; see the Wayland Test Run block above for the current state (`/usr/bin/krfb-virtualmonitor`, version 26.04.3).

krfb-virtualmonitor    MISSING (at time of original scan — now installed, see note above)
kscreen-doctor         /usr/bin/kscreen-doctor
websockify             /usr/bin/websockify
qrencode               /usr/bin/qrencode
gst-launch-1.0         /usr/bin/gst-launch-1.0
xrandr                 /usr/bin/xrandr
x11vnc                 /usr/bin/x11vnc
python3                /usr/bin/python3
pkexec                 /usr/bin/pkexec
systemctl              /usr/bin/systemctl
ffmpeg                 /usr/bin/ffmpeg
python3 --version:     Python 3.14.6

## Missing, and their package names

- **krfb-virtualmonitor**:
```
no match — file DB not synced, run: sudo pacman -Fy   (then re-run this script)
```



*(Add more Test Run blocks here as needed.)*

---

## Block 0 — Existing tools (not per-distro, do this once)

- Deskreen mirroring quality: workable
- Deskreen software-only extend possible: no
- KDE Connect requires an app, which does not fit my requirements
- **"I'm building this because the existing tools are unable to do what i need"**

## Already installed

(paste the A.4 output for whichever machine you consider primary)

## Missing, and their package names

-

## Block E (only if Path B)

**Not run.** Block D's verdict was borderline-Path-A, not a clean Path B trigger (see the Wayland Test Run block above) — so Block E's portal/PipeWire/VAAPI checks were skipped per research-checklist.md's own instruction ("skip this if Path A worked"). If a future session decides Path B is needed after all (e.g. video support becomes a real requirement), Block E still needs to be run before committing to that architecture.

## Block F — Recovery rehearsal

**See the dedicated "Block F — Recovery rehearsal" section above**, inline with the Wayland Test Run — moved there because the finding (self-healing on process death) is directly tied to that run's Block C/D results and made more sense read together.

## Surprises / things that didn't match expectations

- **`krfb-virtualmonitor` hard-refuses to run on X11 at all** — not slow, not degraded, a flat startup failure (`Virtual Monitors are only supported on Wayland`) printed only to the systemd journal, not stdout/stderr. This means the checklist's "Try it on X11 (optional but useful)" step (C.8) is moot — there's nothing to try, the answer is already definitive from the plain Wayland-vs-X11 launch attempt.
- **The virtual output's real name never matches `--name`.** Requested `testscreen`, got `Virtual-testscreen`. Any code that constructs the output name from the `--name` argument needs to instead poll `kscreen-doctor -o` and match on a `Virtual-<name>` pattern (or similar) rather than assuming an exact match.
- **The real monitor's own output name is not stable across session types** — `HDMI-A-0` under X11 became `HDMI-A-1` under Wayland, same physical monitor, same cable, same machine. Anything that hardcodes or caches an output name across a session-type change (or possibly even across reboots) needs to re-derive it, not trust a stored value.
- **SIGINT is ignored by `krfb-virtualmonitor`** (confirmed via `/proc/<pid>/status` SigIgn bitmap) when launched detached/backgrounded — `kill -INT` had zero effect. `SIGTERM` and `SIGKILL` both worked and both resulted in full cleanup. The daemon (M3/M5) should signal it with SIGTERM, not assume Ctrl+C-style SIGINT will work.
- **Cleanup is dramatically better than the brief anticipated.** BRIEF §5.3 designs `--recover` around actively restoring display config and removing the virtual output as necessary steps. In practice, for the "krfb-virtualmonitor process dies" failure mode specifically, KWin tears the virtual output down on its own within about a second, regardless of *how* the process died (including SIGKILL, which runs zero cleanup code in the target). This doesn't make `--recover` unnecessary — other failure modes (orphaned `websockify`, a stuck daemon, a corrupt snapshot file) are untested and may behave very differently — but it changes the risk profile for the specific "krfb-virtualmonitor crashed or was killed" case from "actively dangerous, needs careful recovery" to "self-healing in the common case."
- **Negative output positions are rejected** by `kscreen-doctor` (`applying config failed! Position of ... is negative`). A "virtual monitor to the left of primary" layout can't be done by giving the virtual output a negative X coordinate — the primary's own origin would need to move instead. Not needed for BRIEF §5.5's stated default (right of primary), but worth knowing if positioning options expand later.
- **The `novnc` package path differs from the checklist's example** — it's `/usr/share/webapps/novnc` on this distro, not `/usr/share/novnc`. Package-name/path assumptions need a real check per-distro, exactly as the brief warns generally.
- **Testing "does it keep updating on a background workspace" turned out to be non-trivial to rig safely without a real desktop-switch keybinding handy** — KWin virtual desktops are session-wide, not per-output, so a naive D-Bus-driven desktop switch hides all windows rather than isolating the virtual output's own rendering behavior. This test remains genuinely unverified, not just "skipped for time" — it needs a window explicitly pinned "on all desktops" to test correctly, and should not be assumed to pass just because other things worked.
- **VNC passwords are silently capped at 8 characters.** `krfb-virtualmonitor` links `libvncserver`, whose classic VNC auth is DES-based with a hard 8-char limit — longer passwords get truncated with no error. the password used throughout Block C/D testing happened to be exactly 8 chars, which masked this. **Do not confuse this VNC-level password with the app's own PIN/device-token layer (BRIEF §5.6)** — they are different secrets with different strength, and the VNC one is inherently weak. This is a good argument for keeping the VNC password an internal implementation detail (random, never shown to the user) rather than something resembling the user-facing PIN.
- **`krfb-virtualmonitor` has no bind-address / listen-interface option.** Checked `--help-all` — only `--port` exists, no `--listen`/`--bind`/`--interface`. Confirmed via `ss -tlnp`: it listens on `0.0.0.0` (all interfaces) and `[::]` (all IPv6), not just localhost. This means **the raw VNC port is reachable from anywhere on the LAN**, protected only by the (8-char-capped) VNC password — completely bypassing the app's PIN/token auth layer, which only guards the noVNC web page. On this test machine that port happened to be firewalled off by `ufw` already, but that was incidental, not by design. **M6 must firewall the raw VNC port (5905 in testing) as a deliberate security requirement**, or otherwise ensure it's only reachable via `localhost` (e.g. via `websockify`'s own bind address, not krfb's).
- **`krfb-virtualmonitor --scale <dpr>` exists and was never tested.** Directly relevant to BRIEF §5.5's plan to size the virtual monitor using the client's reported `devicePixelRatio` — this flag is presumably how that gets applied, but its actual effect (does it change the *logical* resolution, add HiDPI buffer scaling, something else?) is unverified. Worth a dedicated small test before M6 designs around it.
- **No `qemu` installed on this machine** (only `virt-manager`/`virsh` as frontends, no actual hypervisor backend). BRIEF §5.12 states VM support is a **requirement**, and M10 lists "verify it runs in a VM" as a done-when criterion. This is presently unverifiable without setting up `qemu-system-x86_64` (or another backend) — flagged so it doesn't get silently skipped later.
- **Python 3.14.6 is installed, with `PEP 668` active** (`/usr/lib/python3.14/EXTERNALLY-MANAGED` present) — `pip install` into system Python is blocked by default; a venv (or `pipx`/`uv`) is required, not optional, on this distro. Also: **`segno` (the brief's suggested QR library) is not in the Arch/CachyOS repos at all** — it would have to come from PyPI inside a venv, or be swapped for shelling out to `qrencode`, which **is** already installed system-wide. Neither `pytest`, `ruff`, `black`, `mypy`, `uv`, nor `pipx` are installed yet — M2's `make check` has nothing to run until these are set up. Both `PyQt6` (6.11.0) and `PySide6` (6.11.1) are already installed, so the brief's "PyQt6 or PySide6" choice for the tray is open on this machine either way — worth noting PySide6 is LGPL vs PyQt6's GPL/commercial dual license, which interacts with the license choice in M11.
- **`kscreen-doctor -o -j` is not clean JSON — `-j` alone is.** BRIEF §5.3 said to
  snapshot with `-o -j`. Tested directly (M3, 2026-08-04): `-o -j` prints valid
  JSON followed by extra ANSI-colored plain-text (`Output: 1 HDMI-A-1
  d1a438f4-...`), which breaks `json.load()` (`Extra data` error at the exact
  byte the JSON object closes). `kscreen-doctor -j` **without** `-o` prints the
  identical JSON content with no trailing text, and parses cleanly with
  `json.load()`. Corrected in `docs/BRIEF.md` §5.3; `state.py` uses `-j` alone.

---

## Stack decisions (confirmed 2026-08-04, ahead of M2)

Language: **Python**, per the brief's original recommendation — confirmed, not changed.

Three sub-decisions that were still open (M2 needs them settled before its first commit):

| Question | Decision | Why |
|---|---|---|
| Dependency management | **`.venv` + `pip`, not system packages** | PEP 668 makes this close to mandatory on this machine already, and the brief targets three distro families (Debian/Fedora/Arch) whose package names/versions/availability all differ — already proven true for `segno`, missing entirely from Arch's repos. One venv-based dependency set behaves identically everywhere. |
| QR code library | **`segno`**, per the brief | Pure-Python, zero C dependencies, renders ASCII directly — exactly what §4 of the brief asked for. Being absent from Arch's repos stops mattering once a venv is already the plan; the alternative (shelling out to `qrencode`) would add an *external binary* dependency for M8's bootstrapper to track per-distro, for a problem `segno` solves with nothing extra. |
| Tray GUI toolkit | **PySide6**, not PyQt6 | Both are already installed on this machine and functionally equivalent for a tray icon + menu. The deciding factor is license: PySide6 is Qt's own LGPL bindings; PyQt6 is Riverbank's GPL/commercial dual license. M11 has "pick a license" as an open item, and the brief flags GPL-compatibility as a concern specifically *if linking KDE components* — PySide6 avoids forcing the whole project's license to GPL just because of the tray's dependency. |
</content>
