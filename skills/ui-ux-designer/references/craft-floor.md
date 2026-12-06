# Craft Floor

The quality floor for built UI: verification checks on the rendered result, and generic
patterns to refuse. Load after direction is settled and apply without announcing the
checklist. A pinned brief or committed visual world overrides every stylistic default
here (accessibility and destructive-action safety remain non-negotiable); the floor
holds the mechanics, it never picks direction.

## Verify

Each check runs on the built result, not the intention. Where a render is available,
verify at the sizes it ships at and batch checks into one look.

- **Contrast**: verify rendered WCAG 2.2 AA contrast (see `accessibility.md`). On colored surfaces, tint secondary text from that hue or the foreground — never neutral gray.
- **Depth**: shadows carry an offset and a soft blur; a zero-offset colored halo is decoration, not elevation.
- **Spacing**: tight groups, generous separation between groups, more space above a heading than below it. Inspect computed values, not intent.
- **Type**: prose measure per `design-foundations.md` (45–75ch, capped ~65–75ch on wide viewports), obvious scale and weight steps, balanced headings. Test real copy at every breakpoint and fix overflow.
- **Motion**: `[Persuade/Experience]` one authored moment rather than scattered effects or one identical entrance on every section; ease-out from an already-visible default, exit faster than enter. `[Operate/Read]` state-conveying transitions only (150–250ms), no page-load choreography.
- **States**: every interactive and data-bearing element renders real content, working controls, keyboard focus, and all applicable states (see `interaction-patterns.md`).
- **Browser surfaces `[Web]`**: style unstyled browser defaults from the palette — text selection, caret, focus rings, underline offset, and `tabular-nums` in numeric data. Keep native scrollbars on Operate surfaces so platform affordances stay familiar.
- **Copy**: the product's own language. Controls name their action (`"Delete project"`, not `"OK"`); errors name the problem and recovery.
- **Coverage**: every brief requirement present and findable within seconds.

## Refuse — generic AI-slop patterns

These are defaults to refuse when the axis is free; a pinned brief can earn them back.
Reaching for one by reflex means rewriting the element, not softening it.

Page scaffolds:

- Same-size cards of icon + heading + text as the page structure; cards are the lazy container, and nested cards are always wrong.
- The hero-metric template (big number, small label, supporting stats, accent) as a reflex.
- Decorative or redundant kicker/eyebrow labels above headings (e.g., `"FEATURES"` above `"Powerful Features"`). Keep overlines only when they carry distinct functional metadata (step numbers, categories, timestamps).
- Section numbers (`01 / 02 / 03`) unless the sequence itself carries information.
- A modal for a task needing neither interruption nor protected focus — exhaust inline and progressive alternatives first.

Surface habits:

- Gradient text; emphasis comes from weight or size.
- Glass and blur as decoration rather than a specific earned effect.
- A one-sided accent bar down the edge of a rounded box (border, inset shadow, or pseudo-element) — use a full border, a tint, or a leading icon/label.
- Hard zero-blur offset shadows outside a genuinely neobrutalist world.
- Sparklines, progress rings, and soft-shadowed rounded rectangles standing in for real content.
- Monospace as a costume for "technical" rather than for code, data, or measurement.
- `[Persuade/Experience]` A generic system display face as the display voice of a distinctive brand page — source a face whose character matches the brief (system fonts are fine and often right for Operate/Read).
- Unicode glyphs or emoji standing in for an icon system (see `design-foundations.md`).
- `[Persuade/Experience]` Geometric masks (circle, polygon, radial-gradient cutout) approximating a photographic subject's organic edge — derive an alpha matte or produce a cut-out asset.
- Light or dark mode picked by category instead of by use scene (who, where, ambient light).

With every check green, spend the surface on the committed direction; when torn between
refined and committed, commit.
