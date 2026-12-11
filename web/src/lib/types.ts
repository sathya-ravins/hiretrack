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
  job_post: StoredJobPost | null;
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

export type CurvePoint = { day: number; still_waiting: number; low: number; high: number };
export type GhostingCurve = {
  group: string;
  applications: number;
  replies: number;
  median_days: number | null;
  points: CurvePoint[] | null;
  forecast: { waited_days: number; horizon_days: number; reply_chance: number | null } | null;
  reason: string | null;
};
export type GhostingReport = {
  stage: Stage;
  min_applications: number;
  min_replies: number;
  horizon_days: number;
  curves: GhostingCurve[];
};

export type ParsedJobPost = {
  role_title: string | null;
  location: string | null;
  remote: "remote" | "hybrid" | "onsite" | "unknown";
  salary_min_gbp: number | null;
  salary_max_gbp: number | null;
  skills: string[];
};
export type StoredJobPost = {
  text: string;
  parser: string;
  fallback_reason: string | null;
  parsed: ParsedJobPost;
};
export type SimilarApplication = {
  id: string;
  company: string;
  role_title: string;
  cv_label: string | null;
  similarity: number;
};
