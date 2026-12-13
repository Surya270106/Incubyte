import { indiaDateBoundary } from "../../lib/format/dates";
import { toPaise } from "../../lib/format/money";
import type { EventSearchQuery } from "../../lib/api/types";

export type EventFilters = {
  name: string;
  venue: string;
  category: string;
  from: string;
  before: string;
  minPrice: string;
  maxPrice: string;
};

export const EMPTY_FILTERS: EventFilters = {
  name: "",
  venue: "",
  category: "",
  from: "",
  before: "",
  minPrice: "",
  maxPrice: "",
};

export function hasEventFilters(filters: EventFilters): boolean {
  return Object.values(filters).some((value) => value.trim().length > 0);
}

export function validEventPriceRange(filters: EventFilters): boolean {
  const minimum = filters.minPrice.trim() ? toPaise(filters.minPrice) : null;
  const maximum = filters.maxPrice.trim() ? toPaise(filters.maxPrice) : null;
  return minimum === null || maximum === null || minimum <= maximum;
}

export function toEventSearchQuery(
  filters: EventFilters,
  page: number,
  pageSize: number,
): EventSearchQuery {
  return {
    ...(filters.name.trim() ? { name: filters.name.trim() } : {}),
    ...(filters.venue.trim() ? { venue: filters.venue.trim() } : {}),
    ...(filters.category.trim() ? { category: filters.category.trim() } : {}),
    ...(filters.from ? { start_from: indiaDateBoundary(filters.from) } : {}),
    ...(filters.before ? { start_to: indiaDateBoundary(filters.before) } : {}),
    ...(filters.minPrice.trim() ? { min_price: filters.minPrice.trim() } : {}),
    ...(filters.maxPrice.trim() ? { max_price: filters.maxPrice.trim() } : {}),
    page,
    page_size: pageSize,
  };
}
