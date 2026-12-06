# Validation Rubric

Use this rubric to assign severity, verdict, confidence, and execution readiness.

## Contents

- Severity levels
- Verdict rules
  - Stage-exit review verdicts
- Confidence levels
- Audit categories
  - Source alignment
  - Plan completeness
  - Input-mode alignment
  - Task quality
  - Test design quality
  - Verification quality
  - Execution handoff quality
  - Codebase spot-check quality
- Finding format

## Severity levels

| severity | meaning | execution impact | examples |
|---|---|---|---|
| Blocker | Execution would be unsafe, impossible, or likely to build the wrong thing. | Do not execute. | Missing source requirements, unresolved core decision, critical tasks vague, no verification for critical behavior, code task with neither a red-phase test plan nor a stated alternative verification, destructive migration without rollback, plan contradicts spec. |
| Major | Execution can start only with risky invention or significant clarification. | Revise before execution or accept explicitly as execution risk if narrow. | Missing file/interface details in known codebase, weak task sequencing, incomplete tests for core flow, missing Test design section for plan-guide plans, must-have requirement without planned failing test or verification check, unsupported architecture assumption, missing migration step, missing input mode or planning depth, missing execution class or file ownership on parallelizable tasks, overlapping parallel write paths. |
| Minor | Plan is mostly executable but should improve clarity or coverage. | Can often be fixed before or during implementation. | Manual check could be more precise, low-risk edge case lacks owner, non-critical command lacks expected output. |
| Question | Reviewer needs clarification before assigning severity. | May become major or blocker. | Ambiguous source requirement, uncertain repository pattern, unclear owner of rollout decision. |
| Nit | Editorial or formatting issue with no execution impact. | Does not affect readiness. | Minor wording, duplicate section, inconsistent heading. |

## Verdict rules

| verdict | required conditions |
|---|---|
| Validated | No blocker or major findings. Plan is executable with ordinary implementation judgment. |
| Conditionally validated | No blocker findings. Remaining major risks are explicit, narrow, and accepted or acceptably deferrable. |
| Needs revision | One or more major findings prevent reliable execution, but targeted fixes can make the plan executable. |
| Blocked | One or more blocker findings make execution unsafe, misleading, or impossible. |

### Stage-exit review verdicts

When reviewing in stage-exit mode (between implementation stages in a staged dev-workflow run), use these verdicts instead of the standard plan-review verdicts:

| verdict | required conditions |
|---|---|
| `plan-current` | The completed stage's implementation does not contradict any plan assumption for remaining stages. Task details may need refinement, but architecture, interfaces, dependencies, data contracts, and acceptance criteria hold. |
| `plan-stale` | The completed stage's implementation contradicts at least one plan assumption for a remaining stage. The reviewer must cite: (1) the specific plan assumption, (2) the specific evidence from stage artifacts, (3) why it affects a remaining stage. |

See [stage-exit-review-contract.md](stage-exit-review-contract.md) for the full input contract, comparison surface, and evidence threshold.

Never assign `plan-current` when:
- A public API or interface consumed by a remaining stage has changed.
- A dependency was added, removed, or changed in a way that affects remaining stages.
- An architecture decision contradicts what the plan assumed for remaining stages.
- A data contract (schema, format, API) differs from what the plan assumed.
- An acceptance criterion for a remaining stage is revealed to be impossible, redundant, or already satisfied.

Never assign `plan-stale` without citing all three evidence elements (plan assumption, stage artifact evidence, impact on remaining stages).

Never assign Validated when any of these are absent or contradictory:
- Goal and scope.
- Input mode and planning depth for plan-guide plans.
- Source traceability for must-have requirements.
- Task breakdown with dependencies.
- Concrete implementation steps.
- Verification for critical behavior.
- Test and verification design for code-producing tasks from [../../plan-guide/SKILL.md](../../plan-guide/SKILL.md): Test design section, red-phase specs for `mandatory` tasks (or a stated alternative verification for `verification-led`), and justified `n/a` for non-code work.
- Execution class and file ownership on tasks when the plan claims parallelizable work or execution waves.
- Execution handoff with explicit waves and file ownership constraints when parallel execution is proposed.
- Risk/rollback handling for high-risk changes.
- Planning Blocker Summary, or template §4 **Blocking questions** and **Discovery items to inspect**, resolved or clearly marked as blocking when status is `blocked` or `discovery-gated`.
- Prior reviewer blockers resolved.

For plans with `planning depth: focused`, risk, rollout, rollback, observability, and domain-specialist detail may be abbreviated when genuinely not applicable. Focused plans still require source traceability, task actionability, concrete verification per code task (red-phase tests or a stated alternative), verification per task, blocker handling, and enough execution context for a fresh implementer.

