/**
 * display-guard.ts — the most important safety mechanism in this project.
 *
 * WHAT A PLUGIN IS (plain language):
 * This file runs inside opencode, not inside monlet. It is never shipped to
 * users and does nothing when the app runs. It exists only to police the AI
 * during development sessions.
 *
 * The mechanism is one hook: "tool.execute.before". Before opencode runs any
 * tool, it calls this function. IF THIS FUNCTION THROWS, THE TOOL CALL NEVER
 * HAPPENS. That is what makes this a wall rather than a suggestion — the AI
 * gets no say in it.
 *
 * WHAT IT DOES:
 * Blocks any shell command that MUTATES display state unless a display
 * snapshot already exists on disk. Read-only commands are always allowed —
 * `kscreen-doctor -o` is how snapshots get made in the first place, so
 * blocking it would break the entire safety story.
 *
 * HONEST LIMITS — READ THESE:
 *   1. This inspects the command string. It can be bypassed by `eval`,
 *      `sh -c`, a shell variable, or a wrapper script. It guards against
 *      drift and mistakes. IT IS NOT A SECURITY BOUNDARY.
 *   2. It only sees commands run through opencode. Commands the human types
 *      in their own terminal are not affected.
 *   3. Plugins load at STARTUP. After editing this file, opencode must be
 *      restarted or the change is not active.
 *
 * Verify it works — do not take anyone's word for it. See docs/ROADMAP.md M2.
 */

import { existsSync, readdirSync } from "node:fs"
import { homedir } from "node:os"
import { join } from "node:path"

/**
 * Commands that CHANGE the display. Each is a regex tested against the whole
 * command string, so a mutation hidden after `&&` or `;` is still caught.
 */
const MUTATING_PATTERNS: Array<{ pattern: RegExp; label: string }> = [
  // `kscreen-doctor output.HDMI-A-1.mode.1920x1080@60` and friends.
  // Matches `output.` or `output ` after the command name.
  {
    pattern: /kscreen-doctor\s+[^|;&]*output[.\s]/i,
    label: "kscreen-doctor changing an output",
  },
  // Creates a virtual monitor. Always a mutation.
  {
    pattern: /krfb-virtualmonitor/i,
    label: "krfb-virtualmonitor (creates a virtual output)",
  },
  // X11 mode-setting. This project is Wayland-only, so these should never
  // appear at all — but if they do, they are display mutations.
  { pattern: /xrandr\s+[^|;&]*--newmode/i, label: "xrandr --newmode" },
  { pattern: /xrandr\s+[^|;&]*--addmode/i, label: "xrandr --addmode" },
  { pattern: /xrandr\s+[^|;&]*--output/i, label: "xrandr --output" },
]

/**
 * Read-only commands that must ALWAYS be allowed, even with no snapshot.
 * These are how a snapshot gets created, so blocking them would be circular.
 */
const ALWAYS_ALLOWED: RegExp[] = [
  // `kscreen-doctor -o` / `-o -j` / `--outputs`, with nothing after it that
  // looks like an assignment. Listing outputs never changes anything.
  /^\s*kscreen-doctor\s+(-o|--outputs)(\s+(-j|--json))?\s*$/i,
]

/** Places a display snapshot may live. Any one of these is enough. */
function snapshotLocations(): string[] {
  const home = homedir()
  const uid = typeof process.getuid === "function" ? process.getuid() : ""
  return [
    // The app's own state file (exists from M3 onward).
    join(home, ".local", "state", "monlet", "state.json"),
    `/run/user/${uid}/monlet/state.json`,
    // The pre-flight research backup. This already exists, which is what
    // solves the chicken-and-egg problem before any app code is written.
    join(home, "display-backup"),
  ]
}

/** True if any snapshot location exists and is non-empty. */
function snapshotExists(): boolean {
  for (const path of snapshotLocations()) {
    if (!existsSync(path)) continue
    try {
      // A directory only counts if it actually has something in it. An empty
      // ~/display-backup/ is not a safety net.
      if (readdirSync(path).length > 0) return true
    } catch {
      // Not a directory — it is a file, and it exists. Good enough.
      return true
    }
  }
  return false
}

export const DisplayGuard = async () => {
  return {
    "tool.execute.before": async (input: any, output: any) => {
      if (input.tool !== "bash") return

      const command: string = output?.args?.command ?? ""
      if (!command.trim()) return

      // Read-only commands short-circuit before any other check.
      if (ALWAYS_ALLOWED.some((re) => re.test(command))) return

      const hit = MUTATING_PATTERNS.find((m) => m.pattern.test(command))
      if (!hit) return

      if (snapshotExists()) return // Snapshot on disk — mutation permitted.

      throw new Error(
        [
          "",
          "  BLOCKED BY display-guard — no display snapshot found on disk.",
          "",
          `  Command:  ${command}`,
          `  Matched:  ${hit.label}`,
          "",
          "  This command can change the display configuration, and there is",
          "  currently no snapshot to recover from if it goes wrong.",
          "",
          "  Take a snapshot first (this command is always allowed):",
          "",
          "      mkdir -p ~/display-backup",
          "      kscreen-doctor -o    > ~/display-backup/before.txt",
          "      kscreen-doctor -o -j > ~/display-backup/before.json",
          "",
          "  Snapshot must come BEFORE the mutation, never after.",
          "  See .opencode/skills/display-safety/SKILL.md",
          "",
        ].join("\n"),
      )
    },
  }
}
