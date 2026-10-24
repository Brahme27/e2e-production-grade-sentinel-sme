"use client";

import { Bar, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, ErrorBox, Loading, Note, PageHeader, Stat, Table } from "@/components/ui";
import { num, pct, useApi } from "@/lib/api";
import type { ModelReport } from "@/lib/types";

const NAMES: Record<string, string> = {
  B0_rules: "B0 · rules (negative net worth or overdue)",
  B1_taffler_style: "B1 · Taffler/Altman-style ratios",
  M1_logistic: "M1 · logistic regression",
  M2_ebm: "M2 · EBM (glass box)",
  M3_lightgbm: "M3 · LightGBM",
};

export default function ModelPage() {
  const { data, error, loading } = useApi<ModelReport>("/v1/model/report");
  if (loading) return <Loading />;
  if (error) return <ErrorBox message={error} />;
  if (!data) return null;
  const champion = data.models[data.champion];
  const calibration = data.calibration_test.map((b) => ({ bin: b.bin + 1, predicted: b.predicted, observed: b.observed }));
  return (
    <div className="space-y-4">
      <PageHeader
        title="Model performance"
        subtitle={`Out-of-time test on landmarks the model never saw (2024–2025). ${data.dataset.rows.toLocaleString()} sampled company-dates, ${data.dataset.features} features.`}
      />
      <Card>
        <div className="grid gap-3 md:grid-cols-5">
          <Stat label="Champion (chosen on validation)" value={<span data-testid="champion">{NAMES[data.champion] ?? data.champion}</span>} />
          <Stat label="Test AUC, 12 months" value={num(champion.test.auc, 3)} />
          <Stat label="Failures in riskiest 10%" value={pct(champion.test.capture_top10, 0)} />
          <Stat label="Calibration error (ECE)" value={num(champion.test.ece, 4)} />
          <Stat label="Failures banded watch or worse" value={pct(data.conformal.failure_coverage, 1)} hint="target ≥ 90%" />
        </div>
      </Card>
      <Card title="From a junior analyst's rule to a tuned model">
        <Table
          headers={["Model", "Valid AUC", "Test AUC", "PR-AUC", "KS", "Top-10% capture", "ECE"]}
          rows={Object.entries(data.models).map(([name, m]) => [
            name === data.champion ? <strong key="n">{NAMES[name] ?? name} ★</strong> : NAMES[name] ?? name,
            num(m.valid.auc, 3),
            num(m.test.auc, 3),
            num(m.test.pr_auc, 3),
            num(m.test.ks, 3),
            pct(m.test.capture_top10, 1),
            num(m.test.ece, 4),
          ])}
        />
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Calibration on the test landmarks">
          <ResponsiveContainer width="100%" height={240}>
            <ComposedChart data={calibration}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="bin" fontSize={12} label={{ value: "risk decile", position: "insideBottom", offset: -2, fontSize: 11 }} />
              <YAxis tickFormatter={(v) => `${(v * 100).toFixed(1)}%`} fontSize={12} width={50} />
              <Tooltip formatter={(v) => pct(Number(v), 2)} />
              <Legend />
              <Bar dataKey="observed" name="observed" fill="#94a3b8" />
              <Line dataKey="predicted" name="predicted" stroke="#23395d" strokeWidth={2} />
            </ComposedChart>
          </ResponsiveContainer>
          <Note>Bars should meet the line: a predicted 2% should fail about 2% of the time.</Note>
        </Card>
        {data.ablations && (
          <Card title="What the evidence is worth (ablation)">
            <Table headers={["Feature groups", "Test AUC", "Top-10% capture"]} rows={Object.entries(data.ablations).map(([k, v]) => [k, num(v.auc, 3), pct(v.capture_top10, 1)])} />
          </Card>
        )}
        {data.survival && (
          <Card title="When, not just if (survival)">
            <Table
              headers={["Horizon", "AUC (Cox CIF)", "AUC (boosted)", "Observed", "Predicted (competing risks)", "Predicted (ignoring exits)"]}
              rows={Object.entries(data.survival.horizons).map(([h, v]) => [h, num(v.auc_cox, 3), num(v.auc_boosted, 3), pct(v.observed_incidence, 2), pct(v.predicted_cif, 2), pct(v.predicted_single_risk, 2)])}
            />
            <Note>Ignoring solvent closures overstates insolvency risk; the competing-risks curve tracks what actually happened.</Note>
          </Card>
        )}
        <Card title="By accounts type">
          <Table headers={["Accounts category", "Test AUC", "Failures"]} rows={Object.entries(data.segments.accounts_category ?? {}).map(([k, v]) => [k || "(blank)", num(v.auc, 3), v.events.toLocaleString()])} />
        </Card>
        {data.backtest && (
          <Card title="Backtest by landmark">
            <Table
              headers={["Landmark", "Gini", "Predicted rate", "Observed rate", "Failures flagged"]}
              rows={Object.entries(data.backtest.landmarks).map(([k, v]) => [k, num(v.gini, 3), pct(v.predicted_rate, 2), pct(v.observed_rate, 2), pct(v.failure_coverage, 0)])}
            />
            {data.backtest.alerts.gini.length > 0 && <ErrorBox message={`Gini fell more than 5 points below validation at ${data.backtest.alerts.gini.join(", ")}`} />}
            {data.backtest.alerts.calibration.length > 0 && <ErrorBox message={`Calibration drifted at ${data.backtest.alerts.calibration.join(", ")}: recalibrate`} />}
            {data.backtest.alerts.coverage.length > 0 && <ErrorBox message={`Fewer than 85% of failures were banded watch or worse at ${data.backtest.alerts.coverage.join(", ")}`} />}
          </Card>
        )}
        {data.drift && (
          <Card title="Drift since training (PSI)">
            <Table
              headers={["Feature", "PSI", "Status"]}
              rows={Object.entries(data.drift.psi).slice(0, 10).map(([k, v]) => [k, num(v.psi, 3), v.status])}
            />
          </Card>
        )}
      </div>
    </div>
  );
}
