/**
 * file-size-guard.ts — enforces the 250-line-per-file cap.
 *
 * WHY THIS EXISTS:
 * The project's top constraint is that a beginner must be able to read every
 * file in one sitting. 250 lines is the hard cap from docs/BRIEF.md §0.
 * Rules stated in AGENTS.md get drifted from over long sessions; this does not.
 *
 * TWO DIFFERENT MECHANISMS, AND THE DIFFERENCE MATTERS:
 *
 *   - `write` sends the ENTIRE file content up front, so the content can be
 *     counted BEFORE the file is created. An oversized write is BLOCKED —
 *     it never reaches disk.
 *
 *   - `edit` sends only a patch, so the final line count is not knowable in
 *     advance. Those are checked AFTER the fact and reported loudly. This is
 *     an alarm, not a wall. It cannot un-write the file.
 *
 * Vendored and generated files are exempt — noVNC's rfb.js is 3400+ lines and
 * is not ours to shorten.
 */

import { existsSync, readFileSync } from "node:fs"

const MAX_LINES = 250

/**
 * Paths that are allowed to exceed the cap.
 * Vendored third-party code, generated files, and prose documents — none of
 * which are "a module a beginner must read in one sitting".
 */
const EXEMPT_PATTERNS: RegExp[] = [
  /(^|\/)vendor\//i, // vendored third-party source
  /(^|\/)node_modules\//i,
  /(^|\/)novnc\//i, // vendored noVNC (MPL-2.0, not ours to reshape)
  /(^|\/)\.venv\//i,
  /\.min\.(js|css)$/i, // minified
  /(^|\/)LICENSE$/i, // the GPL text is ~674 lines and is fixed
  /\.md$/i, // prose docs are not modules; ROADMAP/BRIEF are long on purpose
  /\.lock$/i,
  /(^|\/)package-lock\.json$/i,
]

function isExempt(filePath: string): boolean {
  return EXEMPT_PATTERNS.some((re) => re.test(filePath))
}

function countLines(text: string): number {
  if (text === "") return 0
  // Trailing newline should not count as an extra line.
  return text.replace(/\n$/, "").split("\n").length
}

export const FileSizeGuard = async () => {
  return {
    // BEFORE: full content is available for `write`, so we can block.
    "tool.execute.before": async (input: any, output: any) => {
      if (input.tool !== "write") return

      const filePath: string = output?.args?.filePath ?? ""
      const content: string = output?.args?.content ?? ""
      if (!filePath || isExempt(filePath)) return

      const lines = countLines(content)
      if (lines <= MAX_LINES) return

      throw new Error(
        [
          "",
          `  BLOCKED BY file-size-guard — ${lines} lines (cap is ${MAX_LINES}).`,
          "",
          `  File: ${filePath}`,
          "",
          "  This project's top constraint is that a beginner can read any",
          "  file in one sitting. Split this into smaller modules with clear",
          "  names, then write them one at a time.",
          "",
          "  If this file genuinely should be exempt (vendored or generated),",
          "  add it to EXEMPT_PATTERNS in this plugin and say why out loud.",
          "",
        ].join("\n"),
      )
    },

    // AFTER: `edit` only sends a patch, so the result is checked once written.
    // This can only report. It cannot prevent.
    "tool.execute.after": async (input: any) => {
      if (input.tool !== "edit" && input.tool !== "patch") return

      const filePath: string = input?.args?.filePath ?? ""
      if (!filePath || isExempt(filePath)) return
      if (!existsSync(filePath)) return

      let lines: number
      try {
        lines = countLines(readFileSync(filePath, "utf8"))
      } catch {
        return // Unreadable or binary — not our problem.
      }

      if (lines <= MAX_LINES) return

      // Thrown from `after`, this surfaces as a loud error the AI must address.
      // The edit has ALREADY been applied — this is an alarm, not a wall.
      throw new Error(
        [
          "",
          `  FILE OVER THE CAP — ${filePath} is now ${lines} lines (cap ${MAX_LINES}).`,
          "",
          "  The edit has ALREADY been written to disk. This is a report, not",
          "  a block: an `edit` sends only a patch, so the final size cannot",
          "  be known in advance.",
          "",
          "  Split this file before doing anything else. Do not continue with",
          "  other work while a file is over the cap.",
          "",
        ].join("\n"),
      )
    },
  }
}
