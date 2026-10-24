"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { BandBadge, Card, ErrorBox, Loading, Note, PageHeader, Stat, Table } from "@/components/ui";
import { apiFetch, money, pct, useApi } from "@/lib/api";
import { parseBook } from "@/lib/book";
import type { Migrations, PortfolioView } from "@/lib/types";

function CreatePortfolio() {
  const router = useRouter();
  const [name, setName] = useState("My watchlist");
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    const book = parseBook(text);
    if (!book.numbers.length) return setError("Paste at least one company number.");
    setBusy(true);
    setError(null);
    try {
      const created = await apiFetch<{ id: string }>("/v1/portfolios", {
        method: "POST",
        body: JSON.stringify({ name, company_numbers: book.numbers, exposures: book.exposures }),
      });
      router.push(`/portfolios?id=${created.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card title="New watchlist">
      <div className="space-y-3">
        <input data-testid="portfolio-name" value={name} onChange={(e) => setName(e.target.value)} className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm" />
        <textarea
          data-testid="portfolio-numbers"
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={6}
          placeholder={"One company per line, optional exposure in £:\n01234567, 40000\nSC123456, 15000"}
          className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-sm"
        />
        <div className="flex items-center gap-3">
          <label className="cursor-pointer text-sm text-brand underline">
            or upload a CSV
            <input type="file" accept=".csv,.txt" className="hidden" onChange={async (e) => setText((await e.target.files?.[0]?.text()) ?? "")} />
          </label>
          <button data-testid="portfolio-create" onClick={submit} disabled={busy} className="ml-auto rounded-lg bg-brand px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
            {busy ? "Creating…" : "Score watchlist"}
          </button>
        </div>
        {error && <ErrorBox message={error} />}
      </div>
    </Card>
  );
}

function PortfolioDetail({ id }: { id: string }) {
  const { data, error, reload } = useApi<PortfolioView>(`/v1/portfolios/${id}`);
  const moves = useApi<Migrations>(`/v1/portfolios/${id}/migrations`);
  const running = data?.latest_run?.status === "running";
  useEffect(() => {
    if (!running) return;
    const t = setInterval(reload, 2000);
    return () => clearInterval(t);
  }, [running, reload]);
  const rescore = async () => {
    await apiFetch(`/v1/portfolios/${id}/runs`, { method: "POST" });
    reload();
    moves.reload();
  };
  if (error) return <ErrorBox message={error} />;
  if (!data) return <Loading />;
  const high = data.scores.filter((s) => s.band === "high" || s.band === "critical").length;
  return (
    <div className="space-y-4">
      <Card>
        <div className="grid gap-3 md:grid-cols-4">
          <Stat label="Watchlist" value={data.name} hint={`${data.companies} companies`} />
          <Stat label="Run" value={<span data-testid="run-status">{data.latest_run?.status ?? "—"}</span>} hint={`${data.latest_run?.scored ?? 0} scored, ${data.latest_run?.failed ?? 0} failed`} />
          <Stat label="High or critical" value={high} />
          <Stat label="Expected loss, 12 months" value={money(data.expected_loss_12m)} hint="PD × exposure × 70% LGD" />
        </div>
        <button onClick={rescore} disabled={running} className="mt-3 rounded-lg border border-brand px-3 py-1.5 text-sm text-brand disabled:opacity-50">
          Rescore now
        </button>
      </Card>
      <Card title="Companies, riskiest first">
        <Table
          headers={["Company", "Number", "12m PD", "Band", "Exposure", "Expected loss"]}
          rows={data.scores.map((s) => {
            return [
              s.error ? <span key="e" className="text-slate-400">{s.error}</span> : <Link key="l" href={`/?n=${s.company_number}`} className="text-brand underline">{s.company_name ?? s.company_number}</Link>,
              s.company_number,
              pct(s.pd_12m, 2),
              <BandBadge key="b" band={s.band} />,
              money(s.exposure),
              money(s.expected_loss),
            ];
          })}
        />
      </Card>
      <Card title="Band migrations since the previous run">
        {moves.data && moves.data.runs_compared < 2 && <p className="text-sm text-slate-500">Rescore at least once to see migrations.</p>}
        {moves.data && moves.data.runs_compared === 2 && (
          <Table
            headers={["Company", "From", "To", "PD"]}
            rows={moves.data.changes.map((c) => [
              <span key="n" className={c.jump >= 2 ? "font-semibold text-rose-700" : ""}>{c.company_name ?? c.company_number}{c.jump >= 2 ? " ⚠" : ""}</span>,
              <BandBadge key="f" band={c.from} />,
              <BandBadge key="t" band={c.to} />,
              `${pct(c.pd_from, 2)} → ${pct(c.pd_to, 2)}`,
            ])}
          />
        )}
        <Note>Companies that jump two or more bands (⚠) trigger the weekly alert to the credit team.</Note>
      </Card>
    </div>
  );
}

function PortfolioList() {
  const { data } = useApi<{ id: string; name: string; created_at: string }[]>("/v1/portfolios");
  if (!data?.length) return null;
  return (
    <Card title="Your watchlists">
      <ul className="space-y-1 text-sm">
        {data.map((p) => (
          <li key={p.id}>
            <Link href={`/portfolios?id=${p.id}`} className="text-brand underline">{p.name}</Link>{" "}
            <span className="text-xs text-slate-500">{p.created_at.slice(0, 10)}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function PortfoliosPage() {
  const id = useSearchParams().get("id");
  return (
    <div className="space-y-4">
      <PageHeader title="Portfolios" subtitle="Score a book of customers, see who is riskiest and who moved since the last run." />
      {id ? <PortfolioDetail key={id} id={id} /> : (
        <div className="grid gap-4 lg:grid-cols-2">
          <CreatePortfolio />
          <PortfolioList />
        </div>
      )}
    </div>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<Loading />}>
      <PortfoliosPage />
    </Suspense>
  );
}
