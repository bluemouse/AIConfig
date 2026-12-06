#!/usr/bin/env python3
"""
Install or uninstall portable skills, agents, commands, and guidelines
from this repo into another project.

Copies the single-root layout from AIConfig into a target project root:
skills and command-skills live under .agents/ (they
share the .agents/skills/ namespace; commands carry
disable-model-invocation: true), and each skill install creates the Claude
Code bridge symlink .claude/skills -> ../.agents/skills. Agents distribute as
two real copies (.claude/agents/<name>.md and .github/agents/<name>.agent.md).
Behavioral guidelines install as skills: the source guidelines/<name>.md is
wrapped into the skill package .agents/skills/guidelines-<name>/SKILL.md with
`name: guidelines-<name>` frontmatter injected at install time, so guidelines
load through ordinary skill discovery in the target.
--purge-legacy removes a target's pre-single-root leftovers (.ai/, the
.cursor/ skills/commands/agents wrapper dirs, .github/prompts/, .github/skills/,
.claude/commands/, .agents/guidelines/ (pre-skill-layout guideline files), and
.claude/skills/ when it is a real directory) before installing.

Examples:
    python tools/installer.py /path/to/other-project
    python tools/installer.py /path/to/other-project --skills cpp-coding vulkan-dev
    python tools/installer.py /path/to/other-project --commands commit
    python tools/installer.py /path/to/other-project --bundles core-dev-workflow
    python tools/installer.py /path/to/other-project --bundles extended-dev-workflow --override
    python tools/installer.py /path/to/other-project --bundles core-dev-workflow --skills cpp-coding
    python tools/installer.py /path/to/other-project --bundles target-bundle
    python tools/installer.py /path/to/other-project --guidelines coding-behavior
    python tools/installer.py /path/to/other-project --dev-workflow
    python tools/installer.py /path/to/other-project --dev-workflow --uninstall
    python tools/installer.py /path/to/other-project --agents my-agent --uninstall
    python tools/installer.py /path/to/other-project --commands commit --uninstall
    python tools/installer.py /path/to/other-project --purge-legacy
    python tools/installer.py   # GUI when no arguments
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import yaml
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, TypeVar

# The CLI must import on hosts without python3-tk (containers, minimal WSL,
# headless CI) — only the GUI mode needs tkinter, so a missing install
# degrades to None sentinels instead of a module-level traceback. All five
# names are referenced by GUI code paths only (annotations are lazy via
# `from __future__ import annotations`; run_gui checks `tk` before use).
try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext, ttk
except ImportError:  # pragma: no cover - exercised via sys.modules blocking in tests
    tk = None  # type: ignore[assignment]
    filedialog = None  # type: ignore[assignment]
    messagebox = None  # type: ignore[assignment]
    scrolledtext = None  # type: ignore[assignment]
    ttk = None  # type: ignore[assignment]

REPO_ROOT = Path(__file__).resolve().parent.parent

# The wave-1 skill installer owns the Claude Code bridge semantics
# (.claude/skills -> ../.agents/skills; purge-error on a real dir, warn+skip on
# OSError). Import it rather than reimplementing, so the distribution
# installer and the bootstrap installer can never drift. _MODULE_REPO_ROOT is
# resolved from this file's own location at import time (never the patchable
# REPO_ROOT global) so tests that rebind mod.REPO_ROOT still find the helper.
_MODULE_REPO_ROOT = Path(__file__).resolve().parent.parent
_BRIDGE_HELPER_PATH = (
    _MODULE_REPO_ROOT / "skills" / "skill-creator" / "scripts" / "install_portable_skill.py"
)


def _load_ensure_bridge_symlink() -> Callable[[Path], bool]:
    """Return the wave-1 ensure_bridge_symlink helper.

    Loads install_portable_skill.py under an isolated module name. Its
    sibling imports (quick_validate, scaffold_skill) resolve from the
    skill-creator scripts dir: pre-existing sys.modules entries of the same
    name (test harnesses may register a different directory's module) are
    stashed and restored, and the ones this load creates are removed, so the
    import cannot leak or clobber global state.
    """
    scripts_dir = _BRIDGE_HELPER_PATH.parent
    sibling_names = ("quick_validate", "scaffold_skill")
    stashed = {
        name: sys.modules.pop(name)
        for name in sibling_names
        if name in sys.modules
    }
    old_path = list(sys.path)
    try:
        sys.path.insert(0, str(scripts_dir))
        spec = importlib.util.spec_from_file_location(
            "installer_bridge_install_portable_skill", _BRIDGE_HELPER_PATH
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load module from {_BRIDGE_HELPER_PATH}")
        bridge_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bridge_module)
    finally:
        sys.path[:] = old_path
        for name in sibling_names:
            sys.modules.pop(name, None)
        sys.modules.update(stashed)
    # getattr with a None default: a missing attribute raises plain
    # AttributeError, which the (ImportError, OSError) except-tuple at the
    # call site does not catch (fd-020) — degrade to the callable() guard
    # so a missing helper reports as ImportError, not a raw traceback.
    helper = getattr(bridge_module, "ensure_bridge_symlink", None)
    if not callable(helper):
        raise ImportError(
            f"ensure_bridge_symlink not found in {_BRIDGE_HELPER_PATH}"
        )
    return helper


try:
    _ensure_bridge_symlink_impl = _load_ensure_bridge_symlink()
except (ImportError, OSError) as _bridge_exc:  # pragma: no cover - defensive
    _ensure_bridge_symlink_impl = None
    print(
        f"warning: could not load the Claude Code bridge helper "
        f"({_bridge_exc}); skill installs will skip the bridge symlink",
        file=sys.stderr,
    )


def ensure_bridge_symlink(root: Path) -> bool:
    """Create the .claude/skills -> ../.agents/skills bridge in a target root.

    Thin pass-through to the wave-1 helper so both installers share one
    implementation. Returns True when the bridge exists; when the helper is
    unavailable (or refuses a real .claude/skills dir) the install continues
    without the bridge and the helper's own message reports why.
    """
    if _ensure_bridge_symlink_impl is None:
        return False
    try:
        return _ensure_bridge_symlink_impl(root)
    except Exception as exc:  # SkillScaffoldError or any helper refusal
        print(f"warning: {exc}", file=sys.stderr)
        return False

# cr-010: this path constant is re-declared by sibling installers (bootstrap
# layout mandates independent script dirs) — skills/skill-creator/scripts/
# install_portable_skill.py (SHARED_SKILL_DIR) and skills/command-creator/
# scripts/quick_validate.py (COMMAND_SKILL_DIR_PARTS) declare the same
# .agents/skills/ root; change them together.
SHARED_SKILL_DIR = ".agents/skills/{name}"

# Installed command-skills live at .agents/skills/cmd-<name>/ while the slash
# command stays /<name> (frontmatter name is the invocation identity; the
# directory is storage). Twin site (cr-010): skills/command-creator/scripts/
# quick_validate.py:COMMAND_SKILL_DIR_PREFIX — change both.
COMMAND_SKILL_DIR_PREFIX = "cmd-"
COMMAND_SKILL_DIR = ".agents/skills/" + COMMAND_SKILL_DIR_PREFIX + "{name}"

# Agents distribute from two real copies (dual-target layout): the verbatim
# Claude Code copy and the Copilot .agent.md transform.
CLAUDE_AGENT_FILE = ".claude/agents/{name}.md"
GITHUB_AGENT_FILE = ".github/agents/{name}.agent.md"

# Scripts are no longer a separate asset kind: the dev-workflow validation
# scripts moved into skills/dev-workflow-orchestrator/scripts/ and ship with
# that skill. Legacy .agents/tools/<name>/ trees from a pre-move installer
# are removed by --purge-legacy (see LEGACY_PURGE_REL_PATHS).

# Behavioral guidelines installable to target projects. Excluded from the
# no-selector default (they change agent behavior in the target, so
# installing one is always a deliberate choice — a bundle selection or an
# explicit --guidelines), but a bundle may carry them via its `guidelines`
# list. A guideline installs as a skill package: the source
# guidelines/<name>.md is wrapped into .agents/skills/guidelines-<name>/SKILL.md
# with `name: guidelines-<name>` frontmatter injected at install time, so
# guidelines load through ordinary skill discovery in the target.
GUIDELINE_SKILL_PREFIX = "guidelines-"
INSTALLABLE_GUIDELINES = (
    "coding-behavior",
    "response",
    "code-comment",
    "minutes",
)

# Skills (including command-skills) are discovered under .agents/skills/.
TOOL_SKILL_SCAN_REL_DIRS = (".agents/skills",)

# Agents are discovered from both dual-target files.
TOOL_AGENT_SCAN_REL_DIRS = (
    (".claude/agents", ".md"),
    (".github/agents", ".agent.md"),
)

# Legacy paths a pre-single-root installer may have left in a target project.
# --purge-legacy removes these; .claude/skills is only purged when it is a
# real directory (the bridge symlink is left alone). .github/skills was the
# old installer's Copilot skill-wrapper dir (removed TOOL_SKILL_DIRS layout);
# .github/agents is current-layout and stays (exact-dir entries, no overlap).
# .agents/tools held the standalone dev-workflow scripts before they moved
# into the dev-workflow-orchestrator skill package.
LEGACY_PURGE_REL_PATHS = (
    ".ai",
    ".cursor/skills",
    ".cursor/commands",
    ".cursor/agents",
    ".github/prompts",
    ".github/skills",
    ".claude/commands",
    ".agents/tools",
    # Pre-skill-layout guideline files (guidelines now install as
    # .agents/skills/guidelines-<name>/ skill packages).
    ".agents/guidelines",
)

SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

# cr-008: the single-root layout writes no per-tool skill wrapper outputs —
# VS Code reads .agents/ natively (and discovers .github/agents/ without a
# reload) — so only Claude Code needs a reload (through the
# .claude/skills bridge).
RELOAD_REMINDER = (
    "Restart or reload Claude Code so it rediscovers installed skills and "
    "command-skills through the .claude/skills bridge (and picks up the "
    "agent files under .claude/agents); VS Code (Copilot) "
    "discovers .agents/ and .github/agents/ natively on their next session."
)

BUNDLES_JSON = Path(__file__).resolve().parent / "bundles.json"

TARGET_BUNDLE_ID = "target-bundle"
TARGET_BUNDLE_NAME = "Target bundle"
TARGET_BUNDLE_DESCRIPTION = (
    "Skills, agents, and commands currently installed in the selected "
    "target project (matching this AIConfig catalog)."
)

# Dev-workflow harness: the orchestrator plus all phase doer/checker skills
# and the dev-workflow command (validation scripts ship inside the
# orchestrator skill package). Installed/uninstalled together via the
# dev-workflow-harness bundle (and the --dev-workflow CLI alias).
DEV_WORKFLOW_SKILLS = (
    "dev-workflow-orchestrator",
    "prompt-clarifier",
    "research-guide",
    "research-reviewer",
    "plan-guide",
    "plan-reviewer",
    "plan-executor",
    "implementation-auditor",
    "code-review-resolver",
    "code-reviewer",
    "commit-message-writer",
)
DEV_WORKFLOW_COMMANDS = (
    "run-dev-workflow",
    "research",
    "plan",
    "implement",
    "review",
)
DEV_WORKFLOW_AGENTS = (
    "research-reviewer",
    "plan-reviewer",
    "implementation-auditor",
    "code-reviewer",
)

BundleSelectionState = Literal["all", "none", "partial"]


class InstallerError(Exception):
    """Raised for user-correctable errors."""


@dataclass(frozen=True)
class Bundle:
    id: str
    name: str
    description: str
    skills: frozenset[str]
    agents: frozenset[str] = frozenset()
    commands: frozenset[str] = frozenset()
    guidelines: frozenset[str] = frozenset()

    @property
    def is_empty(self) -> bool:
        """Return True if the bundle has no members of any kind."""
        return not (self.skills or self.agents or self.commands or self.guidelines)


# Backward-compatible alias.
SkillBundle = Bundle

_T = TypeVar("_T")


def bundle_selection_state(
    members: Sequence[_T],
    selected: Callable[[_T], bool],
) -> BundleSelectionState:
    """Return whether all, none, or some bundle members are selected."""
    if not members:
        return "none"
    selected_count = sum(1 for member in members if selected(member))
    if selected_count == 0:
        return "none"
    if selected_count == len(members):
        return "all"
    return "partial"


def bundle_toggle_target_state(current: BundleSelectionState) -> bool:
    """Return the selection value to apply when a bundle toggle is clicked."""
    return current != "all"


def format_selection_help(
    entries: Sequence[tuple[str, str]],
    *,
    empty_message: str,
) -> str:
    """Format selected item names and descriptions for the Help window."""
    if not entries:
        return empty_message

    blocks: list[str] = []
    for name, description in entries:
        body = description.strip() or "(No description available.)"
        underline = "=" * len(name)
        blocks.append(f"{name}\n{underline}\n{body}")
    return "\n\n".join(blocks) + "\n"


def bundle_help_entries(
    bundles: Sequence[Bundle],
    *,
    present_members: Callable[[Bundle], Sequence[_T]],
    is_selected: Callable[[_T], bool],
) -> list[tuple[str, str]]:
    """Return display name and description tuples for bundles with any selected members."""
    entries: list[tuple[str, str]] = []
    for bundle in bundles:
        members = present_members(bundle)
        state = bundle_selection_state(members, is_selected)
        if state == "none":
            continue
        display_name = bundle.name if state == "all" else f"{bundle.name} (partial)"
        entries.append((display_name, bundle.description))
    return entries


@dataclass
class OperationResult:
    installed: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    # Advisory fields (empty by default — rendering is conditional):
    # - dependency_added: skills the resolver auto-selected beyond the
    #   user's explicit picks ("Also selecting (dependencies)" lines,
    #   AC-3). Known only at resolve time; run_cli threads it in.
    # - orphaned_skills: installed skills no remaining installed member
    #   depends on after an uninstall (AC-4 — reported, never removed).
    dependency_added: list[str] = field(default_factory=list)
    orphaned_skills: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def slugify_name(value: str) -> str:
    """Normalize and validate a skill, agent, or command slug."""
    normalized = value.strip().lower()
    normalized = re.sub(r"[^a-z0-9]+", "-", normalized)
    normalized = re.sub(r"-+", "-", normalized).strip("-")
    if not normalized:
        raise InstallerError("Name cannot be empty after normalization.")
    if len(normalized) > 64:
        raise InstallerError("Name must be 64 characters or fewer.")
    if not SLUG_PATTERN.fullmatch(normalized):
        raise InstallerError(f"Invalid name: {value!r}")
    return normalized


def load_skill_bundles(path: Path = BUNDLES_JSON) -> list[Bundle]:
    """Load workflow bundles from bundles.json.

    Each bundle may define any combination of skills, agents, and commands.
    Bases are reusable member sets keyed by id; a base may also carry any
    combination of the three member types.
    """
    if not path.is_file():
        raise InstallerError(f"Bundle config not found: {path}")

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InstallerError(f"Invalid bundle config {path}: {exc}") from exc

    if not isinstance(payload, dict):
        raise InstallerError(f"Invalid bundle config {path}: root must be an object.")

    base_registry = _load_bundle_base_registry(path, payload.get("bases"))

    raw_bundles = payload.get("bundles")
    if not isinstance(raw_bundles, list) or not raw_bundles:
        raise InstallerError(f"Invalid bundle config {path}: 'bundles' must be a non-empty list.")

    bundles: list[Bundle] = []
    seen_ids: set[str] = set()
    for index, entry in enumerate(raw_bundles):
        if not isinstance(entry, dict):
            raise InstallerError(
                f"Invalid bundle config {path}: bundles[{index}] must be an object."
            )

        missing = [key for key in ("id", "name", "description") if key not in entry]
        if missing:
            raise InstallerError(
                f"Invalid bundle config {path}: bundles[{index}] missing keys: {', '.join(missing)}"
            )

        bundle_id = slugify_name(str(entry["id"]))
        if bundle_id in seen_ids:
            raise InstallerError(f"Invalid bundle config {path}: duplicate bundle id {bundle_id!r}.")
        seen_ids.add(bundle_id)

        resolved_skills: set[str] = set()
        resolved_agents: set[str] = set()
        resolved_commands: set[str] = set()
        resolved_guidelines: set[str] = set()

        raw_bundle_bases = entry.get("bases", [])
        if raw_bundle_bases is None:
            raw_bundle_bases = []
        if not isinstance(raw_bundle_bases, list):
            raise InstallerError(
                f"Invalid bundle config {path}: bundles[{index}] bases must be a list."
            )
        for base_id in raw_bundle_bases:
            base_key = slugify_name(str(base_id))
            if base_key not in base_registry:
                raise InstallerError(
                    f"Invalid bundle config {path}: bundles[{index}] references unknown base {base_key!r}."
                )
            base = base_registry[base_key]
            resolved_skills.update(base.skills)
            resolved_agents.update(base.agents)
            resolved_commands.update(base.commands)
            resolved_guidelines.update(base.guidelines)

        resolved_skills.update(_parse_member_list(entry, "skills", path, index))
        resolved_agents.update(_parse_member_list(entry, "agents", path, index))
        resolved_commands.update(_parse_member_list(entry, "commands", path, index))
        resolved_guidelines.update(_parse_member_list(entry, "guidelines", path, index))

        if not (
            resolved_skills
            or resolved_agents
            or resolved_commands
            or resolved_guidelines
        ):
            raise InstallerError(
                f"Invalid bundle config {path}: bundles[{index}] resolved to an empty bundle."
            )

        bundles.append(
            Bundle(
                id=bundle_id,
                name=str(entry["name"]).strip(),
                description=str(entry["description"]).strip(),
                skills=frozenset(resolved_skills),
                agents=frozenset(resolved_agents),
                commands=frozenset(resolved_commands),
                guidelines=frozenset(resolved_guidelines),
            )
        )

    return bundles


def _parse_member_list(
    entry: dict,
    key: str,
    path: Path,
    index: int,
) -> set[str]:
    """Parse an optional member list (skills/agents/commands/guidelines) from a bundle/base entry."""
    if key not in entry:
        return set()
    raw = entry[key]
    if not isinstance(raw, list):
        raise InstallerError(
            f"Invalid bundle config {path}: bundles[{index}] {key} must be a list."
        )
    return {slugify_name(str(name)) for name in raw}


def _load_bundle_base_registry(path: Path, raw_bases: object) -> dict[str, Bundle]:
    """Parse the top-level bases registry from bundles.json.

    A base is a reusable member set. It must define at least one of skills,
    agents, commands, or guidelines. For backward compatibility, a base with
    only a ``skills`` key is valid.
    """
    if raw_bases is None:
        return {}
    if not isinstance(raw_bases, list):
        raise InstallerError(f"Invalid bundle config {path}: 'bases' must be a list.")

    base_registry: dict[str, Bundle] = {}
    for index, entry in enumerate(raw_bases):
        if not isinstance(entry, dict):
            raise InstallerError(
                f"Invalid bundle config {path}: bases[{index}] must be an object."
            )

        if "id" not in entry:
            raise InstallerError(
                f"Invalid bundle config {path}: bases[{index}] missing keys: id"
            )

        base_id = slugify_name(str(entry["id"]))
        if base_id in base_registry:
            raise InstallerError(f"Invalid bundle config {path}: duplicate base id {base_id!r}.")

        skills = frozenset(_parse_member_list(entry, "skills", path, index))
        agents = frozenset(_parse_member_list(entry, "agents", path, index))
        commands = frozenset(_parse_member_list(entry, "commands", path, index))
        guidelines = frozenset(_parse_member_list(entry, "guidelines", path, index))

        if not (skills or agents or commands or guidelines):
            raise InstallerError(
                f"Invalid bundle config {path}: bases[{index}] must define at least one of "
                "skills, agents, commands, or guidelines."
            )

        base_registry[base_id] = Bundle(
            id=base_id,
            name=base_id,
            description="",
            skills=skills,
            agents=agents,
            commands=commands,
            guidelines=guidelines,
        )

    return base_registry


def normalize_names(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        slug = slugify_name(value)
        if slug not in seen:
            seen.add(slug)
            ordered.append(slug)
    return ordered


def known_bundle_ids(path: Path = BUNDLES_JSON) -> list[str]:
    """Return sorted bundle ids from bundles.json plus the dynamic target bundle."""
    return sorted({bundle.id for bundle in load_skill_bundles(path)} | {TARGET_BUNDLE_ID})


def plain_skill_catalog() -> set[str]:
    """Return discovered plain skills (no guidelines- or cmd- prefixes).

    Dependency edges may only target plain skills (settled edge scope:
    skill-to-skill, command-to-skill, agent-to-skill). discover_skills()
    returns guidelines-<name> and cmd-<name> dirs alongside plain skills,
    so the prefix filters mirror the default-selection filters.
    """
    return {
        name
        for name in discover_skills()
        if not name.startswith(GUIDELINE_SKILL_PREFIX)
        and not name.startswith(COMMAND_SKILL_DIR_PREFIX)
    }


def load_dependencies(path: Path | None = None) -> dict[str, dict[str, dict[str, list[str]]]]:
    """Load and validate the dependency map (tools/dependencies.json).

    Schema: {"skills": {name: {"depends": [skill, ...]}},
             "commands": {...}, "agents": {...}} — every member entry must
    carry a depends list (a missing or non-list depends is a load error
    naming the member). Every depends target must be a discovered plain
    skill at load time; unknown, prefixed (guidelines-/cmd-), or
    non-skill targets raise InstallerError naming the edge. A missing
    file yields an empty map (older checkouts resolve no edges).
    """
    if path is None:
        # Resolve at call time (not def time): tests rebind REPO_ROOT.
        path = REPO_ROOT / "tools" / "dependencies.json"
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallerError(f"Invalid dependency map {path}: {exc}")
    if not isinstance(payload, dict):
        raise InstallerError(f"Invalid dependency map {path}: top level must be an object.")
    catalog = plain_skill_catalog()
    deps: dict[str, dict[str, dict[str, list[str]]]] = {}
    for kind in ("skills", "commands", "agents"):
        entry = payload.get(kind, {})
        if entry is None:
            entry = {}
        if not isinstance(entry, dict):
            raise InstallerError(
                f"Invalid dependency map {path}: {kind} must be an object."
            )
        kind_map: dict[str, dict[str, list[str]]] = {}
        for member, spec in entry.items():
            if not isinstance(spec, dict) or "depends" not in spec:
                raise InstallerError(
                    f"Invalid dependency map {path}: {kind}.{member} must "
                    "carry a depends list."
                )
            depends = spec["depends"]
            if not isinstance(depends, list):
                raise InstallerError(
                    f"Invalid dependency map {path}: {kind}.{member} depends "
                    "must be a list."
                )
            for target in depends:
                if not isinstance(target, str) or target not in catalog:
                    raise InstallerError(
                        f"Invalid dependency map {path}: {kind}.{member} "
                        f"depends on {target!r}, which is not a discovered "
                        "plain skill (typo, non-skill kind, or "
                        "guidelines-/cmd- prefixed name)."
                    )
            kind_map[slugify_name(str(member))] = {
                "depends": [slugify_name(str(t)) for t in depends]
            }
        deps[kind] = kind_map
    return deps


def resolve_dependencies(
    selection: "BundleSelection",
    *,
    uninstall: bool = False,
    added_out: list[str] | None = None,
) -> "BundleSelection":
    """Transitively expand a selection with its skill dependencies.

    Install-only (user decision at clarify): uninstall selections return
    unchanged so teardown stays exactly-what-you-selected. Idempotent:
    applying the closure twice yields the same selection.

    added_out (rr-012: an optional out-parameter, not a return-type
    change — the default keeps every existing caller byte-identical)
    receives the dependency skills the closure added beyond the incoming
    selection, so the CLI can report "also selecting" (AC-3).
    """
    if uninstall:
        return selection
    incoming_skills = set(selection.skills)
    expanded = _resolve_dependency_closure(selection)
    if added_out is not None:
        added_out.extend(
            name for name in expanded.skills if name not in incoming_skills
        )
    selection.skills = expanded.skills
    return selection


def _resolve_dependency_closure(
    selection: "BundleSelection",
    deps: dict[str, dict[str, dict[str, list[str]]]] | None = None,
) -> "BundleSelection":
    """Return a new selection with the transitive skill closure applied.

    Shared walker behind resolve_dependencies (install accounting) and
    reconcile_selection's batch fixpoint — one BFS, one termination
    discipline.
    """
    if deps is None:
        deps = load_dependencies()
    closure = BundleSelection(
        skills=list(selection.skills),
        agents=list(selection.agents),
        commands=list(selection.commands),
        guidelines=list(selection.guidelines),
    )
    if not deps:
        return closure
    queue: list[tuple[str, str]] = []
    for name in closure.skills:
        queue.append(("skills", name))
    for name in closure.commands:
        queue.append(("commands", name))
    for name in closure.agents:
        queue.append(("agents", name))
    seen_members: set[tuple[str, str]] = set(queue)
    added_skills: set[str] = set(closure.skills)
    while queue:
        kind, name = queue.pop()
        for target in deps.get(kind, {}).get(name, {}).get("depends", []):
            if ("skills", target) not in seen_members:
                seen_members.add(("skills", target))
                added_skills.add(target)
                queue.append(("skills", target))
    closure.skills = normalize_names(sorted(added_skills))
    return closure


def _merged_direct_dependencies(
    deps: dict[str, dict[str, dict[str, list[str]]]] | None = None,
) -> dict[str, set[str]]:
    """Return {member name: direct depends targets} merged across kinds.

    Names DO collide across kinds on the real map — skill/agent twin
    slugs exist (code-reviewer, implementation-auditor, plan-reviewer,
    research-reviewer) and their edges diverge — so the union is a real
    semantic choice, not a no-op. It is deliberate for the dependent-side
    analyses (cascade deselect, orphan report): those ask "who still
    needs this skill", and a dependent reached through either twin's
    entry keeps the skill needed. The expansion paths (check and batch
    reconcile) must NOT use this map — they stay kind-aware, reading
    each member's own-kind entry (cr-001/cr-003), so a checked skill
    never inherits its agent twin's edges.
    """
    if deps is None:
        deps = load_dependencies()
    direct: dict[str, set[str]] = {}
    for kind_map in deps.values():
        for member, spec in kind_map.items():
            direct.setdefault(member, set()).update(spec.get("depends", []))
    return direct


def reverse_dependencies(
    deps: dict[str, dict[str, dict[str, list[str]]]] | None = None,
) -> dict[str, set[str]]:
    """Return {skill name: members that transitively depend on it}.

    Transitive: A→B→C puts A in reverse[C] (through B). The seen-set
    bounds the walk, so cycles in the map terminate. Shared foundation of
    cascade deselect and the orphan report; pure function over the map.
    """
    direct = _merged_direct_dependencies(deps)
    reverse: dict[str, set[str]] = {}
    for member, targets in direct.items():
        seen: set[str] = set()
        queue = list(targets)
        while queue:
            target = queue.pop()
            if target in seen:
                continue
            seen.add(target)
            reverse.setdefault(target, set()).add(member)
            queue.extend(direct.get(target, ()))
    return reverse


def reconcile_selection(
    selection: "BundleSelection",
    *,
    event: str,
    member: str | None,
    uninstall: bool,
    member_kind: str | None = None,
) -> "BundleSelection":
    """Apply one selection-lifecycle event to a panel selection.

    Headless seam behind the GUI checkbox dynamics (pr-001: a pure state
    transition — the caller applies the returned states to the checkbox
    vars). Event kinds (rr-004 — manual and batch events follow different
    rules, because auto-check on every write would re-check a just-
    unchecked dependency before the cascade could fire, making AC-2
    unreachable):

    - "check" (member required): auto-check — add the member's transitive
      dependency skills. No cascade: nothing was lost.
    - "uncheck" (member required): cascade — drop the member plus every
      member (any kind) that transitively depends on it. No auto-check.
      member_kind ("skills"/"agents"/"commands", GUI-supplied) matters on
      shared slugs: depends targets are always skills by schema, so only
      a skill uncheck can have dependents — unchecking agent
      "code-reviewer" must not cascade to the same-named skill.
    - "batch" (member must be None): closure-wins fixpoint — auto-check
      dependencies of all checked members, uncheck dependents whose
      dependency is still missing, iterate (a checked dependent forces its
      dependency; never ship a known gap).

    Uninstall mode is a no-op returning the selection unchanged (rr-003)
    — teardown stays exactly-what-you-selected; the orphan report is the
    uninstall-mode analog of dependency awareness. The argument is never
    mutated; a new BundleSelection is returned.
    """
    if uninstall:
        return selection
    if event not in ("check", "uncheck", "batch"):
        raise InstallerError(f"Unknown selection reconcile event {event!r}.")
    if event in ("check", "uncheck") and member is None:
        raise InstallerError(f"Event {event!r} requires a member name.")
    if event == "batch" and member is not None:
        raise InstallerError("Event 'batch' must not name a member.")

    new = BundleSelection(
        skills=list(selection.skills),
        agents=list(selection.agents),
        commands=list(selection.commands),
        guidelines=list(selection.guidelines),
    )

    if event == "check":
        # Auto-check: walk the member's own-kind dependency chain; every
        # reached skill joins the selection (AC-1). ia-006: the chain's
        # FIRST hop is the member's own-kind map entry (commands and
        # agents have real edges — commands.implement -> the orchestrator
        # — so a kind gate would silently disable AC-1 for two panels).
        # Every later hop reads the skills map (cr-003: kind-tagged for
        # real, not just claimed — depends targets are skills by schema,
        # so a shared slug's twin edges in another kind can never leak
        # into the walk). The own-kind first hop also resolves the
        # shared slug naturally: checking agent "code-reviewer" walks
        # agents.code-reviewer's edges, never the same-named skill's.
        deps = load_dependencies()
        kind_map = deps.get(member_kind or "skills", {})
        skills_map = deps.get("skills", {})
        added = set(new.skills)
        queue = list(kind_map.get(member, {}).get("depends", ()))
        while queue:
            target = queue.pop()
            if target in added:
                continue
            added.add(target)
            queue.extend(skills_map.get(target, {}).get("depends", ()))
        new.skills = normalize_names(sorted(added))
        return new

    if event == "uncheck":
        # Cascade: the member leaves its own kind, plus its transitive
        # dependents leave every kind (AC-2). Dependents exist only when
        # the member is a skill (schema: depends targets are skills), so a
        # shared-slug agent uncheck drops only the agent — the same-named
        # skill is a dependency target, not a dependent.
        # member_kind and the field share their names ("skills",
        # "agents", "commands"), so the own-kind drop is one setattr.
        own = member_kind if member_kind in ("skills", "agents", "commands") else "skills"
        setattr(new, own, [n for n in getattr(new, own) if n != member])
        if member_kind in (None, "skills"):
            removed = reverse_dependencies().get(member, ())
            if removed:
                new.skills = [n for n in new.skills if n not in removed]
                new.agents = [n for n in new.agents if n not in removed]
                new.commands = [n for n in new.commands if n not in removed]
        return new

    # Batch: closure-wins fixpoint. The auto-check pass adds every
    # dependency of every checked member — a typed (kind, name) walk
    # (cr-001: the merged bare-name map unions a shared slug's twin
    # kinds, so a checked skill would inherit its agent twin's edges and
    # over-select; the typed walk reads each member's own-kind entry,
    # matching the check branch's own-kind discipline). The cascade pass
    # then drops members with a still-missing dependency, read from each
    # member's own-kind map entry (unreachable while the map validates
    # targets as discovered skills — kept so a future map semantics
    # change cannot silently ship a known gap). Each iteration either
    # stabilizes or shrinks the selection, so the loop terminates.
    deps = load_dependencies()
    while True:
        new.skills = _resolve_dependency_closure(new, deps).skills
        added = set(new.skills)
        missing = [
            name
            for kind, names in (
                ("skills", new.skills),
                ("agents", new.agents),
                ("commands", new.commands),
            )
            for name in names
            if any(
                target not in added
                for target in deps.get(kind, {}).get(name, {}).get(
                    "depends", ()
                )
            )
        ]
        if not missing:
            return new
        dropped = set(missing)
        new.skills = [n for n in new.skills if n not in dropped]
        new.agents = [n for n in new.agents if n not in dropped]
        new.commands = [n for n in new.commands if n not in dropped]


@dataclass
class BundleSelection:
    """Resolved members of one or more bundles, grouped by kind."""

    skills: list[str] = field(default_factory=list)
    agents: list[str] = field(default_factory=list)
    commands: list[str] = field(default_factory=list)
    guidelines: list[str] = field(default_factory=list)

    def extend(self, other: "BundleSelection") -> None:
        self.skills.extend(other.skills)
        self.agents.extend(other.agents)
        self.commands.extend(other.commands)
        self.guidelines.extend(other.guidelines)

    def dedupe(self) -> None:
        self.skills = normalize_names(self.skills)
        self.agents = normalize_names(self.agents)
        self.commands = normalize_names(self.commands)
        self.guidelines = normalize_names(self.guidelines)
        # Skills and command-skills share the .agents/skills/ namespace. A
        # name reached through both kinds (e.g. a bundle lists it as a skill
        # while it is also a discovered command) must install once — keep the
        # explicit command selection and drop the skill duplicate.
        # Twin rule (cr-010): install_items re-applies the same drop in its
        # prologue for names that reach it without this dedupe — change both.
        if self.commands:
            command_names = set(self.commands)
            self.skills = [
                name for name in self.skills if name not in command_names
            ]

    @property
    def is_empty(self) -> bool:
        return not (self.skills or self.agents or self.commands or self.guidelines)


def resolve_bundle(
    bundle_ids: Sequence[str],
    *,
    path: Path | None = None,
    target_root: Path | None = None,
) -> BundleSelection:
    """Resolve bundle ids from bundles.json into a grouped member selection."""
    if path is None:
        # Resolve at call time (not def time): tests rebind REPO_ROOT.
        path = REPO_ROOT / "tools" / "bundles.json"
    bundles = load_skill_bundles(path)
    by_id = {bundle.id: bundle for bundle in bundles}
    normalized_bundle_ids = normalize_names(bundle_ids)
    selection = BundleSelection()
    for raw_id in bundle_ids:
        bundle_id = slugify_name(str(raw_id))
        if bundle_id == TARGET_BUNDLE_ID:
            if target_root is None:
                raise InstallerError("Target bundle requires a target project path.")
            target_bundle = build_target_bundle(target_root)
            if target_bundle.is_empty and normalized_bundle_ids == [TARGET_BUNDLE_ID]:
                raise InstallerError(
                    "Target bundle: no matching installed members found in target project."
                )
            selection.extend(BundleSelection(
                skills=sorted(target_bundle.skills),
                agents=sorted(target_bundle.agents),
                commands=sorted(target_bundle.commands),
                guidelines=sorted(target_bundle.guidelines),
            ))
            continue
        if bundle_id not in by_id:
            known = ", ".join(known_bundle_ids(path))
            raise InstallerError(
                f"Unknown bundle {bundle_id!r}. Known bundles: {known}"
            )
        bundle = by_id[bundle_id]
        selection.extend(BundleSelection(
            skills=sorted(bundle.skills),
            agents=sorted(bundle.agents),
            commands=sorted(bundle.commands),
            guidelines=sorted(bundle.guidelines),
        ))
    selection.dedupe()
    return selection


def resolve_bundle_skills(
    bundle_ids: Sequence[str],
    *,
    path: Path | None = None,
    target_root: Path | None = None,
) -> list[str]:
    """Resolve bundle ids from bundles.json into a deduplicated skill list.

    Backward-compatible wrapper around resolve_bundle for callers that only
    need skills. path=None defers to resolve_bundle's call-time REPO_ROOT
    resolution, so a rebound REPO_ROOT is honored here too.
    """
    return resolve_bundle(bundle_ids, path=path, target_root=target_root).skills


def resolve_cli_selection(
    *,
    bundle_ids: Sequence[str] | None,
    skill_names: Sequence[str] | None,
    agent_names: Sequence[str] | None,
    command_names: Sequence[str] | None,
    guideline_names: Sequence[str] | None = None,
    target_root: Path | None = None,
    uninstall: bool = False,
    added_out: list[str] | None = None,
) -> BundleSelection:
    """Resolve CLI selection from bundles, explicit names, or all discovered items.

    The resolved selection is expanded with its transitive skill
    dependencies (tools/dependencies.json) unless uninstall is True —
    dependency auto-selection is install-only; uninstall stays
    exactly-what-you-selected. added_out (optional out-parameter,
    rr-012) receives the auto-added dependency skills for the
    "also selecting" accounting (AC-3).
    """
    selection = BundleSelection()
    if bundle_ids:
        selection.extend(resolve_bundle(bundle_ids, target_root=target_root))
    if skill_names:
        selection.skills.extend(normalize_names(skill_names))
    if agent_names:
        selection.agents.extend(normalize_names(agent_names))
    if command_names:
        selection.commands.extend(normalize_names(command_names))
    if guideline_names:
        selection.guidelines.extend(normalize_names(guideline_names))
    if (
        bundle_ids
        or skill_names
        or agent_names
        or command_names
        or guideline_names
    ):
        selection.dedupe()
        return resolve_dependencies(
            selection, uninstall=uninstall, added_out=added_out
        )
    # No explicit selection: default to all discovered items. Guidelines
    # change agent behavior in the target, so they stay out of the
    # no-selector default — the guidelines-<name> skill packages this repo
    # carries are filtered out of the default install (the target bundle
    # maps them back to guideline names as its own kind instead).
    # discover_skills() has no
    # command-skill filter, so a command-skill name lands in BOTH lists and
    # must run through the same dedupe as the explicit-selection path (fd-019)
    # — without it, the default uninstall hits the cr-004 cross-kind guard
    # for every command-skill and false-fails with exit 1 on a clean teardown.
    default_selection = BundleSelection(
        skills=[
            name
            for name in discover_skills()
            # Guidelines stay out of the default selection; command-skill
            # dirs (cmd-<name>) are commands, not plain skills — filter
            # both out of the default skill list.
            if not name.startswith(GUIDELINE_SKILL_PREFIX)
            and not name.startswith(COMMAND_SKILL_DIR_PREFIX)
        ],
        agents=discover_agents(),
        commands=discover_commands(),
    )
    default_selection.dedupe()
    return resolve_dependencies(
        default_selection, uninstall=uninstall, added_out=added_out
    )


def resolve_cli_skills(
    *,
    bundle_ids: Sequence[str] | None,
    skill_names: Sequence[str] | None,
    target_root: Path | None = None,
) -> list[str]:
    """Resolve CLI skill selection from bundles, explicit names, or all discovered skills.

    Backward-compatible wrapper around resolve_cli_selection for callers that
    only need skills.
    """
    return resolve_cli_selection(
        bundle_ids=bundle_ids,
        skill_names=skill_names,
        agent_names=None,
        command_names=None,
        target_root=target_root,
    ).skills


def resolve_panel_selection(
    skills: Sequence[str],
    agents: Sequence[str],
    commands: Sequence[str],
    guidelines: Sequence[str],
    *,
    uninstall: bool,
    added_out: list[str] | None = None,
) -> BundleSelection:
    """Resolve a GUI panel selection with its transitive skill dependencies.

    InstallerApp._run's Install-press resolution (accepted ledger
    deviation: the checkboxes do not visibly pre-check dependencies).
    The selection math lives here rather than inside the Tk callback so
    the GUI seam is testable on hosts without a display. added_out
    (optional out-parameter, rr-012) mirrors resolve_cli_selection's
    accounting for the GUI operation log (pr-003 — defense-in-depth:
    with live auto-check the panel closure is already consistent).
    """
    selection = BundleSelection(
        skills=list(skills),
        agents=list(agents),
        commands=list(commands),
        guidelines=list(guidelines),
    )
    return resolve_dependencies(
        selection, uninstall=uninstall, added_out=added_out
    )


COMMAND_SKILL_FLAG = "disable-model-invocation"
COMMAND_SKILL_SKILL_MD = "SKILL.md"


def is_command_skill(skill_md: Path) -> bool:
    """Return True when the SKILL.md at this path is a command-skill.

    Commands are skills whose frontmatter carries
    ``disable-model-invocation: true`` — they share the .agents/skills/
    namespace with plain skills, so the flag is the only discriminator.
    Every unreadable shape (missing file, malformed frontmatter) reads as a
    plain skill; this never raises.

    Twin sites (cr-010 — bootstrap layout mandates independent script dirs,
    so this is re-implemented locally; keep the flag semantics identical):
    skills/command-creator/scripts/scaffold_command.py:is_command_skill and
    skills/skill-creator/scripts/install_portable_skill.py:is_command_skill.
    """
    if not skill_md.is_file():
        return False
    try:
        content = skill_md.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    frontmatter = parse_frontmatter(content)
    if frontmatter is None:
        return False
    return frontmatter.get(COMMAND_SKILL_FLAG) is True


def discover_skills_in_project(project_root: Path) -> list[str]:
    """Return skill slugs installed under project_root/.agents/skills/."""
    names: set[str] = set()
    shared_root = project_root / ".agents" / "skills"
    if not shared_root.is_dir():
        return []
    for child in shared_root.iterdir():
        if child.is_dir() and (child / "SKILL.md").is_file():
            names.add(child.name)
    return sorted(names)


def discover_agents_in_project(project_root: Path) -> list[str]:
    """Return agent slugs installed under project_root/.claude/agents/."""
    names: set[str] = set()
    shared_root = project_root / ".claude" / "agents"
    if not shared_root.is_dir():
        return []
    for child in shared_root.iterdir():
        if child.is_file() and child.suffix == ".md" and not child.name.startswith("."):
            names.add(child.stem)
    return sorted(names)


def discover_commands_in_project(project_root: Path) -> list[str]:
    """Return command-skill slugs installed in the target.

    Commands share the .agents/skills/ namespace with skills; only
    flag-bearing (disable-model-invocation: true) entries are commands.
    Command-skills install into the cmd-<name> dir; the returned slug is the
    command name (prefix stripped).
    """
    names: set[str] = set()
    shared_root = project_root / ".agents" / "skills"
    if not shared_root.is_dir():
        return []
    for child in shared_root.iterdir():
        if (
            child.is_dir()
            and child.name.startswith(COMMAND_SKILL_DIR_PREFIX)
            and is_command_skill(child / COMMAND_SKILL_SKILL_MD)
        ):
            names.add(child.name[len(COMMAND_SKILL_DIR_PREFIX):])
    return sorted(names)


def discover_guidelines() -> list[str]:
    """Return allowlisted behavioral guidelines that exist in this repo."""
    return sorted(
        name
        for name in INSTALLABLE_GUIDELINES
        if (REPO_ROOT / "guidelines" / f"{name}.md").is_file()
    )


def load_guidelines_descriptions(names: Sequence[str]) -> dict[str, str]:
    """Return the first markdown heading of each named guideline, keyed by name."""
    descriptions: dict[str, str] = {}
    for name in names:
        path = REPO_ROOT / "guidelines" / f"{name}.md"
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                descriptions[name] = stripped.lstrip("#").strip()
                break
    return descriptions


def build_target_bundle(
    target_root: Path,
    *,
    available_skills: Sequence[str] | None = None,
    available_agents: Sequence[str] | None = None,
    available_commands: Sequence[str] | None = None,
    available_guidelines: Sequence[str] | None = None,
) -> Bundle:
    """Build the dynamic target bundle from installed members in the target project.

    Membership for each kind is the intersection of what is installed in the
    target project's shared ``.agents/`` layer and what is available in this
    AIConfig repository catalog. Installed guideline skill packages
    (``guidelines-<name>``) map back to their guideline names.
    """
    if available_skills is None:
        available_skills = discover_skills()
    if available_agents is None:
        available_agents = discover_agents()
    if available_commands is None:
        available_commands = discover_commands()
    if available_guidelines is None:
        available_guidelines = discover_guidelines()

    def _intersect(
        installed: Sequence[str], available: Sequence[str]
    ) -> frozenset[str]:
        available_set = set(available)
        return frozenset(name for name in installed if name in available_set)

    # Command-skill dirs (cmd-<name>) are commands, not plain skills —
    # excluded here so the target bundle does not carry them through the
    # skills pass. Guideline packages are handled as their own kind below,
    # derived from raw target discovery so membership does not depend on
    # this repo's own regenerated guideline packages being present.
    installed_in_target = discover_skills_in_project(target_root)
    installed_skill_names = _intersect(installed_in_target, available_skills)
    installed_guideline_names = frozenset(
        name
        for name in installed_in_target
        if name.startswith(GUIDELINE_SKILL_PREFIX)
    )
    return Bundle(
        id=TARGET_BUNDLE_ID,
        name=TARGET_BUNDLE_NAME,
        description=TARGET_BUNDLE_DESCRIPTION,
        skills=frozenset(
            name
            for name in installed_skill_names
            if not name.startswith(GUIDELINE_SKILL_PREFIX)
            and not name.startswith(COMMAND_SKILL_DIR_PREFIX)
        ),
        agents=_intersect(discover_agents_in_project(target_root), available_agents),
        commands=_intersect(discover_commands_in_project(target_root), available_commands),
        guidelines=_intersect(
            (
                name[len(GUIDELINE_SKILL_PREFIX):]
                for name in installed_guideline_names
            ),
            available_guidelines,
        ),
    )


def resolve_target_bundle_skills(target_root: Path) -> list[str]:
    """Return sorted skills for the dynamic target bundle."""
    return sorted(build_target_bundle(target_root).skills)


def discover_skills() -> list[str]:
    names: set[str] = set()
    for rel_dir in TOOL_SKILL_SCAN_REL_DIRS:
        scan_root = REPO_ROOT / rel_dir
        if not scan_root.is_dir():
            continue
        for child in scan_root.iterdir():
            if child.is_dir() and (child / "SKILL.md").is_file():
                names.add(child.name)
    return sorted(names)


def discover_agents() -> list[str]:
    names: set[str] = set()
    for rel_dir, suffix in TOOL_AGENT_SCAN_REL_DIRS:
        scan_root = REPO_ROOT / rel_dir
        if not scan_root.is_dir():
            continue
        for child in scan_root.iterdir():
            if not child.is_file() or child.name.startswith("."):
                continue
            if suffix == ".agent.md" and child.name.endswith(".agent.md"):
                names.add(child.name[: -len(".agent.md")])
            elif suffix == ".md" and child.suffix == ".md" and not child.name.endswith(".agent.md"):
                names.add(child.stem)
    return sorted(names)


def discover_commands() -> list[str]:
    """Return command-skill slugs in this repo's .agents/skills/ catalog.

    Commands are skills whose SKILL.md frontmatter carries
    disable-model-invocation: true (see is_command_skill) and whose install
    dir carries the cmd- prefix; the returned slug is the command name
    (prefix stripped).
    """
    names: set[str] = set()
    for rel_dir in TOOL_SKILL_SCAN_REL_DIRS:
        scan_root = REPO_ROOT / rel_dir
        if not scan_root.is_dir():
            continue
        for child in scan_root.iterdir():
            if (
                child.is_dir()
                and child.name.startswith(COMMAND_SKILL_DIR_PREFIX)
                and is_command_skill(child / COMMAND_SKILL_SKILL_MD)
            ):
                names.add(child.name[len(COMMAND_SKILL_DIR_PREFIX):])
    return sorted(names)


def parse_frontmatter(content: str) -> dict | None:
    """Parse YAML frontmatter from a skill or agent markdown file.

    The closing delimiter is the first line that equals ``---`` exactly —
    a non-greedy regex would silently truncate at any embedded
    ``---``-prefixed line inside a value (e.g. a column-0 ``--- `` marker in
    a block scalar), yielding a lossy dict instead of a parse failure. The
    scan is equality-based, not strip-based: an indented ``---`` line inside
    a block-scalar value is content and must not close the frontmatter.
    """
    lines = content.splitlines()
    if not lines or lines[0] != "---":
        return None

    end = None
    for idx in range(1, len(lines)):
        if lines[idx] == "---":
            end = idx
            break
    if end is None:
        return None

    try:
        frontmatter = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError:
        return None

    if not isinstance(frontmatter, dict):
        return None

    return frontmatter


def read_description_from_markdown(path: Path) -> str | None:
    """Return the frontmatter description from a markdown file, if present."""
    if not path.is_file():
        return None

    try:
        content = path.read_text(encoding="utf-8")
    except OSError:
        return None

    frontmatter = parse_frontmatter(content)
    if frontmatter is None:
        return None

    description = frontmatter.get("description")
    if not isinstance(description, str):
        return None

    stripped = description.strip()
    return stripped or None


def load_skill_descriptions(names: Sequence[str]) -> dict[str, str]:
    """Map skill slugs to descriptions from .agents/skills SKILL.md frontmatter."""
    descriptions: dict[str, str] = {}
    for name in names:
        path = REPO_ROOT / ".agents" / "skills" / name / "SKILL.md"
        description = read_description_from_markdown(path)
        if description is not None:
            descriptions[name] = description
    return descriptions


def load_agent_descriptions(names: Sequence[str]) -> dict[str, str]:
    """Map agent slugs to descriptions from the Claude agent copy's frontmatter."""
    descriptions: dict[str, str] = {}
    for name in names:
        path = REPO_ROOT / ".claude" / "agents" / f"{name}.md"
        description = read_description_from_markdown(path)
        if description is not None:
            descriptions[name] = description
    return descriptions


