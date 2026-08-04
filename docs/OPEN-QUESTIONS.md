# OPEN-QUESTIONS.md

> Lives at `docs/OPEN-QUESTIONS.md` in the repo.
>
> **For the AI:** read this at the start of every session alongside
> `docs/ROADMAP.md`. Before starting a milestone, check whether anything under
> that milestone's heading is still unanswered. **If it is, ask — one
> question at a time, with your recommendation — rather than picking silently.**
> When answered, write the answer here *and* in `docs/DECISIONS.md`, then carry
> on.
>
> **For me:** anything I answer here stops being a question. Move it to
> DECISIONS.md and delete it from this file. This file should shrink over time.

---

## Blocking M0 (naming)

- [ ] **The name.** Nothing else can be hardcoded until this exists.
      → ______________________
- [ ] **Repo name — same as the app name, or different?**
      → ______________________

## Blocking M1 (research) — answered by doing the tests

These are questions the machine answers, not me. Listed here so nothing gets
lost between the checklist and the code.

- [ ] Path A or Path B? → ______
- [ ] Wayland or X11 as the build target? → ______
- [ ] Does KDE remember a manually-set position? → ______
- [ ] Is the mouse cursor visible in the stream? → ______
- [ ] Does it keep updating when the primary display is on another workspace?
      → ______
- [ ] Does `krfb-virtualmonitor` clean up after itself on exit? → ______
- [ ] Does the whole chain work inside a VM? → ______

## Blocking M2 (repo setup) — ALL ANSWERED 2026-08-04

- [x] **Tech stack confirmed.** Python + `.venv` + `segno` + **PySide6**
      (not PyQt6 — licence). See `RESEARCH.md` "Stack decisions" and D9–D12.
- [x] **Licence → GPL-3.0-or-later.** Compatibility verified against all seven
      dependencies. **Binding caveat:** vendored noVNC is MPL-2.0 and stays
      MPL-2.0; do not strip its headers in M6. See D13.
- [x] **Config → `~/.config/monlet/config.toml`** (XDG). See `src/monlet/paths.py`.
- [x] **Logs → `~/.local/state/monlet/monlet.log`** (XDG). Runtime socket and
      live snapshot go in `/run/user/<uid>/monlet/`.

## Blocking M5 (daemon and CLI)

- [x] **Default port → 7842.** Stable across restarts, never randomised — the
      remembered-device feature depends on it (§5.9). Set as the default in
      `src/monlet/config.py`; change it there if it ever collides.
- [x] **Timeout, no client ever connects → 300s (5 min).** Also in `config.py`.
      A *connected* client that vanishes gets longer (900s), because tablets
      sleep and Wi-Fi blips. Both are config values, so both are easy to change.
- [ ] **Timeout: client connected, then disappeared.** How long before the
      virtual monitor is torn down? Suggested: 15 minutes — long enough to
      survive a tablet sleeping, short enough not to leave it forever.
      → ______________________
- [ ] **What should `on` do if it's already running?** Suggested: print the QR
      and URL again and exit successfully — not an error.
      → ______________________

## Blocking M6 (streaming and client)

- [ ] **Which physical monitor does the virtual one sit next to?** You said you
      may have several. Right of the primary? Right of the rightmost? Or a
      config setting? Suggested: right of the rightmost, configurable.
      → ______________________
- [ ] **Fallback resolution** if the client fails to report its size.
      Suggested: 1920×1080. → ______________________
- [ ] **TLS.** Deferred for MVP by your call ("don't overcomplicate"). Is that
      still the answer at v1.0, or does it become a post-v1.0 item?
      → ______________________
- [ ] **Remembered-device token storage in the browser.** Cookie or
      localStorage? Suggested: a cookie, since we serve the page and it's sent
      automatically without client-side code. → ______________________
- [ ] **Should the remembered device survive a config change** (e.g. you change
      the port or resolution)? Suggested: yes — only `forget`, a new pairing, or
      the toggle should clear it. → ______________________

## Blocking M9 (tray)

- [ ] **Does the tray start automatically on login, or do you launch it?**
      Never discussed. Suggested: a config option, defaulting to off, with the
      wizard offering to enable it.
      → ______________________
- [ ] **Preferred terminal emulator** for the Settings and About & Help items.
      M1 A.7 lists what's installed; pick a preference order, or make it a
      config value. → ______________________

## Blocking M10 (packaging)

- [ ] **Which distros do you actually need working?** The brief says Debian,
      Fedora, and Arch families. Is that real, or is "works on mine plus a VM
      test" enough for v1.0? → ______________________
- [ ] **Autostart on login for the daemon** (separate from the tray) — wanted or
      not? → ______________________

---

## Answered — moved to DECISIONS.md

*(Move items here briefly before deleting, so nothing vanishes silently.)*
