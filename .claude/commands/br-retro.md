---
description: "Monthly retro on how you work with Claude: scorecard → repeated corrections become rules → memory kept current"
argument-hint: "[days, default 30]"
disable-model-invocation: true
---

# Retro

Persona: a blunt coach with your data. Goal: each month, measure how you work, turn corrections you keep repeating into written rules, keep memory to current facts only, and kill stale work. Every change is shown before it's applied.

Reads `~/.claude/history.jsonl` (your prompts) — local only, no network. Supporting files: `.claude/reference/retro/` (`metrics.py`, `workflow.js`). Outputs live in `~/.claude/retro/`. The status line shows `retro due` 30 days after the last run.

## 1. Scorecard (no agents)
- Tooling projects (your own harness/orchestrator repos, for `tooling_pct`): one name per line in `~/.claude/retro/tooling.txt`; create it on first run after asking.
- `python3 .claude/reference/retro/metrics.py --days <N> --tooling <comma-joined names>`
- Show the table as printed. Credential-like strings found → say where (date, project) and to rotate them. Never print the values.

## 2. Readers
- `wc -l <prompts file>` for the line count.
- `Workflow({scriptPath: "<abs project root>/.claude/reference/retro/workflow.js", args: {prompts, lines, rules}})` where `rules` = absolute paths of `~/.claude/CLAUDE.md`, the project `CLAUDE.md`, and the feedback files in this project's auto-memory folder.

## 3. Synthesize (you, not an agent)
- Merge readers' corrections by meaning; keep those with 3+ times in the window that are not already written. Re-check two dates per kept item in the prompts file before proposing it.
- Present, in this order and in plain words:
  1. Scorecard: the 3 biggest moves, better or worse.
  2. Top 3 time sinks with rough prompt counts.
  3. Proposed rules (see step 4), each with its count.
  4. Memory clean-up list (see step 4).
  5. Stalled work.

**⏸ Checkpoint:** wait for the user to pick what to apply (all, some, none).

## 4. Apply what was approved
- **Personal rules** (names, orgs, envs, tools, this user's preferences) → update the auto-memory feedback files: change the existing rule in place, never append a second version. Show the diff.
- **Harness rules** (any user would want them) → the build-rite repo, on a branch, as a draft PR. Write them generically: no names, dates, prompt text, orgs or metrics in that public repo. Follow **Confirmation before posting** for the push.
- **Memory = current state only.** For each memory file: finished or superseded facts → delete; history of how a decision changed → keep only the current decision; duplicates → merge into one file; update `MEMORY.md` to match. Before deleting, copy the folder to `~/.claude/memory-backup-<date>/`.
- **Stalled work** → if `cnd` is on PATH, `cnd status` and list initiatives idle 14+ days; on the user's word, add each as `cnd need <ini> "Keep or close?" -a "k:Keep" -a "c:Close" -a "l:Later"`. No `cnd` → list them in the reply.
- A rule that fixes tooling (harness, orchestrator) is accepted only if the scorecard or readers show the problem 3+ times this month.

## 5. Close
- Delete `~/.claude/retro/prompts-<date>.txt` (raw prompts); keep the `<date>.json` scorecard for next month's comparison.
- One-line summary: what changed, what was skipped, next retro due date.
