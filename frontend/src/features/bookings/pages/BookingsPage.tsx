import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Dialog } from "../../../components/ui/Dialog";
import { Poster } from "../../../components/ui/Poster";
import { StatusBadge } from "../../../components/ui/StatusBadge";
import { Button } from "../../../components/ui/Button";
import {
  BookingListSkeleton,
  QueryError,
} from "../../../components/feedback/QueryStates";
import { useToast } from "../../../components/feedback/ToastProvider";
import { bookingApi } from "../../../lib/api/api";
import type { BookingResponse } from "../../../lib/api/types";
import { explainApiError, isApiError } from "../../../lib/api/errors";
import { formatDateTime, hasEventStarted } from "../../../lib/format/dates";
import { formatINR } from "../../../lib/format/money";
import { queryKeys } from "../../../lib/query/keys";
import { useAuth } from "../../../app/auth-context";

const PAGE_SIZE = 20;

function BookingItem({
  booking,
  onCancel,
}: {
  booking: BookingResponse;
  onCancel: (booking: BookingResponse) => void;
}) {
  const isConfirmed = booking.status === "confirmed";
  const canCancel = isConfirmed && !hasEventStarted(booking.event.starts_at);
  return (
    <article
      className={`booking-row${isConfirmed ? "" : " booking-row--cancelled"}`}
    >
      <Poster event={booking.event} className="poster--booking" />
      <div className="booking-row__details">
        <StatusBadge
          label={isConfirmed ? "Confirmed" : "Cancelled"}
          tone={isConfirmed ? "success" : "neutral"}
        />
        <h3>{booking.event.name}</h3>
        <div className="event-meta">
          <span>{formatDateTime(booking.event.starts_at)}</span>
          <span>{booking.event.venue}</span>
        </div>
        <p className="booking-financials">
          {booking.tickets} ticket{booking.tickets === 1 ? "" : "s"} ×{" "}
          {formatINR(booking.ticket_price_at_booking)} ={" "}
          <strong>{formatINR(booking.total_price)}</strong>
        </p>
        <p className="booking-reference">
          Booking {booking.id} · booked {formatDateTime(booking.booked_at)}
        </p>
      </div>
      <div className="booking-row__action">
        {canCancel ? (
          <Button
            variant="secondary"
            size="small"
            onClick={() => onCancel(booking)}
          >
            Cancel booking
          </Button>
        ) : null}
        {isConfirmed && !canCancel ? (
          <span className="field-hint">Event started · can’t be cancelled</span>
        ) : null}
      </div>
    </article>
  );
}

