import {
  addEventSeats,
  bookEvent,
  cancelBooking,
  createEvent,
  getCurrentUser,
  listEvents,
  listMyBookings,
  login,
  register,
  replaceEvent,
  searchEvents,
  softDeleteEvent,
  type AddSeatsRequest,
  type BookingCreateRequest,
  type EventCreateRequest,
  type EventUpdateRequest,
  type LoginRequest,
  type RegistrationRequest,
} from "./generated";
import { requestData } from "./client";
import type {
  BookingPageResponse,
  BookingResponse,
  EventPageResponse,
  EventResponse,
  EventSearchQuery,
  LoginResponse,
  UserSummary,
} from "./types";

export const authApi = {
  register: (body: RegistrationRequest) =>
    requestData<UserSummary>(register({ body }), { authenticated: false }),
  login: (body: LoginRequest) =>
    requestData<LoginResponse>(login({ body }), { authenticated: false }),
  me: () => requestData<UserSummary>(getCurrentUser()),
};

export const eventApi = {
  list: (page: number, pageSize: number) =>
    requestData<EventPageResponse>(
      listEvents({ query: { page, page_size: pageSize } }),
    ),
  search: (query: EventSearchQuery) =>
    requestData<EventPageResponse>(searchEvents({ query })),
  create: (body: EventCreateRequest) =>
    requestData<EventResponse>(createEvent({ body })),
  replace: (eventId: string, body: EventUpdateRequest) =>
    requestData<EventResponse>(
      replaceEvent({ path: { event_id: eventId }, body }),
    ),
  addSeats: (eventId: string, body: AddSeatsRequest) =>
    requestData<EventResponse>(
      addEventSeats({ path: { event_id: eventId }, body }),
    ),
  archive: (eventId: string) =>
    requestData<void>(softDeleteEvent({ path: { event_id: eventId } }), {
      allowEmpty: true,
    }),
  book: (eventId: string, body: BookingCreateRequest) =>
    requestData<BookingResponse>(
      bookEvent({ path: { event_id: eventId }, body }),
    ),
};

export const bookingApi = {
  listMine: (page: number, pageSize: number) =>
    requestData<BookingPageResponse>(
      listMyBookings({ query: { page, page_size: pageSize } }),
    ),
  cancel: (bookingId: string) =>
    requestData<BookingResponse>(
      cancelBooking({ path: { booking_id: bookingId } }),
    ),
};
