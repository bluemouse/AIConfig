# Platform Conventions

Per-platform conventions and stack mapping. Detect the stack from the repository before
applying any of this — never assume. When a platform convention conflicts with a
cross-platform design decision, prefer the platform convention for native-feeling apps;
prefer product consistency for brand-critical surfaces. Mode-specific typography, color,
and motion calibration live in `design-foundations.md` and `interaction-patterns.md`.

## Web

- **Responsive**: mobile-first; breakpoints where content breaks, not device names (commonly ~640/768/1024/1280px); container queries for component-level adaptation.
- **Viewport**: `<meta name="viewport" content="width=device-width, initial-scale=1">`; never disable user zoom; reserve media space (aspect-ratio, width/height attrs) to keep CLS < 0.1.
- **Performance as UX**: lazy-load below-fold images (WebP/AVIF), code-split routes, defer non-critical JS; LCP < 2.5s and INP < 200ms are design constraints, not afterthoughts.
- **Links vs buttons**: navigation = link (shareable URL, middle-click, back button); action = button. Never `<div onclick>`.
- **Hover**: enhancement only — every hover-revealed action needs a touch/keyboard path.
- **Scrolling**: one primary scroll container; avoid nested scroll traps; infinite lists get a footer and preserve position on back-navigation.

### Stack mapping

| Stack | Tokens | Components | Notes |
| --- | --- | --- | --- |
| Tailwind | `@theme` / config tokens | utility classes, Headless UI | Use config tokens, not arbitrary values |
| shadcn/ui | CSS variables | Radix primitives | Copy-in components; keep token layer |
| React/Next | CSS vars or theme object | — | RSC for content, client components for interaction |
| Vue/Svelte/Astro | CSS vars | — | Scoped styles still consume semantic tokens |

## iOS (SwiftUI)

- Follow HIG: large-title navigation, sheets for focused tasks, swipe-back gesture, bottom tab bar for top-level sections.
- Dynamic Type via semantic fonts (`.body`, `.headline`); safe-area insets for all edge content; SF Symbols for icons.
- Standard components (`NavigationStack`, `List`, `Form`, `Toolbar`) before custom; respect system settings (bold text, reduce motion, increased contrast).
- Touch targets per `accessibility.md` (≥ 44×44pt); destructive actions in red; `confirmationDialog` for destructive confirmation.

## Android (Jetpack Compose)

- Material 3 baseline: top app bar, FAB for the primary screen action, navigation rail/bar for large screens, bottom navigation for compact.
- `MaterialTheme` color/typography/shape schemes as the token layer; edge-to-edge with `WindowInsets` handling; predictive back support.
- Touch targets per `accessibility.md` (≥ 48×48dp); ripple for interactive surfaces; `contentDescription` on meaningful icons.
- Design decisions from this skill feed [../../android-dev/SKILL.md](../../android-dev/SKILL.md) for implementation.

## Cross-platform mobile (Flutter & React Native)

- **Flutter**: define semantic tokens via `ThemeData` + `ThemeExtension<T>` (both light and dark themes); adapt navigation and dialogs to platform (`Material` on Android, `Cupertino` or adaptive widgets where iOS users expect native feel); respect `MediaQuery.textScalerOf` and `SafeArea`; wire `Semantics` labels on custom painters/icons.
- **React Native**: centralize semantic tokens in a theme provider (or NativeWind/Unistyles config) keyed by `useColorScheme()`; use `SafeAreaView`/insets, native navigation stacks (`react-navigation` / Expo Router) so swipe-back and hardware back behave natively; set `accessibilityRole`, `accessibilityLabel`, and `hitSlop` on compact controls.

## Desktop (macOS, Windows, Linux, Qt, Electron/Tauri)

- **Qt Widgets**: UI/UX design and `.ui` authoring defer to [../../qt-ui-guide/SKILL.md](../../qt-ui-guide/SKILL.md).
- **OS conventions**:
  - **macOS**: top screen menu bar, primary/confirm button on the right (`Cancel | Save`), `Cmd` shortcuts, native open/save sheets, traffic-light controls top-left.
  - **Windows / Linux**: in-window menu bar (or compact header bar/command palette), primary/confirm button on the left on Windows (`Save | Cancel`, though GNOME follows right-aligned confirm), `Ctrl` shortcuts, window controls top-right.
- **Desktop ergonomics**: resizable windows with sensible min sizes and persisted window/pane geometry; full keyboard access and discoverable shortcuts (menus + command palette); undo/redo stack for document/editor actions; non-blocking progress for long operations; follow OS light/dark theme and system scaling.
- **Electron / Tauri**: follow the Web section plus desktop ergonomics — keep native drag regions and window controls if using custom title bars, use native OS file dialogs/menus where possible, and never trap standard OS shortcuts.

## Cross-platform consistency

- One design token vocabulary across platforms; per-platform rendering of the same semantic tokens (e.g. `primary` → CSS var, SwiftUI asset, Compose scheme, Flutter `ThemeExtension`).
- Keep workflows identical across platforms; adapt interaction idioms (hover → long-press, right-click → context menu button).
- Test the design on the weakest target platform first, not the designer's machine.
