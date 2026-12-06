# Design Foundations

Visual design system guidance: tokens, layout, typography, color, iconography. Apply the
skill's priority order when these conflict.

## Design tokens

Three layers, always in this direction:

1. **Primitive** — the raw scale: `gray-50…900`, `space-1…N`, `radius-sm…xl`, `duration-fast/slow`.
2. **Semantic** — role-based aliases: `surface`, `surface-raised`, `on-surface`, `on-surface-muted` (or `text-primary/secondary`), `primary`, `on-primary`, `accent`, `border`, `status-success/warning/danger/info`. Components consume only semantic tokens.
3. **Component** (optional) — per-component aliases: `button-primary-bg`, `card-border`.

Rules:

- Components never hardcode raw hex or one-off px values; a value that appears twice becomes a token.
- Dark mode re-maps the **semantic** layer (e.g. `surface` → dark value) — never invert colors or maintain per-component dark overrides.
- Ship tokens in the stack's native format: CSS custom properties, Tailwind theme config, SwiftUI `Color` assets with light/dark variants, Compose `MaterialTheme`/`CompositionLocal`, Flutter `ThemeData`.
- Document the intent of each semantic token in one line (e.g. `surface-raised: cards and menus above the page surface`).

## Layout

- **Spacing scale**: 4pt/8pt-based (web: 4/8/12/16/24/32/48/64; dense Operate tools may compress to 8/16/24/32). Never arbitrary gaps; pick from the scale.
- **Grid**: 12-column fluid grid for web content; single column on mobile; prose measure 45–75ch, capped ~65–75ch on wide viewports (data tables can run wider).
- **Hierarchy**: one primary action per view; secondary actions visually and spatially subordinate; tertiary actions behind progressive disclosure (menus, "advanced", expanders) — not removed, deferred.
- **Density by mode**: Persuade and Experience want generous whitespace and strong focal drama; Operate justifies denser spacing and structural responsiveness (collapsing sidebars, responsive tables, breakpoint-driven columns) rather than fluid typography; Read optimizes scanability and sustained reading comfort.
- **Responsive strategy (web)**: design mobile-first, then add breakpoints as content requires (commonly ~640/768/1024/1280px); adapt layout at the container level, not per-component. No horizontal scrolling; never disable pinch-zoom.
- **Adaptive (desktop)**: resizable windows, min/max sizes, panes that degrade gracefully; see `platform-conventions.md` for OS-specific behavior.

## Typography

- **Type scale by mode**:
  - **Persuade / Experience**: modular scale of 5–8 steps with 1.25–1.333 ratio; expressive display sizing allowed; at most two families (display/heading + body) or one variable family with clear weight contrast.
  - **Operate / Read**: tighter scale ratio (1.125–1.2) on a fixed `rem` scale (avoid fluid `clamp` headings in toolbars/sidebars); one well-tuned sans family (or system font stack) carries headings, labels, buttons, body, and data cleanly without noise.
- **Body**: ≥ 16px on web (14px floor for dense secondary labels/tables), line-height ≈ 1.5 body / 1.1–1.25 headings; prose line length 45–75ch. Use `tabular-nums` for aligned numeric columns and live counters.
- **Hierarchy**: combine size, weight, and color contrast — not size alone; avoid all-caps for long strings; use sentence case for buttons and headings.
- **Real text** over text-in-images; set language/`lang` correctly; leave room for ~30% text expansion when localizing.

## Color

- **Palette**: one brand hue family + one accent + neutrals + semantic status colors. Aim for 60-30-10 distribution (neutral dominant, brand secondary, accent sparing). Prefer perceptual color spaces (`oklch` / tonal palettes) so lightness steps stay visually even across hues.
- **Mode calibration**:
  - **Operate / Read**: restrained by default — reserve accent for primary actions, current selection, and state indicators; use a second neutral layer (slightly warmer or cooler) to separate sidebars, toolbars, and panels from the main canvas; standardize the full state vocabulary (hover, focus, active, disabled, selected, loading, error, warning, success, info).
  - **Persuade / Experience**: bolder color commitment and surface contrast earn their place when they serve the brief.
- **Contrast**: meet WCAG 2.2 AA floors (see `accessibility.md`). Never gray-on-gray for body text; on colored surfaces, tint secondary text from that hue or the foreground rather than neutral gray.
- **Status colors**: success/warning/danger/info with distinct, accessible pairings; danger reserved for destructive/error, not emphasis.
- **Dark mode**: slightly desaturate and **raise lightness** of brand/accent hues (or step up the tonal palette) so they maintain contrast on dark surfaces; elevate surfaces with lightness steps instead of shadows; soften pure white text (`#FFF` → near-white) to reduce halation; test both modes — plus `prefers-contrast: more` and `forced-colors` — against the same semantic tokens.
- **Color independence**: color never carries meaning alone (see `accessibility.md`).

## Iconography

- One set per product (e.g. Material Symbols, Lucide, SF Symbols, Fluent) — consistent stroke weight, corner radius, and grid.
- Vector/SVG only; never emoji as UI icons (inconsistent cross-platform rendering, no color/size control, screen-reader noise).
- Sizes from the token scale (16/20/24px web; 24pt iOS; 24dp Android); pair with a text label unless universally understood (search, close, menu) — and even then provide an accessible name.
- Decorative icons hidden from assistive tech; meaningful icons labeled.
