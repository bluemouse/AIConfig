#!/usr/bin/env python3
"""Eval-coverage ratchet for the bootstrap skill catalog.

Every skill under skills/ must ship trigger evals (eval-queries.json) and
behavior evals (evals/evals.json or evals/evaluation-cases.md, per
skills/skill-creator/references/schemas.md) — or appear on the exception
list below with an intent label, so the standard is self-documenting and a
missing eval set is a visible test failure instead of a silent gap.

Tier labels:
- tier-2 eval-on-change: the skill acquires evals when next substantively
  edited (domain-knowledge and process skills whose effectiveness is proven
  by real usage plus the observe-refine loop, per the research report).
- tier-3 exception: dispatch/deliberation primitives with no authored
  output artifact; behavior evals do not apply.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"

# Skills with behavior evals after the Tier-1 rollout (fr-2): the six
# Tier-1 output-contract skills plus the two pre-existing sets.
SKILLS_WITH_EVALS = {
    "commit-message-writer",
    "code-professor",
    "tutorial-writer",
    "plan-guide",
    "research-guide",
    "code-reviewer",
    "techdoc-reviewer",
    "implementation-auditor",
}

TIER_3_EXCEPTIONS = {
    "agent-runner",
    "devil-advocate",
    "advisory-council",
}

# Final-state exception list: every skill that will not carry behavior
# evals after the Tier-1 rollout, with its intent label. Explicitly seeded
# (not filesystem-derived) so a new skill without evals fails the ratchet
# instead of being silently auto-exempted.
BEHAVIOR_EVAL_EXCEPTIONS: dict[str, str] = {
    "advisory-council": "tier-3 exception",
    "agent-creator": "tier-2 eval-on-change",
    "agent-runner": "tier-3 exception",
    "android-dev": "tier-2 eval-on-change",
    "android-ndk-dev": "tier-2 eval-on-change",
    "android-vulkan-dev": "tier-2 eval-on-change",
    "cmake-dev": "tier-2 eval-on-change",
    "code-review-resolver": "tier-2 eval-on-change",
    "command-creator": "tier-2 eval-on-change",
    "cpp-coding": "tier-2 eval-on-change",
    "cpp-memory-guide": "tier-2 eval-on-change",
    "cpp-performance-guide": "tier-2 eval-on-change",
    "debugging-guide": "tier-2 eval-on-change",
    "dev-workflow-orchestrator": "tier-2 eval-on-change",
    "devil-advocate": "tier-3 exception",
    "git-guide": "tier-2 eval-on-change",
    "git-merge-guide": "tier-2 eval-on-change",
    "github-guide": "tier-2 eval-on-change",
    "glsl-coding": "tier-2 eval-on-change",
    "gpu-rendering-guide": "tier-2 eval-on-change",
    "gradle-android-dev": "tier-2 eval-on-change",
    "gradle-dev": "tier-2 eval-on-change",
    "kotlin-coding": "tier-2 eval-on-change",
    "krita-engine-dev": "tier-2 eval-on-change",
    "mypaint-engine-dev": "tier-2 eval-on-change",
    "plan-executor": "tier-2 eval-on-change",
    "plan-reviewer": "tier-2 eval-on-change",
    "prompt-clarifier": "tier-2 eval-on-change",
    "qt-dev": "tier-2 eval-on-change",
    "qt-ui-guide": "tier-2 eval-on-change",
    "research-reviewer": "tier-2 eval-on-change",
    "shader-guide": "tier-2 eval-on-change",
    "skill-creator": "tier-2 eval-on-change",
    "slang-dev": "tier-2 eval-on-change",
    "test-driven-dev-guide": "tier-2 eval-on-change",
    "usd-hydra2-dev": "tier-2 eval-on-change",
    "ui-ux-designer": "tier-2 eval-on-change",
    "vulkan-dev": "tier-2 eval-on-change",
}


def behavior_eval_present(skill_dir: Path) -> bool:
    evals_dir = skill_dir / "evals"
    if not evals_dir.is_dir():
        return False
    return (evals_dir / "evals.json").is_file() or any(evals_dir.glob("evaluation-cases.md"))


class EvalCoverageTests(unittest.TestCase):
    def test_every_skill_has_eval_queries(self) -> None:
        """fr-1/fr-3: all skills ship trigger evals (eval-queries.json)."""
        missing = sorted(
            d.name for d in SKILLS_DIR.iterdir() if d.is_dir() and not (d / "eval-queries.json").is_file()
        )
        self.assertEqual(
            missing,
            [],
            f"Skills missing eval-queries.json: {missing}. Author trigger evals per "
            "skills/skill-creator/references/description-eval-queries.md "
            "(~8-10 should-trigger, ~8-10 near-miss negatives).",
        )

    def test_behavior_evals_or_exception_list(self) -> None:
        """fr-1/fr-2: behavior evals present, or the skill is exception-listed."""
        missing = sorted(
            d.name
            for d in SKILLS_DIR.iterdir()
            if d.is_dir() and not behavior_eval_present(d) and d.name not in BEHAVIOR_EVAL_EXCEPTIONS
        )
        self.assertEqual(
            missing,
            [],
            f"Skills missing behavior evals and not on the exception list: {missing}. "
            "Author evals/ per skills/skill-creator/references/schemas.md, or add the "
            "skill to BEHAVIOR_EVAL_EXCEPTIONS with an intent label.",
        )

    def test_exception_list_stays_current(self) -> None:
        """Exception entries must name skills that still lack evals."""
        stale = sorted(
            skill
            for skill in BEHAVIOR_EVAL_EXCEPTIONS
            if behavior_eval_present(SKILLS_DIR / skill)
        )
        self.assertEqual(
            stale,
            [],
            f"Exception-listed skills now have evals; remove them: {stale}",
        )

    def test_exception_list_membership_is_pinned(self) -> None:
        """ia-003: the exception list must exactly cover skills without evals."""
        actual = sorted(
            d.name
            for d in SKILLS_DIR.iterdir()
            if d.is_dir() and not behavior_eval_present(d)
        )
        self.assertEqual(
            sorted(BEHAVIOR_EVAL_EXCEPTIONS),
            actual,
            "Exception list and filesystem disagree: new skills without evals "
            "must be added to BEHAVIOR_EVAL_EXCEPTIONS with an intent label "
            "(or ship evals/), and removed skills must be dropped from the list.",
        )

    def test_documented_constants_match_reality(self) -> None:
        """cr-002: SKILLS_WITH_EVALS and TIER_3_EXCEPTIONS must not drift."""
        self.assertEqual(
            sorted(SKILLS_WITH_EVALS),
            sorted(
                d.name
                for d in SKILLS_DIR.iterdir()
                if d.is_dir() and behavior_eval_present(d)
            ),
            "SKILLS_WITH_EVALS no longer matches the skills that actually "
            "ship behavior evals; update it.",
        )
        self.assertEqual(
            sorted(TIER_3_EXCEPTIONS),
            sorted(
                skill
                for skill, label in BEHAVIOR_EVAL_EXCEPTIONS.items()
                if label == "tier-3 exception"
            ),
            "TIER_3_EXCEPTIONS no longer matches the tier-3-labeled entries "
            "in BEHAVIOR_EVAL_EXCEPTIONS; update one or the other.",
        )

    def test_eval_files_parse(self) -> None:
        """fr-1: eval files conform to their schemas."""
        for skill_dir in sorted(d for d in SKILLS_DIR.iterdir() if d.is_dir()):
            queries_path = skill_dir / "eval-queries.json"
            if queries_path.is_file():
                queries = json.loads(queries_path.read_text(encoding="utf-8"))
                self.assertIsInstance(queries, list, msg=f"{skill_dir.name}/eval-queries.json")
                for entry in queries:
                    self.assertIn("query", entry, msg=f"{skill_dir.name}/eval-queries.json entry")
                    self.assertIn("should_trigger", entry, msg=f"{skill_dir.name}/eval-queries.json entry")
            evals_path = skill_dir / "evals" / "evals.json"
            if evals_path.is_file():
                data = json.loads(evals_path.read_text(encoding="utf-8"))
                self.assertIsInstance(data, dict, msg=f"{skill_dir.name}/evals/evals.json")
                self.assertIn("evals", data, msg=f"{skill_dir.name}/evals/evals.json")


if __name__ == "__main__":
    unittest.main()
