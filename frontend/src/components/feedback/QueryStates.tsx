import { RefreshCw } from "lucide-react";

export function EventListSkeleton() {
  return (
    <div className="skeleton-list" aria-hidden="true">
      <div className="skeleton-feature">
        <div className="skeleton skeleton-feature__art" />
        <div>
          <div className="skeleton skeleton-line skeleton-line--short" />
          <div className="skeleton skeleton-line skeleton-line--title" />
          <div className="skeleton skeleton-line" />
        </div>
      </div>
      {Array.from({ length: 4 }, (_, index) => (
        <div className="skeleton-row" key={index}>
          <div className="skeleton skeleton-date" />
          <div>
            <div className="skeleton skeleton-line skeleton-line--title" />
            <div className="skeleton skeleton-line" />
          </div>
          <div className="skeleton skeleton-row__poster" />
        </div>
      ))}
    </div>
  );
}

export function BookingListSkeleton() {
  return (
    <div className="skeleton-bookings" aria-hidden="true">
      {Array.from({ length: 3 }, (_, index) => (
        <div className="skeleton-booking" key={index}>
          <div className="skeleton skeleton-booking__art" />
          <div>
            <div className="skeleton skeleton-line skeleton-line--short" />
            <div className="skeleton skeleton-line skeleton-line--title" />
            <div className="skeleton skeleton-line" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function AdminListSkeleton() {
  return (
    <div className="skeleton-admin" aria-hidden="true">
      {Array.from({ length: 5 }, (_, index) => (
        <div className="skeleton-admin__row" key={index}>
          <div className="skeleton skeleton-line skeleton-line--short" />
          <div className="skeleton skeleton-line skeleton-line--title" />
          <div className="skeleton skeleton-line" />
          <div className="skeleton skeleton-line skeleton-line--short" />
        </div>
      ))}
    </div>
  );
}

export function QueryError({
  title = "We could not load this yet",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry: () => void;
}) {
  return (
    <div className="query-error" role="alert">
      <div>
        <h2>{title}</h2>
        <p>{message}</p>
      </div>
      <button
        className="button button--secondary"
        type="button"
        onClick={onRetry}
      >
        <RefreshCw size={16} aria-hidden="true" /> Try again
      </button>
    </div>
  );
}
