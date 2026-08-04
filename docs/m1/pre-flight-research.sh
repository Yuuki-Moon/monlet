#!/usr/bin/env bash
#
# pre-flight-research.sh — automates the safe, read-only parts of
# research-checklist.md (Blocks A, A.5, A.6, A.7, V.2) plus the Block B.1
# display-config backup, and prints a ready-to-paste RESEARCH.md "Test Run"
# block.
#
# What this script does NOT do (still manual — see research-checklist.md):
#   Block 0  — trying Deskreen / KDE Connect Virtual Display
#   Block C  — creating/testing krfb-virtualmonitor
#   Block D  — browser/VNC reachability, fps, latency, cursor visibility
#   Block E  — portal/PipeWire/VAAPI checks (only relevant if Path B)
#   Block F  — recovery rehearsal
#
# Usage: ./pre-flight-research.sh
# Output goes to stdout — copy/paste the whole block into RESEARCH.md.
#
# ###########################################################################
# ##  PRIVACY WARNING — READ BEFORE COMMITTING THIS SCRIPT'S OUTPUT.       ##
# ###########################################################################
#
# This script's output contains personal / machine-identifying information:
#
#   * your LAN IP address        (collected around line 271)
#   * your hostname              (collected around line 365)
#   * $HOME paths, which include your username
#
# That information WILL end up in RESEARCH.md verbatim if you paste the block
# in unedited. It happened once already: the first M1 run put a real LAN IP,
# a real hostname and /home/<user> into RESEARCH.md, and they had to be
# scrubbed by hand before the first commit.
#
# SCRUB THE OUTPUT BEFORE COMMITTING IT. The conventions already used in
# RESEARCH.md are:
#
#   LAN IP     ->  192.168.X.X
#   hostname   ->  <distro>-desktop
#   /home/you  ->  ~
#   passwords  ->  CHANGEME
#
# Git history is permanent and this repo may become public. Scrub first.
# ###########################################################################

set -u

# ---------------------------------------------------------------------------
# refuse to run as root
# ---------------------------------------------------------------------------
#
# This script reads and backs up *your* Plasma session (D-Bus, kscreen
# config, etc). Root has no session bus of its own, so commands like
# `kscreen-doctor -o` don't fail fast under sudo — they hang waiting for a
# bus that will never appear. Even with the timeout guards below, running
# as root is never useful here: the backup would land in /root instead of
# your home, and every session-bus check would just report failure.
if [[ "${EUID:-$(id -u)}" -eq 0 ]]; then
  echo "Don't run this as root/sudo — it reads your own Plasma session," >&2
  echo "not root's (which doesn't have one). Run it as your normal user:" >&2
  echo "  ./pre-flight-research.sh" >&2
  exit 1
fi

# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

have() { command -v "$1" >/dev/null 2>&1; }

# run a command, return its output or a fixed "not available" marker
run() {
  local out
  if out="$("$@" 2>&1)"; then
    printf '%s' "$out"
  else
    printf '(error running `%s`: %s)' "$*" "$out"
  fi
}

# same as run(), but for commands that talk to D-Bus / the session bus
# (kscreen-doctor, systemctl --user). These can hang indefinitely instead
# of failing when the session bus is missing or wedged, so always cap them.
DBUS_TIMEOUT=5
run_dbus() {
  local out status
  out="$(timeout "$DBUS_TIMEOUT" "$@" 2>&1)"
  status=$?
  if [[ $status -eq 124 ]]; then
    printf '(timed out after %ss running `%s` — no session bus reachable?)' "$DBUS_TIMEOUT" "$*"
  elif [[ $status -ne 0 ]]; then
    printf '(error running `%s`: %s)' "$*" "$out"
  else
    printf '%s' "$out"
  fi
}

pkg_mgr=""
detect_pkg_mgr() {
  if have pacman; then pkg_mgr="pacman"
  elif have dnf; then pkg_mgr="dnf"
  elif have apt; then pkg_mgr="apt"
  elif have zypper; then pkg_mgr="zypper"
  else pkg_mgr="unknown"
  fi
}

# ---------------------------------------------------------------------------
# Block A.1 — session and desktop
# ---------------------------------------------------------------------------

