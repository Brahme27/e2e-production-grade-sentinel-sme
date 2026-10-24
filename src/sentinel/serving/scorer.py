"""Score one company live: the same feature functions as training, applied to its rows.

Steps: look up the company in the serving store → register, filing, Gazette and macro
features as of the store's date → fetch and parse its latest accounts (one range request,
cached) → model → calibrated 12-month PD → conformal band → insolvency incidence curve →
reason codes → a fact sheet the memo writer may quote.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from sentinel.explain.reasons import contributions, reasons
from sentinel.features.filing import filing_features, filings
from sentinel.features.financial import financial_features
from sentinel.features.gazette import gazette_features
from sentinel.features.pit import available_by
from sentinel.features.register import register_features
from sentinel.ingest.http import FetchError, PoliteClient
from sentinel.ingest.macro import macro_features
from sentinel.ingest.remote_zip import Member, read_member
from sentinel.ingest.sources import Sources
from sentinel.log import get_logger
from sentinel.models.survival import HORIZONS, survival_design
from sentinel.parse.ixbrl import FIELDS, canonical, parse_document
from sentinel.serving.store import ServingStore

log = get_logger(__name__)
HORIZON_LABELS = {182: "6m", 365: "12m", 548: "18m", 730: "24m"}


class UnknownCompanyError(LookupError):
    """The company number is not on the register snapshot being served."""


@dataclass
class Scorer:
    store: ServingStore
    bundle: dict[str, Any]
    sources: Sources
    client: PoliteClient
    cache_dir: Path

    # ------------------------------------------------------------------ financials
    def _latest_document(self, index: pl.DataFrame) -> dict[str, Any] | None:
        if index.is_empty():
            return None
        known = available_by(
            index.lazy().with_columns(pl.col("filed_month").dt.month_end().alias("available_from")),
            self.store.as_of,
        ).sort("made_up_date", "available_from")
        rows = known.collect()
        return rows.row(rows.height - 1, named=True) if rows.height else None

    def financials(self, index: pl.DataFrame) -> dict[str, Any]:
        """Parsed figures of the latest accounts known at the store date (cached on disk)."""
        doc = self._latest_document(index)
        empty: dict[str, Any] = {"member": None, "parse_ok": False, "accounts_made_up": None}
        if doc is None:
            return empty
        path = self.cache_dir / f"{doc['member']}.json"
        if path.exists():
            return dict(json.loads(path.read_text(encoding="utf-8")))
        member = Member(
            doc["member"], doc["offset"], doc["compressed_size"], doc["size"], doc["method"]
        )
        try:
            content = read_member(
                self.client, self.sources.accounts_url(doc["filed_month"]), member
            )
            parsed = canonical(parse_document(content), doc["made_up_date"])
        except (FetchError, ValueError, OSError) as exc:
            log.warning("live_document_failed", member=doc["member"], error=str(exc)[:200])
            return empty
        record = {
            "member": doc["member"],
            "parse_ok": True,
            "accounts_made_up": doc["made_up_date"].isoformat(),
        } | parsed
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(record), encoding="utf-8")
        tmp.replace(path)
        return record

    # ------------------------------------------------------------------ features
    def features(self, number: str) -> tuple[pl.DataFrame, dict[str, Any], pl.DataFrame]:
        as_of = self.store.as_of
        current, previous = self.store.register(number)
        if current.is_empty():
            raise UnknownCompanyError(number)
        register = register_features(
            current.lazy(), previous.lazy() if not previous.is_empty() else None, as_of
        )
        index = self.store.accounts_index(number)
        filing = filing_features(filings(index.lazy()), as_of)
        gazette = gazette_features(self.store.notices(number).lazy(), as_of)
        parsed = self.financials(index)
        figures = pl.DataFrame(
            [
                {f + sfx: parsed.get(f + sfx) for f in FIELDS for sfx in ("", "_prior")}
                | {"member": parsed["member"]}
            ],
            schema={f + sfx: pl.Float64 for f in FIELDS for sfx in ("", "_prior")}
            | {"member": pl.String},
        )
        financial = financial_features(figures.lazy()).with_columns(
            pl.lit(number).alias("company_number"),
            pl.lit(parsed["parse_ok"]).alias("has_financials"),
        )
        row = (
            register.join(filing, on="company_number", how="left")
            .join(gazette, on="company_number", how="left")
            .join(financial, on="company_number", how="left")
            .with_columns(
                pl.col("filings_total").is_not_null().alias("has_electronic_accounts"),
                pl.col("petitions_ever").fill_null(0),
                pl.col("petitions_12m").fill_null(0),
                pl.col("petitions_dismissed_12m").fill_null(0),
                *[
                    pl.lit(v).alias(k)
                    for k, v in macro_features(self.store.bank_rate(), as_of).items()
                ],
            )
            .collect()
        )
        meta = {
            "company_name": current["company_name"][0],
            "status": current["status"][0],
            "accounts_made_up": parsed.get("accounts_made_up"),
            "figures": {
                k: parsed.get(k)
                for k in (
                    "net_assets",
                    "net_assets_prior",
                    "cash",
                    "cash_prior",
                    "creditors_within_1y",
                    "current_assets",
                    "turnover",
                    "employees",
                )
            },
        }
        return row, meta, index

    # ------------------------------------------------------------------ score
    def score(self, number: str) -> dict[str, Any]:
        number = number.strip().upper()
        row, meta, index = self.features(number)
        bundle = self.bundle
        pre = bundle["preprocessor"]
        x = pre.transform(row)
        raw = bundle["model"].score(x)
        pd12 = float(bundle["calibrator"].predict(raw)[0])
        sector = np.asarray([row["sic_section"][0]], dtype=object)
        band = str(bundle["conformal"].band(np.asarray([pd12]), sector)[0])
        curve: dict[str, float] = {}
        if bundle.get("cox") is not None:
            design, _ = survival_design(x, bundle["cox_features"], bundle["cox_medians"])
            cif = bundle["cox"].cif(design)[0]
            curve = {
                HORIZON_LABELS[h]: round(float(v), 5) for h, v in zip(HORIZONS, cif, strict=True)
            }
        values = row.row(0, named=True)
        drivers, mitigants = reasons(contributions(bundle, x)[0], list(x.columns), values)
        filed = filings(index.lazy()).collect() if not index.is_empty() else pl.DataFrame()
        timeline = (
            [
                {
                    "made_up": r["made_up_date"].isoformat(),
                    "filed": r["available_from"].isoformat(),
                    "late": bool(r["late"]),
                }
                for r in filed.sort("made_up_date").tail(6).iter_rows(named=True)
            ]
            if filed.height
            else []
        )
        return {
            "company_number": number,
            "company_name": meta["company_name"],
            "status": meta["status"],
            "as_of": self.store.as_of.isoformat(),
            "pd_12m": round(pd12, 5),
            "band": band,
            "cumulative_incidence": curve,
            "drivers": [d.__dict__ for d in drivers],
            "mitigants": [m.__dict__ for m in mitigants],
            "sector": values.get("sic_section"),
            "age_years": round(float(values["age_years"]), 1)
            if values.get("age_years") is not None
            else None,
            "accounts_category": values.get("accounts_category"),
            "has_financials": bool(values.get("has_financials")),
            "accounts_made_up": meta["accounts_made_up"],
            "figures": meta["figures"],
            "filing_timeline": timeline,
            "petitions_12m": int(values.get("petitions_12m") or 0),
            "model": bundle["champion"],
        }


def fact_sheet(scored: dict[str, Any]) -> dict[str, Any]:
    """Only what the memo may quote (ADR: the LLM summarises evidence, it never decides)."""
    figures = {k: v for k, v in scored["figures"].items() if v is not None}
    return {
        "as_of": scored["as_of"],
        "company": {
            "number": scored["company_number"],
            "name": scored["company_name"],
            "sector": scored["sector"],
            "age_years": scored["age_years"],
            "accounts_category": scored["accounts_category"],
        },
        "risk": {
            "pd_12m": scored["pd_12m"],
            "band": scored["band"],
            "cif": scored["cumulative_incidence"],
        },
        "financials": {"balance_sheet_date": scored["accounts_made_up"], **figures},
        "petitions_12m": scored["petitions_12m"],
        "drivers": [d["text"] for d in scored["drivers"]],
        "mitigants": [m["text"] for m in scored["mitigants"]],
    }
