"""iXBRL parsing: numbers, facts, dimensions, canonical fields — on real filings."""

from __future__ import annotations

import gzip
from datetime import date
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from sentinel.parse.ixbrl import canonical, parse_document, parse_number

FIXTURES = sorted((Path(__file__).parents[1] / "fixtures" / "ixbrl").glob("*.html.gz"))


def load(path: Path) -> tuple[date, dict[str, float | None]]:
    made_up = date.fromisoformat(path.name.split("_")[1][:10])
    return made_up, canonical(parse_document(gzip.decompress(path.read_bytes())), made_up)


# ---------------------------------------------------------------- numbers
@pytest.mark.parametrize(
    ("text", "fmt", "expected"),
    [
        ("1,234", "ixt:numcommadot", 1234.0),
        ("1,234.56", "ixt2:numdotdecimal", 1234.56),
        ("1.234,56", "ixt:numdotcomma", 1234.56),
        ("1.234,56", "ixt4:num-comma-decimal", 1234.56),
        ("-", None, 0.0),
        ("–", "ixt:zerodash", 0.0),
        ("nil", "ixt4:fixed-zero", 0.0),
        ("(2,500)", None, 2500.0),  # brackets are display only; sign comes from sign="-"
        ("n/a", None, None),
    ],
)
def test_parse_number_formats(text: str, fmt: str | None, expected: float | None) -> None:
    assert parse_number(text, fmt) == expected


@given(st.integers(min_value=0, max_value=10**12))
def test_uk_formatted_integers_round_trip(value: int) -> None:
    assert parse_number(f"{value:,}", "ixt:numcommadot") == float(value)


# ---------------------------------------------------------------- real filings
@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.name[:19])
def test_balance_sheet_identities_hold_on_real_filings(path: Path) -> None:
    """The parser must reproduce the arithmetic every balance sheet obeys, both years."""
    _, fields = load(path)
    checked = 0
    for sfx in ("", "_prior"):

        def get(name: str, sfx: str = sfx) -> float | None:
            return fields[name + sfx]

        nca, ca, cr = get("net_current_assets"), get("current_assets"), get("creditors_within_1y")
        if None not in (nca, ca, cr):
            assert nca == pytest.approx(ca - cr)  # type: ignore[operator]
            checked += 1
        talcl = get("total_assets_less_cl")
        if None not in (talcl, nca):
            assert talcl == pytest.approx((get("fixed_assets") or 0) + nca)  # type: ignore[operator]
            checked += 1
        if None not in (get("equity"), get("net_assets")):
            assert get("equity") == get("net_assets")
            checked += 1
    assert checked >= 1  # every fixture exercises at least one identity


def test_known_values_from_two_filings() -> None:
    by_name = {p.name[:8]: p for p in FIXTURES}
    _, small = load(by_name["10347801"])
    assert small["current_assets"] == 83514.0
    assert small["creditors_within_1y"] == 84897.0
    assert small["net_current_assets"] == -1383.0  # net current LIABILITIES: sign="-"
    assert small["cash_prior"] is None  # a first set of accounts has no comparative
    _, insolvent_looking = load(by_name["08231371"])
    assert insolvent_looking["net_assets"] == -21441.0
    assert insolvent_looking["creditors_after_1y"] == 24212.0


def test_old_uk_gaap_and_frs102_taxonomies_both_parse() -> None:
    old = next(p for p in FIXTURES if p.name.startswith("03382647"))  # uk-gaap-pt, ix 2008
    new = next(p for p in FIXTURES if p.name.startswith("03460009"))  # FRS 102, ix 2013
    assert load(old)[1]["equity"] == 100.0
    assert load(new)[1]["cash"] == 93960.0


