import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Dialog } from "../../../components/ui/Dialog";
import { Button } from "../../../components/ui/Button";
import { useToast } from "../../../components/feedback/ToastProvider";
import { eventApi } from "../../../lib/api/api";
import type {
  EventCreateRequest,
  EventResponse,
  EventUpdateRequest,
} from "../../../lib/api/types";
import { explainApiError } from "../../../lib/api/errors";
import {
  localDateTimeInput,
  serializeIndiaLocalDateTime,
} from "../../../lib/format/dates";
import { toPaise } from "../../../lib/format/money";
import { queryKeys } from "../../../lib/query/keys";

type EventForm = {
  event_code: string;
  name: string;
  venue: string;
  category: string;
  starts_at: string;
  ticket_price: string;
  total_seats: string;
};

const MAX_SEATS = 2_147_483_647;
const MAX_PRICE_PAISE = 999_999_999_999n;

function initialForm(event?: EventResponse): EventForm {
  return {
    event_code: event?.event_code ?? "",
    name: event?.name ?? "",
    venue: event?.venue ?? "",
    category: event?.category ?? "",
    starts_at: event ? localDateTimeInput(event.starts_at) : "",
    ticket_price: event?.ticket_price ?? "0.00",
    total_seats: "",
  };
}

function priceIsValid(value: string): boolean {
  const amount = toPaise(value);
  return amount !== null && amount <= MAX_PRICE_PAISE;
}

