import { describe, expect, it } from "vitest";
import { budgetShare, formatCredits, formatInr, sessionCount } from "./format";

describe("formatInr", () => {
  it("formats whole rupees with Indian digit grouping", () => {
    expect(formatInr(47500)).toBe("₹47,500");
    expect(formatInr(500000)).toBe("₹5,00,000");
  });
});

describe("budgetShare", () => {
  it("returns the percentage of the budget", () => {
    expect(budgetShare(25, 100)).toBe(25);
  });

  it("clamps overspend to 100 and negatives to 0", () => {
    expect(budgetShare(150, 100)).toBe(100);
    expect(budgetShare(-5, 100)).toBe(0);
  });

  it("returns 0 for a zero budget instead of dividing by zero", () => {
    expect(budgetShare(10, 0)).toBe(0);
  });
});

describe("sessionCount", () => {
  it("counts only numbered session lines", () => {
    const agenda = [
      "09:00-09:30 Registration & networking",
      "10:15-11:15 Session 1",
      "11:15-11:30 Break",
      "11:30-12:30 Session 2",
    ];
    expect(sessionCount(agenda)).toBe(2);
  });
});

describe("formatCredits", () => {
  it("uses the singular for exactly one credit", () => {
    expect(formatCredits(1)).toBe("1 credit");
    expect(formatCredits(0)).toBe("0 credits");
  });
});
