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
 *   2. Blocks `git commit` / `git push` when the staged diff contains them.
 *
 * NOTE ON ITS OWN PRIVACY:
 * This file must not itself contain the LAN IP or username it protects — that
 * would defeat the purpose. Machine-specific values are read from environment
 * variables and fall back to detecting them at runtime. Generic patterns
 * (private IP ranges, /home/<anything>, key headers) are hardcoded because
 * they reveal nothing.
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
import { homedir, hostname, userInfo } from "node:os"

type Rule = { pattern: RegExp; label: string; hint: string }

/** Build the rule list. Machine-specific values come from the environment. */
function buildRules(): Rule[] {
  const rules: Rule[] = [
    // ---- Credential shapes. These are never acceptable in a commit. ----
    {
      pattern: /-----BEGIN[ A-Z]*PRIVATE KEY-----/,
      label: "a private key block",
      hint: "Never commit private keys. Rotate it if it was ever real.",
    },
    {
      pattern: /\bgh[pousr]_[A-Za-z0-9]{20,}\b/,
      label: "a GitHub token",
      hint: "Revoke it immediately at github.com/settings/tokens.",
    },
    {
      pattern: /\bAKIA[0-9A-Z]{16}\b/,
      label: "an AWS access key ID",
      hint: "Revoke it in the AWS console.",
    },
    {
      pattern: /\bxox[baprs]-[A-Za-z0-9-]{10,}\b/,
      label: "a Slack token",
      hint: "Revoke it.",
    },
    {
      pattern:
        /\b(password|passwd|secret|api[_-]?key|access[_-]?token)\s*[:=]\s*["']?(?!CHANGEME|<|\$|\{|example|placeholder|your[_-])[^\s"',;]{6,}/i,
      label: "a hardcoded password or secret",
      hint: "Use a placeholder like CHANGEME, or read it from config at runtime.",
    },

    // ---- Machine-identifying data. Generic patterns, no personal values. ----
    {
      // Private IPv4 ranges. Public IPs are not matched — those are usually
      // documentation examples and blocking them causes false positives.
      pattern:
        /\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b/,
      label: "a private LAN IP address",
      hint: "Replace with 192.168.X.X — the convention already used in RESEARCH.md.",
    },
    {
      // Any real home path, not just this machine's.
      pattern: /\/home\/(?!<|\$|user\b|youruser\b|username\b)[a-z_][a-z0-9_-]*/i,
      label: "a /home/<user> path (leaks a username)",
      hint: "Replace with ~ or $HOME.",
    },
    {
      pattern: /\b(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\b/,
      label: "a MAC address",
      hint: "Remove it — it uniquely identifies hardware.",
    },
  ]

  // This machine's hostname and username, read at runtime so they are not
  // written down here. MONLET_PRIVACY_EXTRA can add comma-separated terms.
  const dynamic: string[] = []

  try {
    const h = hostname()
    if (h && h.length > 3 && !/^(localhost|archlinux)$/i.test(h)) dynamic.push(h)
  } catch {
    /* hostname unavailable — skip */
  }

  try {
    const u = userInfo().username
    // Only guard usernames long enough not to cause constant false positives.
    if (u && u.length > 3 && !/^(root|user|admin)$/i.test(u)) dynamic.push(u)
  } catch {
    /* userInfo unavailable — skip */
  }

  for (const term of (process.env.MONLET_PRIVACY_EXTRA ?? "").split(",")) {
    const t = term.trim()
    if (t.length > 2) dynamic.push(t)
  }

  for (const term of dynamic) {
    const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
    rules.push({
      pattern: new RegExp(`\\b${escaped}\\b`, "i"),
      label: "this machine's hostname or username",
      hint: "Replace with a generic placeholder such as <distro>-desktop.",
    })
  }

  return rules
}

const RULES = buildRules()

/** Paths where a match is expected and harmless. */
const EXEMPT = [
  /(^|\/)\.opencode\/plugins\/privacy-guard\.ts$/, // this file describes the patterns
  /(^|\/)\.git\//,
  /(^|\/)\.venv\//,
  /(^|\/)node_modules\//,
]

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

export const PrivacyGuard = async () => {
  return {
    "tool.execute.before": async (input: any, output: any) => {
      const args = output?.args ?? {}

      // --- 1. Content being written to a file ---
      if (input.tool === "write" || input.tool === "edit" || input.tool === "patch") {
        const filePath: string = args.filePath ?? ""
        if (EXEMPT.some((re) => re.test(filePath))) return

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

      // Only look at added lines. Removed lines are what a scrub looks like,
      // and blocking those would prevent committing the fix.
      const added = staged
        .split("\n")
        .filter((l) => l.startsWith("+") && !l.startsWith("+++"))
        .join("\n")
      if (!added.trim()) return

      const rule = firstMatch(added)
      if (rule) {
        const m = added.match(rule.pattern)
        refuse("the staged diff", rule, m?.[0] ?? "")
      }
    },
  }
}