export function BookingsPage() {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<BookingResponse | null>(null);
  const bookingsQuery = useQuery({
    queryKey: queryKeys.bookings.mine(user?.id ?? "", page, PAGE_SIZE),
    queryFn: () => bookingApi.listMine(page, PAGE_SIZE),
    enabled: Boolean(user?.id),
  });
  const cancelMutation = useMutation({
    mutationFn: (booking: BookingResponse) => bookingApi.cancel(booking.id),
    onSuccess: () => {
      setSelected(null);
      void queryClient.invalidateQueries({ queryKey: queryKeys.bookings.all });
      void queryClient.invalidateQueries({ queryKey: queryKeys.events.all });
      showToast(
        "Booking cancelled. The server has restored its seats.",
        "success",
      );
    },
    onError: (error: unknown) => {
      if (
        isApiError(error, "BOOKING_ALREADY_CANCELLED") ||
        isApiError(error, "EVENT_ALREADY_STARTED") ||
        isApiError(error, "BOOKING_NOT_FOUND")
      ) {
        void queryClient.invalidateQueries({
          queryKey: queryKeys.bookings.all,
        });
        void queryClient.invalidateQueries({ queryKey: queryKeys.events.all });
      }
    },
  });
  const bookings = bookingsQuery.data?.items ?? [];
  const confirmed = bookings.filter(
    (booking) => booking.status === "confirmed",
  );
  const cancelled = bookings.filter(
    (booking) => booking.status === "cancelled",
  );
  const pages = Math.max(
    1,
    Math.ceil((bookingsQuery.data?.total ?? 0) / PAGE_SIZE),
  );

  return (
    <section
      className="page wrap"
      aria-labelledby="bookings-title"
      aria-busy={bookingsQuery.isFetching}
    >
      <header className="page-heading">
        <h1 id="bookings-title">My bookings</h1>
        <p className="muted">
          Your confirmed and cancelled reservations. Event and booking times are
          shown in IST.
        </p>
      </header>
      {bookingsQuery.isPending ? (
        <div className="query-loading" role="status">
          <span className="sr-only">Loading your bookings…</span>
          <BookingListSkeleton />
        </div>
      ) : null}
      {bookingsQuery.isError && !bookingsQuery.data ? (
        <QueryError
          message={explainApiError(bookingsQuery.error)}
          onRetry={() => void bookingsQuery.refetch()}
        />
      ) : null}
      {bookingsQuery.isError && bookingsQuery.data ? (
        <div className="inline-query-error" role="status">
          <span>{explainApiError(bookingsQuery.error)}</span>
          <button
            className="text-button"
            type="button"
            onClick={() => void bookingsQuery.refetch()}
          >
            Retry
          </button>
        </div>
      ) : null}
      {!bookingsQuery.isPending && bookingsQuery.data?.total === 0 ? (
        <div className="empty-state">
          <h2>No bookings yet.</h2>
          <p className="muted">
            When you reserve a ticket, it will appear here.
          </p>
          <Link className="button" to="/events">
            Find an event
          </Link>
        </div>
      ) : null}
      {confirmed.length ? (
        <section className="booking-group" aria-labelledby="confirmed-title">
          <h2 className="section-label" id="confirmed-title">
            Confirmed · {confirmed.length}
          </h2>
          {confirmed.map((booking) => (
            <BookingItem
              key={booking.id}
              booking={booking}
              onCancel={setSelected}
            />
          ))}
        </section>
      ) : null}
      {cancelled.length ? (
        <section className="booking-group" aria-labelledby="cancelled-title">
          <h2 className="section-label" id="cancelled-title">
            Cancelled · {cancelled.length}
          </h2>
          {cancelled.map((booking) => (
            <BookingItem
              key={booking.id}
              booking={booking}
              onCancel={setSelected}
            />
          ))}
        </section>
      ) : null}
      {bookingsQuery.data && bookingsQuery.data.total > 0 ? (
        <div className="pagination" aria-label="Booking pages">
          <Button
            variant="secondary"
            size="small"
            disabled={page <= 1}
            onClick={() => setPage((current) => current - 1)}
          >
            Previous
          </Button>
          <span>
            Page {page} of {pages} · {bookingsQuery.data.total} bookings
          </span>
          <Button
            variant="secondary"
            size="small"
            disabled={page >= pages}
            onClick={() => setPage((current) => current + 1)}
          >
            Next
          </Button>
        </div>
      ) : null}

      <Dialog
        title="Cancel this booking?"
        open={selected !== null}
        busy={cancelMutation.isPending}
        onClose={() => {
          if (!cancelMutation.isPending) {
            setSelected(null);
            cancelMutation.reset();
          }
        }}
      >
        {selected ? (
          <div className="dialog-content">
            <p>
              {selected.tickets} ticket{selected.tickets === 1 ? "" : "s"} for{" "}
              <strong>{selected.event.name}</strong> will be returned to
              availability. This cannot be undone.
            </p>
            <p className="field-hint">Booking {selected.id}</p>
            {cancelMutation.error ? (
              <div className="form-error" role="alert">
                {explainApiError(cancelMutation.error)}
              </div>
            ) : null}
            <div className="dialog-actions">
              <Button
                variant="secondary"
                type="button"
                disabled={cancelMutation.isPending}
                onClick={() => {
                  setSelected(null);
                  cancelMutation.reset();
                }}
              >
                Keep booking
              </Button>
              <Button
                variant="danger"
                type="button"
                disabled={cancelMutation.isPending}
                onClick={() => cancelMutation.mutate(selected)}
              >
                {cancelMutation.isPending ? (
                  <>
                    <span className="spinner" aria-hidden="true" /> Cancelling…
                  </>
                ) : (
                  "Cancel booking"
                )}
              </Button>
            </div>
          </div>
        ) : null}
      </Dialog>
    </section>
  );
}
