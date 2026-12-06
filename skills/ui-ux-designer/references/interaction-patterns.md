# Interaction Patterns

Navigation, forms, feedback, states, and motion. Every screen ships all applicable
states; the happy path alone is an incomplete design.

## State coverage

Design each of these for every data-bearing view:

| State | Content |
| --- | --- |
| Loading | Skeletons matching final layout for content > 1s; spinner only for short indeterminate waits; never a blank screen |
| Empty | Explain what will appear, why it's absent, and the action to create/import content; illustration optional, CTA required |
| Error | What failed, why (if known), and retry/recovery; preserve user input |
| Partial/degraded | Show what loaded; mark what didn't with inline retry |
| Success | Confirmation proportional to stakes (inline for minor, toast for background, modal only for irreversible milestones) |
| Disabled | Visible but inert with a tooltip/label explaining why and how to enable |

Destructive actions: confirmation with a clear consequence statement ("Delete 3 files?
This can't be undone."), typed confirmation or undo window for high-stakes loss; prefer
undo over confirmation for reversible actions.

## Feedback

- Acknowledge input within ~100ms (pressed state, optimistic toggle); anything longer needs progress indication.
- Optimistic UI where the failure rate is low and rollback is clean; always reconcile with server truth and surface conflicts.
- Toasts/snackbars: transient, non-blocking, ≤ 1 action, never the only place errors live.
- Per-item feedback beats global (inline row status over a page-level banner).

## Forms

- Visible labels on every field — above by default; side-aligned acceptable in dense desktop forms; never placeholder-only. Placeholders show format examples, not labels.
- Validate on blur, not per keystroke; re-validate live once a field has an error so the user sees the fix land.
- Errors: actionable message adjacent to the field ("Password must be at least 12 characters" not "Invalid input"); summarize at the top for long forms and move focus to the first error.
- Preserve input across validation failures and navigation; never silently discard.
- Group and order fields by task logic; mark optional (not required) fields; defaults for everything sensibly defaultable.
- Primary submit = one per form; disable submit only for in-flight submissions, not for incomplete input (let validation explain instead).

## Navigation

- Predictable structure: ≤ 5 top-level destinations on mobile (tab bar); visible current location (active state, breadcrumbs); a working back path everywhere.
- Web: persistent header nav, breadcrumbs for deep hierarchies, URL reflects view state where shareable.
- Mobile: bottom tabs for top-level, stack push for detail, back gesture honored; hamburger/hidden nav is a last resort for deep utility only.
- Desktop: menus + toolbar + shortcuts; keyboard access to every command.
- Deep links and refresh survive (web); state restoration where the platform supports it.

## Data tables and dense data

- **Headers & scrolling**: sticky column headers on vertical scroll; preserve row identity (frozen first column) when horizontal scroll is unavoidable.
- **Alignment & numbers**: left-align text, right-align numbers/currency with `tabular-nums`, center-align short status badges or icons; keep column headers aligned with their values.
- **Empty vs. filtered-empty**: distinguish "no data yet" (create/import CTA) from "no rows match your filters" (one-click "Clear filters" action).
- **Scale & bulk actions**: paginate or virtualize large datasets (> ~100 rows); surface active sort/filter state visibly; show a contextual bulk-action bar when rows are selected.

## Motion

- Purpose: motion communicates relationship, hierarchy, or change — never decoration. If removing it loses no meaning, remove it.
- Durations by mode: micro-feedback 100–200ms; Operate/Read state transitions 150–250ms (no orchestrated page-load sequences — users load into a task); Persuade/Experience transitions 150–300ms (exit faster than enter; larger surfaces slower than smaller ones).
- Easing: standard ease-out for entering, ease-in for exiting, linear only for continuous loops; avoid bounce for utility UI.
- Spatial continuity: elements that change screens keep their position relationship (shared-element transitions where the platform supports them).
- Always honor `prefers-reduced-motion` / platform reduce-motion settings: replace movement with opacity or instant state changes.
- Performance budget: keep animations on compositor-friendly properties (`transform`, `opacity`); maintain 60fps or drop the effect.
