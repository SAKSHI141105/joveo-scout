import { describe, expect, it } from "vitest";
import { postedAgo, safeUrl, salaryText } from "../lib/format";

describe("format", () => {
  const now = new Date("2026-12-13T12:00:00Z");

  it("says how old a posting is", () => {
    expect(postedAgo("2026-12-13T08:00:00Z", now)).toBe("posted today");
    expect(postedAgo("2026-12-12T08:00:00Z", now)).toBe("posted yesterday");
    expect(postedAgo("2026-12-01T08:00:00Z", now)).toBe("posted 12 days ago");
    expect(postedAgo(null, now)).toBe("date not given");
    expect(postedAgo("nonsense", now)).toBe("date not given");
  });

  it("formats a salary range", () => {
    expect(salaryText(null, null, "USD")).toBe("");
    expect(salaryText(80000, 100000, "USD")).toBe("$80,000 to $100,000");
    expect(salaryText(90000, 90000, "USD")).toBe("$90,000");
    expect(salaryText(1200000, null, "INR")).toBe("₹12,00,000");
  });

  it("only keeps web links", () => {
    expect(safeUrl("https://www.adzuna.in/details/1")).toBe("https://www.adzuna.in/details/1");
    expect(safeUrl("javascript:alert(1)")).toBeNull();
    expect(safeUrl("not a url")).toBeNull();
  });
});
