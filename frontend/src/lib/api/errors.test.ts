import { describe, expect, it } from "vitest";
import { ApiError, explainApiError } from "./errors";

describe("API error feedback", () => {
  it.each([
    [401, "Your session expired."],
    [403, "You do not have permission"],
    [404, "That item is no longer available"],
    [409, "conflicts with newer data"],
    [422, "review the entered values"],
    [408, "took too long to complete"],
    [504, "took too long to respond"],
  ])("explains an unrecognized HTTP %i response", (status, expected) => {
    expect(
      explainApiError(new ApiError(status, "UNRECOGNIZED_CODE", "")),
    ).toContain(expected);
  });

  it("keeps a more specific backend error code ahead of status fallback", () => {
    expect(
      explainApiError(
        new ApiError(409, "EVENT_START_TIME_LOCKED", "backend detail"),
      ),
    ).toBe("This event cannot be rescheduled because booking history exists.");
  });

  it("distinguishes network failures from unrecognized application errors", () => {
    expect(explainApiError(new ApiError(0, "NETWORK_ERROR", ""))).toContain(
      "could not reach the service",
    );
    expect(explainApiError(new Error("unexpected"))).toBe(
      "Something went wrong. Please try again.",
    );
  });
});
