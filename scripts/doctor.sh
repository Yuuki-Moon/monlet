#!/usr/bin/env bash
#
# doctor.sh — "is this machine ready to work on monlet?"
#
# Read-only checks, plus ONE safe auto-fix: building the Python venv (exactly
# what `make venv` already does — nothing new or risky). Everything else is
# printed as a command for YOU to run by hand. This script never calls sudo
# and never installs a system package itself — that is M8's actual job
# (docs/ROADMAP.md), not a side effect of a status check.
#
# Usage: ./scripts/doctor.sh   (or: make doctor)

set -u

# Same reasoning as docs/m1/pre-flight-research.sh: this reads YOUR session,
# not root's, and root doesn't have a session bus to read.
if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
  echo "Don't run this as root/sudo — it checks your own session." >&2
  exit 1
fi

have() { command -v "$1" >/dev/null 2>&1; }

ok()   { printf '  [ok]   %s\n' "$1"; }
warn() { printf '  [!!]   %s\n' "$1"; }
info() { printf '  [--]   %s\n' "$1"; }

problems=0

echo "monlet doctor — checking this machine"
echo "======================================"

# --- 1. Dev basics -----------------------------------------------------

echo
echo "-- Dev basics --"

if have python3; then
  ok "python3: $(python3 --version 2>&1)"
else
  warn "python3 not found — required. See pyproject.toml for the floor version."
  problems=$((problems + 1))
fi

if have gh; then
  if gh auth status >/dev/null 2>&1; then
    ok "gh: authenticated ($(gh api user --jq .login 2>/dev/null || echo 'unknown user'))"
  else
    warn "gh is installed but not logged in — run: gh auth login"
    problems=$((problems + 1))
  fi
else
  warn "gh (GitHub CLI) not found — needed to push/clone via gh, and for M8."
  problems=$((problems + 1))
fi

if git remote get-url origin >/dev/null 2>&1; then
  ok "git remote 'origin': $(git remote get-url origin)"
else
  warn "no git remote 'origin' — this checkout can't push/pull anywhere."
  info "  fix: gh repo create <you>/monlet --private --source=. --remote=origin --push"
  problems=$((problems + 1))
fi

# --- 2. Display environment (informational — M3 doesn't need any of this) --

echo
echo "-- Display environment (for M4 onward; not required yet) --"

session="${XDG_SESSION_TYPE:-unknown}"
if [[ "$session" == "wayland" ]]; then
  ok "session type: wayland"
else
  warn "session type: $session — this project is Wayland-only (RESEARCH.md)."
fi

desktop="${XDG_CURRENT_DESKTOP:-unknown}"
if [[ "$desktop" == *KDE* ]]; then
  ok "desktop: $desktop"
else
  warn "desktop: $desktop — expected KDE Plasma 6."
fi

if have plasmashell; then
  ok "plasmashell: $(plasmashell --version 2>&1)"
else
  info "plasmashell not found (fine off a KDE machine, e.g. CI or a laptop)."
fi

for bin in kscreen-doctor krfb-virtualmonitor websockify; do
  if have "$bin"; then
    ok "$bin: $(command -v "$bin")"
  else
    info "$bin not found — not needed until M4/M6."
  fi
done

# --- 3. Install requirements ---------------------------------------------

echo
echo "-- Python environment --"

if [[ -x .venv/bin/python ]]; then
  ok "venv already exists: $(.venv/bin/python --version 2>&1)"
else
  info "no venv yet — building one now (same as 'make venv')..."
  if python3 -m venv .venv && .venv/bin/pip install --upgrade pip >/dev/null \
       && .venv/bin/pip install -e ".[dev]" >/dev/null; then
    ok "venv built: $(.venv/bin/python --version 2>&1)"
  else
    warn "venv build failed — run 'make venv' by hand to see the error."
    problems=$((problems + 1))
  fi
fi

echo
echo "-- Missing system packages --"

pkg_mgr=""
if have pacman; then pkg_mgr="pacman"
elif have dnf; then pkg_mgr="dnf"
elif have apt; then pkg_mgr="apt"
fi

missing=()
for bin in kscreen-doctor krfb-virtualmonitor websockify; do
  have "$bin" || missing+=("$bin")
done

if [[ "${#missing[@]}" -eq 0 ]]; then
  ok "nothing missing from the checked list."
else
  info "not auto-installed — run these yourself when you need them:"
  for bin in "${missing[@]}"; do
    case "$pkg_mgr" in
      pacman) echo "      sudo pacman -S $bin" ;;
      dnf)    echo "      sudo dnf install $bin" ;;
      apt)    echo "      sudo apt install $bin" ;;
      *)      echo "      ($bin — unknown package manager, look it up manually)" ;;
    esac
  done
fi

# --- Summary --------------------------------------------------------------

echo
echo "======================================"
if [[ "$problems" -eq 0 ]]; then
  echo "All good. Run 'make check' next."
else
  echo "$problems thing(s) need attention — see [!!] lines above."
fi
