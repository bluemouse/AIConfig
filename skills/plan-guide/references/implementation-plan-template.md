# Implementation Plan Template

Use this structure for a plan that should be executable by a developer, engineer, or AI agent. Adapt section depth to scope, but do not omit traceability, test design, task details, verification, and readiness.

## Contents

- 1. Planning status
- 2. Goal and scope
  - Goal
  - In scope
  - Out of scope
  - First executable slice
- 3. Source traceability
- 4. Assumptions and decisions
  - Confirmed decisions
  - Planning assumptions
  - Blocking questions
  - Discovery items to inspect
- 5. Implementation strategy
- 6. Test design
- 7. Task breakdown
  - Task pg-001: [Concrete task title]
- 8. Verification matrix
- 9. Risk, rollout, and rollback
- 10. Execution handoff
  - Stage breakdown
- 11. Reviewer feedback status

```markdown
# Implementation Plan: [Feature / Fix / Change Name]

## 1. Planning status
- Status: draft | discovery-gated | ready for review | validated | conditionally validated | blocked
- Input mode: research handoff | direct spec | codebase-led | plan normalization | review repair loop
- Planning depth: focused | standard | rigorous
- Source artifact(s): [research-report / spec / requirements / bug report / codebase context / external plan]
- Upstream readiness: ready | conditionally ready | not ready | unknown
- Latest plan-reviewer status: not reviewed | validated | conditionally validated | needs revision | blocked
- Active planning roles/lenses: [list]
- Execution recommendation: do not execute yet | execute after review | execute with accepted risks | blocked

## 2. Goal and scope
### Goal
[One concise statement of the outcome.]

### In scope
- [Specific included behavior/change.]

### Out of scope
- [Explicit non-goal.]

### First executable slice
[Smallest coherent implementation slice if the full scope is large.]

## 3. Source traceability
| source id / section | requirement, decision, or constraint | plan coverage | test ids (§6) | verification ids (§8) |
|---|---|---|---|---|
|  |  | task ids | t-xxx | v-xxx |

## 4. Assumptions and decisions
### Confirmed decisions
- [Decision and source.]

### Planning assumptions
| assumption | confidence | impact if wrong | validation or mitigation |
|---|---|---|---|
|  | high/medium/low |  |  |

### Blocking questions
- [Include when status is blocked, draft, or discovery-gated.]

### Discovery items to inspect
- [Include when status is discovery-gated. List repository, system, or dependency facts that must be inspected before exact implementation steps can be written.]

## 5. Implementation strategy
- Recommended approach:
- Architecture/module boundaries:
- Interfaces and contracts:
- Data model or migration notes:
- Compatibility and rollout approach:
- Observability and support approach:
- Test discipline: `mandatory` (strict red-green-refactor) when the requirement, the plan, or the task's risk profile calls for it; `verification-led` for code tasks with a stated alternative verification strategy (e.g. fixture-gated check, schema conformance, build+run evidence); `n/a` for non-code/check-only work with concrete checks. Every task needs concrete verification either way.
- Alternatives rejected:

## 6. Test design

| test id | type | requirement ids | test file | test name / scenario | red-phase expected failure | fixtures / notes |
|---|---|---|---|---|---|---|
| t-001 | unit/integration/e2e/contract |  |  |  |  |  |

Reconciliation: [How the test design resolves conflicts with the task decomposition and requirements table — stated, not implied.]

## 7. Task breakdown

### Task pg-001: [Concrete task title]
- Purpose:
- Source requirements covered:
- Depends on:
- Execution class: parallel | sequential | integration
- File ownership:
  - Allowed write paths:
  - Shared files or parent-led integration:
- Files to create:
- Files to modify:
- Interfaces consumed:
- Interfaces produced:
- Implementation steps:
  1. Write failing test(s): [test file, name, scenario — must fail before production code.]
  2. [Minimal production change to pass the test.]
  3. [Refactor or integrate as needed.]
- Red-phase tests (write first):
  - [Exact test file, test name, scenario, expected failure.]
- Supplementary checks:
  - [Manual, integration, or observability check when needed.]
- Test discipline: mandatory | verification-led (code with a stated alternative verification strategy) | n/a (non-code or config/infra verified by checks only — justify)
- Verification:
  - Command/check: `[exact command or manual check]`
  - Expected result: [observable result]
- Acceptance criteria satisfied:
- Risks and rollback:
- Stop conditions:
- Suggested commit/review checkpoint:

[Repeat tasks with stable ids.]

## 8. Verification matrix
| id | type | command or check | expected result | covers |
|---|---|---|---|---|
| v-001 | unit/integration/e2e/manual/performance/security/observability |  |  | requirement/task ids |

## 9. Risk, rollout, and rollback
| risk | likelihood | impact | mitigation | rollback or fallback | owner/phase |
|---|---|---|---|---|---|
|  | high/medium/low | high/medium/low |  |  |  |

## 10. Execution handoff
- Execution mode: linear | staged
- Recommended execution order:
- Execution waves:
  - Wave 1: [parallel task ids and file ownership]
  - Wave 2: [dependent or integration task ids]
- Parallelizable work:
- Sequential work and why:
- Integration tasks:
- File ownership constraints:
- Critical path:
- Required preflight checks:
- Stop conditions:
- Verification evidence the implementer must collect: for `mandatory` tasks, failing test output before production code and passing test after each task; for `verification-led` and `n/a` tasks, the stated verification command and its observed result
- Review checkpoints:
- Post-implementation validation:

### Stage breakdown
[Include when Execution mode is `staged`. Omit for linear plans. A stage is a group of `pg-NNN` tasks that together form a self-contained, verifiable, committable unit. Each stage runs the full implement → audit → review → commit loop, with `plan-reviewer` stage-exit review between stages.]

| stage id | task ids | commit checkpoint | verification target |
|---|---|---|---|
| stage-1 | pg-001, pg-002 | [commit message or checkpoint description] | [verification command or check] |
| stage-2 | pg-003 | [commit message or checkpoint description] | [verification command or check] |
| stage-N | [task ids] | [commit message or checkpoint description] | [verification command or check] |

Stage notes:
- Stages are ordered; each stage depends on the prior stage's committed output.
- Between stages, `plan-reviewer` runs a stage-exit review emitting `plan-current` (light refinement) or `plan-stale` (full re-plan).
- After all stages commit, a final deep code review runs on the cumulative commit range.

## 11. Reviewer feedback status
[Include when a plan-reviewer report was provided.]
- Latest verdict and confidence:
- Findings resolved:
- Findings accepted as execution risks:
- Findings rejected with rationale:
- Remaining blockers or major issues:
- Re-review recommendation:
```

Rules:
- Replace every bracketed prompt with concrete content or remove the line.
- Do not include placeholders in a ready, validated, or conditionally validated plan.
- Mark missing source context as draft, discovery-gated, or blocked.
- Keep task ids stable across review iterations so reviewer findings remain traceable.
- Use `validated` only after plan-reviewer approval or explicit user acceptance of a reviewer-approved plan.
