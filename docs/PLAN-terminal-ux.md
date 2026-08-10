# PLAN — M7 Terminal UX (next session)

Status: **saved, not started.** Awaiting the user's word to begin implementation.

This is the agreed scope for the next session, replacing the earlier idea of a
separate pre-flight auto-halt. All three items are test-first, shown failing,
`make check` green before any commit. `--recover` stays consistent with the
D24 firewall hint and the M7 backlog note at `docs/ROADMAP.md:391`.

---

## Change 1 — bare `monlet` behaviour (start, or status + help hint)

File: `src/monlet/cli_commands.py` → `cmd_toggle()` (line 137).
Also: `src/monlet/cli.py` → epilog (line 43).

Current behaviour: bare `monlet` is a toggle — starts if stopped, **stops**
if running.

Desired:
- stopped → `cmd_on` (start) — unchanged.
- running → `cmd_status` (print status), **do not stop**.
- both branches print, once:
  `Run 'monlet help' — or 'monlet --recover' if something breaks.`

Notes:
- The bare-`monlet` hint points at the new `monlet help` command as the
  primary deep-help entry. `--help` / epilog stays the quick argparse summary.
- Epilog updated to say start-or-status (not toggle).
- Function-name open question: keep `cmd_toggle` (small diff, name now lies)
  vs rename to `cmd_default`. Decide at implementation.

Tests:
- `tests/test_cli_commands.py` — rewrite `test_toggle_turns_off_when_something_is_running`
  to `..._shows_status_when_running` (asserts a `status` call, not `off`,
  never spawns). Keep the starts-when-stopped test.
- Verify `tests/test_smoke.py:35` and `tests/test_cli_dispatch.py:34` wording.

---

## Change 2 — `monlet help` command (detailed usage + credits)

A real `help` *command* (full commits) separate from argv `--help` (argparse's
auto summary), giving room for prose and credits.

Contains:
- Human-readable walkthrough of all usage: every command (`on`, `off`,
  `status`, `forget`, `config`, `first-light`, `diagnose`, `--recover`, bare
  invocation), what each does, when to use it.
- The LAN + KDE Plasma 6 / Wayland-only scope stated plainly.
- **Credits section:** the program's own provenance plus third-party pieces we
  vendor/link — primarily the **vendored noVNC** (MPL-2.0), and anything else
  pulled in. Reference license compatibility the way `LICENSE` / D13
  (GPL-3.0-or-later) already documents at `docs/ROADMAP.md:253`.

---

## Change 3 — `monlet diagnose` (what went wrong last run + suggestions)

A single on-demand command. Reports what went wrong on the **last execution**
(not a live daemon status), in plain human language, with a concrete fix
suggestion per problem. No Python tracebacks. Read-only where possible; every
external command via `runner.py`.

Sourced from the persisted last-run record + dry checks: daemon alive? socket
reachable? virtual monitor present & snapshot matches? firewall open? PIN/token
state consistent?

Example line:
`Virtual screen not found. Fix: run 'monlet --recover', then 'monlet on'.`

There is deliberately **no** separate pre-flight auto-halt — the user chose a
single on-demand command.

Tests fake the runner; must never touch a real display.

---

## Open items for the implementation session (research first)

1. **Where does the "last execution" record live?** What state/snapshot files
   exist to source `diagnose` from — name the exact sources before writing it.
2. **Full credits list** for `monlet help` — confirm noVNC (MPL-2.0) + any
   other vendored dependency beyond D13's list.
3. `cmd_toggle` vs `cmd_default` naming.