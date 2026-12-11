// Shapes returned by the FastAPI service (see /openapi.json).

export type Stage = "applied" | "screening" | "interview" | "offer" | "rejected" | "withdrawn";
export type CompanySize = "startup" | "small" | "medium" | "large";

export type Company = { id: string; name: string; size: CompanySize };

export type ApplicationSummary = {
  id: string;
  company: Company;
  cv_version_id: string | null;
  role_title: string;
  applied_on: string;
  source: string | null;
  stage: Stage;
  stage_on: string;
};

export type StageEvent = { id: string; stage: Stage; occurred_on: string; note: string | null };

export type ApplicationDetail = ApplicationSummary & {
  events: StageEvent[];
  job_post: Record<string, unknown> | null;
};

export type CvVersionSummary = { id: string; label: string; created_at: string };
export type CvVersion = CvVersionSummary & { body: string };

export type DiffSegment = { op: "equal" | "insert" | "delete"; text: string };
export type CvComparison = {
  base: CvVersionSummary;
  head: CvVersionSummary;
  segments: DiffSegment[];
  words_added: number;
  words_removed: number;
};

export type ReplyRate = {
  cv_version: CvVersionSummary;
  sent: number;
  settled: number;
  replied: number;
  rate: number | null;
  low: number | null;
  high: number | null;
};
export type ReplyRates = { window_days: number; min_settled: number; versions: ReplyRate[] };