export function AdminEventFormDialog({
  open,
  event,
  onClose,
}: {
  open: boolean;
  event?: EventResponse;
  onClose: () => void;
}) {
  const [form, setForm] = useState<EventForm>(() => initialForm(event));
  const [formError, setFormError] = useState("");
  const [pastWarning, setPastWarning] = useState(false);
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const mutation = useMutation({
    mutationFn: (payload: EventCreateRequest | EventUpdateRequest) =>
      event
        ? eventApi.replace(event.id, payload as EventUpdateRequest)
        : eventApi.create(payload as EventCreateRequest),
    onSuccess: (_response, variables) => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.events.all });
      const createdInPast =
        !event && new Date(variables.starts_at).getTime() <= Date.now();
      showToast(
        createdInPast
          ? "Event created. Past-dated events do not appear in the upcoming list."
          : event
            ? "Event changes saved."
            : "Event created.",
        "success",
      );
      onClose();
    },
  });

  function setField(field: keyof EventForm, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
    setFormError("");
  }

  function submit(eventObject: FormEvent<HTMLFormElement>) {
    eventObject.preventDefault();
    setFormError("");
    const eventCode = form.event_code.trim();
    const name = form.name.trim();
    const venue = form.venue.trim();
    const category = form.category.trim();
    if (!eventCode || !name || !venue || !category)
      return setFormError("Complete all event text fields.");
    if (!priceIsValid(form.ticket_price.trim()))
      return setFormError(
        "Enter a non-negative ticket price with at most two decimal places, up to ₹9,999,999,999.99.",
      );
    if (!form.starts_at)
      return setFormError("Choose an event start date and time.");
    let startsAt: string;
    try {
      startsAt =
        event && form.starts_at === localDateTimeInput(event.starts_at)
          ? event.starts_at
          : serializeIndiaLocalDateTime(form.starts_at);
    } catch {
      return setFormError("Choose a valid event start date and time.");
    }

    const editableFields = {
      event_code: eventCode,
      name,
      venue,
      category,
      starts_at: startsAt,
      ticket_price: form.ticket_price.trim(),
    };
    if (event) {
      mutation.mutate(editableFields);
      return;
    }
    const seatsText = form.total_seats.trim();
    if (!/^\d+$/.test(seatsText))
      return setFormError("Initial capacity must be a positive whole number.");
    const capacity = Number(seatsText);
    if (!Number.isSafeInteger(capacity) || capacity < 1 || capacity > MAX_SEATS)
      return setFormError(
        "Initial capacity must be between 1 and 2,147,483,647.",
      );
    mutation.mutate({ ...editableFields, total_seats: capacity });
  }

  return (
    <Dialog
      title={event ? "Edit event" : "New event"}
      open={open}
      busy={mutation.isPending}
      onClose={onClose}
    >
      <form className="dialog-form" onSubmit={submit} noValidate>
        {formError ? (
          <div className="form-error" role="alert">
            {formError}
          </div>
        ) : null}
        {mutation.error ? (
          <div className="form-error" role="alert">
            {explainApiError(mutation.error)}
          </div>
        ) : null}
        <div className="field">
          <label htmlFor="event-code">Event code</label>
          <input
            id="event-code"
            name="event_code"
            autoComplete="off"
            value={form.event_code}
            onChange={(eventObject) =>
              setField("event_code", eventObject.target.value)
            }
            required
          />
        </div>
        <div className="field">
          <label htmlFor="event-name">Name</label>
          <input
            id="event-name"
            name="name"
            value={form.name}
            onChange={(eventObject) =>
              setField("name", eventObject.target.value)
            }
            required
          />
        </div>
        <div className="field">
          <label htmlFor="event-venue">Venue</label>
          <input
            id="event-venue"
            name="venue"
            value={form.venue}
            onChange={(eventObject) =>
              setField("venue", eventObject.target.value)
            }
            required
          />
        </div>
        <div className="field">
          <label htmlFor="event-category">Category</label>
          <input
            id="event-category"
            name="category"
            value={form.category}
            onChange={(eventObject) =>
              setField("category", eventObject.target.value)
            }
            aria-describedby="category-hint"
            required
          />
          <span className="field-hint" id="category-hint">
            Categories are open text.
          </span>
        </div>
        <div className="field">
          <label htmlFor="event-start">Start date and time (IST)</label>
          <input
            id="event-start"
            name="starts_at"
            type="datetime-local"
            value={form.starts_at}
            onChange={(eventObject) => {
              const value = eventObject.target.value;
              setField("starts_at", value);
              setPastWarning(
                Boolean(value && Date.parse(`${value}:00+05:30`) <= Date.now()),
              );
            }}
            required
          />
        </div>
        {pastWarning ? (
          <p className="form-note form-note--warning" role="status">
            This date is in the past. The API allows past-dated events, but they
            will not appear in the upcoming list.
          </p>
        ) : null}
        <div className="field">
          <label htmlFor="event-price">Ticket price (INR)</label>
          <input
            id="event-price"
            name="ticket_price"
            inputMode="decimal"
            value={form.ticket_price}
            onChange={(eventObject) =>
              setField("ticket_price", eventObject.target.value)
            }
            aria-describedby="price-hint"
            required
          />
          <span className="field-hint" id="price-hint">
            Zero-cost events are allowed.
          </span>
        </div>
        {event ? (
          <p className="form-note">
            Capacity changes are handled separately through Add seats. The
            start-time field remains editable; the API checks whether booking
            history locks rescheduling.
          </p>
        ) : (
          <div className="field">
            <label htmlFor="event-capacity">Initial capacity</label>
            <input
              id="event-capacity"
              name="total_seats"
              type="number"
              min="1"
              max={MAX_SEATS}
              step="1"
              value={form.total_seats}
              onChange={(eventObject) =>
                setField("total_seats", eventObject.target.value)
              }
              required
            />
          </div>
        )}
        <div className="dialog-actions">
          <Button
            variant="secondary"
            type="button"
            disabled={mutation.isPending}
            onClick={onClose}
          >
            Cancel
          </Button>
          <Button type="submit" disabled={mutation.isPending}>
            {mutation.isPending ? (
              <>
                <span className="spinner" aria-hidden="true" /> Saving…
              </>
            ) : event ? (
              "Save changes"
            ) : (
              "Create event"
            )}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