section_session() {
  local session_type="${XDG_SESSION_TYPE:-unknown}"
  local desktop="${XDG_CURRENT_DESKTOP:-unknown}"
  local plasma_ver kwin_ver

  if have plasmashell; then
    plasma_ver="$(run plasmashell --version)"
  else
    plasma_ver="plasmashell not found"
  fi

  if have kwin_wayland; then
    kwin_ver="$(run kwin_wayland --version)"
  elif have kwin_x11; then
    kwin_ver="$(run kwin_x11 --version)"
  else
    kwin_ver="kwin_wayland/kwin_x11 not found"
  fi

  SESSION_TYPE="$session_type"
  DESKTOP="$desktop"
  PLASMA_VER="$plasma_ver"
  KWIN_VER="$kwin_ver"
}

# ---------------------------------------------------------------------------
# Block A.2 / A.2b — distro, package manager, virt
# ---------------------------------------------------------------------------

section_distro() {
  if [[ -r /etc/os-release ]]; then
    OS_RELEASE="$(head -3 /etc/os-release)"
  else
    OS_RELEASE="/etc/os-release not found"
  fi

  detect_pkg_mgr
  PKG_MGR_LINE="detected: ${pkg_mgr}"
}

section_virt() {
  if have systemd-detect-virt; then
    # systemd-detect-virt exits non-zero when the answer is "none" (bare
    # metal) — that's expected, not an error, so read the output directly.
    VIRT_OUT="$(systemd-detect-virt 2>&1)"
  else
    VIRT_OUT="systemd-detect-virt not found"
  fi

  if have lspci; then
    VGA_LINE="$(lspci 2>/dev/null | grep -i vga)"
    [[ -z "$VGA_LINE" ]] && VGA_LINE="(no VGA line found)"
  else
    VGA_LINE="lspci not found"
  fi

  # Block V.2 — hardware video encoding. A failure here is expected/good in a VM.
  if have vainfo; then
    if VAINFO_OUT="$(vainfo 2>&1)"; then
      HW_ENCODE="yes — vainfo succeeded:\n$(printf '%s' "$VAINFO_OUT" | head -5)"
    else
      HW_ENCODE="no — vainfo failed (expected in a VM):\n$(printf '%s' "$VAINFO_OUT" | head -5)"
    fi
  else
    HW_ENCODE="vainfo not found — cannot determine"
  fi
}

# ---------------------------------------------------------------------------
# Block A.3 — GPU / driver
# ---------------------------------------------------------------------------

section_gpu() {
  if have lspci; then
    GPU_LINE="$(lspci -k 2>/dev/null | grep -A3 -i vga)"
    [[ -z "$GPU_LINE" ]] && GPU_LINE="(no VGA block found)"
  else
    GPU_LINE="lspci not found"
  fi

  if have glxinfo; then
    GLX_LINE="$(glxinfo -B 2>/dev/null | grep -E 'OpenGL renderer|OpenGL version')"
    [[ -z "$GLX_LINE" ]] && GLX_LINE="(glxinfo ran but produced no OpenGL renderer/version lines)"
  else
    case "$pkg_mgr" in
      pacman) GLX_LINE="glxinfo not found — try: sudo pacman -S mesa-utils" ;;
      dnf)    GLX_LINE="glxinfo not found — try: sudo dnf install glx-utils" ;;
      apt)    GLX_LINE="glxinfo not found — try: sudo apt install mesa-utils" ;;
      *)      GLX_LINE="glxinfo not found" ;;
    esac
  fi
}

# ---------------------------------------------------------------------------
# Block A.4 — dependency matrix
# ---------------------------------------------------------------------------

DEP_CMDS=(krfb-virtualmonitor kscreen-doctor websockify qrencode gst-launch-1.0 xrandr x11vnc python3 pkexec systemctl ffmpeg)
declare -A DEP_STATUS
MISSING_DEPS=()

section_dependencies() {
  local cmd path
  for cmd in "${DEP_CMDS[@]}"; do
    if path="$(command -v "$cmd" 2>/dev/null)"; then
      DEP_STATUS["$cmd"]="$path"
    else
      DEP_STATUS["$cmd"]="MISSING"
      MISSING_DEPS+=("$cmd")
    fi
  done

  if have python3; then
    PY_VER="$(run python3 --version)"
  else
    PY_VER="MISSING"
  fi
}

# ---------------------------------------------------------------------------
# Block A.5 — package names for missing pieces (best-effort, live lookup)
# ---------------------------------------------------------------------------

