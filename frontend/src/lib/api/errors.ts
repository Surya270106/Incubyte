export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }

  get isNetworkError(): boolean {
    return this.status === 0;
  }
}

const messages: Record<string, string> = {
  AUTHENTICATION_FAILED:
    "That email and password combination was not recognized.",
  FORBIDDEN: "You do not have permission to do that.",
  EMAIL_ALREADY_REGISTERED:
    "An account with that email already exists. Sign in instead.",
  EVENT_NOT_FOUND: "This event is no longer available. Refresh the event list.",
  BOOKING_NOT_FOUND:
    "That booking is no longer available. Refresh your bookings.",
  EVENT_CODE_ALREADY_EXISTS:
    "That event code is already in use, including by an archived event.",
  EVENT_ALREADY_STARTED:
    "The event has started, so this action is no longer available.",
  INSUFFICIENT_SEATS:
    "Availability changed while you were viewing this event. Refresh and choose again.",
  BOOKING_ALREADY_CANCELLED:
    "This booking has already been cancelled. Refresh your bookings.",
  EVENT_START_TIME_LOCKED:
    "This event cannot be rescheduled because booking history exists.",
  VALIDATION_ERROR: "Please review the form and try again.",
  INTERNAL_SERVER_ERROR:
    "The service could not complete that request. Try again shortly.",
};

const statusMessages: Record<number, string> = {
  401: "Your session expired. Sign in again to continue.",
  403: "You do not have permission to do that.",
  404: "That item is no longer available. Refresh and try again.",
  408: "The request took too long to complete. Check the page before retrying.",
  409: "The request conflicts with newer data. Refresh and try again.",
  422: "Please review the entered values and try again.",
  504: "The service took too long to respond. Check the page before retrying.",
};

export function explainApiError(error: unknown): string {
  if (!(error instanceof ApiError))
    return "Something went wrong. Please try again.";
  if (error.isNetworkError) {
    return "We could not reach the service. Check your connection and try again.";
  }
  return (
    messages[error.code] ??
    statusMessages[error.status] ??
    "The service could not complete that request. Try again shortly."
  );
}

export function isApiError(error: unknown, code?: string): error is ApiError {
  return (
    error instanceof ApiError && (code === undefined || error.code === code)
  );
}
