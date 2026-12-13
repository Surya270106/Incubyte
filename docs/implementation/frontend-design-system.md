# Frontend design and interaction notes

The frontend follows the approved `docs/design-reference/Incubyte-Events-Main.html` visual direction. The prototype is treated as a visual reference; its in-memory examples and simulated behavior are not used in the application.

## Visual system

- White and near-black surfaces with subtle hairline dividers define the light and dark themes.
- Fraunces is reserved for editorial headings and Hanken Grotesk for navigation, controls, metadata and body copy. Local system fallbacks remain available if Google Fonts cannot load.
- Vermilion marks the brand, warnings and sold-out state. It is not used as a broad decorative fill.
- Content is centered at about 1040 px with compact page gutters. Event discovery uses an editorial featured row and list rows, while booking and admin views reuse the same type and divider system.
- Posters are deterministic typographic initials on quiet grayscale treatments. The API has no image field, so the UI does not display remote photography or imply that events have uploaded artwork.
- Desktop navigation is horizontal. Small screens use compact top branding and fixed bottom tabs with safe-area padding.

## Interaction and accessibility

- Search controls map to the backend's independent AND filters. Name and venue stay separate; date bounds use Asia/Kolkata midnight with an explicit `+05:30` offset.
- Monetary values remain decimal strings at the API boundary and use integer paise for calculations.
- Booking and cancellation mutations do not optimistically change inventory. Booking mutations do not retry automatically; an ambiguous network result directs the customer to My bookings before another attempt.
- Native modal dialogs handle create/edit, add seats, archive and cancellation confirmation. Form labels, focus indicators, status announcements, semantic navigation and reduced-motion preferences are included.
- Motion is limited to short page transitions and small interaction feedback. It does not animate inventory or imply that a server action succeeded before the API response.

## Component selection

The application uses small local components for buttons, posters, badges, feedback and native dialogs. No Aceternity, ReactBits or 21st.dev component was added: the required patterns are simple, and a new animation or component dependency would not improve the approved minimal interface. Lucide icons provide a consistent semantic icon set.

## Review limits

The source HTML and frontend styles were inspected directly. Interactive browser screenshot review was not run in this environment because local-file browser rendering is restricted. Responsive layouts are implemented at desktop, tablet and mobile breakpoints; visual confirmation at 1440, 1024, 768 and 390 px remains for a browser-enabled review.
