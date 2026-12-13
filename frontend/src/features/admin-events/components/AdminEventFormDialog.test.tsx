import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ToastProvider } from "../../../components/feedback/ToastProvider";
import type { EventResponse } from "../../../lib/api/types";
import { AdminEventFormDialog } from "./AdminEventFormDialog";

const eventMocks = vi.hoisted(() => ({
  create: vi.fn(),
  replace: vi.fn(),
}));

vi.mock("../../../lib/api/api", () => ({
  eventApi: {
    create: eventMocks.create,
    replace: eventMocks.replace,
  },
}));

const savedEvent: EventResponse = {
  id: "event-1",
  event_code: "JAZZ-2027",
  name: "Evening of Jazz",
  venue: "Studio Hall",
  category: "Music",
  starts_at: "2027-01-02T09:30:45+05:30",
  ticket_price: "0.00",
  currency_code: "INR",
  total_seats: 4,
  available_seats: 4,
};

function renderForm(event?: EventResponse) {
  const queryClient = new QueryClient({
    defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <AdminEventFormDialog open event={event} onClose={vi.fn()} />
      </ToastProvider>
    </QueryClientProvider>,
  );
}

describe("admin event form contract", () => {
  beforeEach(() => vi.clearAllMocks());

  it("creates an event with the initial capacity and an explicit IST offset", async () => {
    const user = userEvent.setup();
    eventMocks.create.mockResolvedValue(savedEvent);
    renderForm();

    await user.type(screen.getByLabelText("Event code"), " jazz-2027 ");
    await user.type(screen.getByLabelText("Name"), " Evening of Jazz ");
    await user.type(screen.getByLabelText("Venue"), " Studio Hall ");
    await user.type(screen.getByLabelText("Category"), " Music ");
    await user.type(
      screen.getByLabelText("Start date and time (IST)"),
      "2027-01-02T09:30",
    );
    const priceInput = screen.getByLabelText("Ticket price (INR)");
    await user.clear(priceInput);
    await user.type(priceInput, "0.00");
    await user.type(screen.getByLabelText("Initial capacity"), "4");
    await user.click(screen.getByRole("button", { name: "Create event" }));

    await waitFor(() =>
      expect(eventMocks.create).toHaveBeenCalledWith({
        event_code: "jazz-2027",
        name: "Evening of Jazz",
        venue: "Studio Hall",
        category: "Music",
        starts_at: "2027-01-02T09:30:00+05:30",
        ticket_price: "0.00",
        total_seats: 4,
      }),
    );
  });

  it("sends only the six editable fields for a full replacement", async () => {
    const user = userEvent.setup();
    eventMocks.replace.mockResolvedValue(savedEvent);
    renderForm(savedEvent);

    await user.clear(screen.getByLabelText("Name"));
    await user.type(screen.getByLabelText("Name"), "Jazz at Studio Hall");
    await user.click(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() => expect(eventMocks.replace).toHaveBeenCalledOnce());
    expect(eventMocks.replace).toHaveBeenCalledWith("event-1", {
      event_code: "JAZZ-2027",
      name: "Jazz at Studio Hall",
      venue: "Studio Hall",
      category: "Music",
      starts_at: "2027-01-02T09:30:45+05:30",
      ticket_price: "0.00",
    });
    expect(eventMocks.replace.mock.calls[0][1]).not.toHaveProperty(
      "total_seats",
    );
  });

  it("rejects zero initial capacity without calling the API", async () => {
    const user = userEvent.setup();
    renderForm();
    await user.type(screen.getByLabelText("Event code"), "JAZZ-2027");
    await user.type(screen.getByLabelText("Name"), "Evening of Jazz");
    await user.type(screen.getByLabelText("Venue"), "Studio Hall");
    await user.type(screen.getByLabelText("Category"), "Music");
    await user.type(
      screen.getByLabelText("Start date and time (IST)"),
      "2027-01-02T09:30",
    );
    await user.type(screen.getByLabelText("Initial capacity"), "0");
    await user.click(screen.getByRole("button", { name: "Create event" }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Initial capacity must be between 1 and 2,147,483,647.",
    );
    expect(eventMocks.create).not.toHaveBeenCalled();
  });
});
