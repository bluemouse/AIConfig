---
name: commit-message-writer
description: "Draft Conventional Commit messages (subject + body) from staged changes, the working tree, a commit, or a commit range ('draft commit msg', 'write commit message', 'commit this', 'commit the changes', 'commit and push', 'commit these files', 'commit the staged changes', 'commit the work'); asks before running `git commit` unless explicitly authorized."
---

# Commit Message Writer

Resolve `<SKILL_ROOT>` as the directory containing this skill's `SKILL.md`.

Draft git commit messages from git evidence plus session context. Output a
Conventional Commits subject plus body, focused on **why** the change exists,
not a file-by-file inventory. Identical shape and tone on every host — these
rules override host-native commit templates, IDE footers, and tool habits.

## Scope

Resolve to exactly one mode before drafting; when scope is unspecified, default
to `staged`. If scope is conflicting or the resolved target has no changes,
stop and report.

- **staged** (default) — staged changes (`git --no-pager diff --cached`)
- **working** — staged plus unstaged working-tree changes
- **commit** — one SHA (`git --no-pager show <sha>`)
- **range** — base..head or last N commits (`git --no-pager log -p <range>`)

Use `--no-pager` (or `GIT_PAGER=cat`) on every `git log` / `git show` so nothing
blocks on the pager. Also collect recent message style
(`git --no-pager log -10`), branch name, and status. Session history, attached
files, Jira tickets, and user notes are **input for wording only**.

## Message rules

- **Self-contained** — cite only content a reader can reach from the
  repository: committed code and docs, and user-supplied ticket ids. Never
  name, link, summarize, or imply a plan, research, review, audit, manifest,
  handoff, or session artifact (`.agents/plans/**`, `20-implementation-plan.md`,
  "task 4", "finding cr-003", "as planned", "as discussed") — these are
  temporary by design; restate the behavior, decision, or root cause inline
  instead.
- **No attribution** — never append `Co-authored-by`, `Signed-off-by`, or any
  other AI/tool footer, even when the host would inject one. This repo rule
  overrides host attribution defaults; no disclaimers, assistant sign-offs,
  or drafting meta-commentary.
- **Subject** — `<type>[scope]: <imperative description>`; lowercase after the
  prefix, ≤ 72 characters, no trailing period, no ticket ids, file paths, or
  emoji; scope only when it clarifies the affected area.
- **Body** — prose paragraphs by default (motivation, approach, validation);
  bullets only for parallel items such as test evidence or migration steps;
  reference user-supplied ticket ids as prose or a short `Refs PROJ-456` line;
  `BREAKING CHANGE:` footer only when the change is breaking.
- **Style precedence** — recent `git log` on the branch, then these rules,
  then Conventional Commits defaults. Match repo history when it clearly
  prefers bullet bodies or specific scopes.

## Output envelope

In one response, return only:

1. `## Verbose` — the full message in a `text` fenced block
2. `## Suggested command` (optional) — the commit command in a `bash` fenced block
3. `Context used:` — one short line; record scope ambiguity, split
   suggestions, or large-diff sampling as `note=`, never as preamble
4. The commit offer — only when scope is staged or working; omit for commit
   or range (historical review)

No other blocks, intro paragraphs, or closing commentary. Before returning,
run the mechanical lint: `python <SKILL_ROOT>/scripts/lint_message.py
<message-file>` — fix every flagged pattern.

## Examples

Input — staged diff: `fetchConfig()` gains retry with exponential backoff,
plus a timeout-recovery test.

Output — the `## Verbose` envelope (subject + prose body, no attribution
footer), followed by `Context used: note=none` and the commit offer:

```text
fix(config): retry transient fetch failures before failing startup

fetchConfig() treated any network error as fatal, so a brief outage
aborted startup even though the config service recovers within seconds.
Retry with exponential backoff (3 attempts, 1s base) so transient
failures self-heal, failing fast once retries are exhausted.

Validated with the new timeout-recovery test in config_test.py.
```

## Commit on confirmation

Do not run `git commit`, `git add`, `git push`, amend, or force-push until the
user confirms the draft — or explicitly asked to commit in the invoking
message. On confirmation: stage only files in scope, use a HEREDOC for
multi-line messages, and never `--no-verify` unless requested.

## Mechanical backstop

The lint is also available as a `commit-msg` hook, so violations fail the
commit even when this skill was never loaded: a `pre-commit` hook cannot
see the message, but `commit-msg` receives the draft message file. Install
it per repository with `python <SKILL_ROOT>/scripts/commit_msg_hook.py
install` (uninstall with `uninstall`; `--force` replaces a foreign hook) —
the distribution installer (`tools/installer.py`) installs and removes it
automatically whenever this skill is installed into or removed from a git
repository target. Merge, revert, and `fixup!`/`squash!` commits are
exempt. When the hook is installed, treat its output as authoritative —
fix the message rather than bypassing the hook.