def load_command_descriptions(names: Sequence[str]) -> dict[str, str]:
    """Map command-skill slugs to descriptions from their SKILL.md frontmatter."""
    descriptions: dict[str, str] = {}
    for name in names:
        path = REPO_ROOT / COMMAND_SKILL_DIR.format(name=name) / "SKILL.md"
        description = read_description_from_markdown(path)
        if description is not None:
            descriptions[name] = description
    return descriptions


def validate_target(
    source: Path,
    target: Path,
    *,
    create: bool,
    allow_self: bool = False,
) -> Path:
    target = target.resolve()
    source = source.resolve()
    if target == source and not allow_self:
        raise InstallerError("Target cannot be the AIConfig repository root.")
    if source in target.parents:
        raise InstallerError(
            "Target cannot be inside the AIConfig repository "
            f"({target} is under {source})."
        )
    if not target.exists():
        if create:
            target.mkdir(parents=True, exist_ok=True)
        else:
            # create=False callers (uninstall, purge, dry run) require an
            # existing target — a dry run previews an operation on a real
            # project and must never mkdir; uninstall/purge have nothing to
            # act on.
            raise InstallerError(f"Target project not found: {target}")
        return target
    if not target.is_dir():
        raise InstallerError(f"Target is not a directory: {target}")
    return target


