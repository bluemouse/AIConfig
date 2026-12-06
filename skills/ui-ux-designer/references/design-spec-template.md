# Design Specification Template

Use this structure for new screens, flows, or substantial redesigns so an implementing
skill or developer can act without guessing. Omit sections that do not apply; label any
assumptions explicitly.

## 1. Context & Goal

- **User goal**: what the user is trying to accomplish and what success looks like.
- **Surface mode**: Persuade | Operate | Read | Experience (and why).
- **Platform & stack**: detected stack/platform, target viewports/devices, theme modes (light/dark/high-contrast), localization/RTL needs.
- **Constraints & assumptions**: existing design system tokens/components reused; explicit assumptions for unspecified behavior.

## 2. Workflow & Information Architecture

- **Entry & exit points**: how the user arrives, primary action (one per view), secondary actions, back/cancel/escape paths.
- **Screen / region hierarchy**: ordered regions (e.g., header, sidebar, primary workspace, inspector, action bar) and what belongs behind progressive disclosure.

## 3. Component & State Matrix

Map each interactive or data-bearing region to its stack primitive and all required states:

| Region / Component | Stack Primitive | Default | Loading | Empty / Filtered-Empty | Error | Disabled / Partial |
| --- | --- | --- | --- | --- | --- | --- |
| `<name>` | `<component>` | `<behavior>` | `<skeleton/indicator>` | `<message + CTA>` | `<message + retry>` | `<state + reason>` |

Note destructive-action confirmations or undo windows where applicable.

## 4. Visual & Token Deltas

- **Reused tokens**: semantic tokens consumed from the existing system (`surface`, `on-surface`, `primary`, `border`, spacing/type steps).
- **Proposed token additions** (only if existing tokens are insufficient): name, semantic role, light/dark values.
- **Typography, spacing, and iconography**: mode-calibrated type scale, spacing steps, icon set/sizes.

## 5. Responsive / Adaptive Behavior

- **Breakpoints / window sizes**: layout shifts (e.g., sidebar collapse, table-to-card or sticky column, bottom nav → rail) and safe-area / min-size rules.

## 6. Accessibility & Copy

- **Keyboard & focus**: tab order, shortcuts, dialog focus trap and restoration, `scroll-margin` around sticky bars.
- **Semantics & labels**: heading outline, landmarks, accessible names for icon-only controls, live-region announcements.
- **Key microcopy**: exact primary CTA labels (verb + noun), empty-state copy, inline validation errors, and destructive confirmation text.
