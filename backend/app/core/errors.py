class AuthenticationFailed(Exception):
    """Raised when login credentials do not identify a valid account."""


class RegistrationConflict(Exception):
    """Raised when a normalized email address already belongs to an account."""


class AuthorizationDenied(Exception):
    """Raised when an authenticated user lacks permission for an operation."""


class EventNotFound(Exception):
    """Raised when an event is missing or soft-deleted."""


class EventCodeConflict(Exception):
    """Raised when an event code is already reserved by another event."""


class EventAlreadyStarted(Exception):
    """Raised when an operation is disallowed because the event has started."""


class EventCapacityExceeded(Exception):
    """Raised when an addition exceeds PostgreSQL integer capacity."""


class InsufficientSeats(Exception):
    """Raised when an event lacks enough available tickets."""


class BookingNotFound(Exception):
    """Raised when a booking is not visible to the current user."""


class BookingAlreadyCancelled(Exception):
    """Raised when a cancelled booking is cancelled again."""


class EventStartTimeLocked(Exception):
    """Raised when booking history prevents changing an event's start time."""


class BookingAmountExceeded(Exception):
    """Raised when a booking total exceeds the NUMERIC(12,2) storage limit."""
