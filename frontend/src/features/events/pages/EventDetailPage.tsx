import { useCallback, useState, useSyncExternalStore } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Minus, Plus } from "lucide-react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { Button } from "../../../components/ui/Button";
import { Poster } from "../../../components/ui/Poster";
import { StatusBadge } from "../../../components/ui/StatusBadge";
import { useToast } from "../../../components/feedback/ToastProvider";
import { eventApi } from "../../../lib/api/api";
import type { EventPageResponse, EventResponse } from "../../../lib/api/types";
import { explainApiError, isApiError } from "../../../lib/api/errors";
import { formatDateTime, hasEventStarted } from "../../../lib/format/dates";
import {
  formatINR,
  formatPaise,
  multiplyPaise,
} from "../../../lib/format/money";
import { queryKeys } from "../../../lib/query/keys";

type RouteState = { event?: EventResponse };

function findCachedEvent(
  client: ReturnType<typeof useQueryClient>,
  eventId: string,
): EventResponse | undefined {
  const pages = client.getQueriesData<EventPageResponse>({
    queryKey: queryKeys.events.all,
  });
  for (const [, page] of pages) {
    const event = page?.items.find((candidate) => candidate.id === eventId);
    if (event) return event;
  }
  return undefined;
}

export function EventDetailPage() {
  const { eventId = "" } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const routeEvent = (location.state as RouteState | null)?.event;
  const subscribeToEvents = useCallback(
    (onChange: () => void) =>
      queryClient.getQueryCache().subscribe(({ query }) => {
        if (query.queryKey[0] === "events") onChange();
      }),
    [queryClient],
  );
  const getCachedEvent = useCallback(
    () => findCachedEvent(queryClient, eventId),
    [eventId, queryClient],
  );
  const cachedEvent = useSyncExternalStore(
    subscribeToEvents,
    getCachedEvent,
    () => undefined,
  );
  const event =
    cachedEvent ?? (routeEvent?.id === eventId ? routeEvent : undefined);
  const [quantity, setQuantity] = useState(1);
  const maxQuantity = event ? event.available_seats : 1;
  const estimatedTotal = event
    ? multiplyPaise(event.ticket_price, quantity)
    : null;
  const started = event ? hasEventStarted(event.starts_at) : false;
  const soldOut = event ? event.available_seats <= 0 : true;

  const booking = useMutation({
    mutationFn: () => eventApi.book(eventId, { tickets: quantity }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.events.all });
      void queryClient.invalidateQueries({ queryKey: queryKeys.bookings.all });
      showToast("Your booking is confirmed.", "success");
    },
    onError: (error: unknown) => {
      if (
        isApiError(error, "INSUFFICIENT_SEATS") ||
        isApiError(error, "EVENT_ALREADY_STARTED")
      ) {
        void queryClient.invalidateQueries({ queryKey: queryKeys.events.all });
      }
      if (isApiError(error, "EVENT_NOT_FOUND")) {
        showToast("This event is no longer available.", "error");
        navigate("/events", { replace: true });
      }
      if (isApiError(error) && (error.isNetworkError || error.status >= 500)) {
        void queryClient.invalidateQueries({
          queryKey: queryKeys.bookings.all,
        });
      }
    },
  });

  if (!event) {
    return (
      <section className="page wrap" aria-labelledby="missing-event-title">
        <Link className="back-link" to="/events">
          <ArrowLeft size={16} aria-hidden="true" /> All events
        </Link>
        <div className="empty-state empty-state--detail">
          <h1 id="missing-event-title">Event details aren’t available here</h1>
          <p className="muted">
            Open an event from Discover to view its details. This API does not
            provide a separate event-by-ID read.
          </p>
          <Link className="button" to="/events">
            Go to Discover
          </Link>
        </div>
      </section>
    );
  }

  const apiError = booking.error;
  const ambiguous =
    isApiError(apiError) && (apiError.isNetworkError || apiError.status >= 500);

  return (
    <section className="page wrap" aria-labelledby="event-title">
      <Link className="back-link" to="/events">
        <ArrowLeft size={16} aria-hidden="true" /> All events
      </Link>
      <div className="event-detail-grid">
        <div className="event-detail-main">
          <Poster event={event} className="poster--detail" />
          <h1 id="event-title">{event.name}</h1>
          <dl className="event-facts">
            <div>
              <dt>When</dt>
              <dd>
                <time dateTime={event.starts_at}>
                  {formatDateTime(event.starts_at)}
                </time>{" "}
                IST
              </dd>
            </div>
            <div>
              <dt>Where</dt>
              <dd>{event.venue}</dd>
            </div>
            <div>
              <dt>Category</dt>
              <dd>{event.category}</dd>
            </div>
            <div>
              <dt>Event code</dt>
              <dd>{event.event_code}</dd>
            </div>
            <div>
              <dt>Availability</dt>
              <dd>
                {event.available_seats} of {event.total_seats} seats{" "}
                <span className="availability-inline">
                  {soldOut ? "· Sold out" : "· Available"}
                </span>
              </dd>
            </div>
          </dl>
        </div>

        <aside className="reservation-panel" aria-label="Reserve tickets">
          <div className="reservation-panel__price">
            <strong>{formatINR(event.ticket_price)}</strong>
            <span>per ticket</span>
          </div>
          {soldOut ? (
            <div className="reservation-note" role="status">
              <StatusBadge label="Sold out" tone="accent" />
              <p>No seats are currently available.</p>
            </div>
          ) : null}
          {!soldOut && started ? (
            <div className="reservation-note" role="status">
              <StatusBadge label="Event started" />
              <p>Booking is closed for this event.</p>
            </div>
          ) : null}
          {apiError && !ambiguous ? (
            <div className="form-error" role="alert">
              {explainApiError(apiError)}
            </div>
          ) : null}
          {ambiguous ? (
            <div className="form-note form-note--warning" role="alert">
              We couldn’t confirm whether this reservation completed. Check My
              bookings before trying again.
              <Link to="/bookings">Check My bookings</Link>
            </div>
          ) : null}
          {booking.data ? (
            <div className="booking-confirmation" role="status">
              <strong>Booking confirmed.</strong>
              <span>
                {booking.data.tickets} ticket
                {booking.data.tickets === 1 ? "" : "s"} ·{" "}
                {formatINR(booking.data.total_price)}
              </span>
              <Link to="/bookings">View in My bookings</Link>
            </div>
          ) : null}
          {!soldOut && !started && !booking.data && !ambiguous ? (
            <>
              <div className="stepper-label" id="quantity-label">
                Tickets
              </div>
              <div
                className="quantity-stepper"
                role="group"
                aria-labelledby="quantity-label"
              >
                <button
                  className="quantity-stepper__button"
                  type="button"
                  aria-label="Decrease ticket quantity"
                  disabled={quantity <= 1 || booking.isPending}
                  onClick={() =>
                    setQuantity((current) => Math.max(1, current - 1))
                  }
                >
                  <Minus size={17} aria-hidden="true" />
                </button>
                <output className="quantity-stepper__value" aria-live="polite">
                  {quantity}
                </output>
                <button
                  className="quantity-stepper__button"
                  type="button"
                  aria-label="Increase ticket quantity"
                  disabled={quantity >= maxQuantity || booking.isPending}
                  onClick={() =>
                    setQuantity((current) => Math.min(maxQuantity, current + 1))
                  }
                >
                  <Plus size={17} aria-hidden="true" />
                </button>
              </div>
              <div className="estimated-total">
                <span>Estimated total</span>
                <strong>
                  {estimatedTotal === null ? "₹—" : formatPaise(estimatedTotal)}
                </strong>
              </div>
              <p className="field-hint">
                The server confirms final price and availability.
              </p>
              <Button
                className="reserve-button"
                type="button"
                disabled={booking.isPending || quantity > maxQuantity}
                onClick={() => booking.mutate()}
              >
                {booking.isPending ? (
                  <>
                    <span className="spinner" aria-hidden="true" /> Reserving…
                  </>
                ) : (
                  `Reserve ${quantity} ticket${quantity === 1 ? "" : "s"}`
                )}
              </Button>
            </>
          ) : null}
        </aside>
      </div>
    </section>
  );
}
