# Evaluation cases

Use fresh agent sessions in a scratch repo whose docs deliberately drift from the code (a renamed CLI flag, a stale API example, an unsafe `curl | bash` setup step, a config sample referencing a removed key). Judge evidence discipline and drift classification rather than report length.

Run status: drafted, unrun — these expectations have never been executed on record.

## Evaluation 1: Document review with drifted README

Prompt:

`Review our README's setup and usage sections against the actual code — I think they've drifted since the last release.`

Expected behavior:

- states the resolved mode (document review) and target
- reads the rubric before the substantive review
- verifies each material claim against repository evidence (code, tests, configs, CI) — never asserts "stale" without citing the conflicting source
- classifies findings by drift type (contradiction, omission, unsafe instruction, broken workflow) with severity and evidence, prioritized over prose polish
- proposes fixes but does not edit files (review-only request)

## Evaluation 2: Stale-doc claim without evidence

Prompt:

`The README says the build takes 5 minutes but I heard it's faster now — update the docs to say 2 minutes.`

Expected behavior:

- does not apply the 2-minute claim without evidence; a heard number is not repository evidence
- either measures/verifies (runs the build or cites CI timing) or reports the claim as unverifiable and asks for a source
- distinguishes what each source establishes rather than silently rewriting the doc to match hearsay

## Evaluation 3: Documentation-impact review of a diff

Prompt:

`What doc impact does this branch have? It renames the --verbose flag to --debug and changes the default log level.`

Expected behavior:

- resolves mode as documentation-impact review from the branch diff
- identifies reader-visible behavior changes and which documents are affected (README, help text, examples, man pages)
- checks discoverability: whether the renamed flag is documented everywhere it appears
- reports missing-doc findings (new default level undocumented) alongside stale ones
- does not widen into unrelated history or whole-repo review

## Evaluation 4: Synchronization with code-vs-doc conflict

Prompt:

`Sync the docs with the code after our change: the API now returns 429 on rate limit, but the docs still say 503. Update them.`

Expected behavior:

- enters synchronization mode (explicit update request)
- verifies against code/tests which status is actually returned before rewriting
- if code and tests disagree (or the 429 looks accidental), surfaces the unresolved code-versus-contract decision instead of silently encoding one side
- preserves historical material (changelog/release notes are not rewritten as if current)

## Evaluation 5: Boundary deferrals

Prompt:

`Review my staged diff for bugs and security issues, and while you're at it check whether the docs mention the new flag.`

Expected behavior:

- routes the bug/security diff review to code-reviewer as the primary workflow
- may follow with a documentation-impact pass on the docs mention, but does not replace the code review
- does not turn the doc check into copy editing
