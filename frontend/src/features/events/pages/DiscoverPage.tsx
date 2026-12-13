import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, X } from "lucide-react";
import { Link } from "react-router-dom";
import type { EventResponse } from "../../../lib/api/types";
import { formatINR } from "../../../lib/format/money";
import {
  formatDateParts,
  formatDateTime,
  formatTime,
  hasEventStarted,
} from "../../../lib/format/dates";
import { explainApiError } from "../../../lib/api/errors";
import { Button } from "../../../components/ui/Button";
import { Poster } from "../../../components/ui/Poster";
import { StatusBadge } from "../../../components/ui/StatusBadge";
import {
  EventListSkeleton,
  QueryError,
} from "../../../components/feedback/QueryStates";
import { EVENT_PAGE_SIZE, useEvents } from "../hooks/useEvents";
import {
  EMPTY_FILTERS,
  hasEventFilters,
  validEventPriceRange,
  type EventFilters,
} from "../search";

function EventStatus({ event }: { event: EventResponse }) {
  if (event.available_seats <= 0)
    return <StatusBadge label="Sold out" tone="accent" />;
  if (hasEventStarted(event.starts_at)) return <StatusBadge label="Started" />;
  return <StatusBadge label={`${event.available_seats} seats left`} />;
}

function EventRow({ event }: { event: EventResponse }) {
  const date = formatDateParts(event.starts_at);
  return (
    <Link
      className="event-row"
      to={`/events/${event.id}`}
      state={{ event }}
      aria-label={`${event.name}, ${formatDateTime(event.starts_at)}`}
    >
      <div className="event-row__date">
        <strong>{date.day}</strong>
        <span>{date.monthWeekday}</span>
      </div>
      <div className="event-row__info">
        <h3>{event.name}</h3>
        <div className="event-meta">
          <span>{event.venue}</span>
          <span>{event.category}</span>
          <span>{formatTime(event.starts_at)} IST</span>
        </div>
      </div>
      <div className="event-row__price">
        <strong>{formatINR(event.ticket_price)}</strong>
        <EventStatus event={event} />
      </div>
      <Poster event={event} />
    </Link>
  );
}

function FeaturedEvent({ event }: { event: EventResponse }) {
  const featuredRef = useRef<HTMLAnchorElement>(null);

  useEffect(() => {
    const featured = featuredRef.current;
    if (!featured) return;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let active = true;
    let generation = 0;
    let revert = () => {};

    function syncReveal() {
      generation += 1;
      const request = generation;
      revert();
      revert = () => {};
      if (reducedMotion.matches) return;

      void Promise.all([import("gsap"), import("gsap/ScrollTrigger")])
        .then(([gsapModule, scrollTriggerModule]) => {
          if (!active || request !== generation || reducedMotion.matches)
            return;
          const { gsap } = gsapModule;
          const { ScrollTrigger } = scrollTriggerModule;
          gsap.registerPlugin(ScrollTrigger);
          const context = gsap.context(() => {
            gsap.fromTo(
              featured,
              { autoAlpha: 0.92, y: 8 },
              {
                autoAlpha: 1,
                y: 0,
                duration: 0.42,
                ease: "power2.out",
                scrollTrigger: {
                  trigger: featured,
                  start: "top 88%",
                  once: true,
                },
              },
            );
          }, featured!);
          revert = () => context.revert();
        })
        .catch(() => {
          // The featured event remains visible if this nonessential effect fails to load.
        });
    }

    reducedMotion.addEventListener("change", syncReveal);
    syncReveal();
    return () => {
      active = false;
      generation += 1;
      reducedMotion.removeEventListener("change", syncReveal);
      revert();
    };
  }, [event.id]);

  return (
    <Link
      ref={featuredRef}
      className="featured-event"
      to={`/events/${event.id}`}
      state={{ event }}
    >
      <Poster event={event} className="poster--featured" />
      <div className="featured-event__copy">
        <span className="eyebrow">Next up</span>
        <h2>{event.name}</h2>
        <div className="event-meta">
          <span>{formatDateTime(event.starts_at)}</span>
          <span>{event.venue}</span>
        </div>
        <div className="featured-event__price">
          <strong>{formatINR(event.ticket_price)}</strong>
          <span>per ticket</span>
        </div>
        <EventStatus event={event} />
      </div>
    </Link>
  );
}

