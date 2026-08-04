---
name: display-safety
description: Use when touching kscreen-doctor, krfb-virtualmonitor, xrandr, display snapshots, --recover, or anything under src/monlet/display/. Covers snapshot-before-mutate rules, revert requirements, the measured quirks of krfb-virtualmonitor and kscreen-doctor on KDE Wayland, and why tests must never run a real display command.
---

# Display safety

Everything here is a **measured fact from `RESEARCH.md`**, not desk research.
Where this disagrees with `docs/BRIEF.md` §3, this wins — and say so out loud.

---

## The three rules that are not negotiable

1. **The snapshot is written BEFORE any mutation. Never after.**
   A snapshot taken after a change records the broken state and is worse than
   no snapshot, because it looks like a safety net and is not one.
2. **Every mutation has a corresponding, tested revert.**
   If you cannot say how it is undone, do not write it.
3. **No display-mutating command ever runs from a test.**
   Tests use the fake runner. Always. A test suite that can change the
   developer's display is a bug regardless of whether it passes.

`.opencode/plugins/display-guard.ts` enforces rule 1 mechanically during
sessions. It is a backstop for mistakes, **not a security boundary** — it
matches command strings and can be bypassed by `eval`, `sh -c`, or a variable.
Do not rely on it to be careful for you.

---

## Read-only vs mutating

**Always safe, and never blocked:**

```
kscreen-doctor -o          # list outputs, human-readable
kscreen-doctor -o -j       # list outputs, JSON — this is how snapshots are made
```

**Mutating — requires a snapshot on disk first:**

```
kscreen-doctor output.<NAME>.mode.<W>x<H>@<Hz>
kscreen-doctor output.<NAME>.position.<X>,<Y>
kscreen-doctor output.<NAME>.addCustomMode.<W>.<H>.<mHz>.full
krfb-virtualmonitor ...          # creates a virtual output
xrandr --newmode / --addmode / --output    # X11 only — should never appear here
```

Taking a snapshot by hand:

```
mkdir -p ~/display-backup
kscreen-doctor -o    > ~/display-backup/before.txt
kscreen-doctor -o -j > ~/display-backup/before.json
```

---

## Measured quirks — these cost real debugging time

### The output name is never what you asked for
`--name testscreen` produces an output called **`Virtual-testscreen`**.

**Never construct the output name from the `--name` argument.** Poll
`kscreen-doctor -o` and match a `Virtual-<name>` pattern.

### Output names are not stable across session types
The same physical monitor was `HDMI-A-0` under X11 and `HDMI-A-1` under
Wayland. Same cable, same machine. **Never cache an output name** across
sessions or reboots — re-derive it.

### Poll for registration; do not sleep blindly
The virtual output appeared in `kscreen-doctor -o` within **~1 second** —
faster than the brief's "couple of seconds" warning. Poll with a timeout.
A blind `sleep` is either a race or wasted time.

### Two mode syntaxes, both required, easy to mix up
```
kscreen-doctor output.NAME.addCustomMode.1280.720.60000.full   # dots, mHz
kscreen-doctor output.NAME.mode.1280x720@60                    # WxH@Hz
```
`addCustomMode` **only registers** a mode. It does not switch to it. A `.mode.`
call must follow. Confirmed by direct test.

### Negative positions are rejected
`position.-1920,500` fails with
`Position of enabled output ... is negative`.
Placing the virtual monitor to the *left* of the primary requires moving the
**primary's** origin instead.

### Stop it with SIGTERM, never SIGINT
`SIGINT` is explicitly ignored — confirmed via the `SigIgn` bitmap in
`/proc/<pid>/status`. `kill -INT` had zero effect. `SIGTERM` and `SIGKILL`
both work and both clean up fully.

### Default position is already correct
The virtual output is automatically placed at `1920,0` — immediately right of
the primary, which is exactly the desired default. **No position-management
code is needed for the common case.**

### KDE remembers a manually-set position
Verified across a full teardown and recreation, tied to the output's UUID.
**Set a position only on first creation, then leave it alone.** The
"store and reapply" fallback in BRIEF §5.5 is not needed.

---

## Cleanup is better than the brief assumed

KWin tears down the virtual output by itself within ~1 second when
`krfb-virtualmonitor` dies — **including on `SIGKILL`**, where no cleanup code
in the target runs at all. Display state was byte-identical to baseline
afterwards.

**This does not make `--recover` unnecessary.** It covers failure modes that
are still completely untested: orphaned `websockify`, a stuck daemon, a corrupt
or partially-written snapshot file. Do not assume those self-heal.

---

## Wayland only

`krfb-virtualmonitor` exits immediately on X11 with
`Virtual Monitors are only supported on Wayland` — a deliberate check in the
binary. **Never write X11 code for this project.**

The error appears only in `journalctl --user`. It prints nothing to
stdout/stderr, so a failed launch looks silent. Check the journal when
debugging a launch that seems to do nothing.

---

## Security: the raw VNC port is exposed

`krfb-virtualmonitor` has **no bind-address option** (only `--port`). It
listens on `0.0.0.0` and `[::]`. The raw VNC port is reachable from the whole
LAN, protected only by an 8-character-capped VNC password — **bypassing the
app's PIN/token auth entirely**, which only guards the web page.

M6 must firewall that port or ensure only `localhost` reaches it. This is a
requirement, not polish.

The VNC password is capped at 8 characters silently (DES-based auth truncates
without error). Generate it randomly, keep it internal, never show it to the
user, and never confuse it with the user-facing PIN.

---

## Testing display code

Every external command goes through `src/monlet/runner.py`. Tests substitute a
fake runner that records what *would* have run and returns canned output.

- A test that shells out to `kscreen-doctor` or `krfb-virtualmonitor` is
  **always wrong**, even if it passes.
- Assert on the **command that would have been run**, not on real display state.
- The M4 leak test greps for KDE-specific strings outside `display/kde_*.py`
  and must fail if they appear elsewhere.

---

## If something goes wrong

```
monlet --recover
```

Must work with the daemon dead, over SSH, with no graphical session, and
without importing Qt.

**`/undo` will not save the display.** It tracks file edits, not Bash commands
or external processes. Every display change happens through Bash. Only
`--recover` and the snapshot restore display state.
