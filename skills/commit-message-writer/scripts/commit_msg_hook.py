#!/usr/bin/env python3
"""Install, remove, or run the commit-msg hook for commit-message-writer.

A `pre-commit` hook cannot lint the message — it runs before the message
exists. This installs a `commit-msg` hook instead: git hands it the draft
message file, and the hook runs the same mechanical lint as
`lint_message.py`, failing the commit on violations. Merge, revert, and
`fixup!`/`squash!` commits are exempt (their messages are generated or
target autosquash). The hook stub never embeds the lint rules; it locates
`lint_message.py` via the path recorded at install time, then via the
skill's installed location relative to the repository, so distributed
installs keep working and rule changes need no hook regeneration.

Usage:
    python <SKILL_ROOT>/scripts/commit_msg_hook.py install [--force] [--root DIR]
    python <SKILL_ROOT>/scripts/commit_msg_hook.py uninstall [--root DIR]
    python <SKILL_ROOT>/scripts/commit_msg_hook.py lint <message-file>

Exit codes:
    0 — success (or message passes the lint)
    1 — lint violations found
    2 — usage error, not a git repository, or refused to overwrite a
        foreign hook (pass --force to replace it)
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

MARKER = "Installed by the commit-message-writer skill"
_STUB_TEMPLATE = """\
#!/bin/sh
# {marker}.
# Lints the commit message with the skill's mechanical lint before the
# commit is created; merge, revert, and fixup!/squash! commits are exempt.
# Regenerate: python scripts/commit_msg_hook.py install   (in the skill package)
# Remove:     python scripts/commit_msg_hook.py uninstall
set -u
MSG_FILE="${{1:?usage: commit-msg <message-file>}}"

if git rev-parse -q --verify MERGE_HEAD >/dev/null 2>&1 \\
    || git rev-parse -q --verify REVERT_HEAD >/dev/null 2>&1; then
    exit 0
fi
read -r FIRST_LINE < "$MSG_FILE" || FIRST_LINE=""
case "$FIRST_LINE" in
    "fixup! "*|"squash! "*) exit 0 ;;
esac

RECORDED="__CMW_LINT_PATH__"
GIT_TOPLEVEL="$(git rev-parse --show-toplevel 2>/dev/null || true)"
GIT_COMMON="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)"
FOUND=""
for CAND in "$RECORDED" \\
    "$GIT_TOPLEVEL/.agents/skills/commit-message-writer/scripts/lint_message.py" \\
    "$GIT_COMMON/../.agents/skills/commit-message-writer/scripts/lint_message.py"; do
    if [ -n "$CAND" ] && [ -f "$CAND" ]; then
        FOUND="$CAND"
        break
    fi
done
if [ -z "$FOUND" ]; then
    echo "commit-msg hook: lint_message.py not found (expected .agents/skills/commit-message-writer)." >&2
    echo "Reinstall the skill package, or remove this hook: python skills/commit-message-writer/scripts/commit_msg_hook.py uninstall" >&2
    exit 1
fi
PY="$(command -v python3 || command -v python || true)"
if [ -z "$PY" ]; then
    echo "commit-msg hook: no python3 on PATH" >&2
    exit 1
fi
exec "$PY" "$FOUND" "$MSG_FILE"
"""


def build_stub(lint_path: Path) -> str:
    """Return the hook script text, pointing first at the given lint path."""
    return _STUB_TEMPLATE.replace("__CMW_LINT_PATH__", str(lint_path)).format(
        marker=MARKER
    )


def _git_common_dir(root: Path) -> Path:
    """Absolute path of the common .git dir for the repo containing root."""
    for args in (
        ["rev-parse", "--path-format=absolute", "--git-common-dir"],
        ["rev-parse", "--git-common-dir"],  # git < 2.31
    ):
        proc = subprocess.run(
            ["git", "-C", str(root), *args], capture_output=True, text=True
        )
        if proc.returncode == 0:
            path = Path(proc.stdout.strip())
            # Relative output is relative to root (git ran with -C root).
            return path if path.is_absolute() else (root / path).resolve()
    raise SystemExit(f"ERROR: not a git repository: {root}")


def hook_path(root: Path) -> Path:
    return _git_common_dir(root) / "hooks" / "commit-msg"


def install(root: Path, lint_path: Path, force: bool) -> int:
    hook = hook_path(root)
    hook.parent.mkdir(parents=True, exist_ok=True)
    if hook.exists() and MARKER not in hook.read_text(encoding="utf-8"):
        if not force:
            print(
                f"ERROR: {hook} already exists and is not this skill's hook; "
                "pass --force to replace it",
                file=sys.stderr,
            )
            return 2
    hook.write_text(build_stub(lint_path), encoding="utf-8")
    hook.chmod(0o755)
    print(f"Installed commit-msg hook: {hook}")
    return 0


def uninstall(root: Path) -> int:
    hook = hook_path(root)
    if not hook.exists():
        print(f"No commit-msg hook at {hook}")
        return 0
    if MARKER not in hook.read_text(encoding="utf-8"):
        print(f"ERROR: {hook} is not this skill's hook; not removing it", file=sys.stderr)
        return 2
    hook.unlink()
    print(f"Removed commit-msg hook: {hook}")
    return 0


def lint(message_file: Path) -> int:
    """Delegate to lint_message.py — it owns the reporting logic."""
    lint_script = Path(__file__).resolve().parent / "lint_message.py"
    os.execv(sys.executable, [sys.executable, str(lint_script), str(message_file)])


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__, file=sys.stderr)
        return 2
    command, rest = argv[0], argv[1:]
    if command == "lint":
        if len(rest) != 1:
            print("ERROR: lint takes exactly one message file", file=sys.stderr)
            return 2
        return lint(Path(rest[0]))
    if command not in ("install", "uninstall"):
        print(f"ERROR: unknown command {command!r}", file=sys.stderr)
        print(__doc__, file=sys.stderr)
        return 2
    force = False
    root = Path.cwd()
    args = iter(rest)
    for arg in args:
        if arg == "--force":
            force = True
        elif arg == "--root":
            value = next(args, None)
            if value is None:
                print("ERROR: --root requires a directory path", file=sys.stderr)
                return 2
            root = Path(value)
        else:
            print(f"ERROR: unknown option {arg!r}", file=sys.stderr)
            return 2
    if command == "install":
        return install(root, Path(__file__).resolve().parent / "lint_message.py", force)
    return uninstall(root)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
