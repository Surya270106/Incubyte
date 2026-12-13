import type { EventSearchQuery } from "../api/types";

export const queryKeys = {
  auth: {
    me: ["auth", "me"] as const,
  },
  events: {
    all: ["events"] as const,
    page: (page: number, pageSize: number) =>
      ["events", "page", page, pageSize] as const,
    search: (query: EventSearchQuery) => ["events", "search", query] as const,
  },
  bookings: {
    all: ["bookings"] as const,
    mine: (userId: string, page: number, pageSize: number) =>
      ["bookings", "me", userId, page, pageSize] as const,
  },
};