def format_rel(path: Path, base: Path) -> str:
    try:
        return str(path.relative_to(base))
    except ValueError:
        return str(path)


def skill_copy_pairs(source_root: Path, target_root: Path, name: str) -> list[tuple[Path, Path]]:
    """Return (src, dest) pairs for a skill directory tree.

    Skills and command-skills share .agents/skills/, so the same copy pair
    serves both kinds.
    """
    shared_src = source_root / SHARED_SKILL_DIR.format(name=name)
    shared_dest = target_root / SHARED_SKILL_DIR.format(name=name)
    return [(shared_src, shared_dest)]


def agent_copy_pairs(source_root: Path, target_root: Path, name: str) -> list[tuple[Path, Path]]:
    """Return (src, dest) pairs for an agent's dual-target copies."""
    return [
        (
            source_root / CLAUDE_AGENT_FILE.format(name=name),
            target_root / CLAUDE_AGENT_FILE.format(name=name),
        ),
        (
            source_root / GITHUB_AGENT_FILE.format(name=name),
            target_root / GITHUB_AGENT_FILE.format(name=name),
        ),
    ]


def skill_remove_paths(target_root: Path, name: str) -> list[Path]:
    return [target_root / SHARED_SKILL_DIR.format(name=name)]


def agent_remove_paths(target_root: Path, name: str) -> list[Path]:
    return [
        target_root / CLAUDE_AGENT_FILE.format(name=name),
        target_root / GITHUB_AGENT_FILE.format(name=name),
    ]


