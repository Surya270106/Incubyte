---
name: Incubyte.Events
description: Editorial event discovery and ticket booking for the Incubyte events community.
colors:
  primary: "#111111"
  background: "#FFFFFF"
  surface: "#FAFAFA"
  muted: "#6B6B6B"
  border: "#E6E6E6"
  accent: "#D8381B"
  accent-text: "#C22A11"
  accent-foreground: "#FFFFFF"
  dark-background: "#0E0E0E"
  dark-surface: "#161616"
  dark-primary: "#F2F2F2"
  dark-muted: "#A3A3A3"
  dark-border: "#2A2A2A"
  dark-accent: "#FF6A4D"
  dark-accent-foreground: "#0E0E0E"
typography:
  display:
    fontFamily: "Fraunces, Georgia, serif"
    fontSize: "3rem"
    fontWeight: 600
    lineHeight: 1.05
    letterSpacing: "-0.035em"
  body:
    fontFamily: "Hanken Grotesk, Segoe UI, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: "0em"
  label:
    fontFamily: "Hanken Grotesk, Segoe UI, sans-serif"
    fontSize: "0.84rem"
    fontWeight: 600
    lineHeight: 1.35
    letterSpacing: "0em"
rounded:
  sm: "5px"
  md: "6px"
  dialog: "10px"
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.background}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "42px"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.primary}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "42px"
  input:
    backgroundColor: "{colors.background}"
    textColor: "{colors.primary}"
    rounded: "{rounded.sm}"
    padding: "0 11px"
    height: "42px"
---

# Design System: Incubyte.Events

## Overview

**Creative North Star: “The Editorial Event Ledger”**

Incubyte.Events treats the event calendar like a carefully composed cultural journal. The interface puts event names, dates, venues, price and availability in a clear reading order, using typography and fine rules to organize information instead of decorative panels.

The supplied Main HTML establishes the visual direction. This React interface preserves its quiet monochrome base, restrained vermilion accent and typographic event art while using the live API for every account, listing and booking state. The working source remains the approved reference in `docs/design-reference/Incubyte-Events-Main.html`.

**Key Characteristics:**

- Editorial event rows with one restrained “Next up” feature.
- White and near-black surfaces separated by thin rules.
- Fraunces headings paired with Hanken Grotesk interface text.
- Vermilion marks brand emphasis, warnings and low inventory.
- Deterministic typographic posters stand in for unavailable event photography.

## Colors

The light palette keeps information high contrast and surfaces nearly flat; the dark palette uses the same hierarchy with softened black and white values.

### Primary

- **Primary ink** (`#111111`): Main text and primary actions in the light theme.
- **Vermilion accent** (`#D8381B`): Brand marker, warnings and sold-out emphasis in the light theme.
- **Vermilion text** (`#C22A11`): Darker text tint for warning and status labels on light surfaces.
- **Accent foreground** (`#FFFFFF`): Text and icons on the light accent.

### Neutral

- **Background** (`#FFFFFF`) and **surface** (`#FAFAFA`): Page canvas and quiet grouped surfaces.
- **Muted text** (`#6B6B6B`): Secondary information and metadata.
- **Hairline** (`#E6E6E6`): Dividers and control outlines.
- **Dark background** (`#0E0E0E`) and **dark surface** (`#161616`): Dark theme canvas and grouped surfaces.
- **Dark primary** (`#F2F2F2`), **dark muted** (`#A3A3A3`) and **dark hairline** (`#2A2A2A`): Dark theme text and dividers.
- **Dark vermilion** (`#FF6A4D`) with **dark accent foreground** (`#0E0E0E`): Dark theme emphasis and its readable foreground.

## Typography

**Display / Body / Label Fonts:** Fraunces with Georgia fallback for display; Hanken Grotesk with Segoe UI and system sans-serif fallbacks for interface text. The display face gives event titles a literary voice, while the body face keeps operational details compact and legible.

### Hierarchy

- **Display** (600, up to `3rem`, `1.05` line height, `-0.035em` tracking): Page and featured event headings.
- **Title** (500, about `1.2rem`, compact line height): Event and booking row titles.
- **Body** (400, `1rem`, `1.5` line height): Explanations and content text.
- **Label** (600, about `0.84rem`): Form labels, controls and compact metadata.
- **Eyebrow** (700, `0.72rem`, `0.12em` tracking): Small administrative or sectional labels where orientation helps.

## Layout

The desktop content column is capped near `1040px`, with `20px` horizontal gutters and a compact top navigation. Discover uses a wider first row for the single featured event and consistent editorial rows below. Booking and admin pages keep metadata near each event rather than adding a dashboard sidebar.

At widths up to `850px`, filters and admin actions reflow. At `620px`, navigation moves to a safe-area-aware bottom tab bar and page content stacks vertically. A `390px` breakpoint tightens the event row and filter layout. The document keeps a `320px` minimum canvas width.

## Elevation & Depth

The system is mostly flat. Hairline borders and light surface changes define grouping; no card shadow is used for ordinary content. The modal dialog uses a restrained soft shadow (`0 18px 60px` with a theme-adjusted black alpha) to separate it from the dimmed page. The sticky header uses a subtle translucent surface and blur only to remain legible over scrolling content.

## Shapes

Controls and posters use small `5–6px` corners. Dialogs use a `10px` radius. Chips use a full pill radius only for quick category selection. Fine borders provide most separation, keeping event rows visually connected to the page rather than turning each item into a card.

## Components

- **Primary buttons:** Ink fill, background-colored text, `42px` height and `6px` radius. Hover shifts by one pixel; disabled actions lose opacity and do not respond.
- **Secondary buttons:** Transparent fill with a hairline border. Hover introduces a quiet surface and stronger border.
- **Inputs:** White or dark canvas fill, thin border, `42px` height, compact horizontal padding and a visible accent focus outline. Errors use the danger role and explanatory text.
- **Navigation:** Sticky horizontal links on wide screens, with an understated active underline. Mobile uses fixed bottom tabs, icons and labels, plus device safe-area padding.
- **Category chips:** Small outlined pills. Selection strengthens the border and text color without introducing a filled color block.
- **Event rows:** Date, title and venue/category/time, price and availability form a readable horizontal line with a small deterministic poster. The row changes surface subtly on hover.
- **Posters:** Grayscale color pair selected deterministically from event metadata, with large Fraunces initials. They do not imply that a photo exists in the API.
- **Dialogs:** Native modal behavior with a labelled heading, close action, focus management from the browser and a dimmed backdrop. Async actions disable dismissal while pending.

## Do's and Don'ts

### Do:

- **Do** use Fraunces for expressive headings and Hanken Grotesk for controls and supporting information.
- **Do** keep the content column near `1040px` and maintain `20px` gutters on larger screens.
- **Do** use vermilion for brand emphasis and meaningful warnings.
- **Do** show event time in IST and price in INR using server-returned decimal strings.
- **Do** respect reduced-motion preferences and keep action feedback tied to API outcomes.

### Don't:

- **Don't** invent event photos, descriptions, categories, availability or booking outcomes that the API does not provide.
- **Don't** turn discovery into a grid of uniform dashboard cards.
- **Don't** use gradients, glass effects or animation as decoration.
- **Don't** add payment, checkout, waitlist, refund or organizer analytics flows.