# ---------------------------------------------------------------- synthetic documents
IXBRL = """<?xml version="1.0" encoding="UTF-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:ix="http://www.xbrl.org/2013/inlineXBRL"
  xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:xbrldi="http://xbrl.org/2006/xbrldi"
  xmlns:core="http://xbrl.frc.org.uk/fr/2021-01-01/core" xmlns:ixt="x">
<body><ix:header><ix:resources>
 <xbrli:context id="c"><xbrli:entity/><xbrli:period><xbrli:instant>2024-03-31</xbrli:instant></xbrli:period></xbrli:context>
 <xbrli:context id="p"><xbrli:entity/><xbrli:period><xbrli:instant>2023-03-31</xbrli:instant></xbrli:period></xbrli:context>
 <xbrli:context id="c1y"><xbrli:entity><xbrli:segment>
   <xbrldi:explicitMember dimension="core:MaturitiesOrExpirationPeriodsDimension">core:WithinOneYear</xbrldi:explicitMember>
 </xbrli:segment></xbrli:entity><xbrli:period><xbrli:instant>2024-03-31</xbrli:instant></xbrli:period></xbrli:context>
 <xbrli:context id="cy"><xbrli:entity/><xbrli:period><xbrli:startDate>2023-04-01</xbrli:startDate><xbrli:endDate>2024-03-31</xbrli:endDate></xbrli:period></xbrli:context>
</ix:resources></ix:header>
<p><ix:nonFraction name="core:Creditors" contextRef="c1y" unitRef="GBP" format="ixt:numcommadot">12,000</ix:nonFraction></p>
<p><ix:nonFraction name="core:Creditors" contextRef="c" unitRef="GBP">99</ix:nonFraction></p>
<p><ix:nonFraction name="core:Equity" contextRef="c" unitRef="GBP" scale="3" sign="-">4.5</ix:nonFraction></p>
<p><ix:nonFraction name="core:Equity" contextRef="p" unitRef="GBP">1,000</ix:nonFraction></p>
<p><ix:nonFraction name="core:TurnoverRevenue" contextRef="cy" unitRef="GBP">250,000</ix:nonFraction></p>
<p><ix:nonFraction name="core:CashBankOnHand" contextRef="c" unitRef="GBP" xsi:nil="true"
   xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"></ix:nonFraction></p>
<p><ix:nonFraction name="core:Debtors" contextRef="missing" unitRef="GBP">5</ix:nonFraction></p>
</body></html>"""


def test_dimensions_scale_sign_and_flows() -> None:
    fields = canonical(parse_document(IXBRL.encode()), date(2024, 3, 31))
    assert fields["creditors_within_1y"] == 12000.0  # Creditors + WithinOneYear dimension
    assert fields["creditors_after_1y"] is None  # the undimensioned 99 is not "after 1 year"
    assert fields["equity"] == -4500.0  # scale=3, sign="-"
    assert fields["equity_prior"] == 1000.0
    assert fields["turnover"] == 250000.0  # a duration fact, not an instant
    assert fields["cash"] is None  # xsi:nil
    assert fields["debtors"] is None  # unknown context ignored


PLAIN_XBRL = """<?xml version="1.0"?>
<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:pt="http://www.xbrl.org/uk/gaap/core/2009-09-01">
 <context id="cur"><entity/><period><instant>2016-12-31</instant></period></context>
 <pt:CashBankInHand contextRef="cur" unitRef="GBP" decimals="0">1500</pt:CashBankInHand>
 <pt:ShareholderFunds contextRef="cur" unitRef="GBP" decimals="0">-320</pt:ShareholderFunds>
 <pt:CreditorsDueWithinOneYear contextRef="cur" unitRef="GBP" decimals="0">900</pt:CreditorsDueWithinOneYear>
</xbrl>"""


def test_plain_xbrl_with_old_taxonomy_aliases() -> None:
    fields = canonical(parse_document(PLAIN_XBRL.encode()), date(2016, 12, 31))
    assert fields["cash"] == 1500.0
    assert fields["equity"] == -320.0
    assert fields["creditors_within_1y"] == 900.0


def test_garbage_is_not_a_crash() -> None:
    assert parse_document(b"not xml at all") == []
    assert canonical([], date(2024, 1, 1))["cash"] is None
