---
name: ProofGate
description: A dense, calm review tool. Verdicts and findings first, rules and space instead of cards.
colors:
  accent: "#c8452b"
  canvas: "#f7f8fa"
  surface: "#fdfdfe"
  panel: "#f0f2f5"
  line: "#d9dee5"
  ink: "#1a1f27"
  ink-soft: "#525b69"
  ok: "#14663a"
  warn: "#7d4e00"
  bad: "#a32020"
typography:
  body:
    fontFamily: "'Source Sans 3', 'Segoe UI', 'Noto Sans', 'Noto Sans Devanagari', system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
rounded:
  sm: "4px"
  md: "6px"
  lg: "8px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "32px"
---

# Design System: ProofGate

## Brief

Creators and company reviewers checking marketing content daily; mostly they read a verdict, fix findings, or decide a queue item.
Soft panelled governance dashboard, following the user's reference (a risk-management dashboard on Dribbble).

All values live as CSS variables at the top of `CSS` in `ui.py`.

## Rules

- **Black pill** marks the current page, selected tab and main action (light pill in dark mode). **Vermilion** (#c8452b) is data, links and focus. Green, amber and red mean a verdict. No purple or blue.
- **Public home page** (`marketing.py`): ink #14171a, paper #f7f4ee, vermilion accent, green for approved. Every number on it comes from the live demo data.
- **Panels:** white, 1px line, 16px radius, on a tinted canvas. No panel inside a panel.
- **Dashboard:** figure strip, timeline beside a column of three highlights, then the table.
- **Result page:** record strip, verdict, findings beside a rail for actions and risk.
- **Type:** Poppins (covers Devanagari). Sizes 12, 13, 15, 18, 24. Weights 400, 500, 600.
- **Charts** show real counts only, with a text equivalent.
- **Motion:** 150ms and 240ms; off under reduced motion. Controls are 44px on touch screens.

## Don't

Gradients, glows, uppercase labels, emoji as icons, a second accent, invented numbers.
