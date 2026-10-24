export type Band = "low" | "watch" | "high" | "critical";

export interface Reason {
  feature: string;
  text: string;
  contribution: number;
}

export interface Score {
  company_number: string;
  company_name: string;
  status: string;
  as_of: string;
  pd_12m: number;
  band: Band;
  cumulative_incidence: Record<string, number>;
  drivers: Reason[];
  mitigants: Reason[];
  sector: string | null;
  age_years: number | null;
  accounts_category: string | null;
  has_financials: boolean;
  accounts_made_up: string | null;
  figures: Record<string, number | null>;
  filing_timeline: { made_up: string; filed: string; late: boolean }[];
  petitions_12m: number;
  model: string;
}

export interface SearchHit {
  company_number: string;
  company_name: string;
  status: string;
  postcode: string | null;
}

export interface Memo {
  summary: string;
  key_risks: string[];
  mitigants: string[];
  recommended_action: string;
  review_date: string;
  figures_cited: string[];
}

export interface MemoResponse {
  status: "verified" | "flagged" | "unavailable";
  attempts: number;
  memo: Memo | null;
  verification: { numbers: number; verified: number; unverified: string[]; flagged_sentences: string[] } | null;
  error: string;
}

export interface PortfolioView {
  id: string;
  name: string;
  companies: number;
  lgd: number;
  expected_loss_12m: number | null;
  latest_run: { id: string; status: string; scored: number; failed: number; started_at: string } | null;
  scores: {
    company_number: string;
    company_name: string | null;
    pd_12m: number | null;
    band: Band | null;
    exposure: number | null;
    expected_loss: number | null;
    error: string | null;
  }[];
}

export interface Migrations {
  runs_compared: number;
  changes: { company_number: string; company_name: string | null; from: Band; to: Band; jump: number; pd_from: number; pd_to: number }[];
  alerts: { company_number: string }[];
}

export interface ModelSummary {
  valid: Record<string, number>;
  test: Record<string, number>;
  seconds: number;
}

export interface ModelReport {
  champion: string;
  dataset: { rows: number; features: number; by_split: Record<string, { rows: number; events_12m: number; base_rate: number }> };
  models: Record<string, ModelSummary>;
  conformal: { failure_coverage: number; survivor_high_rate: number; by_sector: Record<string, { failure_coverage: number; survivor_high_rate: number }> };
  calibration_test: { bin: number; predicted: number; observed: number; weight: number }[];
  segments: Record<string, Record<string, { auc: number; events: number }>>;
  ablations?: Record<string, { auc: number; capture_top10: number }>;
  survival?: { horizons: Record<string, { auc_cox: number; auc_boosted: number; observed_incidence: number; predicted_cif: number; predicted_single_risk: number }> };
  drift?: { alerts: string[]; watch: string[]; psi: Record<string, { psi: number; status: string }> };
  backtest?: {
    validation_gini: number | null;
    landmarks: Record<string, { auc: number; gini: number; predicted_rate: number; observed_rate: number; calibration_ratio: number | null; failure_coverage: number; events: number }>;
    alerts: { gini: string[]; calibration: string[]; coverage: string[] };
  };
}