# Commands are command-skills under .agents/skills/ — but in the cmd-<name>
# install dir (COMMAND_SKILL_DIR), unlike plain skills. They get dedicated
# copy/remove paths; no separate tool files exist.
def command_copy_pairs(source_root: Path, target_root: Path, name: str) -> list[tuple[Path, Path]]:
    """Return (src, dest) pairs for a command-skill directory tree."""
    shared_src = source_root / COMMAND_SKILL_DIR.format(name=name)
    shared_dest = target_root / COMMAND_SKILL_DIR.format(name=name)
    return [(shared_src, shared_dest)]


def command_remove_paths(target_root: Path, name: str) -> list[Path]:
    """Return paths a command uninstall removes, oldest first.

    The first entry is the pre-dir-prefix install (.agents/skills/<name>),
    left behind when this repo (or a target) upgraded from the unprefixed
    layout — a stale slash-command install the host still reads. It is
    only actually removed when it is flag-bearing (a prior command-skill,
    not a user-authored plain skill): the uninstall pass checks
    is_command_skill before removing it. The second entry is the current
    cmd-<name> install.
    """
    return [
        target_root / SHARED_SKILL_DIR.format(name=name),
        target_root / COMMAND_SKILL_DIR.format(name=name),
    ]


def guideline_skill_name(name: str) -> str:
    """Return the installed skill name for a guideline (guidelines-<stem>)."""
    return f"{GUIDELINE_SKILL_PREFIX}{slugify_name(name)}"


def guideline_skill_content(source_root: Path, name: str) -> str:
    """Build the SKILL.md content for a guideline.

    The source guidelines/<name>.md carries only a frontmatter `description`;
    the skill `name` is injected here (prefixed with GUIDELINE_SKILL_PREFIX)
    so the source stays clean and the installed name is installer-owned. The
    body transfers verbatim. Raises InstallerError on unreadable frontmatter
    (guideline sources must always carry a single-line description).
    """
    src = source_root / "guidelines" / f"{name}.md"
    content = src.read_text(encoding="utf-8")
    lines = content.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise InstallerError(f"guideline {name}: missing frontmatter in {src}")
    end = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end = idx
            break
    if end is None:
        raise InstallerError(f"guideline {name}: unclosed frontmatter in {src}")
    try:
        frontmatter = yaml.safe_load("".join(lines[1:end])) or {}
    except yaml.YAMLError as exc:
        raise InstallerError(f"guideline {name}: malformed frontmatter in {src}: {exc}")
    if not isinstance(frontmatter, dict):
        raise InstallerError(f"guideline {name}: frontmatter must be a mapping in {src}")
    description = frontmatter.get("description")
    if not isinstance(description, str) or not description.strip():
        raise InstallerError(f"guideline {name}: missing description in {src} frontmatter")
    # Skill trigger descriptions are single-line (the repo's description and
    # eval conventions assume one line); a multi-line value would also fold
    # through yaml.dump into a block scalar in the generated frontmatter.
    if len(description.splitlines()) != 1:
        raise InstallerError(
            f"guideline {name}: description must be a single line in {src} frontmatter"
        )
    # Re-emit the frontmatter with the injected name; other keys transfer
    # verbatim so a future guideline can carry extra fields without an
    # installer change.
    injected = dict(frontmatter)
    injected["name"] = guideline_skill_name(name)
    fm_block = yaml.dump(
        injected,
        default_flow_style=False,
        allow_unicode=True,
        sort_keys=False,
        width=4096,
    ).strip()
    body = "".join(lines[end + 1 :])
    return f"---\n{fm_block}\n---\n{body}"


def guideline_copy_pairs(source_root: Path, target_root: Path, name: str) -> list[tuple[Path, Path]]:
    """Return the (src, dest) pair for a behavioral guideline skill package."""
    skill_name = guideline_skill_name(name)
    return [
        (
            source_root / "guidelines" / f"{name}.md",
            target_root / SHARED_SKILL_DIR.format(name=skill_name) / "SKILL.md",
        )
    ]


def guideline_remove_paths(target_root: Path, name: str) -> list[Path]:
    return [target_root / SHARED_SKILL_DIR.format(name=guideline_skill_name(name))]


def guideline_is_installer_written(source_root: Path, target_root: Path, name: str) -> bool:
    """Return True only when the installed guideline skill matches the installer's source.

    A user-modified or stale copy must never be silently deleted on uninstall —
    removal requires a byte-identical match against the content the installer
    would regenerate, mirroring the provenance rule the docs kind used before
    its removal. Note: editing a guideline source after a target installed it
    makes the older installed copy read as user-modified; uninstall then keeps
    it (reported under `skipped`) until a `--override` reinstall or manual
    delete.
    """
    src = source_root / "guidelines" / f"{name}.md"
    dest = guideline_copy_pairs(source_root, target_root, name)[0][1]
    if not src.is_file() or not dest.is_file():
        return False
    return guideline_skill_content(source_root, name) == dest.read_text(
        encoding="utf-8"
    )




def remove_path(path: Path) -> None:
    # A symlink is unlinked itself, never followed (rmtree on a symlink
    # raises, and following one would delete the link target's contents).
    if path.is_symlink():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)
    elif path.is_file():
        path.unlink()


# Non-runtime directory names and file globs omitted by copy_path.
# Twin site: skills/skill-creator/scripts/install_portable_skill.py
# (IGNORE_DIR_NAMES, IGNORE_FILE_GLOBS) — keep the union identical.
COPY_IGNORE_PATTERNS = (
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".hypothesis",
    "node_modules",
    "testdata",
    "fixtures",
    "evals",
    "*.pyc",
    "*.pyo",
    "*.skill",
    ".DS_Store",
    ".coverage",
    ".coverage.*",
    "eval-queries.json",
    "SOURCES.md",
    "conftest.py",
    "test_*.py",
    "*_test.py",
)


