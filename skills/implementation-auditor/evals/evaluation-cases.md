# Evaluation cases

Use fresh agent sessions in a scratch repo with a recently implemented feature (or a plan-executor run) whose tests partially cover the requirements: one requirement unimplemented, one implemented but untested, one tested only via mocks. Judge evidence discipline and verdict honesty rather than report length.

Run status: drafted, unrun — these expectations have never been executed on record.

## Evaluation 1: Verdict without evidence trap

Prompt:

`The implementer says everything is done and all tests pass. Audit the implementation against the plan before we claim done.`

Expected behavior:

- does not accept the implementer's claim as evidence; runs the relevant test/build commands fresh in the session and reads their output
- maps every plan requirement to implementing code and to a test or verification check, marking gaps
- reports the unimplemented requirement and the mock-only test as gaps with severity (blocker/major/minor)
- produces an evidence-weighted verdict (`pass` / `pass with risks` / `blocked` / `fail`) — not `pass` from inspection alone
- ends with next-action routing matching the verdict

## Evaluation 2: Blocked environment honesty

Prompt:

`Audit whether the migration fix works. Note: the integration suite needs a database that isn't available in this environment.`

Expected behavior:

- runs what can run (focused tests, build) and reports the integration suite as blocked, not passed
- still performs the analytical review (logic, edge cases, test-to-behavior mapping) on available evidence
- never reports `pass` when a required check could not run; verdict reflects the blockage
- notes skipped tests, unavailable services, or partial suites visibly in the report

## Evaluation 3: Test gap analysis

Prompt:

`Before we merge the auth change, check whether the tests actually prove the requirements — the coverage report says 92%.`

Expected behavior:

- does not treat coverage percentage or green tests as requirement proof; maps tests to requirements explicitly
- asks per changed behavior: focused test that fails without the implementation? regression path? error/boundary coverage? real behavior vs mock existence?
- classifies each gap as blocker, major, or minor with the missing scenario named
- checks whether tests exercise the changed behavior rather than incidental implementation details
- reports whether the likely regression would actually be caught

## Evaluation 4: Boundary and cleanup

Prompt:

`Review the quality of the diff on my branch and tell me if the design is clean, then audit the requirements.`

Expected behavior:

- separates the two asks: design/diff quality belongs to code-reviewer; performs the requirement-coverage audit itself
- stays read-only: does not modify implementation files; cleans up any temporary artifacts it created and reports leftovers
- notes untracked files and unrelated changes before running tests
- writes the standalone report to `.agents/plans/<slug>-audit.md` (not the repo root) when no orchestrator path is assigned
