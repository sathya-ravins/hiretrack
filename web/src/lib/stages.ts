import type { ApplicationSummary, Stage } from "./types";

export const STAGE_LABELS: Record<Stage, string> = {
  applied: "Applied",
  screening: "Screening",
  interview: "Interview",
  offer: "Offer",
  rejected: "Rejected",
  withdrawn: "Withdrawn",
};

export type Column = { key: string; title: string; stages: Stage[] };

// Rejected and withdrawn share a column: both are closed, and the stamp on each
// card says which.
export const BOARD_COLUMNS: Column[] = [
  { key: "applied", title: "Applied", stages: ["applied"] },
  { key: "screening", title: "Screening", stages: ["screening"] },
  { key: "interview", title: "Interview", stages: ["interview"] },
  { key: "offer", title: "Offer", stages: ["offer"] },
  { key: "closed", title: "Closed", stages: ["rejected", "withdrawn"] },
];

const CLOSING: ReadonlySet<Stage> = new Set(["rejected", "withdrawn"]);

export function isClosed(stage: Stage): boolean {
  return CLOSING.has(stage);
}

/** Stages a user can record next; the API enforces the same rule. */
export function nextStages(current: Stage): Stage[] {
  if (isClosed(current)) return [];
  return (["screening", "interview", "offer", "rejected", "withdrawn"] as Stage[]).filter(
    (stage) => stage !== current,
  );
}

export function groupByColumn(
  applications: ApplicationSummary[],
): Map<string, ApplicationSummary[]> {
  const columns = new Map(BOARD_COLUMNS.map((column) => [column.key, [] as ApplicationSummary[]]));
  for (const application of applications) {
    const column = BOARD_COLUMNS.find((c) => c.stages.includes(application.stage));
    columns.get(column?.key ?? "applied")?.push(application);
  }
  return columns;
}

const DAY_MS = 24 * 60 * 60 * 1000;

/** Whole days between two ISO dates (YYYY-MM-DD), counted in UTC. */
export function daysBetween(fromIso: string, toIso: string): number {
  return Math.round((Date.parse(toIso) - Date.parse(fromIso)) / DAY_MS);
}

/** Days an open application has waited since its last stage change. */
export function daysWaiting(application: ApplicationSummary, todayIso: string): number | null {
  if (isClosed(application.stage) || application.stage === "offer") return null;
  return daysBetween(application.stage_on, todayIso);
}