def copy_path(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        # fd-010: never ship interpreter caches — stale .pyc bytecode in a
        # target shadows the freshly installed .py until the mtime/hash
        # revalidation happens to run. The bootstrap skill installer filters
        # the same names (make_copy_ignore); keep COPY_IGNORE_PATTERNS in sync.
        shutil.copytree(
            src,
            dest,
            ignore=shutil.ignore_patterns(*COPY_IGNORE_PATTERNS),
        )
    elif src.is_file():
        shutil.copy2(src, dest)
    else:
        raise InstallerError(f"Source path does not exist: {src}")


def warn_unpaired_cross_skill_refs(
    target_root: Path, slug: str, skills: Sequence[str], result: OperationResult
) -> None:
    """cr-002: warn when an installed skill's cross-skill links have no target.

    A skill body may link sibling skills by relative path (e.g.
    `../dev-workflow-orchestrator/references/reviewer-core/...` or
    `../skill-creator/references/creation-common.md`) — links that resolve
    only when the referenced skill is also installed. Installing the consumer
    alone ships dangling links. Warn, do not block: the consumer may already
    be installed in the target (the check re-reads the installed copy, and a
    skipped copy carries the same body), or the target may install the
    referenced skill separately.
    """
    skill_md = target_root / SHARED_SKILL_DIR.format(name=slug) / "SKILL.md"
    if not skill_md.is_file():
        return
    body = skill_md.read_text(encoding="utf-8", errors="replace")
    install_set = {slugify_name(s) for s in skills}
    # Cross-skill references appear as markdown links of the form
    # `](../<sibling>/...)`. Match only markdown link targets — plain code
    # spans containing `../<sibling>/` include REST URL paths like
    # `.../pulls/{n}/reviews` that are not skill references.
    referenced = set(re.findall(r"\]\(\.\./([a-z0-9-]+)/", body))
    for sibling in sorted(referenced):
        sibling_dir = target_root / SHARED_SKILL_DIR.format(name=sibling)
        if not sibling_dir.is_dir() and sibling not in install_set:
            result.warnings.append(
                f"skill {slug}: references sibling skill {sibling} by relative "
                f"path but it is not installed and not in this install set — "
                f"also pass --skills {sibling} so the cross-skill links resolve"
            )


def warn_unpaired_agent_skill(
    target_root: Path, slug: str, skills: Sequence[str], result: OperationResult
) -> None:
    """ar-012: warn when an installed agent references a skill that is not installed.

    Checker agents reference `.agents/skills/<name>/` as their criteria source;
    installing the agent without its paired skill leaves the agent's skill
    reference unresolvable in the target. Warn, do not block — non-checker
    agents may legitimately reference skills installed separately. The check
    reads the installed Claude copy; a skipped (existing) copy carries the
    same body. Only meaningful for agent installs — skill, command,
    and guideline installs never write the `.claude/agents/<name>.md` file
    this reads, so it is called only from the agents loop.
    """
    agent_path = target_root / CLAUDE_AGENT_FILE.format(name=slug)
    if not agent_path.is_file():
        return
    agent_md = agent_path.read_text(encoding="utf-8", errors="replace")
    install_set = {slugify_name(s) for s in skills}
    referenced = sorted(
        {
            ref
            for ref in re.findall(r"\.agents/skills/([a-z0-9-]+)(?:/|\b)", agent_md)
            if not ref.startswith(COMMAND_SKILL_DIR_PREFIX)
            and not ref.startswith(GUIDELINE_SKILL_PREFIX)
        }
    )
    for ref_slug in referenced:
        ref_dir = target_root / SHARED_SKILL_DIR.format(name=ref_slug)
        if not ref_dir.is_dir() and ref_slug not in install_set:
            result.warnings.append(
                f"agent {slug}: references skill {ref_slug} under .agents/skills/ "
                f"but it is not installed and not in this install set — also pass "
                f"--skills {ref_slug} so the agent's skill reference resolves"
            )


def install_items(
    *,
    source_root: Path,
    target_root: Path,
    skills: Sequence[str],
    agents: Sequence[str],
    commands: Sequence[str],
    guidelines: Sequence[str] = (),
    override: bool = False,
    dry_run: bool = False,
    allow_self: bool = False,
) -> OperationResult:
    result = OperationResult()
    # A dry run previews an operation on a real project: the target must
    # exist and nothing is ever created (create=False mirrors the uninstall
    # and purge precedent).
    effective_allow_self = bool(
        allow_self and guidelines and not (skills or agents or commands)
    )
    target_root = validate_target(
        source_root, target_root, create=not dry_run, allow_self=effective_allow_self
    )

    # Skills and command-skills share .agents/skills/: a name passed as both
    # installs once (the command pass would otherwise see the skill pass's
    # fresh copy as an existing dest and skip/error). With the cmd- dir
    # prefix the two kinds no longer collide on the directory name, but the
    # dedupe still applies: a name selected as both would install two
    # trees (plain + cmd-) for one conceptual member.
    # Twin rule (cr-010): BundleSelection.dedupe applies the same drop at
    # selection time — change both.
    command_names = {slugify_name(name) for name in commands}
    skills = [name for name in skills if slugify_name(name) not in command_names]

    for name in skills:
        slug = slugify_name(name)
        pairs = skill_copy_pairs(source_root, target_root, slug)
        shared_src = pairs[0][0]
        if not shared_src.is_dir():
            result.errors.append(
                f"skill {slug}: missing shared source {format_rel(shared_src, source_root)}"
            )
            continue

        # Symmetric collision guard (cr-004): the destination SKILL.md is a
        # command-skill (disable-model-invocation: true) and the incoming
        # source is not — the copy would silently convert a slash-command
        # into a model-invocable skill. Refused even under --override.
        dest_skill_md = pairs[0][1] / COMMAND_SKILL_SKILL_MD
        if is_command_skill(dest_skill_md) and not is_command_skill(
            shared_src / COMMAND_SKILL_SKILL_MD
        ):
            result.errors.append(
                f"skill {slug}: refusing to replace command-skill "
                f"{format_rel(dest_skill_md, target_root)} with a plain skill "
                "(commands and skills share .agents/skills/; remove it via "
                "--uninstall --commands or pick a different name)"
            )
            continue

        for src, dest in pairs:
            rel_dest = format_rel(dest, target_root)
            if dest.exists():
                if not override:
                    result.skipped.append(rel_dest)
                    continue
                if dry_run:
                    result.installed.append(rel_dest)
                    continue
                remove_path(dest)
            if dry_run:
                result.installed.append(rel_dest)
                continue
            try:
                copy_path(src, dest)
                result.installed.append(rel_dest)
            except OSError as exc:
                result.errors.append(f"{rel_dest}: {exc}")

        # Skills install into .agents/skills/ — bridge Claude Code to it so
        # the installed skills are discovered (shared with the wave-1
        # installer's semantics; a refusal is reported, never fatal). A dry
        # run never creates the bridge.
        if not dry_run:
            ensure_bridge_symlink(target_root)

    # cr-002: cross-skill relative links resolve only when the referenced
    # sibling skill is also installed (folded references like reviewer-core
    # and creation-common make this common). Warn, do not block.
    for name in skills:
        if not dry_run:
            warn_unpaired_cross_skill_refs(
                target_root, slugify_name(name), skills, result
            )

    for name in agents:
        slug = slugify_name(name)
        pairs = agent_copy_pairs(source_root, target_root, slug)
        # Pre-check BOTH dual-target sources before writing any pair
        # (cr-005): a missing copy would otherwise raise InstallerError from
        # copy_path mid-run (uncaught by the per-pair except OSError),
        # aborting the bulk install with no per-name error entry.
        missing_sources = [
            format_rel(src, source_root) for src, _ in pairs if not src.is_file()
        ]
        if missing_sources:
            result.errors.append(
                f"agent {slug}: missing source(s) {', '.join(missing_sources)}"
            )
            continue

        for src, dest in pairs:
            rel_dest = format_rel(dest, target_root)
            if dest.exists():
                if not override:
                    result.skipped.append(rel_dest)
                    continue
                if dry_run:
                    result.installed.append(rel_dest)
                    continue
                remove_path(dest)
            if dry_run:
                result.installed.append(rel_dest)
                continue
            try:
                copy_path(src, dest)
                result.installed.append(rel_dest)
            except OSError as exc:
                result.errors.append(f"{rel_dest}: {exc}")

        # ar-012: an installed agent whose body references a skill under
        # .agents/skills/ (the checker agents' criteria source) needs that
        # skill installed too; without it, the agent's step-2 skill
        # reference is unresolvable in the target. Warn, do not block —
        # non-checker agents may legitimately have no paired skill.
        warn_unpaired_agent_skill(target_root, slug, skills, result)

    for name in commands:
        slug = slugify_name(name)
        pairs = command_copy_pairs(source_root, target_root, slug)
        shared_src = pairs[0][0]
        if not shared_src.is_dir():
            result.errors.append(
                f"command {slug}: missing source {format_rel(shared_src, source_root)}"
            )
            continue
        # Commands and skills share .agents/skills/ and the same copy pairs,
        # so the source alone cannot prove the kind (cr-006): without this
        # check --commands <plain-skill-name> would silently install the
        # plain skill.
        if not is_command_skill(shared_src / COMMAND_SKILL_SKILL_MD):
            result.errors.append(
                f"command {slug}: not a command-skill (missing "
                "disable-model-invocation: true in "
                f"{format_rel(shared_src / COMMAND_SKILL_SKILL_MD, source_root)})"
            )
            continue

        # Reverse collision guard (cr-105): the destination exists as a
        # well-formed plain skill (valid frontmatter, no
        # disable-model-invocation: true) — a command install would rmtree
        # user-authored skill files and convert the name into a command-skill.
        # Refused even under --override, matching the bootstrap command
        # installer's refusal for a real prior skill (scaffold_command.py
        # assert_command_skill_target_available) and mirroring the skills
        # pass's cr-004 guard. A dest SKILL.md without valid frontmatter
        # (corrupted or stale content) is not a skill — --override replaces it
        # per the stale-replacement contract; without --override the skip
        # below still applies (no destruction either way).
        dest_skill_md = pairs[0][1] / COMMAND_SKILL_SKILL_MD
        dest_frontmatter = None
        if dest_skill_md.is_file():
            try:
                dest_frontmatter = parse_frontmatter(
                    dest_skill_md.read_text(encoding="utf-8")
                )
            except (OSError, UnicodeDecodeError):
                # Undecodable/unreadable dest content is stale, not a skill —
                # parity with is_command_skill's twins (cr-102): degrade,
                # never raise. --override replaces it below.
                dest_frontmatter = None
        if (
            dest_skill_md.exists()
            and dest_frontmatter is not None
            and not is_command_skill(dest_skill_md)
        ):
            result.errors.append(
                f"command {slug}: refusing to replace existing plain skill "
                f"{format_rel(dest_skill_md, target_root)} with a command-skill "
                "(commands and skills share .agents/skills/; remove it via "
                "--uninstall --skills or pick a different name)"
            )
            continue

        for src, dest in pairs:
            rel_dest = format_rel(dest, target_root)
            if dest.exists():
                if not override:
                    result.skipped.append(rel_dest)
                    continue
                if dry_run:
                    result.installed.append(rel_dest)
                    continue
                remove_path(dest)
            if dry_run:
                result.installed.append(rel_dest)
                continue
            try:
                copy_path(src, dest)
                result.installed.append(rel_dest)
            except OSError as exc:
                result.errors.append(f"{rel_dest}: {exc}")

        # Commands are command-skills under .agents/skills/ — they need the
        # same Claude Code bridge as skills. A dry run never bridges.
        if not dry_run:
            ensure_bridge_symlink(target_root)

    for name in guidelines:
        slug = slugify_name(name)
        pairs = guideline_copy_pairs(source_root, target_root, slug)
        shared_src = pairs[0][0]
        missing_src = next(
            (src for src, _ in pairs if not src.is_file()),
            None,
        )
        if missing_src is not None:
            available = sorted(
                guideline_name
                for guideline_name in INSTALLABLE_GUIDELINES
                if (source_root / "guidelines" / f"{guideline_name}.md").is_file()
            )
            result.errors.append(
                f"guideline {slug}: missing source {format_rel(missing_src, source_root)} "
                f"(available guidelines: {', '.join(available) or 'none'})"
            )
            continue

        # Generate the skill package from the guideline source (name injection
        # happens in guideline_skill_content), then write it like any skill.
        # Frontmatter defects surface as InstallerError, reported per-name
        # (cr-005) instead of aborting the whole run and losing the report.
        src, dest = pairs[0]
        rel_dest = format_rel(dest, target_root)
        if dest.exists():
            if not override:
                result.skipped.append(rel_dest)
                continue
            if dry_run:
                result.installed.append(rel_dest)
                continue
            remove_path(dest)
        if dry_run:
            # The mkdir + write_text at this spot is one mutation unit.
            result.installed.append(rel_dest)
            continue
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(guideline_skill_content(source_root, slug), encoding="utf-8")
            result.installed.append(rel_dest)
        except OSError as exc:
            result.errors.append(f"{rel_dest}: {exc}")
        except InstallerError as exc:
            result.errors.append(str(exc))
        # Guidelines install into .agents/skills/ — they need the same Claude
        # Code bridge as skills (a guidelines-only install must still create
        # it, or Claude Code never discovers the new packages). A dry run
        # never bridges.
        if not dry_run:
            ensure_bridge_symlink(target_root)

    return result


def purge_legacy_paths(target_root: Path, *, dry_run: bool = False) -> OperationResult:
    """Remove a target project's pre-single-root install leftovers.

    Purges the legacy shared layer (.ai/ — the whole directory), the Cursor
    wrapper dirs (.cursor/skills, .cursor/commands, .cursor/agents),
    .github/prompts/, .github/skills/ (the old Copilot skill-wrapper dir),
    and .claude/commands/. Also removes .claude/skills/ but
    ONLY when it is a real directory: if it is already the Claude Code bridge
    symlink (.claude/skills -> ../.agents/skills) it is left alone. The
    current-layout paths (.agents/, .claude/agents/, .github/agents/) are
    never touched.
    """
    result = OperationResult()
    # Same refusal every mutating path applies (cr-001): purging this repo
    # itself would rmtree the gitignored .ai/ workflow state (unrecoverable)
    # plus the real .claude/skills/ and .claude/commands/. REPO_ROOT is read
    # at call time so tests (and alternate checkouts) can rebind it.
    # validate_target owns missing-target handling (create=False raises
    # for an absent target) — no is_dir re-check needed here.
    validate_target(REPO_ROOT, target_root, create=False)

    legacy_paths = [target_root / rel for rel in LEGACY_PURGE_REL_PATHS]
    claude_skills = target_root / ".claude" / "skills"
    # The bridge symlink IS the new layout — only a real directory is legacy.
    if not claude_skills.is_symlink():
        legacy_paths.append(claude_skills)

    for path in legacy_paths:
        if not path.exists() and not path.is_symlink():
            continue
        if dry_run:
            result.removed.append(format_rel(path, target_root))
            continue
        try:
            remove_path(path)
            result.removed.append(format_rel(path, target_root))
        except OSError as exc:
            result.errors.append(f"{format_rel(path, target_root)}: {exc}")
    return result


def format_purge_result(result: OperationResult, *, dry_run: bool = False) -> str:
    verb = "Would purge legacy paths" if dry_run else "Purged legacy paths"
    lines: list[str] = []
    if result.removed:
        lines.append(f"{verb}:")
        lines.extend(f"  - {path}" for path in result.removed)
    else:
        lines.append(f"{verb}: (none found)")
    if result.errors:
        lines.append("Errors:")
        lines.extend(f"  - {msg}" for msg in result.errors)
    return "\n".join(lines)


def is_guideline_skill(skill_dir: Path) -> bool:
    """Return True when the skill dir at this path is a guideline skill package.

    Guideline packages are installer-generated under the guidelines- prefix;
    a name reaching uninstall through --skills must be refused there (use
    --uninstall --guidelines instead, which applies the byte-identical
    provenance check) — the same cross-kind guard cr-004 applies to
    command-skills.
    """
    return skill_dir.name.startswith(GUIDELINE_SKILL_PREFIX)


# Removal contract (F1, settled by user decision): uninstall is
# unconditional for skills, agents, and commands — scripted
# teardowns (CI cleanup, reprovisioning) rely on removal always happening,
# so no provenance or user-modification check applies to those kinds. This
# is deliberate, not an oversight: the docs member kind's
# *_is_installer_written machinery was removed (see
# test_installer_dev_workflow.py::test_no_docs_member_kind_remains — the
# docs-kind precedent, not a general pin) and no per-kind provenance helper
# exists. Guidelines are the sole exception: their installed content is
# installer-generated end-to-end (guideline_skill_content), so their removal
# path verifies a byte-identical regeneration match first.
def uninstall_items(
    *,
    target_root: Path,
    skills: Sequence[str],
    agents: Sequence[str],
    commands: Sequence[str],
    guidelines: Sequence[str] = (),
    dry_run: bool = False,
    allow_self: bool = False,
) -> OperationResult:
    result = OperationResult()
    # validate_target owns missing-target handling (create=False raises for
    # an absent target) — a teardown of a non-existent project is an error,
    # consistent with purge; a scripted uninstall of a missing target should
    # fail loudly rather than report an empty success.
    effective_allow_self = bool(
        allow_self and guidelines and not (skills or agents or commands)
    )
    target_root = validate_target(
        REPO_ROOT, target_root, create=False, allow_self=effective_allow_self
    )

    for name in skills:
        slug = slugify_name(name)
        # cr-004: a name reached through --skills whose install is a
        # command-skill is refused — removing it here would delete a
        # slash-command install. --uninstall --commands remains the removal
        # path for command-skills (command_remove_paths is unchanged).
        # Guideline skill packages get the same guard: --uninstall --skills
        # must not bypass the guideline provenance check (--guidelines is
        # the removal path, and it verifies a byte-identical match first).
        for path in skill_remove_paths(target_root, slug):
            if path.exists() and is_command_skill(path / COMMAND_SKILL_SKILL_MD):
                result.errors.append(
                    f"skill {slug}: refusing to uninstall command-skill "
                    f"{format_rel(path, target_root)} via --skills "
                    "(use --uninstall --commands instead)"
                )
                break
            if path.exists() and is_guideline_skill(path):
                result.errors.append(
                    f"skill {slug}: refusing to uninstall guideline skill "
                    f"{format_rel(path, target_root)} via --skills "
                    "(use --uninstall --guidelines instead)"
                )
                break
        for path in skill_remove_paths(target_root, slug):
            if path.exists() and (
                is_command_skill(path / COMMAND_SKILL_SKILL_MD) or is_guideline_skill(path)
            ):
                continue
            if path.exists():
                if dry_run:
                    result.removed.append(format_rel(path, target_root))
                    continue
                try:
                    remove_path(path)
                    result.removed.append(format_rel(path, target_root))
                except OSError as exc:
                    result.errors.append(f"{format_rel(path, target_root)}: {exc}")

    for name in agents:
        slug = slugify_name(name)
        for path in agent_remove_paths(target_root, slug):
            if path.exists():
                if dry_run:
                    result.removed.append(format_rel(path, target_root))
                    continue
                try:
                    remove_path(path)
                    result.removed.append(format_rel(path, target_root))
                except OSError as exc:
                    result.errors.append(f"{format_rel(path, target_root)}: {exc}")

    for name in commands:
        slug = slugify_name(name)
        for path in command_remove_paths(target_root, slug):
            if not path.exists():
                continue
            # The unprefixed legacy path (.agents/skills/<name>) predates the
            # cmd- dir prefix. Only a flag-bearing SKILL.md there is a prior
            # command-skill install — a plain skill squatting on the name
            # must survive a commands-only uninstall (cr-004 semantics).
            if (
                not path.name.startswith(COMMAND_SKILL_DIR_PREFIX)
                and not is_command_skill(path / COMMAND_SKILL_SKILL_MD)
            ):
                continue
            if dry_run:
                result.removed.append(format_rel(path, target_root))
                continue
            try:
                remove_path(path)
                result.removed.append(format_rel(path, target_root))
            except OSError as exc:
                result.errors.append(f"{format_rel(path, target_root)}: {exc}")

    for name in guidelines:
        slug = slugify_name(name)
        # Provenance-safe uninstall: verify the installed copy matches the
        # installer's source before removing it.
        remove_paths = guideline_remove_paths(target_root, slug)
        if not any(path.exists() for path in remove_paths):
            continue
        try:
            installer_written = guideline_is_installer_written(
                REPO_ROOT, target_root, slug
            )
        except InstallerError as exc:
            # Unreadable source frontmatter reports per-name (cr-005) rather
            # than aborting the run and losing the partial report.
            result.errors.append(str(exc))
            continue
        if not installer_written:
            # Provenance-safe: a user-modified or stale copy is left in place.
            for path in remove_paths:
                if path.exists():
                    result.skipped.append(format_rel(path, target_root))
            continue
        for path in remove_paths:
            if not path.exists():
                continue
            if dry_run:
                result.removed.append(format_rel(path, target_root))
                continue
            try:
                remove_path(path)
                result.removed.append(format_rel(path, target_root))
            except OSError as exc:
                result.errors.append(f"{format_rel(path, target_root)}: {exc}")

    return result


def _removed_path_member_name(path: str) -> tuple[str, str] | None:
    """Map a format_rel removed path back to its (kind, member name).

    Uninstall removal records store target-relative paths (OperationResult
    .removed); orphan analysis needs kind-tagged member names (cr-002: a
    shared slug must leave only the kind whose path was removed, so a
    dry-run preview cannot conflate a removed agent with its same-named
    installed skill). Both dual-target agent paths collapse to the same
    pair and dedupe naturally via the set. Unrecognized shapes are
    skipped — never guessed (pr-004).
    """
    rel = path.strip("/")
    parts = rel.split("/")
    if rel.startswith(".claude/agents/") and rel.endswith(".md"):
        return ("agents", parts[-1][: -len(".md")])
    if rel.startswith(".github/agents/") and rel.endswith(".agent.md"):
        return ("agents", parts[-1][: -len(".agent.md")])
    if rel.startswith(".agents/skills/") and len(parts) == 3:
        name = parts[-1]
        if name.startswith(COMMAND_SKILL_DIR_PREFIX):
            return ("commands", name[len(COMMAND_SKILL_DIR_PREFIX):])
        return ("skills", name)
    return None


def orphaned_skills(
    target_root: Path, result: OperationResult, *, dry_run: bool = False
) -> list[str]:
    """Return installed skills no remaining installed member depends on.

    Called after uninstall_items, per remaining-set rule (rr-002): a real
    run re-discovers the target (a removal that errored or was refused
    leaves the member installed, correctly counting as a remaining
    dependent); a dry run subtracts the removed-path names from discovery
    instead (rr-011 — the resolved selection would wrongly exclude
    guard-refused members from the remaining dependents).

    Kind filters (rr-001): guidelines-<name> packages are outside the
    dependency map and never map members; cmd-<name> dirs are commands,
    not plain skills, and their dependents are read from the commands kind.
    Reported only (AC-5) — nothing is removed here.
    """
    remaining_skills = set(discover_skills_in_project(target_root))
    remaining_agents = set(discover_agents_in_project(target_root))
    remaining_commands = set(discover_commands_in_project(target_root))
    if dry_run:
        # rr-011: derive what a real run would leave from the recorded
        # would-be-removed paths, not from the selection. The pairs are
        # kind-tagged (cr-002): each name leaves only its own kind's
        # remaining set, so a shared slug's other-kind twin stays
        # counted as a remaining member.
        removed: dict[str, set[str]] = {
            "skills": set(),
            "agents": set(),
            "commands": set(),
        }
        for path in result.removed:
            tagged = _removed_path_member_name(path)
            if tagged is not None:
                kind, name = tagged
                removed[kind].add(name)
        remaining_skills -= removed["skills"]
        remaining_agents -= removed["agents"]
        remaining_commands -= removed["commands"]

    deps = load_dependencies()
    if not deps:
        return []
    direct = _merged_direct_dependencies(deps)

    # Every remaining installed member that the map knows pulls in its
    # dependency targets — the "still needed" set.
    needed: set[str] = set()
    for name in [*remaining_skills, *remaining_agents, *remaining_commands]:
        queue = list(direct.get(name, ()))
        while queue:
            target = queue.pop()
            if target in needed:
                continue
            needed.add(target)
            queue.extend(direct.get(target, ()))

    # Candidates are remaining plain skills the map knows as dependency
    # targets — a skill no edge ever names may exist for reasons the map
    # cannot see (risk 4: never claim orphan-hood outside map reachability).
    known_targets: set[str] = set()
    for targets in direct.values():
        known_targets.update(targets)
    candidates = {
        name
        for name in remaining_skills
        if not name.startswith(GUIDELINE_SKILL_PREFIX)
        and not name.startswith(COMMAND_SKILL_DIR_PREFIX)
        and name in known_targets
    }
    return sorted(name for name in candidates if name not in needed)


def format_result(
    result: OperationResult, *, uninstall: bool, dry_run: bool = False
) -> str:
    # Under a dry run the headings read as would-be actions ("Would
    # install/remove") so a skimmed section cannot be mistaken for a
    # completed one; the banner itself is printed once by run_cli for
    # composed runs.
    verb_install = "Would install" if dry_run else "Installed"
    verb_remove = "Would remove" if dry_run else "Removed"
    lines: list[str] = []
    if uninstall:
        if result.removed:
            lines.append(f"{verb_remove}:")
            lines.extend(f"  - {path}" for path in result.removed)
        if result.skipped:
            lines.append("Skipped (left in place; remove manually or reinstall with --override):")
            lines.extend(f"  - {path}" for path in result.skipped)
        if not result.removed and not result.skipped:
            lines.append(f"{verb_remove}: (nothing matched)")
    else:
        if result.installed:
            lines.append(f"{verb_install}:")
            lines.extend(f"  - {path}" for path in result.installed)
        if result.dependency_added:
            # AC-3 accounting: the resolver pulled these skills in beyond
            # the user's explicit picks — one line so the expansion is
            # never silent. Empty on the default install-all path.
            lines.append("Also selecting (dependencies):")
            lines.extend(f"  - {name}" for name in result.dependency_added)
        if result.skipped:
            lines.append("Skipped (already exists; use --override to replace):")
            lines.extend(f"  - {path}" for path in result.skipped)
        if not result.installed and not result.skipped:
            lines.append(f"{verb_install}: (nothing copied)")

    if result.orphaned_skills:
        # AC-4/AC-5: informational only — the orphaned skills stay on disk;
        # removal is the user's explicit call via --skills <name>. Under a
        # dry run nothing was removed, so the heading reads as a preview
        # (cr-006), matching the would-be install/remove verbs above.
        orphan_verb = (
            "Would be no longer needed by any installed member "
            if dry_run
            else "No longer needed by any installed member "
        )
        lines.append(f"{orphan_verb}(remove with --skills <name>):")
        lines.extend(f"  - {name}" for name in result.orphaned_skills)

    if result.errors:
        lines.append("Errors:")
        lines.extend(f"  - {msg}" for msg in result.errors)

    if result.warnings:
        lines.append("Warnings:")
        lines.extend(f"  - {msg}" for msg in result.warnings)

    if result.ok and not uninstall and result.installed and not dry_run:
        # A dry run installed nothing — the reload reminder would mislead.
        lines.append("")
        lines.append(RELOAD_REMINDER)

    return "\n".join(lines)


# The commit-message-writer skill ships a commit-msg git hook that lints
# commit messages mechanically (a pre-commit hook cannot see the message).
# Installing or uninstalling the skill in a git-repository target manages
# the hook with it, so distributed installs get the backstop automatically.
COMMIT_MSG_HOOK_SKILL = "commit-message-writer"
COMMIT_MSG_HOOK_MARKER = "Installed by the commit-message-writer skill"


def _target_git_common_dir(target_root: Path) -> Path | None:
    """Return the target's absolute git common dir, or None outside a repo."""
    try:
        proc = subprocess.run(
            [
                "git",
                "-C",
                str(target_root),
                "rev-parse",
                "--path-format=absolute",
                "--git-common-dir",
            ],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        # No git binary on PATH: the installer worked git-less before this
        # helper existed — treat as "cannot determine", not a crash.
        return None
    if proc.returncode != 0:
        return None
    path = Path(proc.stdout.strip())
    # Relative output is relative to target_root (git ran with -C).
    return path if path.is_absolute() else (target_root / path).resolve()


def _commit_msg_hook_script(target_root: Path) -> Path:
    return (
        target_root
        / SHARED_SKILL_DIR.format(name=COMMIT_MSG_HOOK_SKILL)
        / "scripts"
        / "commit_msg_hook.py"
    )


def commit_msg_hook_install_lines(
    target_root: Path, *, dry_run: bool
) -> tuple[list[str], list[str]]:
    """Install the commit-msg lint hook in a git-repository target.

    Runs only when the installed skill package carries the hook script
    (minimal or older sources predate it). Returns (installed, warnings).
    """
    hook_script = _commit_msg_hook_script(target_root)
    if not hook_script.is_file():
        return [], []
    git_dir = _target_git_common_dir(target_root)
    if git_dir is None:
        return [], [
            "commit-msg hook: skipped (target is not a git repository; "
            f"run 'python {format_rel(hook_script, target_root)} install' after git init)"
        ]
    hook_path = git_dir / "hooks" / "commit-msg"
    rel_hook = f"{format_rel(hook_path, target_root)} (commit-message-writer lint hook)"
    if dry_run:
        return [rel_hook], []
    proc = subprocess.run(
        [sys.executable, str(hook_script), "install", "--root", str(target_root)],
        capture_output=True,
        text=True,
    )
    if proc.returncode == 0:
        return [rel_hook], []
    detail = (proc.stderr.strip().splitlines() or ["unknown error"])[-1]
    return [], [f"commit-msg hook: {detail}"]


def commit_msg_hook_uninstall_lines(
    target_root: Path, *, dry_run: bool
) -> tuple[list[str], list[str]]:
    """Remove the skill's commit-msg hook from the target, if present.

    Uses the target's installed script when it survives the skill removal,
    else this repo's installed copy — the marker check makes either safe.
    Returns (removed, warnings).
    """
    git_dir = _target_git_common_dir(target_root)
    if git_dir is None:
        return [], []
    hook_path = git_dir / "hooks" / "commit-msg"
    if not hook_path.exists():
        return [], []
    hook_text = hook_path.read_text(encoding="utf-8")
    if COMMIT_MSG_HOOK_MARKER not in hook_text:
        return [], [
            f"commit-msg hook: {format_rel(hook_path, target_root)} is not "
            "this skill's hook; left in place"
        ]
    if dry_run:
        return [format_rel(hook_path, target_root)], []
    script = _commit_msg_hook_script(target_root)
    if not script.is_file():
        script = _commit_msg_hook_script(REPO_ROOT)
    if not script.is_file():
        return [], [
            "commit-msg hook: remove "
            f"{format_rel(hook_path, target_root)} manually (hook script not found)"
        ]
    proc = subprocess.run(
        [sys.executable, str(script), "uninstall", "--root", str(target_root)],
        capture_output=True,
        text=True,
    )
    if proc.returncode == 0:
        return [format_rel(hook_path, target_root)], []
    detail = (proc.stderr.strip().splitlines() or ["unknown error"])[-1]
    return [], [f"commit-msg hook: {detail}"]


def run_operation(
    *,
    target: Path,
    skills: Sequence[str],
    agents: Sequence[str],
    commands: Sequence[str],
    guidelines: Sequence[str] = (),
    uninstall: bool = False,
    override: bool = False,
    dry_run: bool = False,
    allow_self: bool = False,
    dependency_added: Sequence[str] = (),
) -> tuple[int, str]:
    if not skills and not agents and not commands and not guidelines:
        raise InstallerError("Select at least one skill, agent, command, or guideline.")

    if uninstall:
        result = uninstall_items(
            target_root=target,
            skills=skills,
            agents=agents,
            commands=commands,
            guidelines=guidelines,
            dry_run=dry_run,
            allow_self=allow_self,
        )
        result.orphaned_skills = orphaned_skills(
            target, result, dry_run=dry_run
        )
        if COMMIT_MSG_HOOK_SKILL in {slugify_name(name) for name in skills}:
            removed, warnings = commit_msg_hook_uninstall_lines(target, dry_run=dry_run)
            result.removed.extend(removed)
            result.warnings.extend(warnings)
    else:
        result = install_items(
            source_root=REPO_ROOT,
            target_root=target,
            skills=skills,
            agents=agents,
            commands=commands,
            guidelines=guidelines,
            override=override,
            dry_run=dry_run,
            allow_self=allow_self,
        )
        result.dependency_added = list(dependency_added)
        if COMMIT_MSG_HOOK_SKILL in {slugify_name(name) for name in skills}:
            installed, warnings = commit_msg_hook_install_lines(target, dry_run=dry_run)
            result.installed.extend(installed)
            result.warnings.extend(warnings)

    message = format_result(result, uninstall=uninstall, dry_run=dry_run)
    if result.errors:
        return 1, message
    return 0, message


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Install or uninstall portable skills, agents, commands, and "
            "guidelines from this AIConfig repository into another project."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python tools/installer.py /path/to/project\n"
            "  python tools/installer.py /path/to/project --skills cpp-coding\n"
            "  python tools/installer.py /path/to/project --commands commit\n"
            "  python tools/installer.py /path/to/project --bundles core-dev-workflow\n"
            "  python tools/installer.py /path/to/project --bundles extended-dev-workflow --override\n"
            "  python tools/installer.py /path/to/project --bundles core-dev-workflow --skills cpp-coding\n"
            "  python tools/installer.py /path/to/project --bundles target-bundle\n"
            "  python tools/installer.py /path/to/project --bundles dev-workflow-harness\n"
            "  python tools/installer.py /path/to/project --dev-workflow\n"
            "  python tools/installer.py /path/to/project --uninstall --agents my-agent\n"
            "  python tools/installer.py /path/to/project --uninstall --commands commit\n"
            "\n"
            "Run without arguments to open the GUI."
        ),
    )
    parser.add_argument(
        "target",
        nargs="?",
        help="Destination project root.",
    )
    parser.add_argument(
        "--bundles",
        nargs="+",
        metavar="ID",
        help=(
            "Bundle ids from bundles.json or target-bundle to install or uninstall. "
            "A bundle may include skills, agents, and commands."
        ),
    )
    parser.add_argument(
        "--skills",
        nargs="+",
        metavar="NAME",
        help="Skill names to install or uninstall (default: all discovered skills unless --bundles is set).",
    )
    parser.add_argument(
        "--agents",
        nargs="+",
        metavar="NAME",
        help="Agent names to install or uninstall (default: all discovered agents).",
    )
    parser.add_argument(
        "--commands",
        nargs="+",
        metavar="NAME",
        help=(
            "Command names to install or uninstall (default: all discovered "
            "commands). Commands install as command-skills under "
            ".agents/skills/cmd-<name>/ with disable-model-invocation: true."
        ),
    )
    parser.add_argument(
        "--guidelines",
        nargs="+",
        metavar="NAME",
        help=(
            "Behavioral guideline names (under guidelines/) to install or uninstall. "
            "Never part of the default install; bundles may carry them. "
            "Installed as the skill package .agents/skills/guidelines-<name>/ in the target."
        ),
    )
    parser.add_argument(
        "--dev-workflow",
        action="store_true",
        help=(
            "Alias for --bundles dev-workflow-harness: install or uninstall the complete "
            "dev-workflow harness (see tools/bundles.md for membership) as a unit."
        ),
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="Remove the selected skills, agents, commands, and guidelines from the target project.",
    )
    parser.add_argument(
        "--purge-legacy",
        action="store_true",
        help=(
            "Remove the target's pre-single-root install leftovers: .ai/, "
            ".cursor/skills|commands|agents/, .github/prompts/, "
            ".github/skills/, .claude/commands/, .agents/guidelines/, "
            ".agents/tools/, and .claude/skills/ only when it is a real "
            "directory (the bridge symlink is left alone). Composes with "
            "the kind selectors or runs standalone; requires TARGET."
        ),
    )
    parser.add_argument(
        "--override",
        action="store_true",
        help="Replace existing skills, agents, commands, and guidelines in the target project.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help=(
            "Preview the operation: report what would be installed, skipped, "
            "removed, or refused without writing anything to the target "
            "(including the .claude/skills bridge). The target must already exist."
        ),
    )
    return parser.parse_args(argv)