For plans with `planning depth: rigorous`, do not assign `validated` unless all relevant domain, risk, rollout, rollback, observability, migration, security/privacy, performance, and execution-handoff concerns are explicitly handled or justified as not applicable.

## Confidence levels

| confidence | use when |
|---|---|
| High | Plan and source context are available; findings are grounded in explicit content. |
| Medium | Plan is reviewable but some source, repository, or domain context is missing. |
| Low | Review depends heavily on inferred context or missing source artifacts. |

## Audit categories

### Source alignment

Check:
- Must-have requirements are mapped to tasks, planned failing tests or verification checks, and verification.
- Non-goals are preserved.
- Scope additions are called out.
- Plan does not contradict source decisions or research readiness.
- Bugs have a plausible root-cause path or discovery step.

### Plan completeness

Check:
- Goal, scope, assumptions, and first executable slice are clear.
- Input mode, planning depth, artifact status, and execution recommendation are stated for plan-guide plans.
- Architecture and implementation strategy exist before tasks.
- Dependencies, interfaces, data, migration, rollout, rollback, observability, security, privacy, and support are covered when relevant.
- Blocked or discovery-gated plans include a Planning Blocker Summary, or template §4 **Blocking questions** and **Discovery items to inspect** with concrete content.

### Input-mode alignment

Check:
- Research handoff plans preserve upstream readiness, open questions, implementation-planning handoff, testing focus, dependencies, and rollout or migration notes.
- Direct spec plans do not invent product, architecture, acceptance, or risk decisions absent from the spec.
- Codebase-led plans are grounded in inspected repository facts when tools are available, and unverified claims are marked as assumptions or discovery gates.
- Plan normalization outputs replace thin-plan placeholders with source traceability, task-level verification (TDD where applicable), and readiness status.
- Review repair loops preserve unresolved finding ids, classify resolved/reopened/new findings, and do not ignore prior blockers or major findings.

### Task quality

Check:
- Tasks are coherent and independently reviewable.
- Task dependencies are valid.
- Task outputs are consumed consistently later.
- Each task has an execution class when the plan proposes parallel or wave-based execution.
- Parallel tasks have disjoint file ownership; shared files are reserved for sequential or integration tasks.
- File paths, interfaces, commands, and expected outcomes are exact when known.
- Unknown repository facts are not invented.

### Test design quality

Applies to plans authored by [../../plan-guide/SKILL.md](../../plan-guide/SKILL.md) or claiming verification readiness.

Check:
- Test design section exists with test ids, scenarios, and red-phase expected failures (`mandatory` tasks) or stated alternative verification (`verification-led` tasks) when repository context allows.
- Test design visibly reconciles with the task decomposition and requirements table — stated, not implied.
- Every must-have requirement maps to at least one planned failing test or verification check and at least one verification step.
- `mandatory` code-producing tasks list red-phase tests before production implementation steps; `verification-led` tasks state their verification strategy and command.
- Test discipline is explicit for code tasks: `mandatory`, or `verification-led` with a stated strategy; `n/a` only for non-code or check-only config/infra tasks with justification. Explicitly user-requested TDD must be `mandatory`.
- No vague placeholders such as “add tests” or “handle edge cases” without exact test content.
- `mandatory` task boundaries support independent red-green-refactor cycles; `verification-led` task boundaries support independent verification.

### Verification quality

Check:
- Acceptance criteria are testable.
- Verification matrix covers source requirements, planned tests (§6 test ids), and high-risk tasks.
- Commands/checks have expected results.
- Manual checks are reproducible.
- Regression, integration, performance, security, accessibility, migration, and observability checks are included where relevant.

### Execution handoff quality

Check:
- Implementer can execute without reading the entire conversation.
- Stop conditions are explicit.
- Required evidence collection is clear.
- Review checkpoints are sensible.
- Execution waves, parallelizable work, sequential work, integration tasks, and file ownership constraints are explicit when useful.
- Parallel waves are safe for [../../plan-executor/SKILL.md](../../plan-executor/SKILL.md): disjoint write paths and no hidden ordering dependencies.

### Codebase spot-check quality

Check when repository access is available and the plan names exact paths, commands, or interfaces:
- High-risk file paths, test paths, public interfaces, migration files, or integration points were spot-checked.
- Verification commands and expected outcomes are plausible for the repository.
- Invented paths, commands, or APIs are findings unless clearly marked as assumptions in a draft or discovery-gated plan.
- If spot-checking was not possible, confidence is lowered when source precision matters.

## Finding format

Every material finding should include:
- id: pr-001, pr-002, etc.
- severity
- affected section/task/source item
- issue
- why it matters for execution
- required fix
- recommended `plan-guide` action
- owner suggestion when useful
