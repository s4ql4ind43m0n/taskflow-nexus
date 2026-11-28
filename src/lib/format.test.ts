import { describe, expect, it } from "vitest";

import { days, dueLabel, percent, weekLabel } from "./format";

describe("format helpers", () => {
  it("formats rates as percentages with one decimal", () => {
    expect(percent(0.8401)).toBe("84%");
    expect(percent(0.5556)).toBe("55.6%");
    expect(percent(0)).toBe("0%");
  });

  it("formats cycle times and handles missing values", () => {
    expect(days(6.25)).toBe("6.3 d");
    expect(days(null)).toBe("n/a");
  });

  it("labels ISO weeks in UTC", () => {
    expect(weekLabel("2026-11-23")).toBe("23 Nov");
  });

  it("describes due dates", () => {
    expect(dueLabel(null, 4)).toBe("4 days overdue");
    expect(dueLabel(null, 1)).toBe("1 day overdue");
    expect(dueLabel(0, null)).toBe("Due today");
    expect(dueLabel(3, null)).toBe("Due in 3 days");
    expect(dueLabel(null, null)).toBe("No due date");
  });
});
