# SESSION-PROMPTS.md — how to start a session

> **For the human, not the AI.** Short prompts that point at files on disk.
>
> Salvaged from the pre-M2 `START-HERE.md` and **corrected for opencode**. The
> original was written for Claude Code and referenced commands that do not
> exist in this harness (`/rewind`, `/btw`, `/rename`, `claude --resume`) and
> a hook system this project does not use. Do not resurrect it.

---

## The rule that matters most

**Do not paste the brief into a prompt.** Point at it instead.

`docs/BRIEF.md` is ~990 lines. Pasting it buries the important rules in the
middle of the context window, which is exactly where models attend worst. The
AI can read your repo — tell it *which file* to read.

Files on disk first. Short prompts that point at them.

---

## Every build session

```
Read @docs/ROADMAP.md. Where are we, and what's the next unchecked item?
```

Let it answer. Then:

```
Implement <that item>. Use plan mode first. Tests before implementation.
Show me the failing tests before you write any code.
```

At the end:

```
Update the roadmap: tick only what I verified, refresh the "where I am right
now" block, append one honest line to the session log. Commit.
```

Then start a fresh session.

---

## Starting a milestone

```
Read @docs/ROADMAP.md. We're starting M<n>.

Use plan mode. Propose the scaffolding — one line per file, and tell me what
each one is for in plain language.

Do not create anything until I approve.
```

---

## Things worth knowing in opencode

**Plan mode makes the AI read-only.** It explores and proposes without touching
your source. Use it at the start of every module. Toggle with `Tab`, or `/plan`.

**Start a fresh session between modules.** Long contexts degrade — models attend
poorly to the middle of a long window. Finish a module, commit, update the
roadmap, then start clean. Prefer a fresh session over compaction: a file on
disk beats a summary in context.

**`/undo` reverts changes made through the edit tools.** `/redo` reapplies them.

**⚠️ `/undo` will not save your display.** It tracks *file edits*, not changes
made by Bash commands or external processes. Every display change in this
project happens through Bash. So `/undo` undoes code, never display state.

> **The only things that restore your display are `monlet --recover` and the
> snapshot file.**

**`Esc` stops it mid-action** without losing context. Use it the moment
something looks wrong, not three steps later.

**Use subagents for exploration** — *"use a subagent to investigate X."* They
read files in a separate context and report back a summary, so digging around
does not eat your main conversation.

**Emphasis works.** `IMPORTANT` and `YOU MUST` measurably improve adherence for
rules you care most about. Used sparingly in `AGENTS.md`; add more if you find a
rule being ignored.

**If a rule keeps getting ignored, the file is too long.** Prune it — or convert
the rule into a **plugin** (`.opencode/plugins/*.ts`), which cannot be ignored
at all. That is the difference between a rule the AI is asked to follow and one
it physically cannot break.

---

## The three layers of instruction, and which actually enforces

| Layer | File | Enforcement |
|---|---|---|
| Always-on rules | `AGENTS.md` | **Soft** — read every session, may still drift |
| On-demand detail | `.opencode/skills/<name>/SKILL.md` | **Soft**, loaded only when relevant |
| Hard rules | `.opencode/plugins/*.ts` | **Hard — runs regardless of what the AI decides** |

Instruction files are *context*, not configuration. To make something
impossible rather than discouraged, it has to be a plugin.

**Plugins load at startup.** If you add or change one, **restart opencode** or
it is not active — and a guard you believe is running but is not is worse than
no guard at all.