declare -A PKG_LOOKUP

section_package_lookup() {
  local cmd

  if [[ "${#MISSING_DEPS[@]}" -eq 0 ]]; then
    return
  fi

  for cmd in "${MISSING_DEPS[@]}"; do
    case "$pkg_mgr" in
      pacman)
        if have pacman; then
          # pacman -F needs a synced file db (pacman -Fy). Try as-is, note if it looks unsynced.
          local out
          out="$(pacman -F "$cmd" 2>&1)"
          if [[ -z "$out" ]] || printf '%s' "$out" | grep -q "database file for.*does not exist"; then
            PKG_LOOKUP["$cmd"]="no match — file DB not synced, run: sudo pacman -Fy   (then re-run this script)"
          else
            PKG_LOOKUP["$cmd"]="$(printf '%s' "$out" | head -5)"
          fi
        fi
        ;;
      dnf)
        if have dnf; then
          local out
          out="$(dnf provides "*/$cmd" 2>&1)"
          PKG_LOOKUP["$cmd"]="$(printf '%s' "$out" | head -8)"
        fi
        ;;
      apt)
        if have apt-file; then
          local out
          out="$(apt-file search "$cmd" 2>&1)"
          if [[ -z "$out" ]]; then
            PKG_LOOKUP["$cmd"]="no match (try: sudo apt-file update)"
          else
            PKG_LOOKUP["$cmd"]="$(printf '%s' "$out" | head -5)"
          fi
        else
          PKG_LOOKUP["$cmd"]="apt-file not installed — run: sudo apt install apt-file && sudo apt-file update"
        fi
        ;;
      zypper)
        if have zypper; then
          local out
          out="$(zypper what-provides "$cmd" 2>&1)"
          PKG_LOOKUP["$cmd"]="$(printf '%s' "$out" | head -8)"
        fi
        ;;
      *)
        PKG_LOOKUP["$cmd"]="unknown package manager — look this up manually"
        ;;
    esac
    [[ -z "${PKG_LOOKUP[$cmd]:-}" ]] && PKG_LOOKUP["$cmd"]="(lookup produced no output)"
  done
}

# ---------------------------------------------------------------------------
# Block A.6 — network
# ---------------------------------------------------------------------------

section_network() {
  if have ip; then
    LAN_IPS="$(ip -4 addr show 2>/dev/null | grep -oP '(?<=inet\s)\d+(\.\d+){3}' | grep -v '^127\.')"
    [[ -z "$LAN_IPS" ]] && LAN_IPS="(no non-loopback IPv4 address found)"
  else
    LAN_IPS="ip command not found"
  fi

  # Avoid interactive sudo prompts. `firewall-cmd --state` and `ufw status`
  # both need root, so lead with systemctl (works unprivileged) and only
  # use the detailed commands if they happen to succeed without a prompt.
  if have firewall-cmd; then
    if FIREWALL="$(firewall-cmd --state 2>&1)"; then
      : # got a real answer, use it as-is
    else
      FIREWALL="firewalld service: $(systemctl is-active firewalld 2>&1) (rule details need root — run: sudo firewall-cmd --state)"
    fi
  elif have ufw; then
    UFW_OUT="$(ufw status 2>&1)"
    if [[ "$UFW_OUT" != *"need to be root"* && "$UFW_OUT" != *"ERROR"* ]]; then
      FIREWALL="$UFW_OUT"
    else
      FIREWALL="ufw service: $(systemctl is-active ufw 2>&1) / $(systemctl is-enabled ufw 2>&1) (rule details need root — run: sudo ufw status)"
    fi
  elif have nft; then
    FIREWALL="nftables service: $(systemctl is-active nftables 2>&1) (rule details need root — run: sudo nft list ruleset)"
  else
    FIREWALL="no firewalld/ufw/nftables found"
  fi
}

# ---------------------------------------------------------------------------
# Block A.7 — terminal emulators and systemd --user
# ---------------------------------------------------------------------------

section_terminals() {
  local t found=()
  for t in konsole alacritty kitty gnome-terminal xterm foot; do
    have "$t" && found+=("$t")
  done
  if [[ "${#found[@]}" -eq 0 ]]; then
    TERMINALS="(none of the checked terminals found)"
  else
    TERMINALS="$(IFS=', '; echo "${found[*]}")"
  fi

  if have systemctl; then
    SYSTEMD_USER="$(run_dbus systemctl --user is-system-running)"
  else
    SYSTEMD_USER="systemctl not found"
  fi
}

