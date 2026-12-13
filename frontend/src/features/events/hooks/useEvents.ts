import { useQuery } from "@tanstack/react-query";
import { eventApi } from "../../../lib/api/api";
import { queryKeys } from "../../../lib/query/keys";
import {
  hasEventFilters,
  toEventSearchQuery,
  type EventFilters,
} from "../search";

export const EVENT_PAGE_SIZE = 20;

export function useEvents(filters: EventFilters, page: number) {
  const hasFilters = hasEventFilters(filters);
  const query = toEventSearchQuery(filters, page, EVENT_PAGE_SIZE);
  return useQuery({
    queryKey: hasFilters
      ? queryKeys.events.search(query)
      : queryKeys.events.page(page, EVENT_PAGE_SIZE),
    queryFn: () =>
      hasFilters
        ? eventApi.search(query)
        : eventApi.list(page, EVENT_PAGE_SIZE),
  });
}