def run_cli(argv: Sequence[str]) -> int:
    args = parse_args(argv)
    if args.target is None:
        print("error: TARGET is required in CLI mode.", file=sys.stderr)
        print("Run without arguments to open the GUI.", file=sys.stderr)
        return 2

    purge_messages: list[str] = []
    # cr-101: the purge's own errors must reach the exit code on every
    # purge-involving path, not only the printed report — same
    # errors-recorded-exits-1 convention as run_operation's install and
    # uninstall errors.
    purge_failed = False
    try:
        target = Path(args.target).expanduser().resolve()
        # --purge-legacy composes with the kind selectors or runs standalone:
        # legacy leftovers go first so a fresh install lands clean.
        if args.purge_legacy:
            purge_result = purge_legacy_paths(target, dry_run=args.dry_run)
            purge_messages.append(
                format_purge_result(purge_result, dry_run=args.dry_run)
            )
            purge_failed = not purge_result.ok
        # --dev-workflow is an alias for --bundles dev-workflow-harness.
        bundle_ids = list(args.bundles or [])
        if args.dev_workflow and "dev-workflow-harness" not in bundle_ids:
            bundle_ids.append("dev-workflow-harness")
        has_kind_selectors = bool(
            bundle_ids
            or args.dev_workflow
            or args.skills
            or args.agents
            or args.commands
            or args.guidelines
        )
        if args.purge_legacy and not has_kind_selectors:
            # --purge-legacy standalone: purge only, no install/uninstall
            # operation (the no-selector default must not kick in).
            for purge_message in purge_messages:
                print(purge_message)
            return 1 if purge_failed else 0
        # AC-3: capture what the closure auto-added so run_operation can
        # render "Also selecting (dependencies)" lines; empty by default
        # (default install-all, uninstall, and no-dependency selections).
        added_dependencies: list[str] = []
        selection = resolve_cli_selection(
            bundle_ids=bundle_ids or None,
            skill_names=args.skills,
            agent_names=args.agents,
            command_names=args.commands,
            guideline_names=args.guidelines,
            target_root=target,
            uninstall=args.uninstall,
            added_out=added_dependencies,
        )
        if selection.is_empty:
            if not args.purge_legacy:
                raise InstallerError(
                    "Select at least one skill, agent, command, or guideline."
                )
            # --purge-legacy composed with selectors that resolved empty.
            for purge_message in purge_messages:
                print(purge_message)
            return 1 if purge_failed else 0
        explicit_self_regenerable_only = bool(
            args.guidelines
            and not (
                bundle_ids
                or args.dev_workflow
                or args.skills
                or args.agents
                or args.commands
                or args.purge_legacy
            )
        )
        code, message = run_operation(
            target=target,
            skills=selection.skills,
            agents=selection.agents,
            commands=selection.commands,
            guidelines=selection.guidelines,
            uninstall=args.uninstall,
            override=args.override,
            dry_run=args.dry_run,
            allow_self=explicit_self_regenerable_only,
            dependency_added=added_dependencies,
        )
    except InstallerError as exc:
        # cr-009: a purge already happened irreversibly before this error —
        # its report must reach the user, not vanish with the exception.
        for purge_message in purge_messages:
            print(purge_message)
            print()
        print(f"error: {exc}", file=sys.stderr)
        return 2

    # A dry run prints its banner exactly once, above every composed
    # section (purge report + operation report), so a composed preview
    # reads as one operation rather than several.
    if args.dry_run:
        print("Dry run — no changes were made:")
        print()
    for purge_message in purge_messages:
        print(purge_message)
        print()

    print(message)
    # cr-101: a purge composed with an install/uninstall must not let a
    # successful operation mask purge errors — the exit code reports the
    # whole run (1 when either recorded errors).
    if purge_failed:
        return 1
    return code


