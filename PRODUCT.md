# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Delegated by the owner’s frontend implementation prompt: React 19, strict TypeScript, Vite, and Tailwind CSS v4, integrated with the existing FastAPI API.

## Users

- Event goers who create an account, discover upcoming events, reserve tickets, and manage their own bookings.
- Administrators who create and maintain events and inventory through authenticated admin actions.

## Product Purpose

Provide one application for reserving tickets for upcoming Incubyte events and for administrators to manage the event information and available seats.

## Operating Context

The browser application calls the existing FastAPI API and PostgreSQL-backed services. The API owns identity, current roles, event visibility, price, inventory, booking state, and authoritative event-start checks.

## Capabilities and Constraints

- Account registration, login, current-user lookup, client-side logout, event discovery and search, booking history, booking cancellation, and administrator event creation, replacement, seat additions, and soft deletion.
- Access tokens remain in same-tab session storage. There is no refresh or server logout endpoint.
- No event-by-ID read, event category catalog, image upload, checkout, payment, or admin history endpoint exists.
- Booking and cancellation outcomes must come from the API; clients do not retry or optimistically mutate them.
- Event search uses separate name and venue filters, exact category filtering, explicit-offset date bounds, and inclusive price bounds.

## Brand Commitments

The application name is Incubyte.Events. The supplied `Incubyte Events Main.html` is the owner-approved reference for the frontend’s visual direction.

## Evidence on Hand

- The existing route and schema source under `backend/app/` and its generated FastAPI OpenAPI document.
- `docs/design-reference/Incubyte-Events-Main.html`, copied byte-for-byte from the owner-supplied reference. Its inline demo behavior and sample data are not production behavior.
- Accepted requirements, architecture, decision log, and acceptance matrix under `docs/`.

## Product Principles

- Let the API and database remain authoritative for every protected action and persisted outcome.
- Make current availability and booking history understandable without implying unsupported features.
- Preserve ticket-price snapshots and India Standard Time presentation.
- Keep administrator capabilities separate from customer access and validate permissions on the API.

## Accessibility & Inclusion

Controls must have programmatic labels, visible keyboard focus, keyboard-operable dialogs and navigation, announced errors and status changes, responsive touch targets, and reduced-motion support.
