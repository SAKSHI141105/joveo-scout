// Shapes the backend sends. Kept in step with backend/src/scout/domain/brief.py.

export type Confidence = "High" | "Medium" | "Low";
export type OutlookLabel = "Favourable" | "Competitive" | "Hard to fill";

export interface Insight {
  id: string;
  dimension: "demand" | "compensation" | "skills";
  finding: string;
  confidence: Confidence;
  postings_count: number;
  evidence_ids: string[];
}

export interface KeyFigure {
  id: string;
  label: string;
  value: string;
  confidence: Confidence;
  evidence_ids: string[];
}

export interface SalaryBand {
  low: number;
  high: number;
  currency: string;
  period: string;
  basis: string;
}

export interface QAPair {
  question: string;
  answer: string;
}

export interface RunNotes {
  questions_and_answers: QAPair[];
  postings_fetched: number;
  postings_unique: number;
  postings_relevant: number;
  postings_analysed: number;
  searches: string[];
  broaden_attempts: string[];
  assumptions: string[];
  issues: string[];
}

export interface CountItem {
  name: string;
  count: number;
  share: number;
  evidence_ids: string[];
}

export interface SalaryChart {
  currency: string;
  period: string;
  minimum: number;
  p25: number;
  median: number;
  p75: number;
  maximum: number;
  n_disclosed: number;
  evidence_ids: string[];
}

export interface FreshnessChart {
  n_dated: number;
  share_7d: number;
  share_30d: number;
  stale_share: number;
  median_age_days: number | null;
}

export interface SeekerStats {
  n_postings: number;
  n_years_stated: number;
  experience: CountItem[];
  fresher_ids: string[];
  fresher_share: number;
  entry_ids: string[];
  entry_mismatch_ids: string[];
  stale_ids: string[];
  red_flags: CountItem[];
  red_flag_ids: string[];
}

export interface SeekerChart {
  stats: SeekerStats;
  pay_disclosed_share: number;
  n_pay_disclosed: number;
  n_pay_predicted: number;
  n_pay_missing: number;
}

export interface BriefCharts {
  skills: CountItem[];
  seniority: CountItem[];
  work_mode: CountItem[];
  employers: CountItem[];
  salary: SalaryChart | null;
  freshness: FreshnessChart | null;
  seeker?: SeekerChart | null;
}

export interface MarketBrief {
  role: string;
  location: string;
  generated_at: string;
  summary: string;
  insights: Insight[];
  recommendations: {
    job_title: string;
    salary_band: SalaryBand | null;
    salary_band_note: string | null;
    top_skills: string[];
  };
  hiring_outlook: {
    label: OutlookLabel;
    reason: string;
    confidence: Confidence;
  };
  run_notes: RunNotes;
  figures: KeyFigure[];
  charts?: BriefCharts;
  demo?: boolean;
}

export interface Posting {
  id: string;
  title: string;
  company: string | null;
  location: string;
  created_at: string | null;
  url: string;
  salary_min: number | null;
  salary_max: number | null;
  salary_is_predicted: boolean;
  currency: string;
}

export interface Question {
  id: string;
  text: string;
  options?: string[];
}

export interface ClarifyPayload {
  type: "clarify";
  round: number;
  questions: Question[];
}

export interface SearchPlan {
  title_variants: string[];
  location: string;
  country_code: string;
  max_days_old: number;
  target_postings: number;
}

export interface PlanPayload {
  type: "plan";
  attempt: number;
  plan: SearchPlan;
  problem: string | null;
}

export type InterruptPayload = ClarifyPayload | PlanPayload;

export type ScoutEvent =
  | { event: "run_started"; data: { thread_id: string } }
  | { event: "node_finished"; data: { node: string; summary: string } }
  | { event: "tool_call"; data: { name: string; args: Record<string, unknown> } }
  | { event: "progress"; data: unknown }
  | { event: "interrupt"; data: { id: string; value: InterruptPayload } }
  | {
      event: "done";
      data: { status: "done" | "stopped"; brief: MarketBrief | null; markdown: string | null };
    }
  | { event: "error"; data: { message: string } }
  | { event: "heartbeat"; data: Record<string, never> };
