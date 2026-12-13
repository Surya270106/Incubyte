const INDIA_TIME_ZONE = "Asia/Kolkata";

export function formatDateTime(
  value: string,
  options?: Intl.DateTimeFormatOptions,
): string {
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: INDIA_TIME_ZONE,
    dateStyle: "medium",
    timeStyle: "short",
    ...options,
  }).format(new Date(value));
}

export function formatTime(value: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: INDIA_TIME_ZONE,
    timeStyle: "short",
  }).format(new Date(value));
}

export function formatDateParts(value: string): {
  day: string;
  monthWeekday: string;
} {
  const date = new Date(value);
  return {
    day: new Intl.DateTimeFormat("en-IN", {
      timeZone: INDIA_TIME_ZONE,
      day: "2-digit",
    }).format(date),
    monthWeekday: new Intl.DateTimeFormat("en-IN", {
      timeZone: INDIA_TIME_ZONE,
      weekday: "short",
      month: "short",
    }).format(date),
  };
}

export function localDateTimeInput(value: string): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: INDIA_TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  }).formatToParts(new Date(value));
  const part = (type: Intl.DateTimeFormatPartTypes) =>
    parts.find((item) => item.type === type)?.value ?? "00";
  return `${part("year")}-${part("month")}-${part("day")}T${part("hour")}:${part("minute")}`;
}

export function serializeIndiaLocalDateTime(value: string): string {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) {
    throw new Error("Choose a valid date and time.");
  }
  return `${value}:00+05:30`;
}

export function indiaDateBoundary(value: string): string {
  return `${value}T00:00:00+05:30`;
}

export function hasEventStarted(value: string, now = Date.now()): boolean {
  return new Date(value).getTime() <= now;
}
