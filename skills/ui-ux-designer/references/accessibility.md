# Accessibility

Non-negotiable requirements for every design. Target **WCAG 2.2 AA** as the floor; these
are design-time decisions, not post-hoc fixes.

## Perceivable

- **Contrast**: 4.5:1 for body, placeholder, and small text; 3:1 for large text (≥ 24px regular / 18.66px bold) and meaningful UI components (input borders, icons, focus rings). Support `prefers-contrast: more` and Windows `forced-colors` (system high-contrast borders/focus stay visible).
- **Color independence**: never encode status by color alone — pair with icon, label, or pattern (chart series get distinct markers, not just hues).
- **Text, not images of text**; content reflows at 200% zoom (web) and larger dynamic type sizes (mobile) without loss.
- **Media alternatives**: alt text for informative images; `alt=""` for decorative; captions/transcripts for audio/video.

## Operable

- **Keyboard**: every action reachable and operable by keyboard; logical tab order matching visual order; no keyboard traps; skip link on dense web pages.
- **Visible, unobscured focus (WCAG 2.2)**: never remove focus outlines without an equal-or-better replacement; focus indicator ≥ 2px and 3:1 contrast; sticky headers, footers, and banners must not obscure the focused element (`scroll-margin-top` / inset padding).
- **Touch targets**: ≥ 44×44pt (iOS), 48×48dp (Android), 44×44px recommended on web (WCAG 2.2 minimum floor: 24×24 CSS px with spacing); inline links in prose are the exception — pad their hit area where practical.
- **Single-pointer alternatives (WCAG 2.2)**: every drag-and-drop or multi-finger gesture has a single-click/tap alternative (e.g., move-up/down buttons, menu action).
- **Timing**: no time-limits without pause/extend; no motion-triggered vestibular hazards (auto-playing parallax/carousels get controls and reduced-motion variants).
- **Shortcuts**: desktop apps provide keyboard shortcuts for frequent actions; never collide with screen-reader or OS shortcuts.

## Dialogs and overlays

- **Focus management**: move focus into the dialog on open, trap focus inside while modal, dismiss on `Esc` (unless an explicit confirmation is required), and restore focus to the triggering element on close.
- **Background isolation**: mark background content `inert` (or use native `<dialog>` / platform modal sheets) so screen readers and Tab cannot escape behind the overlay.
- **Container escape**: overlays (menus, popovers, tooltips) must escape `overflow: hidden` / `overflow: auto` ancestors via `<dialog>`, the Popover API, portals, or native sheets.

## Understandable and robust

- **Semantics**: use native elements/components with built-in semantics (buttons as buttons, links as links); custom controls get roles, names, and states (ARIA on web, `accessibilityLabel`/`contentDescription` on mobile).
- **Labels**: every interactive element has an accessible name — icon-only controls always; use concise imperative action labels (`"Search"`, `"Delete project"`, not `"Click to search"` or `"OK"`).
- **Screen reader flow**: heading hierarchy (one h1, no skipped levels), landmarks (nav/main/aside), logical reading order in DOM/semantic order; announce dynamic changes (live regions) without stealing focus.
- **Forms**: label associated with input, error text linked to its field, required state announced, autocomplete attributes on web.
- **Error identification**: errors described in text, not color or shape alone.

## Internationalization and RTL

- Design for ~30% text expansion (German, Russian) and contraction (Chinese, Japanese); no fixed-width text containers without truncation/ellipsis rules.
- Mirror layouts for RTL (`dir="rtl"`, leading/trailing instead of left/right, `layoutDirection`); icons with directional meaning (back arrows, progress) flip; media controls and clocks do not.
- Never concatenate translated fragments in code; use full-sentence templates with placeholders.
- Respect locale formats for dates, numbers, names (don't assume given-name-first).

## Verification

- Automated checks catch only a fraction: contrast analyzers, axe/Lighthouse (web), Accessibility Inspector/Xcode (iOS), Accessibility Scanner (Android).
- Manual passes that matter: keyboard-only walkthrough of the core workflow, screen reader spot-check (NVDA/VoiceOver/TalkBack), 200% zoom, grayscale screenshot for color dependence.
