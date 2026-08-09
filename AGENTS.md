# AGENTS.md

monlet turns a phone or tablet's browser into a wireless second monitor for KDE
Plasma over the LAN.

**Read `docs/ROADMAP.md` before doing anything else.** It says where we are.
Do not work ahead of it.

---

## Who you are working with

A hobbyist coder with below-average experience and no formal training. This
outranks cleverness, performance, and feature completeness.

- Prefer boring, obvious code. No metaclasses, no clever one-liners, no
  monkey-patching, no decorators that need looking up.
- Comment *why*, not *what*, on every non-obvious line.
- Introducing a concept they may not know (IPC, D-Bus, polkit, systemd units)?
  Explain it in two or three plain sentences **before** using it.
- Two approaches, one 20% better but 200% harder to read? **Take the readable
  one and say what was given up.**

## Hard constraints

- **KDE Plasma 6 + Wayland only.** `krfb-virtualmonitor` refuses to start on
  X11. Never write X11 code.
- **Viewport only.** The client displays; it never sends input back. No audio,
  ever. LAN only.
- **200 lines per file, hard cap.** Split anything longer.
- **One module per response. Never implement two.**
- **Every external command goes through `src/monlet/runner.py`.** Calling
  `subprocess` directly anywhere else is a bug.

## Layout

```
src/monlet/          application code
  runner.py          ALL external commands go through here — fakeable in tests
  cli.py             argparse entry point
  config.py          the one place settings are read
  paths.py           the one place file locations are defined
  display/           virtual monitor backends      (built in M4)
  capture/           pixels to browser             (built in M4.5, extended in M6)
tests/               pytest; must never touch the real display
docs/                everything not needed every session
.opencode/plugins/   hard rules that run regardless of what you decide
.opencode/skills/    detailed rules, loaded on demand
```

## Commands

| | |
|---|---|
| Everything (format, lint, test) | `make check` |
| Tests only | `make test` |
| Create/refresh the venv | `make venv` |
| Emergency display recovery | `monlet --recover` |

`make check` must be green before any commit.

## Never do this

1. **Never run a display-mutating command without a snapshot on disk first.**
   Snapshot before mutation, never after. `kscreen-doctor -o` and `-o -j` are
   read-only and always fine — they are how snapshots get made.
2. **Never let a test run a real display command.** Fake the runner. Always.
3. **Never tick a checkbox in `docs/ROADMAP.md` that the user has not verified
   themselves.** Use `[~]` and say what to check. `[x]` is their word, not yours.
4. **Never claim something works that you did not run.** Say "I verified this"
   or "I believe this" — never blur them. Paste real command output as evidence.
5. **Never commit personal data** — LAN IPs, `/home/<user>` paths, hostnames,
   passwords, tokens. Git history is permanent.

## Working agreement

- **Plan mode first** for every module. Wait for approval before editing.
- **Tests first:** write them, run them, *show them failing*, commit them, then
  implement. Do not modify tests to make them pass — if a test is wrong, stop
  and say why.
- **Report failures immediately.** If a spike disproves an assumption, stop and
  say so rather than routing around it silently.
- **If something already written down is wrong, correct the file and say so out
  loud.** Wrong facts on disk are worse than none — the next session trusts them.
- **If the user asks for something contradicting `docs/DECISIONS.md`, point that
  out before doing it.**
- End of session: update `docs/ROADMAP.md` (tick only verified items, **replace**
  the "where I am right now" block) and `docs/DECISIONS.md` if anything was
  decided. Commit.
- **Keep `docs/ROADMAP.md` short — it is read first in every session.** The
  session log lives in `docs/archive/HISTORY.md`; append your one honest line
  *there*. When you replace "where I am right now", move the old block to that
  archive too. **Replace, never append, in ROADMAP.md** — it grew to ~87 KB
  once by appending and had to be split.

## Everything else is in docs/

| File | When to read it |
|---|---|
| `docs/ROADMAP.md` | **Every session, first.** Source of truth. |
| `docs/DECISIONS.md` | Before changing an existing approach |
| `docs/BRIEF.md` | Full spec — when scope is unclear |
| `docs/ARCHITECTURE.md` | Module boundaries and data flow |
| `RESEARCH.md` | Measured facts about the real hardware |
| `docs/PRIOR-ART.md` | Why this exists vs Deskreen / KDE Connect |
| `docs/archive/HISTORY.md` | **Rarely.** Session log + finished checklists. Only when you need why a past decision was made — and `DECISIONS.md` is the better answer first. |

**`RESEARCH.md` beats `docs/BRIEF.md` §3 on any conflict** — it is measurement,
that is desk research. Say out loud when they disagree.
