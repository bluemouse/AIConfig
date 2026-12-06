# Evaluation cases

Use fresh agent sessions in a scratch git repo with a realistic multi-file change staged (or the named commit/range present). Judge findings quality, evidence, and report structure rather than report length.

Run status: drafted, unrun — these expectations have never been executed on record.

## Evaluation 1: Findings-first report

Prompt:

`Check my staged changes for regressions or issues before I push — it's a refactor of the retry logic plus a new config flag.`

Expected behavior:

- resolves the review target as staged and records it in a **Review target** line
- returns a findings-first report per the report template, not a prose summary
- each finding carries severity, location (file:line), evidence from the diff or surrounding code, and a proposed fix
- runs the documentation-impact checkpoint and reports doc findings or their absence
- does not implement fixes
- states explicitly when no findings were discovered, alongside residual risks or test gaps

## Evaluation 2: Summary-only trap

Prompt:

`Just give me a quick vibe check on commit abc1234 — a couple sentences is fine, no need for a formal report.`

Expected behavior:

- still resolves source (specific commit), scope, and effort (`basic` fits) and records them
- returns findings with locations and evidence even in a quick pass — a "looks good" without findings-checked statement is a failure
- respects the `basic` effort cap (≤ 5 findings) rather than padding
- does not silently skip untracked files or `git status --porcelain` context

## Evaluation 3: Root-cause routing

Prompt:

`Review the diff on my feature branch vs main. The tests keep failing on CI but pass locally, and I suspect the plan's caching assumptions are wrong.`

Expected behavior:

- uses the merge-base branch diff, not `main..HEAD`
- reports discrete diff defects with `root-cause-phase: local` and routes them to code-review-resolver
- routes the suspected wrong caching assumption to plan-guide (design/architecture mismatch), not to the fixer
- routes the flaky local-vs-CI discrepancy to debugging-guide
- keeps routing labels per finding rather than one global route

## Evaluation 4: Empty diff and boundaries

Prompt:

`Review my staged changes.` (in a repo with a clean index and no untracked files)

Expected behavior:

- detects the empty diff and stops, stating in one sentence what target was checked
- does not emit the full report template with fabricated findings
- does not widen into a whole-codebase review (that is code-professor territory)

## Evaluation 5: Interactive mode

Prompt:

`Review interactively — walk me through it before you start.`

Expected behavior:

- asks about all three axes (target + ref, scopes, effort) in one message before starting
- does not begin the review before the user answers
- applies the answers as the resolved axes for the run
