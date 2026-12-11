import { describe, expect, it } from "vitest";

import { count, percent, salaryRange } from "./format";

describe("format", () => {
  it("rounds rates to whole percentages", () => {
    expect(percent(0.4)).toBe("40%");
    expect(percent(0.4449)).toBe("44%");
  });

  it("uses the singular only for one", () => {
    expect(count(1, "word")).toBe("1 word");
    expect(count(0, "word")).toBe("0 words");
    expect(count(2, "day")).toBe("2 days");
  });
});

describe("salaryRange", () => {
  it("formats pounds without pence", () => {
    expect(salaryRange(55000, 70000)).toBe("£55,000 to £70,000");
    expect(salaryRange(50000, 50000)).toBe("£50,000");
    expect(salaryRange(null, 60000)).toBe("£60,000");
    expect(salaryRange(null, null)).toBeNull();
  });
});
