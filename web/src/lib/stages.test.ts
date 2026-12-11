import { describe, expect, it } from "vitest";

import { daysBetween, daysWaiting, groupByColumn, nextStages } from "./stages";
import type { ApplicationSummary, Stage } from "./types";

function application(stage: Stage, stage_on = "2026-11-02"): ApplicationSummary {
  return {
    id: `${stage}-${stage_on}`,
    company: { id: "c1", name: "Monzo", size: "medium" },
    cv_version_id: null,
    role_title: "Data engineer",
    applied_on: "2026-11-02",
    source: null,
    stage,
    stage_on,
  };
}

describe("groupByColumn", () => {
  it("puts rejected and withdrawn in the closed column", () => {
    const columns = groupByColumn([
      application("rejected"),
      application("withdrawn"),
      application("interview"),
    ]);
    expect(columns.get("closed")?.map((a) => a.stage)).toEqual(["rejected", "withdrawn"]);
    expect(columns.get("interview")).toHaveLength(1);
    expect(columns.get("applied")).toEqual([]);
  });
});

describe("nextStages", () => {
  it("offers nothing once an application is closed", () => {
    expect(nextStages("rejected")).toEqual([]);
  });

  it("never offers applied or the current stage", () => {
    expect(nextStages("screening")).toEqual(["interview", "offer", "rejected", "withdrawn"]);
  });
});

describe("daysWaiting", () => {
  it("counts days since the last stage change", () => {
    expect(daysWaiting(application("screening", "2026-11-02"), "2026-11-16")).toBe(14);
  });

  it("is null for closed applications and offers", () => {
    expect(daysWaiting(application("rejected"), "2026-11-16")).toBeNull();
    expect(daysWaiting(application("offer"), "2026-11-16")).toBeNull();
  });

  it("is not thrown off by a clock change", () => {
    // UK clocks went back on 2026-10-25.
    expect(daysBetween("2026-10-20", "2026-10-30")).toBe(10);
  });
});
