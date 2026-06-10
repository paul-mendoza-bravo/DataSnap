# DataSnap Design Research Notes

## Sources Reviewed

- Anthropic Agent Skills: Skills are packaged as folders with instructions,
  scripts, and resources that agents can load dynamically.
- Anthropic Claude Design: Onboarding can build a design system from codebase
  and design files, support more than one system, and refine spacing, color,
  and layout over time.
- Airbnb Design Language System: The strongest ideas are unified components,
  accessibility, iconic choices, shared visual language, and reusable components
  that have a clear function and personality.
- Upwork visual identity: The updated direction emphasizes a sleek, minimalist
  system, strong typography, fluid grids, dimensional shape, and motion.
- Onboarding UX research: Good onboarding starts by identifying the user's
  type and desired outcome, not by showing every feature at once.

## Direction For DataSnap

DataSnap should not open with a dense dashboard. The first experience should
feel like a guided product setup:

1. Choose the operation profile.
2. Connect data sources.
3. Choose memory and vector storage.
4. Define automation guardrails.

This makes the application configurable and reconfigurable. A user can keep
separate profiles for different operations, such as intake automation, Slack
operations, knowledge copilot workflows, or compliance-heavy review flows.

## Visual Principles

- One primary question per page.
- Large readable type with enough whitespace.
- Icon-led choices instead of dense text blocks.
- Minimal preview panel that summarizes the selected profile.
- Original DataSnap visual language instead of copying Airbnb, Upwork, or
  Claude branding.
- Warm editorial headings, practical UI labels, and restrained color.
- Cards are used only for selectable options and profile summaries.
- Sensitive automation defaults should be visible without creating fear.

## Typeface Direction

There is no public official Claude UI typeface requirement in the sources
reviewed. For a similar feeling without copying a brand, DataSnap should use:

- Editorial serif for large headings: Georgia, Charter, or Cambria fallback.
- Neutral UI sans for controls and body text: Inter, Segoe UI, Arial fallback.

This pairing keeps the app warmer than a generic SaaS dashboard while staying
clean enough for an automation product.

## Icon Direction

Use original PNG icons with simple geometric forms:

- Operation profile: layered cards and a routing node.
- Data sources: inbox/file/API connectors.
- Knowledge memory: vector nodes around a database cylinder.
- Guardrails: shield/check/review path.
- Slack connector: chat bubbles, not the Slack logo.

These should support the choice cards without turning the setup into a busy
illustration-heavy landing page.
