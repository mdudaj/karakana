# Adaptive component contract

Use for page design and for responsive shell, queue, metric-card or
navigation-disclosure changes.

## Page contract

Before implementation, record the user task, route type, entry points, parent
context, role and record states, expected data volume, and governing requirements.
Inspect the route, shared tokens and components, and comparable routes. Record
the shared page identity, one meaningful H1 in the main landmark, parent return
destination, page and row actions with their eligibility, content groups, query
behavior, and responsive and keyboard behavior. Name reused components and the
intended consumers of any new shared component. Resolve product decisions that
affect the contract with the reviewer before implementation.

| Page type | Content and actions | Behavior |
| --- | --- | --- |
| List or worklist | Shared page identity, permitted page actions, search and filters where useful, meaningful totals, rows, and empty state. Use one accessible trailing View action when the row has a detail route. Keep authorized worklist triage actions discoverable. | Authorize records before filtering, counting, pagination and export. Sort deterministically with a unique tie-breaker. Use the shared pager for growing collections. Return to the first page when filters change and keep relevant query context through detail and Back. |
| Detail | Parent return, key facts and current state, eligible primary and secondary actions, related records, attachments and history. Use the project's workflow controls for editing, approval, archive and downloads. | Check role and record state in the UI and direct endpoints. Independently paginate growing related collections, including attachments, in tabs or disclosures. Preserve sibling pages, disclosure state, and relevant filters. Derive counts from the full authorized collection and evaluate mutations against the complete governing domain state, including prerequisites outside the visible page. |
| Dashboard | Decision-oriented title, applied period and scope, charts with units and empty states, accessible data alternatives and source links. Place Filter with normal page actions when users can change scope. | Check measure definition, units, denominator, missing data and the source behind the result. Keep applied scope and reset accessible with secondary filters collapsed. Preserve relevant filter context in drill-down and export. Label bounded previews and link to the full route or export. |
| Hub or form | Group hub destinations and explain contextual availability. Give a form one task, visible labels and errors, and consistent submit and return actions. | Verify unavailable states, server validation, recoverable input and safe submission retry. Use the project runtime for complex embedded forms. |

## Route verification

- Inspect the route in the normal shell at wide and narrow widths. Check title
  and landmarks, keyboard reachability and focus order, visible focus, usable
  accessible names for icon actions, and status or error announcements. Verify
  that names and state remain understandable without tooltips or colour alone.
- Use normal navigation and direct endpoints for allowed and denied roles and
  applicable record states. Follow the actions and parent return under a
  non-default filter. Inspect narrow layouts for clipped controls and context
  loss, including when a disclosure opens.
- Use the declared page size for each collection and cover zero, one, exactly the page size, and one more
  in tests. Follow a rendered page-two link on a populated fixture. For detail
  pages, verify sibling pages, disclosures, filters and full totals survive
  each independent page change. Include a regression for the motivating issue.
- When scope covers all routes, inventory every first-party route and growing
  embedded collection. Record bounded previews and where their full data is
  available. Distinguish source inventory from a sampled runtime smoke check.
  Record test and rendered evidence with the owner and next action for exceptions.

Use the applicable project accessibility contract. For web patterns, consult
[WCAG 2.2](https://www.w3.org/TR/WCAG22/), [WAI table guidance](https://www.w3.org/WAI/ARIA/apg/patterns/table/)
and [WAI disclosure guidance](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/).

## Diagnose before styling

- Inspect the computed cascade and ancestor sizing. A generic `span` rule can
  override an icon's flex/grid alignment even when its font size is correct.
  Separate icon anatomy from body-text selectors; measure the glyph region as
  well as the outer tonal container.
- Zero document overflow does not prove that controls fit: clipping ancestors
  and intrinsic grid tracks can conceal overflow. Inspect actual controls,
  clipping/scroll ancestors and horizontal scroll offsets. Prefer appropriate
  `minmax(0, 1fr)` tracks and `min-width: 0` on shrinking items over hiding overflow.
- Use container width where shell/sidebar space changes the usable area.
  For fixed small metric sets, consider balanced rows rather than an orphaned
  card; choose thresholds from content needs. Do not impose one card count,
  palette, breakpoint or density across projects.
- A bounded row is not necessarily readable: an intrinsic action column can
  starve identity/metadata columns without overflowing. Wrap actions into their
  own row when needed and verify meaningful text width with populated records.
- Reduce decoration and repeated explanations before hiding operational context.
  If actions are lab, study, account or project scoped, retain a concise visible
  scope indicator and a clear route to the full selector. Test missing and long
  labels as well as normal values. Never change scope implicitly to fit a screen.

## Navigation behavior

Choose semantics from interaction, not the visual name “menu”. Ordinary account
links can use a disclosure with native Tab order, an expanded state and a control
relationship. Escape closes it and returns focus to the trigger; leaving the
region closes without stealing focus from the new target. If using ARIA menu
roles, implement that pattern's full keyboard/selection contract instead.
For persistent-document navigation, check reconnect, revisit and cache behavior.

## Verification

Use `design-qa-playwright` for control-level reflow, open/closed disclosure,
keyboard focus, populated/empty queues and rendered alignment. An existing
page-width smoke test is not evidence that a reported visual bug is fixed.
Prefer a regression which fails on the old behavior before changing baselines.

Sources reviewed 2026-09-20:
- [W3C reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html): narrow
  layouts must retain functionality; genuinely two-dimensional content has
  exceptions, ordinary forms and action rows do not inherit those exceptions.
- [WAI disclosure navigation](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/examples/disclosure-navigation/):
  native links, expanded state, Tab, Escape and focus restoration.

These sources inform behavior. Project design tokens and framework-native
components continue to govern visual identity and implementation.
