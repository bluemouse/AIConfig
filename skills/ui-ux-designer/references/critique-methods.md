# Critique Methods

Deep evaluation methods for UX audits: cognitive-load assessment, Nielsen heuristic
scoring, and persona walkthroughs. Load this **in addition to** `review-checklist.md`
when the user asks for a scored critique, cognitive-load analysis, or multi-persona flow
audit. Fold every surfaced issue into `review-checklist.md`'s single deduplicated
Critical → Low severity list (append the heuristic score table or persona summary only
when it adds signal).

## Cognitive load assessment

Cognitive load is the total mental effort to use an interface; overloaded users make
mistakes and leave. Three types:

- **Intrinsic** — the task's own complexity. Structure it: discrete steps, scaffolding (templates, defaults, examples), progressive disclosure, grouped related decisions.
- **Extraneous** — load caused by bad design. Eliminate ruthlessly: confusing navigation, unclear labels, visual clutter, inconsistent patterns, unnecessary steps between intent and result.
- **Germane** — effort spent building understanding. Support it: consistent patterns that reward learning, feedback that confirms correct understanding, onboarding that teaches through action.

### Working memory rule

Users hold ≤ 4 items in working memory at once. At any decision point, count the
distinct options/actions/information the user must consider simultaneously:

- ≤ 4: manageable. 5–7: group or disclose progressively. 8+: overloaded — users skip, misclick, or abandon.
- Practical: 1 primary + 1–2 secondary buttons, rest in a menu; ≤ 5 top-level nav items; one reading path for long content; one decision per screen for galleries/indexes.

### Checklist (count failures)

1. Single focus — primary task completable without competing distraction?
2. Chunking — information in digestible groups (≤ 4 items per group)?
3. Grouping — related items visually grouped (proximity, borders, shared background)?
4. Visual hierarchy — is the most important thing immediately obvious?
5. One thing at a time — one decision before the next?
6. Minimal choices — ≤ 4 visible options at each decision point?
7. Working memory — must the user remember a previous screen to act here?
8. Progressive disclosure — complexity revealed only when needed?

0–1 failures = low load; 2–3 = moderate (address soon); 4+ = high (critical fix).

### Named violations

| Violation | Fix |
| --- | --- |
| Wall of options (10+ choices, no hierarchy) | Group into categories, highlight recommended, progressive disclosure |
| Memory bridge (step 1 info needed at step 3) | Keep context visible or repeat it where needed |
| Hidden navigation (user builds a mental map) | Show current location (breadcrumbs, active states, progress) |
| Jargon barrier | Plain language; define unavoidable domain terms inline |
| Visual noise floor (equal visual weight everywhere) | One primary element, 2–3 secondary, rest muted |
| Inconsistent pattern (same action, different UI) | Standardize: same action type = same component |
| Multi-task demand (read + decide + navigate at once) | Sequence the steps |
| Context switch (jumping between screens for one decision) | Co-locate the information each decision needs |

## Nielsen heuristic scoring

Score each heuristic 0–4 (4 = genuinely excellent, not "good enough"). Report scores
with evidence; a low score without a cited example is an opinion, not a finding.

1. **Visibility of system status** — timely feedback: loading indicators, action confirmations, progress, current location, inline validation.
2. **Match between system and real world** — user's language, logical order, recognizable metaphors, domain-appropriate terms.
3. **User control and freedom** — undo/redo, cancel, clear back path, easy way to clear filters/selections, escape from long processes.
4. **Consistency and standards** — same words/actions/results everywhere; platform conventions followed.
5. **Error prevention** — confirmation before destructive actions, input constraints, smart defaults, autosave/draft recovery.
6. **Recognition rather than recall** — visible options, contextual help, recent items, autocomplete, labeled icons.
7. **Flexibility and efficiency of use** — keyboard shortcuts, bulk actions, power features that don't complicate basics.
8. **Aesthetic and minimalist design** — every element serves a purpose; no decorative clutter competing for attention.
9. **Error recognition, diagnosis, recovery** — plain-language errors naming the problem and the fix, near the source, preserving user work.
10. **Help and documentation** — searchable, task-focused, contextual, concise.

## Persona walkthroughs

Walk the primary user action as 2–3 archetypes matched to the interface; report specific
red flags, not generic concerns.

- **Impatient power user ("Alex")** — expert, hates hand-holding. Red flags: unskippable onboarding, no keyboard paths, slow unskippable animations, one-at-a-time workflows where batch is natural, redundant confirmations for low-risk actions.
- **Confused first-timer ("Jordan")** — never used this product category. Red flags: icon-only navigation, unexplained jargon, no visible help, ambiguous next steps, no confirmation that an action succeeded.
- **Accessibility-dependent user ("Sam")** — screen reader and/or keyboard-only. Red flags: click-only interactions, invisible focus, color-only meaning, unlabeled controls, time limits without extension, custom components breaking screen-reader flow.
- **Deliberate stress tester ("Riley")** — probes edges: empty/1000-item lists, very long strings, emoji/RTL input, refresh mid-flow, multiple tabs. Red flags: silent failures, broken post-error state, useless empty states, lost work on refresh, inconsistent behavior between similar interactions.
- **Distracted mobile user ("Casey")** — one-handed, interrupted, slow connection. Red flags: primary actions outside the thumb zone, no state persistence, heavy required typing where selection would work, non-lazy assets, tiny or crowded touch targets.

Selection guide: landing/marketing → Jordan, Riley, Casey; dashboard/admin → Alex, Sam;
checkout → Casey, Riley, Jordan; onboarding → Jordan, Casey; data-heavy → Alex, Sam;
form-heavy wizards → Jordan, Sam, Casey. When the project documents real users, derive
1–2 additional personas from that description instead of inventing audience details.
