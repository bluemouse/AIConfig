# Review Checklist

Default rubric, checklist, and report format for UI/UX reviews and critiques. Inspect
the actual artifact (code, mockup, or screenshot) before applying; cite the exact file,
component, or screen for every finding.

**When to add `critique-methods.md` or `craft-floor.md`**: use this file alone for
standard screen/PR/mockup reviews. Add `critique-methods.md` when the user asks for a
deep UX audit, Nielsen heuristic scoring, cognitive-load diagnosis, or persona
walkthroughs; add `craft-floor.md` when reviewing built UI or Persuade/Experience
surfaces for anti-slop patterns, copy discipline, and content truth. Roll all findings
into one deduplicated Critical → Low report below (never emit duplicate findings across
checklists).

## Severity rubric

Rank findings by user impact:

- **Critical**: blocks a core task, risks destructive data loss, or makes an essential workflow inaccessible (including keyboard/screen-reader inaccessibility of a primary action).
- **High**: causes frequent errors, severe confusion, or major inefficiency in a primary workflow; WCAG AA failures on body text or primary controls.
- **Medium**: noticeable friction, inconsistency, missing non-primary states (empty/loading/error), scaling or accessibility weakness, maintainability problem (hardcoded values bypassing tokens).
- **Low**: polish issue with limited workflow impact (spacing irregularities, minor motion timing, icon inconsistency).

## Checklist

Work through in order; skip what the artifact cannot show:

1. **Workflow**: can the user complete the core task? Is the primary action visible and singular? Any dead ends or missing back paths?
2. **States**: loading, empty, error, partial, success, disabled — present and designed (not blank screens or raw stack traces)?
3. **Destructive safety**: confirmations proportional to stakes; undo where possible; input preserved on failure?
4. **Accessibility**: contrast, keyboard operability, visible focus, touch target sizes, labels on icon-only controls, no color-only status, reduced-motion honored?
5. **Hierarchy**: one clear focal point; size/weight/color carrying hierarchy; progressive disclosure instead of clutter?
6. **Consistency**: token usage (no one-off hex/px), one icon set, spacing from the scale, component reuse over bespoke variants?
7. **Typography**: scale respected, body ≥ 16px web, line-height/length in range, real text not images?
8. **Color**: palette discipline, semantic status colors, dark mode re-mapping tokens (not inverting), danger reserved?
9. **Responsive/adaptive**: no horizontal scroll, breakpoints at content breaks, safe areas respected, window resizing handled?
10. **Motion**: purposeful, mode-appropriate durations (150–250ms Operate/Read; 150–300ms Persuade/Experience), exit faster than enter, compositor-friendly properties, reduced-motion variant?
11. **Platform fit**: native conventions honored (nav patterns, back behavior, system theme), links vs buttons correct on web?
12. **Performance as UX**: media sized/reserved (CLS), lazy loading, feedback within ~100ms, progress for > 1s waits?

## Report format

- Lead with a one-line verdict, then findings grouped by severity (Critical → High → Medium → Low).
- Each finding: what (exact location), why it matters (user impact), and the targeted fix.
- End with what is working well (brief) and the top 2–3 next actions.
- For mockups/screenshots: label inferred behavior as assumptions; do not invent what cannot be seen.
