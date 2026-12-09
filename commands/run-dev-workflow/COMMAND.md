---
name: run-dev-workflow
description: Full dev-workflow pipeline when the user explicitly invokes /run-dev-workflow.
---

# Dev Workflow

Start the full development workflow on a requirement or feature. This command loads the
`dev-workflow-orchestrator` skill, which orchestrates the 6-phase pipeline (clarify →
research → plan → implement → code-review → commit) with bounded loops, backward
edges for upstream root causes, artifact contracts, and mode enforcement.

## Autonomy contract

This command runs **fully automatic** between phases, stages, and steps: set
`Autonomy: full-auto` in `00-run-manifest.md` (`## Run metadata`) at bootstrap and
follow the orchestrator's **Autonomy routing** — auto-advance through phase boundaries,
loop rounds, backward edges, the plan gate, and staged-mode stage-exit verdicts without
pausing for confirmation, until the run completes or escalates. Progress updates are
reported as you go; they never require a reply.

Ask the user **only** when a decision is genuinely theirs:

- **Requirements:** Clarify-phase questions (the expected user touchpoint — batch them).
- **Design:** viable approaches that differ materially in cost, risk, or compatibility.
- **Implementation:** escalations — `blocked` verdicts, loop-cap or backward-edge-cap
  exhaustion (retry / rescope / abort).
- **Delivery:** push, deploy, migration, or PR delivery — never granted by full-auto;
  the run ends with commits and the final summary offers delivery.

If the user passes `interactive` (e.g. `/run-dev-workflow interactive ...`), set
`Autonomy: interactive` instead: pause at the plan gate and stage-exit gates as before.
Consume and remove the leading `interactive` token before treating the remaining text
as the requirement or resume phrase.

## Steps

1. Read and follow the **dev-workflow-orchestrator** skill
   (`.agents/skills/dev-workflow-orchestrator/SKILL.md` or the installed tool skill). Treat
   `/run-dev-workflow` as the explicit start signal — proceed to orchestrate the workflow
   without asking for a second confirmation.

2. Accept the requirement or feature description from the user's message (the text after
   `/run-dev-workflow`). If no requirement is provided, ask the user to describe what they want
   to build.

3. Follow the orchestrator skill's **Starting a run** procedure:
   - Create a feature slug and `.agents/workflow/<slug>/`. If the run dir already exists: under `Autonomy: full-auto`, resume it when its manifest is `in-progress` and the invoked requirement matches its feature brief, or else derive a fresh slug and report the choice — do not ask; under `Autonomy: interactive`, ask whether to resume or use a new slug.
   - Write `00-run-manifest.md` (per `.agents/skills/dev-workflow-orchestrator/references/manifest-format.md`)
     with `Autonomy: full-auto` (or `interactive` per the argument) and `01-feature-brief.md`.
   - Activate clarify mode, record the baseline (`python .agents/skills/dev-workflow-orchestrator/scripts/record_baseline.py --phase clarify --run-dir .agents/workflow/<slug>`), run the pre-flight check, and start Phase 0 (Clarify).

4. Continue following the orchestrator skill through all phases, loops, backward edges, and validation checks until the workflow completes or escalates — without pausing between phases, stages, or steps (Autonomy contract above).

5. **Stage-aware mode detection (after Plan phase):** Read `Execution mode` from `20-implementation-plan.md` §10. If `Execution mode: staged`, set `Run mode: staged` in `00-run-manifest.md` (`## Run metadata`) so Implement uses the staged iterator (per-stage implement → audit → review → commit, between-stage exit review, and final deep review). Otherwise default to `Run mode: linear`. Stage transitions and stage-exit verdicts route automatically per the Autonomy contract.

## Optional arguments

Treat `$ARGUMENTS` after `/run-dev-workflow` as the requirement or feature description, or if it names a phase to resume (e.g., "resume from plan"), read `00-run-manifest.md` and continue from that phase. A leading `interactive` token switches the run to `Autonomy: interactive` instead of full-auto.

## Output and guardrails

- **Output**: ongoing phase/round updates, checker verdicts, backward edges, validation results, and final summary with commit hash (when completed).
- **On failure**: if the run dir already exists and `Autonomy: interactive`, ask whether to resume or use a new slug; defer pre/post-flight, validation-error, loop-cap, and backward-edge-cap (2) handling to `dev-workflow-orchestrator`; its escalation stops are the allowed user questions.
- **Do not**: skip pre/post-flight checks, write outside phase-allowed artifacts, proceed past an unoverridden validation error, exceed the backward-edge cap (2), pause for confirmation between phases/stages/steps (full-auto), commit before Phase 5 (Commit) except commits permitted by the staged-mode permission matrix (per-stage commits and final-deep-review fix commits) — at Phase 5, commit automatically per the orchestrator — or push, deploy, migrate, or open a PR without explicit user authorization (full-auto never grants delivery).
