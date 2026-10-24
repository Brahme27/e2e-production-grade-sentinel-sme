# Phase 12: The console ("what a credit analyst actually opens")

**Folder:** `frontend/` (Next.js 16, Tailwind, Recharts)

| Page | What it shows |
|---|---|
| **Companies** (`/`) | search the register; a company's band and 12-month PD, its insolvency-risk curve, reasons (raising / lowering risk), key figures this year vs last, filing record, and a one-click verified memo |
| **Portfolios** (`/portfolios`) | paste or upload a book (`number, exposure`), see it scored riskiest-first with expected loss, rescore, and see band migrations (⚠ = 2+ band jump) |
| **Model** (`/model`) | the model ladder, calibration chart, ablations, survival by horizon, performance by accounts type, backtest and drift |

## How it talks to the API
The browser only talks to the Next.js server. A small **proxy route** forwards allowed
paths (`/v1/companies`, `/v1/portfolios`, `/v1/model`) to the API and adds the secret API key
on the server side, so the key never reaches the browser. It refuses path tricks and
cross-site writes.

**Analogy:** a receptionist who passes your request to the back office and adds the staff
pass you are not allowed to carry.

## How to run
```bash
cd frontend && pnpm install && pnpm dev      # http://localhost:3000 (API on :8000)
```
