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
