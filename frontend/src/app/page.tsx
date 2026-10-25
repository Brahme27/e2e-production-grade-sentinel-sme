"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BandBadge, Card, ErrorBox, Loading, Note, PageHeader, Stat, Table } from "@/components/ui";
import { apiFetch, money, pct, useApi } from "@/lib/api";
import type { MemoResponse, Score, SearchHit } from "@/lib/types";

const FIGURES: [string, string, string | null][] = [
  ["Net assets", "net_assets", "net_assets_prior"],
  ["Cash", "cash", "cash_prior"],
  ["Creditors due within a year", "creditors_within_1y", null],
  ["Current assets", "current_assets", null],
  ["Turnover", "turnover", null],
];

function Search({ onPick }: { onPick: (n: string) => void }) {
  const [q, setQ] = useState("");
  const [term, setTerm] = useState("");
  useEffect(() => {
    const t = setTimeout(() => setTerm(q.trim()), 300);
    return () => clearTimeout(t);
  }, [q]);
  const { data, loading } = useApi<SearchHit[]>(term.length >= 2 ? `/v1/companies/search?q=${encodeURIComponent(term)}` : null);
  return (
    <Card title="Find a company">
      <input
        data-testid="search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder="Company name or number, e.g. 01234567"
        className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand focus:outline-none"
      />
      {loading && <Loading label="Searching the register…" />}
      {data && data.length > 0 && (
        <ul className="mt-3 divide-y divide-slate-100">
          {data.map((hit) => (
            <li key={hit.company_number}>
              <button
                data-testid="result"
                onClick={() => onPick(hit.company_number)}
                className="flex w-full items-center justify-between px-2 py-2 text-left text-sm hover:bg-slate-50"
              >
                <span className="font-medium text-slate-900">{hit.company_name}</span>
                <span className="text-xs text-slate-500">
                  {hit.company_number} · {hit.status}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {data && data.length === 0 && term.length >= 2 && <p className="mt-3 text-sm text-slate-500">No match on the register.</p>}
    </Card>
  );
}

function RiskCurve({ score }: { score: Score }) {
  const points = [{ month: 0, risk: 0 }, ...["6m", "12m", "18m", "24m"].map((k) => ({ month: parseInt(k), risk: score.cumulative_incidence[k] ?? null }))];
  return (
    <ResponsiveContainer width="100%" height={220}>
      <LineChart data={points} margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
        <XAxis dataKey="month" tickFormatter={(m) => `${m}m`} fontSize={12} />
        <YAxis tickFormatter={(v) => `${Number((v * 100).toFixed(1))}%`} fontSize={12} width={45} />
        <Tooltip formatter={(v) => pct(Number(v), 1)} labelFormatter={(m) => `within ${m} months`} />
        <Line type="monotone" dataKey="risk" name="Insolvency" stroke="#be123c" strokeWidth={2} dot />
      </LineChart>
    </ResponsiveContainer>
  );
}

function MemoPanel({ number }: { number: string }) {
  const [memo, setMemo] = useState<MemoResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const generate = async () => {
    setBusy(true);
    setError(null);
    try {
      setMemo(await apiFetch<MemoResponse>(`/v1/companies/${number}/memo`, { method: "POST" }));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  const flagged = new Set(memo?.verification?.flagged_sentences ?? []);
  return (
    <Card title="Credit memo">
      {!memo && (
        <button data-testid="memo-generate" onClick={generate} disabled={busy} className="rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
          {busy ? "Writing and checking every figure…" : "Generate memo"}
        </button>
      )}
      {error && <ErrorBox message={error} />}
      {memo && (
        <div className="space-y-3 text-sm">
          <p data-testid="memo-status" className={`rounded-lg p-2 text-xs font-semibold ${memo.status === "verified" ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800"}`}>
            {memo.status === "verified" && `All ${memo.verification?.numbers ?? 0} figures traced to the model's evidence.`}
            {memo.status === "flagged" && `Some figures could not be verified (${memo.verification?.unverified.join(", ")}). Flagged sentences are highlighted.`}
            {memo.status === "unavailable" && `The memo writer is unavailable: ${memo.error}`}
          </p>
          {memo.memo && (
            <>
              <p className={flagged.has(memo.memo.summary) ? "rounded bg-amber-100 p-1" : ""}>{memo.memo.summary}</p>
              <div className="grid gap-3 md:grid-cols-2">
                <div>
                  <h3 className="mb-1 font-semibold text-slate-700">Key risks</h3>
                  <ul className="list-disc space-y-1 pl-5">{memo.memo.key_risks.map((r) => <li key={r}>{r}</li>)}</ul>
                </div>
                <div>
                  <h3 className="mb-1 font-semibold text-slate-700">Mitigants</h3>
                  <ul className="list-disc space-y-1 pl-5">{memo.memo.mitigants.map((r) => <li key={r}>{r}</li>)}</ul>
                </div>
              </div>
              <p className="text-slate-700">
                Suggested action: <strong>{memo.memo.recommended_action.replaceAll("_", " ")}</strong> · review by {memo.memo.review_date}
              </p>
            </>
          )}
          <Note>The memo summarises model evidence for a human underwriter; it is not a decision.</Note>
        </div>
      )}
    </Card>
  );
}

function CompanyView({ number }: { number: string }) {
  const { data, error, loading } = useApi<Score>(`/v1/companies/${number}/score`);
  if (loading) return <Loading label="Scoring (fetching the latest accounts from Companies House)…" />;
  if (error) return <ErrorBox message={error} />;
  if (!data) return null;
  return (
    <div className="space-y-4" data-testid="company">
      <Card>
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-xl font-semibold text-slate-900">{data.company_name}</h2>
            <p className="text-sm text-slate-500">
              {data.company_number} · {data.status} · SIC section {data.sector ?? "?"} · {data.age_years ?? "?"} years old
            </p>
          </div>
          <div className="flex items-center gap-4">
            <BandBadge band={data.band} large />
            <Stat label="12-month insolvency probability" value={<span data-testid="pd">{pct(data.pd_12m, 1)}</span>} hint={`as of ${data.as_of}`} />
          </div>
        </div>
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Insolvency risk over time">
          <RiskCurve score={data} />
          <p className="text-xs text-slate-500">Cumulative probability of formal insolvency, allowing for the chance that the company closes down solvently first.</p>
        </Card>
        <Card title="Why">
          <h3 className="mb-1 text-sm font-semibold text-rose-700">Raising the risk</h3>
          <ul className="mb-3 list-disc space-y-1 pl-5 text-sm">{data.drivers.length ? data.drivers.map((d) => <li key={d.feature}>{d.text}</li>) : <li>Nothing notable</li>}</ul>
          <h3 className="mb-1 text-sm font-semibold text-emerald-700">Lowering it</h3>
          <ul className="list-disc space-y-1 pl-5 text-sm">{data.mitigants.length ? data.mitigants.map((d) => <li key={d.feature}>{d.text}</li>) : <li>Nothing notable</li>}</ul>
        </Card>
        <Card title={`Key figures${data.accounts_made_up ? ` (balance sheet ${data.accounts_made_up})` : ""}`}>
          {data.has_financials ? (
            <Table headers={["", "Latest", "Year before"]} rows={FIGURES.map(([label, now, before]) => [label, money(data.figures[now]), before ? money(data.figures[before]) : "—"])} />
          ) : (
            <p className="text-sm text-slate-500">No machine-readable balance sheet on file (paper filing or none yet). The score relies on filing behaviour and register data.</p>
          )}
        </Card>
        <Card title="Filing record">
          <Table
            headers={["Year end", "Filed (month end)", ""]}
            rows={data.filing_timeline.map((f) => [f.made_up, f.filed, f.late ? <span key="l" className="text-xs font-semibold text-rose-700">late</span> : <span key="o" className="text-xs text-emerald-700">on time</span>])}
          />
          {data.petitions_12m > 0 && <p className="mt-2 text-sm font-semibold text-rose-700">{data.petitions_12m} winding-up petition(s) in the last 12 months</p>}
        </Card>
      </div>
      <MemoPanel number={data.company_number} />
    </div>
  );
}

function CompaniesPage() {
  const router = useRouter();
  const params = useSearchParams();
  const number = params.get("n");
  return (
    <div className="space-y-4">
      <PageHeader title="Company risk" subtitle="Search any UK private company. Scores use only public Companies House and Gazette data, as of the latest register snapshot." />
      <Search onPick={(n) => router.push(`/?n=${n}`)} />
      {number && <CompanyView key={number} number={number} />}
    </div>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<Loading />}>
      <CompaniesPage />
    </Suspense>
  );
}