class HoverTooltip:
    """Show wrapped text in a delayed popup when the pointer hovers over a widget."""

    def __init__(self, widget: tk.Widget, text: str, *, delay_ms: int = 400) -> None:
        self.widget = widget
        self.text = text.strip()
        self.delay_ms = delay_ms
        self._tooltip: tk.Toplevel | None = None
        self._after_id: str | None = None

        if not self.text:
            return

        widget.bind("<Enter>", self._on_enter, add="+")
        widget.bind("<Leave>", self._on_leave, add="+")

    def _on_enter(self, _event: tk.Event) -> None:
        self._cancel_pending()
        self._after_id = self.widget.after(self.delay_ms, self._show)

    def _on_leave(self, _event: tk.Event) -> None:
        self._cancel_pending()
        self._hide()

    def _cancel_pending(self) -> None:
        if self._after_id is not None:
            self.widget.after_cancel(self._after_id)
            self._after_id = None

    def _show(self) -> None:
        self._after_id = None
        if self._tooltip is not None:
            return

        tooltip = tk.Toplevel(self.widget)
        tooltip.wm_overrideredirect(True)
        label = tk.Label(
            tooltip,
            text=self.text,
            justify=tk.LEFT,
            wraplength=420,
            relief=tk.SOLID,
            borderwidth=1,
            padx=8,
            pady=6,
        )
        label.pack()
        tooltip.update_idletasks()

        x = self.widget.winfo_pointerx() + 16
        y = self.widget.winfo_pointery() + 16
        tooltip.geometry(f"+{x}+{y}")
        self._tooltip = tooltip

    def _hide(self) -> None:
        if self._tooltip is not None:
            self._tooltip.destroy()
            self._tooltip = None

    def set_text(self, text: str) -> None:
        """Update tooltip text shown on the next hover."""
        self.text = text.strip()


class InstallerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("AIConfig Installer")
        self.root.minsize(720, 520)

        # Guideline skill packages stay on their own Guidelines panel —
        # the Skills panel lists ordinary skills only. Bundle-carried
        # guidelines are checked on that panel by the bundle toggles.
        # Command-skill dirs (cmd-<name>) belong to the Commands panel.
        self.skills = [
            name
            for name in discover_skills()
            if not name.startswith(GUIDELINE_SKILL_PREFIX)
            and not name.startswith(COMMAND_SKILL_DIR_PREFIX)
        ]
        self.agents = discover_agents()
        self.commands = discover_commands()
        self.guidelines = discover_guidelines()
        self.skill_descriptions = load_skill_descriptions(self.skills)
        self.agent_descriptions = load_agent_descriptions(self.agents)
        self.command_descriptions = load_command_descriptions(self.commands)
        self.guideline_descriptions = load_guidelines_descriptions(self.guidelines)
        self.skill_vars: dict[str, tk.BooleanVar] = {}
        self.agent_vars: dict[str, tk.BooleanVar] = {}
        self.command_vars: dict[str, tk.BooleanVar] = {}
        self.guideline_vars: dict[str, tk.BooleanVar] = {}

        self.target_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="install")
        self.override_var = tk.BooleanVar(value=False)
        self._syncing_bundle_selection = False
        # Selection-dynamics guards (distinct from the bundle guard the
        # bundle code toggles independently):
        # - _reconciling_selection: suppresses the trace handler while a
        #   reconcile pass mutates vars — the cascade's own writes must not
        #   re-enter the handler against a stale snapshot.
        self._reconciling_selection = False
        # Previous checkbox states, diffed by the trace handler to tell a
        # user check from a user uncheck (the trace fires on any write).
        self._prev_selection: dict[str, bool] = {}
        self.skill_bundles = load_skill_bundles()
        self._bundle_buttons: dict[str, ttk.Checkbutton] = {}
        self._target_bundle: Bundle | None = None
        self._target_bundle_button: ttk.Checkbutton | None = None
        self._target_bundle_tooltip: HoverTooltip | None = None
        self._help_window: tk.Toplevel | None = None

        self._build_ui()
        self.target_var.trace_add("write", lambda *_args: self._refresh_target_bundle())
        self._refresh_target_bundle()
        # Seed the selection snapshot after the panels exist: the trace
        # handler diffs against it to classify user events.
        self._update_prev_selection()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill=tk.BOTH, expand=True)

        target_frame = ttk.LabelFrame(outer, text="Target project", padding=8)
        target_frame.pack(fill=tk.X, pady=(0, 8))
        ttk.Entry(target_frame, textvariable=self.target_var).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 8)
        )
        ttk.Button(target_frame, text="Browse…", command=self._browse_target).pack(side=tk.LEFT)

        lists = ttk.Frame(outer)
        lists.pack(fill=tk.BOTH, expand=True)

        self._add_checkbox_list(
            lists,
            title="Skills",
            items=self.skills,
            var_map=self.skill_vars,
            column=0,
            skill_selection=True,
            descriptions=self.skill_descriptions,
            help_command=self._show_skills_help,
        )
        self._add_checkbox_list(
            lists,
            title="Agents",
            items=self.agents,
            var_map=self.agent_vars,
            column=1,
            descriptions=self.agent_descriptions,
            help_command=self._show_agents_help,
        )
        self._add_checkbox_list(
            lists,
            title="Commands",
            items=self.commands,
            var_map=self.command_vars,
            column=2,
            descriptions=self.command_descriptions,
            help_command=self._show_commands_help,
        )
        self._add_checkbox_list(
            lists,
            title="Guidelines",
            items=self.guidelines,
            var_map=self.guideline_vars,
            column=3,
            descriptions=self.guideline_descriptions,
            help_command=self._show_guidelines_help,
        )

        self._add_bundles_panel(outer)

        options = ttk.LabelFrame(outer, text="Options", padding=8)
        options.pack(fill=tk.X, pady=8)
        ttk.Radiobutton(options, text="Install", variable=self.mode_var, value="install").pack(
            side=tk.LEFT, padx=(0, 12)
        )
        ttk.Radiobutton(
            options, text="Uninstall", variable=self.mode_var, value="uninstall"
        ).pack(side=tk.LEFT, padx=(0, 12))
        ttk.Checkbutton(options, text="Override existing", variable=self.override_var).pack(
            side=tk.LEFT
        )

        actions = ttk.Frame(outer)
        actions.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(actions, text="Run", command=self._run).pack(side=tk.LEFT)
        ttk.Button(actions, text="Close", command=self.root.destroy).pack(side=tk.LEFT, padx=8)

        log_frame = ttk.LabelFrame(outer, text="Output", padding=8)
        log_frame.pack(fill=tk.BOTH, expand=True)
        self.log = scrolledtext.ScrolledText(log_frame, height=12, state=tk.DISABLED)
        self.log.pack(fill=tk.BOTH, expand=True)

    def _add_bundles_panel(self, parent: ttk.Frame) -> None:
        bundles = ttk.LabelFrame(parent, text="Bundles", padding=8)
        bundles.pack(fill=tk.X, pady=(0, 8))

        controls = ttk.Frame(bundles)
        controls.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(
            controls,
            text="Select all",
            command=lambda: self._set_all_bundled_skills(True),
        ).pack(side=tk.LEFT)
        ttk.Button(
            controls,
            text="Select none",
            command=lambda: self._set_all_bundled_skills(False),
        ).pack(side=tk.LEFT, padx=6)
        ttk.Button(controls, text="Help", command=self._show_bundles_help).pack(side=tk.RIGHT)

        for bundle in self.skill_bundles:
            button = ttk.Checkbutton(
                bundles,
                text=bundle.name,
                command=lambda b=bundle: self._toggle_bundle(b),
            )
            button.pack(anchor=tk.W)
            self._bundle_buttons[bundle.id] = button
            if bundle.description.strip():
                HoverTooltip(button, bundle.description)

        target_button = ttk.Checkbutton(
            bundles,
            text=TARGET_BUNDLE_NAME,
            state=tk.DISABLED,
            command=self._toggle_target_bundle,
        )
        target_button.pack(anchor=tk.W)
        self._target_bundle_button = target_button
        self._bundle_buttons[TARGET_BUNDLE_ID] = target_button
        self._target_bundle_tooltip = HoverTooltip(
            target_button,
            "Set a target project to scan installed skills.",
        )

    def _add_checkbox_list(
        self,
        parent: ttk.Frame,
        *,
        title: str,
        items: list[str],
        var_map: dict[str, tk.BooleanVar],
        column: int,
        skill_selection: bool = False,
        descriptions: dict[str, str] | None = None,
        help_command: Callable[[], None] | None = None,
    ) -> None:
        frame = ttk.LabelFrame(parent, text=title, padding=8)
        if column == 0:
            padx = (0, 4)
        else:
            padx = (4, 4)
        frame.grid(row=0, column=column, sticky="nsew", padx=padx)
        parent.columnconfigure(column, weight=1)
        parent.rowconfigure(0, weight=1)

        controls = ttk.Frame(frame)
        controls.pack(fill=tk.X, pady=(0, 6))
        if skill_selection:
            ttk.Button(
                controls,
                text="Select all",
                command=lambda: self._set_all_skills(True),
            ).pack(side=tk.LEFT)
            ttk.Button(
                controls,
                text="Select none",
                command=lambda: self._set_all_skills(False),
            ).pack(side=tk.LEFT, padx=6)
        else:
            ttk.Button(
                controls,
                text="Select all",
                command=lambda: self._set_all(var_map, True),
            ).pack(side=tk.LEFT)
            ttk.Button(
                controls,
                text="Select none",
                command=lambda: self._set_all(var_map, False),
            ).pack(side=tk.LEFT, padx=6)
        if help_command is not None:
            ttk.Button(controls, text="Help", command=help_command).pack(side=tk.RIGHT)

        canvas = tk.Canvas(frame, highlightthickness=0)
        scrollbar = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind(
            "<Configure>",
            lambda _event: canvas.configure(scrollregion=canvas.bbox("all")),
        )
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        for item in items:
            var = tk.BooleanVar(value=False)
            var_map[item] = var
            if var_map is not self.guideline_vars:
                var.trace_add("write", lambda *_args: self._on_selection_changed())
            button = ttk.Checkbutton(inner, text=item, variable=var)
            button.pack(anchor=tk.W)
            if descriptions is not None:
                description = descriptions.get(item)
                if description:
                    HoverTooltip(button, description)

        if not items:
            ttk.Label(inner, text="(none discovered)").pack(anchor=tk.W)

    def _selection_var_maps(self) -> list[dict[str, tk.BooleanVar]]:
        return [self.skill_vars, self.agent_vars, self.command_vars]

    def _current_selection(self) -> "BundleSelection":
        return BundleSelection(
            skills=self._selected(self.skill_vars),
            agents=self._selected(self.agent_vars),
            commands=self._selected(self.command_vars),
        )

    def _update_prev_selection(self) -> None:
        # Keyed by (kind, name): a skill and an agent can share a slug
        # (e.g. code-reviewer), and a name-keyed snapshot would conflate
        # the two panels' states.
        snapshot: dict[tuple[str, str], bool] = {}
        for kind, var_map in zip(
            ("skills", "agents", "commands"), self._selection_var_maps()
        ):
            for name, var in var_map.items():
                snapshot[(kind, name)] = bool(var.get())
        self._prev_selection = snapshot

    def _reconcile_after_batch(self) -> None:
        """One closure-wins reconcile pass over all panel vars (pr-002).

        Called at the end of every batch mutator that sets vars under
        _syncing_bundle_selection — a batch toggle must not fire per-
        checkbox cascade logic dozens of times; the one pass applies the
        event-kind dispatch's "batch" rule (auto-check deps, uncheck
        dependents of missing deps, fixpoint).
        """
        if self.mode_var.get() == "uninstall":
            # rr-003: no reconciliation in uninstall mode — teardown
            # stays exactly-what-you-selected.
            self._update_prev_selection()
            return
        reconciled = reconcile_selection(
            self._current_selection(),
            event="batch",
            member=None,
            uninstall=False,
        )
        self._apply_reconciled_states(reconciled)

    def _apply_reconciled_states(self, selection: "BundleSelection") -> None:
        # pr-014: writes under _reconciling_selection with the snapshot
        # refreshed before the guard releases.
        self._reconciling_selection = True
        try:
            for var_map, names in (
                (self.skill_vars, selection.skills),
                (self.agent_vars, selection.agents),
                (self.command_vars, selection.commands),
            ):
                for name, var in var_map.items():
                    var.set(name in set(names))
            self._update_prev_selection()
        finally:
            self._reconciling_selection = False
        self._sync_bundle_toggles()

    def _on_selection_changed(self) -> None:
        if self._syncing_bundle_selection or self._reconciling_selection:
            return
        self._sync_bundle_toggles()
        if self.mode_var.get() == "uninstall":
            # rr-003: uninstall mode only mirrors bundle highlighting;
            # the orphan report is that mode's dependency awareness.
            self._update_prev_selection()
            return
        # Event-kind dispatch (rr-004): diff the current states against the
        # snapshot to classify this write as a user check or uncheck, then
        # run exactly that rule. A check never cascades (nothing was
        # lost); an uncheck never auto-checks (it would re-check the
        # dependency the user just removed, making AC-2 unreachable).
        current: dict[tuple[str, str], bool] = {}
        for kind, var_map in zip(
            ("skills", "agents", "commands"), self._selection_var_maps()
        ):
            for name, var in var_map.items():
                current[(kind, name)] = bool(var.get())
        events: list[tuple[str, str, str]] = []
        for (kind, name), state in current.items():
            previous = self._prev_selection.get((kind, name), False)
            if state and not previous:
                events.append(("check", kind, name))
            elif previous and not state:
                events.append(("uncheck", kind, name))
        self._prev_selection = current
        if not events:
            return
        selection = self._current_selection()
        for event_kind, kind, name in events:
            selection = reconcile_selection(
                selection,
                event=event_kind,
                member=name,
                uninstall=False,
                member_kind=kind,
            )
        self._apply_reconciled_states(selection)

    def _set_all(self, var_map: dict[str, tk.BooleanVar], value: bool) -> None:
        self._syncing_bundle_selection = True
        try:
            for var in var_map.values():
                var.set(value)
        finally:
            self._syncing_bundle_selection = False
        self._sync_bundle_toggles()
        # Guidelines are outside the dependency graph — a guidelines
        # Select all/none must not re-check member panels.
        if var_map is not self.guideline_vars:
            self._reconcile_after_batch()

    def _set_all_skills(self, value: bool) -> None:
        self._set_all(self.skill_vars, value)

    def _effective_bundles(self) -> list[Bundle]:
        bundles = list(self.skill_bundles)
        if self._target_bundle is not None:
            bundles.append(self._target_bundle)
        return bundles

    def _bundle_member_pairs(self, bundle: Bundle) -> list[tuple[frozenset[str], dict[str, tk.BooleanVar]]]:
        """Return (members, var_map) pairs for each kind present in the bundle."""
        pairs: list[tuple[frozenset[str], dict[str, tk.BooleanVar]]] = []
        if bundle.skills:
            pairs.append((bundle.skills, self.skill_vars))
        if bundle.agents:
            pairs.append((bundle.agents, self.agent_vars))
        if bundle.commands:
            pairs.append((bundle.commands, self.command_vars))
        if bundle.guidelines:
            pairs.append((bundle.guidelines, self.guideline_vars))
        return pairs

    def _bundle_present_members(self, members: frozenset[str], var_map: dict[str, tk.BooleanVar]) -> list[str]:
        return sorted(name for name in members if name in var_map)

    def _all_bundled_member_names(self) -> list[str]:
        names: set[str] = set()
        for bundle in self._effective_bundles():
            for members, var_map in self._bundle_member_pairs(bundle):
                names.update(self._bundle_present_members(members, var_map))
        return sorted(names)

    def _set_all_bundled_skills(self, value: bool) -> None:
        present = self._all_bundled_member_names()
        if not present:
            return
        self._syncing_bundle_selection = True
        try:
            for bundle in self._effective_bundles():
                for members, var_map in self._bundle_member_pairs(bundle):
                    for name in self._bundle_present_members(members, var_map):
                        var_map[name].set(value)
        finally:
            self._syncing_bundle_selection = False
        self._sync_bundle_toggles()
        self._reconcile_after_batch()

    def _bundle_present_vars(self, bundle: Bundle) -> list[tk.BooleanVar]:
        """Return every present BooleanVar across all member kinds in bundle."""
        vars_list: list[tk.BooleanVar] = []
        for members, var_map in self._bundle_member_pairs(bundle):
            for name in self._bundle_present_members(members, var_map):
                vars_list.append(var_map[name])
        return vars_list

    def _toggle_bundle(self, bundle: Bundle) -> None:
        present_vars = self._bundle_present_vars(bundle)
        if not present_vars:
            return
        state = bundle_selection_state(present_vars, lambda var: var.get())
        new_value = bundle_toggle_target_state(state)
        self._syncing_bundle_selection = True
        try:
            for var in present_vars:
                var.set(new_value)
        finally:
            self._syncing_bundle_selection = False
        self._sync_bundle_toggles()
        self._reconcile_after_batch()

    def _toggle_target_bundle(self) -> None:
        if self._target_bundle is None:
            return
        self._toggle_bundle(self._target_bundle)

    def _update_target_bundle_tooltip(self, text: str) -> None:
        if self._target_bundle_tooltip is not None:
            self._target_bundle_tooltip.set_text(text)

    def _refresh_target_bundle(self) -> None:
        button = self._target_bundle_button
        if button is None:
            return

        self._target_bundle = None
        target_text = self.target_var.get().strip()
        if not target_text:
            button.state(["disabled"])
            self._update_target_bundle_tooltip("Set a target project to scan installed members.")
            self._sync_bundle_toggles()
            return

        try:
            target = Path(target_text).expanduser().resolve()
        except (OSError, RuntimeError):
            button.state(["disabled"])
            self._update_target_bundle_tooltip("Invalid target path.")
            self._sync_bundle_toggles()
            return

        if not target.exists() or not target.is_dir():
            button.state(["disabled"])
            self._update_target_bundle_tooltip("Target must be an existing directory.")
            self._sync_bundle_toggles()
            return

        try:
            validate_target(REPO_ROOT, target, create=False)
        except InstallerError as exc:
            button.state(["disabled"])
            self._update_target_bundle_tooltip(str(exc))
            self._sync_bundle_toggles()
            return

        bundle = build_target_bundle(
            target,
            available_skills=self.skills,
            available_agents=self.agents,
            available_commands=self.commands,
            available_guidelines=self.guidelines,
        )
        if bundle.is_empty:
            button.state(["disabled"])
            self._update_target_bundle_tooltip(
                f"{TARGET_BUNDLE_DESCRIPTION} No matching installed members found in target."
            )
            self._sync_bundle_toggles()
            return

        self._target_bundle = bundle
        button.state(["!disabled"])
        counts = [
            (len(bundle.skills), "skill"),
            (len(bundle.agents), "agent"),
            (len(bundle.commands), "command"),
            (len(bundle.guidelines), "guideline"),
        ]
        parts = [f"{count} {word}{'s' if count != 1 else ''}" for count, word in counts if count]
        self._update_target_bundle_tooltip(
            f"{TARGET_BUNDLE_DESCRIPTION} {', '.join(parts)} installed in target."
        )
        self._sync_bundle_toggles()

    def _apply_bundle_toggle_state(
        self,
        widget: ttk.Checkbutton,
        state: BundleSelectionState,
    ) -> None:
        if state == "all":
            widget.state(["!alternate", "selected"])
        elif state == "none":
            widget.state(["!alternate", "!selected"])
        else:
            widget.state(["alternate", "!selected"])

    def _sync_bundle_toggles(self) -> None:
        if not self._bundle_buttons:
            return

        for bundle in self._effective_bundles():
            button = self._bundle_buttons.get(bundle.id)
            if button is None:
                continue
            present_vars = self._bundle_present_vars(bundle)
            state = bundle_selection_state(present_vars, lambda var: var.get())
            self._apply_bundle_toggle_state(button, state)

        target_button = self._bundle_buttons.get(TARGET_BUNDLE_ID)
        if target_button is not None and self._target_bundle is None:
            self._apply_bundle_toggle_state(target_button, "none")

    def _browse_target(self) -> None:
        selected = filedialog.askdirectory(title="Select target project root")
        if selected:
            self.target_var.set(selected)

    def _append_log(self, text: str) -> None:
        self.log.configure(state=tk.NORMAL)
        self.log.insert(tk.END, text + "\n")
        self.log.see(tk.END)
        self.log.configure(state=tk.DISABLED)

    def _selected(self, var_map: dict[str, tk.BooleanVar]) -> list[str]:
        return sorted(name for name, var in var_map.items() if var.get())

    def _help_entries_for_selection(
        self,
        names: Sequence[str],
        descriptions: dict[str, str],
    ) -> list[tuple[str, str]]:
        return [(name, descriptions.get(name, "")) for name in names]

    def _show_help_window(self, title: str, content: str) -> None:
        if self._help_window is not None:
            try:
                if self._help_window.winfo_exists():
                    self._help_window.destroy()
            except tk.TclError:
                pass
            self._help_window = None

        window = tk.Toplevel(self.root)
        window.title(title)
        window.minsize(520, 360)
        window.transient(self.root)
        self._help_window = window

        frame = ttk.Frame(window, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)

        text = scrolledtext.ScrolledText(frame, wrap=tk.WORD, width=72, height=18)
        text.pack(fill=tk.BOTH, expand=True)
        text.insert(tk.END, content)
        text.bind("<Key>", lambda _event: "break")

        actions = ttk.Frame(frame)
        actions.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(actions, text="Close", command=window.destroy).pack(side=tk.RIGHT)

        window.lift()
        window.focus_force()

    def _show_skills_help(self) -> None:
        names = self._selected(self.skill_vars)
        entries = self._help_entries_for_selection(names, self.skill_descriptions)
        content = format_selection_help(entries, empty_message="No skills selected.")
        self._show_help_window("Skills — Help", content)

    def _show_agents_help(self) -> None:
        names = self._selected(self.agent_vars)
        entries = self._help_entries_for_selection(names, self.agent_descriptions)
        content = format_selection_help(entries, empty_message="No agents selected.")
        self._show_help_window("Agents — Help", content)

    def _show_commands_help(self) -> None:
        names = self._selected(self.command_vars)
        entries = self._help_entries_for_selection(names, self.command_descriptions)
        content = format_selection_help(entries, empty_message="No commands selected.")
        self._show_help_window("Commands — Help", content)

    def _show_guidelines_help(self) -> None:
        names = self._selected(self.guideline_vars)
        entries = self._help_entries_for_selection(names, self.guideline_descriptions)
        content = format_selection_help(entries, empty_message="No guidelines selected.")
        self._show_help_window("Guidelines — Help", content)

    def _show_bundles_help(self) -> None:
        entries = bundle_help_entries(
            self._effective_bundles(),
            present_members=self._bundle_present_vars,
            is_selected=lambda var: var.get(),
        )
        content = format_selection_help(entries, empty_message="No bundles selected.")
        self._show_help_window("Bundles — Help", content)

    def _run(self) -> None:
        target_text = self.target_var.get().strip()
        if not target_text:
            messagebox.showerror("Missing target", "Choose a target project folder.")
            return

        skills = self._selected(self.skill_vars)
        agents = self._selected(self.agent_vars)
        commands = self._selected(self.command_vars)
        guidelines = self._selected(self.guideline_vars)
        if not skills and not agents and not commands and not guidelines:
            messagebox.showerror(
                "Nothing selected",
                "Select at least one skill, agent, command, or guideline.",
            )
            return

        uninstall = self.mode_var.get() == "uninstall"
        try:
            # Inside the guard: an invalid dependency map raises
            # InstallerError like every other install failure, so the GUI
            # shows a dialog instead of silently aborting the callback.
            added_dependencies: list[str] = []
            selection = resolve_panel_selection(
                skills,
                agents,
                commands,
                guidelines,
                uninstall=uninstall,
                added_out=added_dependencies,
            )
            target = Path(target_text).expanduser().resolve()
            code, message = run_operation(
                target=target,
                skills=selection.skills,
                agents=selection.agents,
                commands=selection.commands,
                guidelines=selection.guidelines,
                uninstall=uninstall,
                override=self.override_var.get(),
                dependency_added=added_dependencies,
            )
        except InstallerError as exc:
            messagebox.showerror("Error", str(exc))
            return

        self._append_log(message)
        if code != 0:
            messagebox.showwarning("Completed with errors", "See output for details.")
            return


def run_gui() -> int:
    if tk is None:
        # The guarded import came up empty: no python3-tk on this host.
        print(
            "error: tkinter is not available, so the GUI cannot start.\n"
            "Install python3-tk (or run on a host with tkinter) or use the "
            "CLI instead, for example:\n"
            "  python tools/installer.py /path/to/project",
            file=sys.stderr,
        )
        return 2
    if not sys.platform.startswith("win") and not os.environ.get("DISPLAY"):
        print(
            "error: No display available for the GUI.\n"
            "Use the CLI instead, for example:\n"
            "  python tools/installer.py /path/to/project",
            file=sys.stderr,
        )
        return 2

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(f"error: Could not start GUI: {exc}", file=sys.stderr)
        print(
            "Use the CLI instead, for example:\n"
            "  python tools/installer.py /path/to/project",
            file=sys.stderr,
        )
        return 2

    try:
        InstallerApp(root)
    except InstallerError as exc:
        root.destroy()
        messagebox.showerror("Bundle config error", str(exc))
        return 2

    root.mainloop()
    return 0


def main() -> int:
    if len(sys.argv) == 1:
        return run_gui()
    return run_cli(sys.argv[1:])


if __name__ == "__main__":
    raise SystemExit(main())
