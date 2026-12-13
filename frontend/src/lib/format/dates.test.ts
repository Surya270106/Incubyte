import { describe, expect, it } from "vitest";
import {
  formatDateTime,
  indiaDateBoundary,
  serializeIndiaLocalDateTime,
} from "./dates";

describe("explicit India time handling", () => {
  it("serializes local form values with the required India offset", () => {
    expect(serializeIndiaLocalDateTime("2027-01-02T09:30")).toBe(
      "2027-01-02T09:30:00+05:30",
    );
    expect(indiaDateBoundary("2027-01-02")).toBe("2027-01-02T00:00:00+05:30");
    expect(() => serializeIndiaLocalDateTime("2027-01-02")).toThrow();
  });

  it("formats API timestamps in Asia/Kolkata", () => {
    expect(formatDateTime("2027-01-02T04:00:00Z")).toContain("9:30");
  });
});
