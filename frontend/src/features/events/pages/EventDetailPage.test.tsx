import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../../../components/feedback/ToastProvider";
import { ApiError } from "../../../lib/api/errors";
import type { BookingResponse, EventResponse } from "../../../lib/api/types";
import { queryKeys } from "../../../lib/query/keys";
import { EventDetailPage } from "./EventDetailPage";

const eventMocks = vi.hoisted(() => ({
  book: vi.fn(),
  list: vi.fn(),
  search: vi.fn(),
}));

vi.mock("../../../lib/api/api", () => ({
  eventApi: {
    book: eventMocks.book,
    list: eventMocks.list,
    search: eventMocks.search,
  },
}));

const event: EventResponse = {
  id: "event-1",
  event_code: "JAZZ-2027",
  name: "Evening of Jazz",
  venue: "Studio Hall",
  category: "Music",
  starts_at: "2027-01-02T09:30:00+05:30",
  ticket_price: "499.50",
  currency_code: "INR",
  total_seats: 4,
  available_seats: 4,
};

const booking: BookingResponse = {
  id: "booking-1",
  user_id: "user-1",
  event_id: event.id,
  tickets: 2,
  ticket_price_at_booking: "499.50",
  total_price: "999.00",
  booked_at: "2026-12-12T10:00:00Z",
  status: "confirmed",
  currency_code: "INR",
  event: {
    id: event.id,
    event_code: event.event_code,
    name: event.name,
    venue: event.venue,
    category: event.category,
    starts_at: event.starts_at,
  },
};

function renderDetail() {
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });
  client.setQueryData(queryKeys.events.page(1, 20), {
    items: [event],
    page: 1,
    page_size: 20,
    total: 1,
  });
  return render(
    <QueryClientProvider client={client}>
      <ToastProvider>
        <MemoryRouter initialEntries={[`/events/${event.id}`]}>
          <Routes>
            <Route path="/events/:eventId" element={<EventDetailPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe("event detail booking", () => {
  beforeEach(() => vi.clearAllMocks());

  it("uses a loaded event, submits one booking, and confirms only after the response", async () => {
    const user = userEvent.setup();
    let resolveBooking: ((value: BookingResponse) => void) | undefined;
    eventMocks.book.mockImplementation(
      () =>
        new Promise<BookingResponse>((resolve) => {
          resolveBooking = resolve;
        }),
    );
    renderDetail();

    await user.click(
      screen.getByRole("button", { name: "Increase ticket quantity" }),
    );
    await user.click(screen.getByRole("button", { name: "Reserve 2 tickets" }));
    expect(eventMocks.book).toHaveBeenCalledOnce();
    expect(eventMocks.book).toHaveBeenCalledWith(event.id, { tickets: 2 });
    expect(screen.queryByText("Booking confirmed.")).not.toBeInTheDocument();

    resolveBooking?.(booking);
    expect(await screen.findByText("Booking confirmed.")).toBeInTheDocument();
    expect(eventMocks.list).not.toHaveBeenCalled();
    expect(eventMocks.search).not.toHaveBeenCalled();
  });

  it("blocks a resend after an ambiguous booking result and directs to My bookings", async () => {
    const user = userEvent.setup();
    eventMocks.book.mockRejectedValue(
      new ApiError(0, "NETWORK_ERROR", "Connection interrupted."),
    );
    renderDetail();
    await user.click(screen.getByRole("button", { name: "Reserve 1 ticket" }));

    expect(
      await screen.findByRole("link", { name: "Check My bookings" }),
    ).toHaveAttribute("href", "/bookings");
    expect(
      screen.queryByRole("button", { name: /Reserve/ }),
    ).not.toBeInTheDocument();
    await waitFor(() => expect(eventMocks.book).toHaveBeenCalledOnce());
  });
});
