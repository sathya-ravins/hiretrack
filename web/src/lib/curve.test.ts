import { describe, expect, it } from "vitest";

import { bandPath, stepPath } from "./curve";

const identity = (v: number) => v;

describe("stepPath", () => {
  it("steps across then down at each reply day", () => {
    const points = [
      { day: 0, still_waiting: 1, low: 1, high: 1 },
      { day: 2, still_waiting: 0.5, low: 0.3, high: 0.7 },
    ];
    expect(stepPath(points, (p) => p.still_waiting, identity, identity, 5)).toBe("M0,1 H2 V0.5 H5");
  });

  it("is empty without points", () => {
    expect(stepPath([], (p) => p.day, identity, identity, 0)).toBe("");
  });
});

describe("bandPath", () => {
  it("goes out along the upper bound and back along the lower", () => {
    const points = [
      { day: 0, still_waiting: 1, low: 1, high: 1 },
      { day: 2, still_waiting: 0.5, low: 0.3, high: 0.7 },
    ];
    expect(bandPath(points, identity, identity, 5)).toBe("M0,1 H2 V0.7 H5 L5,0.3 H2 V1 H0 Z");
  });
});
