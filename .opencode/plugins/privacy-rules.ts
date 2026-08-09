/**
 * privacy-rules.ts — the pattern list privacy-guard.ts enforces.
 *
 * Split out of privacy-guard.ts purely to keep both files under the
 * project's 200-line cap (AGENTS.md). Import RULES and Rule from here;
 * nothing about the split changes behavior.
 *
 * NOTE ON ITS OWN PRIVACY:
 * This file must not itself contain the LAN IP or username it protects —
 * that would defeat the purpose. Machine-specific values are read from
 * environment variables and detected at runtime. Generic patterns (private
 * IP ranges, /home/<anything>, key headers) are hardcoded because they
 * reveal nothing.
 */

import { hostname, userInfo } from "node:os"

export type Rule = { pattern: RegExp; label: string; hint: string }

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

export const RULES = buildRules()
