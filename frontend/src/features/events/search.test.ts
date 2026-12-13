import { describe, expect, it } from "vitest";
import {
  hasEventFilters,
  toEventSearchQuery,
  validEventPriceRange,
  type EventFilters,
} from "./search";

const filters: EventFilters = {
  name: "  Jazz  ",
  venue: "  Hall  ",
  category: "Music",
  from: "2027-01-02",
  before: "2027-02-01",
  minPrice: "0.00",
  maxPrice: "1200.50",
};

describe("event search query mapping", () => {
  it("keeps independent AND filters and sends IST date boundaries with server pagination", () => {
    expect(toEventSearchQuery(filters, 2, 20)).toEqual({
      name: "Jazz",
      venue: "Hall",
      category: "Music",
      start_from: "2027-01-02T00:00:00+05:30",
      start_to: "2027-02-01T00:00:00+05:30",
      min_price: "0.00",
      max_price: "1200.50",
      page: 2,
      page_size: 20,
    });
    expect(hasEventFilters(filters)).toBe(true);
    expect(validEventPriceRange(filters)).toBe(true);
    expect(validEventPriceRange({ ...filters, minPrice: "1200.51" })).toBe(
      false,
    );
  });
});
