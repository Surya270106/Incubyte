import { describe, expect, it } from "vitest";
import { formatINR, formatPaise, multiplyPaise, toPaise } from "./money";

describe("INR exact decimal handling", () => {
  it("converts decimal rupees to integer paise without floating point", () => {
    expect(toPaise("12.3")).toBe(1230n);
    expect(toPaise("0.01")).toBe(1n);
    expect(toPaise("1.234")).toBeNull();
    expect(toPaise("-1")).toBeNull();
  });

  it("formats Indian digit groups and multiplies ticket totals exactly", () => {
    expect(formatINR("12345678.90")).toBe("₹1,23,45,678.90");
    expect(formatPaise(multiplyPaise("499.50", 3) ?? 0n)).toBe("₹1,498.50");
  });
});
