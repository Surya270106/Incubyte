import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, Plus, UsersRound } from "lucide-react";
import { Button } from "../../../components/ui/Button";
import { Dialog } from "../../../components/ui/Dialog";
import {
  AdminListSkeleton,
  QueryError,
} from "../../../components/feedback/QueryStates";
import { useToast } from "../../../components/feedback/ToastProvider";
import { eventApi } from "../../../lib/api/api";
import { explainApiError } from "../../../lib/api/errors";
import type { EventResponse } from "../../../lib/api/types";
import { formatDateTime } from "../../../lib/format/dates";
import { formatINR } from "../../../lib/format/money";
import { queryKeys } from "../../../lib/query/keys";
import { AdminEventFormDialog } from "../components/AdminEventFormDialog";

type DialogState =
  | { kind: "create" }
  | { kind: "edit"; event: EventResponse }
  | { kind: "seats"; event: EventResponse }
  | { kind: "archive"; event: EventResponse }
  | null;
const PAGE_SIZE = 20;

function AddSeatsDialog({
  event,
  onClose,
}: {
  event: EventResponse;
  onClose: () => void;
}) {
  const [seats, setSeats] = useState("");
  const [error, setError] = useState("");
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const mutation = useMutation({
    mutationFn: (count: number) =>
      eventApi.addSeats(event.id, { seats: count }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.events.all });
      showToast("Seats added.", "success");
      onClose();
    },
  });

  function submit() {
    const count = Number(seats);
    if (
      !/^\d+$/.test(seats) ||
      !Number.isSafeInteger(count) ||
      count < 1 ||
      count > 2_147_483_647
    ) {
      setError("Enter a positive whole number of seats.");
      return;
    }
    setError("");
    mutation.mutate(count);
  }

  return (
    <Dialog title="Add seats" open onClose={onClose} busy={mutation.isPending}>
      <p className="muted">
        Increase capacity for <strong>{event.name}</strong>. Existing bookings
        are preserved.
      </p>
      <div className="field">
        <label htmlFor="seats-count">Additional seats</label>
        <input
          id="seats-count"
          type="number"
          min="1"
          max="2147483647"
          step="1"
          inputMode="numeric"
          value={seats}
          onChange={(e) => setSeats(e.target.value)}
        />
      </div>
      {error ? (
        <div className="form-error" role="alert">
          {error}
        </div>
      ) : null}
      {mutation.error ? (
        <div className="form-error" role="alert">
          {explainApiError(mutation.error)}
        </div>
      ) : null}
      <div className="dialog-actions">
        <Button
          variant="secondary"
          type="button"
          onClick={onClose}
          disabled={mutation.isPending}
        >
          Cancel
        </Button>
        <Button type="button" onClick={submit} disabled={mutation.isPending}>
          {mutation.isPending ? "Adding…" : "Add seats"}
        </Button>
      </div>
    </Dialog>
  );
}

function ArchiveDialog({
  event,
  onClose,
}: {
  event: EventResponse;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const mutation = useMutation({
    mutationFn: () => eventApi.archive(event.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.events.all });
      showToast(
        "Event archived. Existing booking records are retained.",
        "success",
      );
      onClose();
    },
  });
  return (
    <Dialog
      title="Archive event"
      open
      onClose={onClose}
      busy={mutation.isPending}
    >
      <p>
        Archive <strong>{event.name}</strong>? It will be removed from active
        event listings. Existing bookings are retained; this action cannot be
        undone here.
      </p>
      {mutation.error ? (
        <div className="form-error" role="alert">
          {explainApiError(mutation.error)}
        </div>
      ) : null}
      <div className="dialog-actions">
        <Button
          variant="secondary"
          type="button"
          disabled={mutation.isPending}
          onClick={onClose}
        >
          Keep event
        </Button>
        <Button
          variant="danger"
          type="button"
          disabled={mutation.isPending}
          onClick={() => mutation.mutate()}
        >
          {mutation.isPending ? "Archiving…" : "Archive event"}
        </Button>
      </div>
    </Dialog>
  );
}

