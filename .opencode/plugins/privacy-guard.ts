/**
 * privacy-guard.ts — stops personal data reaching git history.
 *
 * WHY THIS EXISTS:
 * Git history is permanent. A private repo that later goes public exposes its
 * whole history at once, and docs/BRIEF.md §6.9 forbids rewriting history on
 * main — so anything committed is committed forever. This already happened
 * once: the M1 research script wrote a real LAN IP, hostname and /home/<user>
 * straight into RESEARCH.md (see docs/DECISIONS.md D15).
 *
 * WHAT IT DOES:
 *   1. Blocks writing/editing content containing machine-identifying data or
 *      credential-shaped strings.
 *   2. Blocks `git commit` / `git push` when the staged diff contains them,
 *      one file at a time, so an EXEMPT path can be skipped correctly (a
 *      single match anywhere in the whole diff used to block the entire
 *      commit even if it came from an exempt file).
 *
 * The rule patterns themselves live in privacy-rules.ts — split out purely
 * to keep this file under the project's 200-line cap.
 *
 * HONEST LIMITS:
 *   - Inspects text only. Base64 blobs, archives and images pass through.
 *   - Bypassable via `sh -c` or shell variables, like any string-matching
 *     guard. It catches mistakes, not a determined attempt.
 *   - GitHub secret scanning does NOT run on private repos without Advanced
 *     Security, so this is the only automated net here.
 *   - Plugins load at STARTUP. Restart opencode after editing this file.
 */

import { execSync } from "node:child_process"
import { RULES, type Rule } from "./privacy-rules"

/**
 * Paths where a match is expected and harmless.
 *
 * Vendored third-party source is exempt: our string patterns can't tell a
 * local variable from a real credential, and this is code we didn't write
 * and shouldn't rewrite to satisfy a scanner — same reasoning as
 * file-size-guard.ts's novnc/ exemption. Concretely: noVNC's own
 * Diffie-Hellman code has a local variable literally named `secret`
 * (core/crypto/dh.js) — that's cryptography terminology, not a leak.
 */
const EXEMPT = [
  /(^|\/)\.opencode\/plugins\/privacy-(guard|rules)\.ts$/, // describes the patterns
  /(^|\/)\.git\//,
  /(^|\/)\.venv\//,
  /(^|\/)node_modules\//,
  /(^|\/)src\/monlet\/capture\/novnc\//,
]

function isExempt(filePath: string): boolean {
  return EXEMPT.some((re) => re.test(filePath))
}

function firstMatch(text: string): Rule | undefined {
  return RULES.find((r) => r.pattern.test(text))
}

function refuse(where: string, rule: Rule, sample: string): never {
  throw new Error(
    [
      "",
      `  BLOCKED BY privacy-guard — ${where} contains ${rule.label}.`,
      "",
      `  Matched: ${sample.slice(0, 80)}`,
      "",
      `  ${rule.hint}`,
      "",
      "  Git history is permanent, and this repo may become public. Anything",
      "  committed is committed forever — see docs/DECISIONS.md D15.",
      "",
    ].join("\n"),
  )
}

/**
 * Split a `git diff --unified=0` into per-file chunks, keyed by the "b/"
 * (post-change) path. Needed so EXEMPT can apply per-file instead of to the
 * whole staged diff at once — otherwise one exempt vendored file's match
 * would either wrongly block everything, or an exemption would wrongly let
 * a real leak through in a different, non-exempt file in the same commit.
 */
function splitDiffByFile(diff: string): Map<string, string> {
  const files = new Map<string, string>()
  let currentPath = ""
  let currentLines: string[] = []

  for (const line of diff.split("\n")) {
    const header = line.match(/^diff --git a\/.+ b\/(.+)$/)
    if (header) {
      if (currentPath) files.set(currentPath, currentLines.join("\n"))
      currentPath = header[1]
      currentLines = []
      continue
    }
    if (currentPath) currentLines.push(line)
  }
  if (currentPath) files.set(currentPath, currentLines.join("\n"))
  return files
}

export const PrivacyGuard = async () => {
  return {
    "tool.execute.before": async (input: any, output: any) => {
      const args = output?.args ?? {}

      // --- 1. Content being written to a file ---
      if (input.tool === "write" || input.tool === "edit" || input.tool === "patch") {
        const filePath: string = args.filePath ?? ""
        if (isExempt(filePath)) return

        const text = [args.content, args.newString, args.patch]
          .filter((v) => typeof v === "string")
          .join("\n")
        if (!text) return

        const rule = firstMatch(text)
        if (rule) {
          const m = text.match(rule.pattern)
          refuse(`the content being written to ${filePath}`, rule, m?.[0] ?? "")
        }
        return
      }

      // --- 2. Commits and pushes: inspect what is actually staged ---
      if (input.tool !== "bash") return
      const command: string = args.command ?? ""
      if (!/\bgit\s+(commit|push)\b/.test(command)) return

      let staged = ""
      try {
        staged = execSync("git diff --cached --unified=0", {
          encoding: "utf8",
          maxBuffer: 20 * 1024 * 1024,
          stdio: ["ignore", "pipe", "ignore"],
        })
      } catch {
        return // Not a git repo, or nothing staged. Let git report it.
      }

      for (const [filePath, fileDiff] of splitDiffByFile(staged)) {
        if (isExempt(filePath)) continue

        // Only look at added lines. Removed lines are what a scrub looks
        // like, and blocking those would prevent committing the fix.
        const added = fileDiff
          .split("\n")
          .filter((l) => l.startsWith("+") && !l.startsWith("+++"))
          .join("\n")
        if (!added.trim()) continue

        const rule = firstMatch(added)
        if (rule) {
          const m = added.match(rule.pattern)
          refuse(`the staged diff (${filePath})`, rule, m?.[0] ?? "")
        }
      }
    },
  }
}
