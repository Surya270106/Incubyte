export type {
  AddSeatsRequest,
  BookingCreateRequest,
  BookingEventSummary,
  BookingPageResponse,
  BookingResponse,
  ErrorEnvelope,
  EventCreateRequest,
  EventPageResponse,
  EventResponse,
  EventUpdateRequest,
  LoginRequest,
  LoginResponse,
  RegistrationRequest,
  UserSummary,
} from "./generated";
import type { SearchEventsData } from "./generated";

export type EventSearchQuery = NonNullable<SearchEventsData["query"]>;