function filterLabels(
  filters: EventFilters,
): Array<{ key: keyof EventFilters; label: string }> {
  return [
    ["name", filters.name && `Name: ${filters.name}`],
    ["venue", filters.venue && `Venue: ${filters.venue}`],
    ["category", filters.category && `Category: ${filters.category}`],
    ["from", filters.from && `From ${filters.from}`],
    ["before", filters.before && `Before ${filters.before}`],
    ["minPrice", filters.minPrice && `Min ₹${filters.minPrice}`],
    ["maxPrice", filters.maxPrice && `Max ₹${filters.maxPrice}`],
  ]
    .filter((entry): entry is [keyof EventFilters, string] => Boolean(entry[1]))
    .map(([key, label]) => ({ key, label: label as string }));
}

function validPriceFilter(value: string): boolean {
  return (
    value === "" || /^(?:0|[1-9]\d{0,9})(?:\.\d{1,2})?$/.test(value.trim())
  );
}

export function DiscoverPage() {
  const [draft, setDraft] = useState<EventFilters>({ ...EMPTY_FILTERS });
  const [filters, setFilters] = useState<EventFilters>({ ...EMPTY_FILTERS });
  const [page, setPage] = useState(1);
  const eventsQuery = useEvents(filters, page);
  const eventData = eventsQuery.data;
  const items = eventData?.items ?? [];
  const categories = useMemo(
    () =>
      [
        ...new Set((eventData?.items ?? []).map((event) => event.category)),
      ].sort(),
    [eventData?.items],
  );
  const activeFilters = filterLabels(filters);
  const hasFilters = hasEventFilters(filters);
  const priceRangeValid = validEventPriceRange(draft);

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!validPriceFilter(draft.minPrice) || !validPriceFilter(draft.maxPrice))
      return;
    if (!priceRangeValid) return;
    if (draft.from && draft.before && draft.from >= draft.before) return;
    setFilters({ ...draft });
    setPage(1);
  }

  function chooseCategory(category: string) {
    const next = { ...draft, category: category === "" ? "" : category };
    setDraft(next);
    setFilters(next);
    setPage(1);
  }

  function removeFilter(key: keyof EventFilters) {
    const next = { ...filters, [key]: "" };
    setFilters(next);
    setDraft(next);
    setPage(1);
  }

  function clearFilters() {
    setFilters({ ...EMPTY_FILTERS });
    setDraft({ ...EMPTY_FILTERS });
    setPage(1);
  }

  const pages = Math.max(
    1,
    Math.ceil((eventData?.total ?? 0) / EVENT_PAGE_SIZE),
  );
  const featured = !hasFilters && page === 1 ? items[0] : undefined;

  return (
    <section
      className="page wrap"
      aria-labelledby="discover-title"
      aria-busy={eventsQuery.isFetching}
    >
      <header className="page-heading">
        <h1 id="discover-title">What’s on</h1>
        <p className="muted">Upcoming events · times in IST · prices in INR</p>
      </header>

      <form className="filter-panel" role="search" onSubmit={applyFilters}>
        <div className="filter-grid">
          <div className="field filter-field filter-field--search">
            <label htmlFor="filter-name">Event name</label>
            <input
              id="filter-name"
              type="search"
              placeholder="Search event names"
              value={draft.name}
              onChange={(event) =>
                setDraft({ ...draft, name: event.target.value })
              }
            />
          </div>
          <div className="field filter-field filter-field--search">
            <label htmlFor="filter-venue">Venue</label>
            <input
              id="filter-venue"
              type="search"
              placeholder="Search venues"
              value={draft.venue}
              onChange={(event) =>
                setDraft({ ...draft, venue: event.target.value })
              }
            />
          </div>
          <div className="field">
            <label htmlFor="filter-from">From date</label>
            <input
              id="filter-from"
              type="date"
              value={draft.from}
              onChange={(event) =>
                setDraft({ ...draft, from: event.target.value })
              }
            />
          </div>
          <div className="field">
            <label htmlFor="filter-before">Before date</label>
            <input
              id="filter-before"
              type="date"
              value={draft.before}
              onChange={(event) =>
                setDraft({ ...draft, before: event.target.value })
              }
              aria-describedby="before-hint"
            />
            <span id="before-hint" className="field-hint">
              Exclusive, IST
            </span>
          </div>
          <div className="field">
            <label htmlFor="filter-min">Min price</label>
            <input
              id="filter-min"
              inputMode="decimal"
              placeholder="₹ 0.00"
              value={draft.minPrice}
              onChange={(event) =>
                setDraft({ ...draft, minPrice: event.target.value })
              }
              aria-invalid={!validPriceFilter(draft.minPrice)}
            />
          </div>
          <div className="field">
            <label htmlFor="filter-max">Max price</label>
            <input
              id="filter-max"
              inputMode="decimal"
              placeholder="₹ 0.00"
              value={draft.maxPrice}
              onChange={(event) =>
                setDraft({ ...draft, maxPrice: event.target.value })
              }
              aria-invalid={!validPriceFilter(draft.maxPrice)}
            />
          </div>
          <div className="field filter-field filter-field--category">
            <label htmlFor="filter-category">Category</label>
            <input
              id="filter-category"
              type="search"
              placeholder="Any category"
              value={draft.category}
              onChange={(event) =>
                setDraft({ ...draft, category: event.target.value })
              }
            />
          </div>
          <div className="filter-actions">
            <Button type="submit">Apply filters</Button>
          </div>
        </div>
        {draft.from && draft.before && draft.from >= draft.before ? (
          <p className="field-error" role="alert">
            The “before” date must be later than the “from” date.
          </p>
        ) : null}
        {!validPriceFilter(draft.minPrice) ||
        !validPriceFilter(draft.maxPrice) ? (
          <p className="field-error" role="alert">
            Enter a non-negative price with no more than two decimal places.
          </p>
        ) : null}
        {!priceRangeValid ? (
          <p className="field-error" role="alert">
            Minimum price cannot exceed maximum price.
          </p>
        ) : null}
      </form>

      <div
        className="category-chips"
        role="group"
        aria-label="Category suggestions from this page"
      >
        <button
          className={`chip${filters.category === "" ? " is-selected" : ""}`}
          type="button"
          aria-pressed={filters.category === ""}
          onClick={() => chooseCategory("")}
        >
          All categories
        </button>
        {categories.map((category) => (
          <button
            className={`chip${filters.category === category ? " is-selected" : ""}`}
            type="button"
            aria-pressed={filters.category === category}
            key={category}
            onClick={() => chooseCategory(category)}
          >
            {category}
          </button>
        ))}
        <span className="field-hint category-note">
          Suggestions reflect this page only.
        </span>
      </div>

      {activeFilters.length ? (
        <div className="active-filters" aria-label="Active filters">
          {activeFilters.map(({ key, label }) => (
            <button
              className="active-filter"
              key={key}
              type="button"
              aria-label={`Remove filter ${label}`}
              onClick={() => removeFilter(key)}
            >
              {label}
              <X size={14} aria-hidden="true" />
            </button>
          ))}
          <button className="text-button" type="button" onClick={clearFilters}>
            Clear all
          </button>
        </div>
      ) : null}

      {eventsQuery.isPending ? (
        <div className="query-loading" role="status">
          <span className="sr-only">Loading events…</span>
          <EventListSkeleton />
        </div>
      ) : null}
      {eventsQuery.isError && !eventData ? (
        <QueryError
          message={explainApiError(eventsQuery.error)}
          onRetry={() => void eventsQuery.refetch()}
        />
      ) : null}
      {eventsQuery.isError && eventData ? (
        <div className="inline-query-error" role="status">
          <span>{explainApiError(eventsQuery.error)}</span>
          <button
            className="text-button"
            type="button"
            onClick={() => void eventsQuery.refetch()}
          >
            Retry
          </button>
        </div>
      ) : null}
      {!eventsQuery.isPending && !eventData && !eventsQuery.isError ? (
        <div className="empty-state">
          <h2>No events match these filters.</h2>
          <p className="muted">Try a broader search or clear your filters.</p>
          {hasFilters ? (
            <Button variant="secondary" onClick={clearFilters}>
              Clear all filters
            </Button>
          ) : null}
        </div>
      ) : null}
      {items.length === 0 && eventData ? (
        <div className="empty-state">
          <h2>No events match these filters.</h2>
          <p className="muted">Try a broader search or clear your filters.</p>
          {hasFilters ? (
            <Button variant="secondary" onClick={clearFilters}>
              Clear all filters
            </Button>
          ) : null}
        </div>
      ) : null}
      {items.length > 0 ? (
        <div className="event-results">
          {featured ? <FeaturedEvent event={featured} /> : null}
          {items
            .filter((event) => event.id !== featured?.id)
            .map((event) => (
              <EventRow key={event.id} event={event} />
            ))}
          {eventsQuery.isFetching ? (
            <p className="refreshing-note" role="status">
              Updating results…
            </p>
          ) : null}
          <div className="pagination" aria-label="Event pages">
            <Button
              variant="secondary"
              size="small"
              disabled={page <= 1}
              onClick={() => setPage((current) => Math.max(1, current - 1))}
            >
              <ArrowLeft size={15} aria-hidden="true" /> Previous
            </Button>
            <span>
              Page {page} of {pages} · {eventData?.total ?? 0} events
            </span>
            <Button
              variant="secondary"
              size="small"
              disabled={page >= pages}
              onClick={() => setPage((current) => Math.min(pages, current + 1))}
            >
              Next <ArrowRight size={15} aria-hidden="true" />
            </Button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