export function AdminEventsPage() {
  const [page, setPage] = useState(1);
  const [dialog, setDialog] = useState<DialogState>(null);
  const query = useQuery({
    queryKey: queryKeys.events.page(page, PAGE_SIZE),
    queryFn: () => eventApi.list(page, PAGE_SIZE),
  });
  const pages = Math.max(1, Math.ceil((query.data?.total ?? 0) / PAGE_SIZE));

  return (
    <section className="page wrap admin-page">
      <div className="page-heading page-heading--split">
        <div>
          <p className="eyebrow">Administration</p>
          <h1>Manage events</h1>
          <p className="muted">
            Create, edit, add seats or archive. This list shows upcoming active
            events.
          </p>
        </div>
        <Button onClick={() => setDialog({ kind: "create" })}>
          <Plus size={17} aria-hidden="true" /> New event
        </Button>
      </div>
      <div
        className="admin-list"
        role="list"
        aria-label="Upcoming active events"
      >
        <div className="admin-list__header" role="presentation">
          <span>Event</span>
          <span>Starts (IST)</span>
          <span>Price</span>
          <span>Seats</span>
          <span>Actions</span>
        </div>
        {query.isPending ? (
          <div role="status" aria-label="Loading upcoming events">
            <AdminListSkeleton />
          </div>
        ) : query.error ? (
          <QueryError
            message={explainApiError(query.error)}
            onRetry={() => void query.refetch()}
          />
        ) : query.data?.items.length ? (
          query.data.items.map((event) => (
            <article className="admin-row" role="listitem" key={event.id}>
              <div className="admin-row__event">
                <span className="eyebrow">{event.event_code}</span>
                <strong>{event.name}</strong>
                <span className="muted">
                  {event.venue} · {event.category}
                </span>
              </div>
              <span className="admin-row__date">
                {formatDateTime(event.starts_at)}
              </span>
              <strong className="admin-row__price">
                {formatINR(event.ticket_price)}
              </strong>
              <span className="admin-row__seats">
                {event.available_seats} / {event.total_seats}
              </span>
              <div className="admin-row__actions">
                <Button
                  size="small"
                  variant="secondary"
                  onClick={() => setDialog({ kind: "edit", event })}
                >
                  Edit
                </Button>
                <Button
                  size="small"
                  variant="secondary"
                  aria-label={`Add seats to ${event.name}`}
                  onClick={() => setDialog({ kind: "seats", event })}
                >
                  <UsersRound size={14} aria-hidden="true" />
                  <span className="desktop-action-label">Add seats</span>
                </Button>
                <Button
                  size="small"
                  variant="danger"
                  aria-label={`Archive ${event.name}`}
                  onClick={() => setDialog({ kind: "archive", event })}
                >
                  <Archive size={14} aria-hidden="true" />
                  <span className="desktop-action-label">Archive</span>
                </Button>
              </div>
            </article>
          ))
        ) : (
          <div className="empty-state">
            <h2>No upcoming events</h2>
            <p className="muted">
              Create an event to make it available for booking.
            </p>
            <Button onClick={() => setDialog({ kind: "create" })}>
              Create event
            </Button>
          </div>
        )}
      </div>
      {query.data && query.data.total > PAGE_SIZE ? (
        <nav className="pagination" aria-label="Admin event pages">
          <Button
            variant="secondary"
            disabled={page <= 1}
            onClick={() => setPage((current) => current - 1)}
          >
            Previous
          </Button>
          <span>
            Page {page} of {pages}
          </span>
          <Button
            variant="secondary"
            disabled={page >= pages}
            onClick={() => setPage((current) => current + 1)}
          >
            Next
          </Button>
        </nav>
      ) : null}
      {dialog?.kind === "create" ? (
        <AdminEventFormDialog open onClose={() => setDialog(null)} />
      ) : null}
      {dialog?.kind === "edit" ? (
        <AdminEventFormDialog
          open
          event={dialog.event}
          onClose={() => setDialog(null)}
        />
      ) : null}
      {dialog?.kind === "seats" ? (
        <AddSeatsDialog event={dialog.event} onClose={() => setDialog(null)} />
      ) : null}
      {dialog?.kind === "archive" ? (
        <ArchiveDialog event={dialog.event} onClose={() => setDialog(null)} />
      ) : null}
    </section>
  );
}
