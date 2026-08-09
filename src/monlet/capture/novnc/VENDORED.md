# Vendored noVNC

**This directory is not ours.** It is a copy of noVNC's JavaScript VNC
client, vendored so `docs/DECISIONS.md` D3's cursor fix (deleting two lines
in `core/rfb.js`) can be applied and shipped, since that requires modifying
the file rather than depending on the system package.

- **Source:** the `novnc` Arch Linux package, version **1.6.0-1**
  (`pacman -Q novnc`), copied from `/usr/share/webapps/novnc/` on the
  development machine, 2026-08-09.
- **Upstream project:** https://github.com/novnc/noVNC — not fetched
  directly from there; see "Why the system package, not upstream" below.
- **License: MPL-2.0**, per `docs/DECISIONS.md` D13. The MPL is *file-level*
  copyleft and survives inside this GPL-3.0-or-later project. **Do not strip
  or alter the `Licensed under MPL 2.0` header at the top of any `.js` file
  in this tree**, including the ones the cursor patch touches.

## What was copied, and what was left out

Only the subset `vnc_lite.html` actually needs, checked by reading its own
`<script type="module">` import and every file `core/rfb.js` pulls in
transitively:

| Kept | Why |
|---|---|
| `vnc_lite.html` | The minimal client page — no CSS, no images, self-contained per its own comment. This project's viewport-only client, not `vnc.html`'s full desktop-app UI. |
| `core/` | `rfb.js` and everything it imports: `crypto/`, `decoders/`, `input/`, `util/`, plus `base64.js`, `deflator.js`, `display.js`, `encodings.js`, `inflator.js`, `ra2.js`, `websock.js`. |
| `vendor/pako/` | `core/deflator.js` and `core/inflator.js` import zlib routines from here — the only external dependency of `core/`. |
| `licenses/` | MPL-2.0 (noVNC itself), plus BSD-2, BSD-3, MIT, OFL-1.1 — the licenses the Arch package bundles for code embedded inside `core/` (e.g. third-party crypto and font routines). Kept together rather than guessing which file needs which. |

**Left out**, and why it's safe to:

- `app/` (~800K) — the full desktop-style UI (toolbar, clipboard, settings
  panel, PNG/SVG assets). `vnc_lite.html` does not import anything from it.
- `po/` (~152K) — translation catalogs for `app/`'s UI strings. Same reason.
- `vnc.html` — the full-UI entry point that uses `app/`. Not used.
- `karma.conf.js`, `package.json` — noVNC's own test/build tooling, not
  needed to serve the client page.

Result: **~750K instead of ~1.7M**, and every file present is one this
project actually loads.

## The cursor patch

`patches/novnc-no-cursor-shape.patch` (repo root) deletes two lines in
`core/rfb.js` that request cursor-*shape* pseudo-encoding. See
`docs/DECISIONS.md` D3 for the full reasoning: noVNC renders cursor shape as
a CSS cursor, which never draws on a touch-only client; not requesting it
makes the VNC server (libvncserver, inside `krfb-virtualmonitor`) fall back
to compositing the cursor into the video frames instead — verified
server-side with `gvnccapture`, **not yet verified with this patched noVNC**.
That verification is M4.5's job.

Applied once, at vendoring time, to the files in this directory — not
re-applied at runtime. If noVNC is ever re-vendored from a newer version,
re-apply the patch and update the version number above.

## Why the system package, not upstream

This copy matches exactly what was measured against in `RESEARCH.md` and
`docs/DECISIONS.md` D3 (file paths like `core/rfb.js:2268-2271` are quoted
there from this exact build). Fetching a different noVNC release from
upstream could shift line numbers, change behavior, or both, without
re-verifying anything. Revisit at M10 (packaging) if a specific upstream
release needs pinning for other distros.