# ---------------------------------------------------------------------------
# Block B.1 — display config backup (safe, only if kscreen-doctor present)
# ---------------------------------------------------------------------------

section_backup() {
  if ! have kscreen-doctor; then
    BACKUP_STATUS="skipped — kscreen-doctor not found on this machine"
    return
  fi

  local backup_dir="$HOME/display-backup"
  mkdir -p "$backup_dir"

  if timeout "$DBUS_TIMEOUT" kscreen-doctor -o >"$backup_dir/before.txt" 2>&1 && \
     timeout "$DBUS_TIMEOUT" kscreen-doctor -o -j >"$backup_dir/before.json" 2>&1; then
    if [[ -d "$HOME/.local/share/kscreen" ]]; then
      cp -r "$HOME/.local/share/kscreen" "$backup_dir/kscreen-config-backup" 2>/dev/null
    fi
    BACKUP_STATUS="saved to $backup_dir/ (before.txt, before.json, kscreen-config-backup/)"
  else
    BACKUP_STATUS="kscreen-doctor failed or timed out after ${DBUS_TIMEOUT}s (no session bus reachable?) — check $backup_dir/before.txt"
  fi
}

# ---------------------------------------------------------------------------
# run everything
# ---------------------------------------------------------------------------

section_session
section_distro
section_virt
section_gpu
section_dependencies
section_package_lookup
section_network
section_terminals
section_backup

# ---------------------------------------------------------------------------
# render output
# ---------------------------------------------------------------------------

TIMESTAMP="$(date '+%Y-%m-%d %H:%M:%S %Z')"
HOSTNAME_VAL="$(hostname 2>/dev/null || echo unknown)"

is_vm="false"
[[ "$VIRT_OUT" != "none" && "$VIRT_OUT" != *"not found"* ]] && is_vm="true"

echo "================================================================"
echo " Pre-flight research output — paste the block below into"
echo " RESEARCH.md (as a new Test Run section, or replace a template"
echo " one). Blocks C/D/E/F below are left blank — do those by hand"
echo " per research-checklist.md."
echo "================================================================"
echo
cat <<EOF
### Test Run: ${HOSTNAME_VAL} (auto-generated ${TIMESTAMP})

- Virtual Machine: ${is_vm}
- Session type (wayland/x11): ${SESSION_TYPE}
- Plasma version: ${PLASMA_VER} / ${KWIN_VER}
- Distro / package manager:
\`\`\`
${OS_RELEASE}
\`\`\`
  ${PKG_MGR_LINE}
- GPU / driver:
\`\`\`
${GPU_LINE}
${GLX_LINE}
\`\`\`
- \`systemd-detect-virt\` output: ${VIRT_OUT}
- VGA device (lspci): ${VGA_LINE}
- Hardware video encoding available (vainfo): ${HW_ENCODE}
- LAN IP:
\`\`\`
${LAN_IPS}
\`\`\`
- Firewall: ${FIREWALL}
- Terminal emulators available: ${TERMINALS}
- \`systemd --user\` works: ${SYSTEMD_USER}
- Display config backup (Block B.1): ${BACKUP_STATUS}
- Package names for missing pieces: see "Missing, and their package names" below
- **Block C — krfb-virtualmonitor** (manual — see research-checklist.md §Block C)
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
- **Block D — Browser path** (manual — see research-checklist.md §Block D)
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

## Already installed

EOF

for cmd in "${DEP_CMDS[@]}"; do
  printf '%-22s %s\n' "$cmd" "${DEP_STATUS[$cmd]}"
done
echo "python3 --version:     ${PY_VER}"

echo
echo "## Missing, and their package names"
echo
if [[ "${#MISSING_DEPS[@]}" -eq 0 ]]; then
  echo "- (nothing missing from the checked list)"
else
  for cmd in "${MISSING_DEPS[@]}"; do
    echo "- **${cmd}**:"
    echo '```'
    echo "${PKG_LOOKUP[$cmd]}"
    echo '```'
  done
fi

echo
echo "================================================================"
echo " Still manual (see research-checklist.md): Block 0, Block C,"
echo " Block D, Block E (if Path B), Block F."
echo "================================================================"
