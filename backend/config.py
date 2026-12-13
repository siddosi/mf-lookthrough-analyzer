"""Universe configuration for the 10-fund look-through analyzer and benchmarks."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = BASE_DIR / "data" / "raw"
DATA_PROCESSED_DIR = BASE_DIR / "data" / "processed"


@dataclass(frozen=True)
class FundConfig:
    fund_id: str
    scheme_code: str
    isin: str
    scheme_name: str
    amc: str
    category: str
    expense_ratio: float
    default_weight_pct: float
    raw_file: str
    sheet_name: str
    source_url: str
    benchmark_name: str


FUND_UNIVERSE: list[FundConfig] = [
    FundConfig(
        fund_id="ppfas_flexi",
        scheme_code="122639",
        isin="INF879O01027",
        scheme_name="Parag Parikh Flexi Cap Fund",
        amc="PPFAS",
        category="Flexi Cap",
        expense_ratio=0.68,
        default_weight_pct=15.0,
        raw_file="ppfas.xls",
        sheet_name="PPFCF",
        source_url="https://amc.ppfas.com/downloads/portfolio-disclosure/2026/PPFAS_Monthly_Portfolio_Report_November_30_2026.xls?09122026",
        benchmark_name="Nifty 500 TRI",
    ),
    FundConfig(
        fund_id="sbi_large",
        scheme_code="119598",
        isin="INF200K01QX4",
        scheme_name="SBI Large Cap Fund",
        amc="SBI",
        category="Large Cap",
        expense_ratio=0.65,
        default_weight_pct=10.0,
        raw_file="sbi.xlsx",
        sheet_name="SBLUECHIP",
        source_url="https://www.sbimf.com/docs/default-source/scheme-portfolios/all-schemes-monthly-portfolio---as-on-30th-november-2026178a56e5-b4b8-4f5f-9e4d-94d0d77aaa7c.xlsx?sfvrsn=1891a80e_2",
        benchmark_name="BSE 100 TRI",
    ),
    FundConfig(
        fund_id="axis_large",
        scheme_code="120465",
        isin="INF846K01DP8",
        scheme_name="Axis Large Cap Fund",
        amc="Axis",
        category="Large Cap",
        expense_ratio=0.88,
        default_weight_pct=10.0,
        raw_file="axis.xlsx",
        sheet_name="AXISEQF",
        source_url="https://www.axismf.com/1/5/464/560/3622/4687/Monthly_Portfolio_30_11_2026_c71955371c.xlsx",
        benchmark_name="BSE 100 TRI",
    ),
    FundConfig(
        fund_id="icici_value",
        scheme_code="120323",
        isin="INF109K012K1",
        scheme_name="ICICI Prudential Value Fund",
        amc="ICICI Prudential",
        category="Value",
        expense_ratio=0.79,
        default_weight_pct=10.0,
        raw_file="icici_value.xlsx",
        sheet_name="DISCO",
        source_url="https://www.icicipruamc.com/blob/downloads/Files/Monthly%20Portfolio%20Disclosures/2026/Nov/Monthly-Portfolio-Disclosure-November-2026.zip",
        benchmark_name="Nifty 500 TRI",
    ),
    FundConfig(
        fund_id="mirae_large_mid",
        scheme_code="118834",
        isin="INF769K01BI1",
        scheme_name="Mirae Asset Large & Midcap Fund",
        amc="Mirae Asset",
        category="Large & Mid Cap",
        expense_ratio=0.83,
        default_weight_pct=10.0,
        raw_file="mirae_lm.xlsx",
        sheet_name="MAEBF",
        source_url="https://www.miraeassetmf.co.in/docs/default-source/portfolios/maebf_nov2026.xlsx",
        benchmark_name="Nifty LargeMidcap 250 TRI",
    ),
    FundConfig(
        fund_id="hdfc_mid",
        scheme_code="118989",
        isin="INF179K01XQ0",
        scheme_name="HDFC Mid Cap Fund",
        amc="HDFC",
        category="Mid Cap",
        expense_ratio=0.73,
        default_weight_pct=10.0,
        raw_file="hdfc_mid.xlsx",
        sheet_name="MIDCAP",
        source_url="https://files.hdfcfund.com/s3fs-public/2026-12/Monthly%20HDFC%20Mid%20Cap%20Fund%20-%2030%20November%202026.xlsx?VersionId=2JU5JAode9EkbVyx3ZNkl6gBWCPdFTOc",
        benchmark_name="Nifty Midcap 150 TRI",
    ),
    FundConfig(
        fund_id="kotak_mid",
        scheme_code="119775",
        isin="INF174K01LT0",
        scheme_name="Kotak Mid Cap Fund",
        amc="Kotak",
        category="Mid Cap",
        expense_ratio=0.54,
        default_weight_pct=10.0,
        raw_file="kotak.xlsx",
        sheet_name="EME",
        source_url="https://vatseelabs-s3.kotakmf.com/FAD/Portfolios/Consolidated-SEBI-Portfolio-as-on-November-30,-2026/ConsolidatedSEBIPortfolioNovember2026.xlsx",
        benchmark_name="Nifty Midcap 150 TRI",
    ),
    FundConfig(
        fund_id="motilal_mid",
        scheme_code="127042",
        isin="INF247L01445",
        scheme_name="Motilal Oswal Midcap Fund",
        amc="Motilal Oswal",
        category="Mid Cap",
        expense_ratio=0.89,
        default_weight_pct=10.0,
        raw_file="motilal.xlsx",
        sheet_name="YO07",
        source_url="https://www.motilaloswalmf.com/content/dam/motilal-mf/downloads/mf/month-end-portfolio/2026/dec/Scheme%20Portfolio%20Details%20November%202026.xlsx",
        benchmark_name="Nifty Midcap 150 TRI",
    ),
    FundConfig(
        fund_id="nippon_small",
        scheme_code="118778",
        isin="INF204K01K15",
        scheme_name="Nippon India Small Cap Fund",
        amc="Nippon India",
        category="Small Cap",
        expense_ratio=0.68,
        default_weight_pct=10.0,
        raw_file="nippon.xls",
        sheet_name="SC",
        source_url="https://mf.nipponindiaim.com/InvestorServices/FactsheetsDocuments/NIMF-MONTHLY-PORTFOLIO-30-Nov-26.xls",
        benchmark_name="Nifty Smallcap 250 TRI",
    ),
    FundConfig(
        fund_id="quant_small",
        scheme_code="120828",
        isin="INF966L01689",
        scheme_name="Quant Small Cap Fund",
        amc="Quant",
        category="Small Cap",
        expense_ratio=0.94,
        default_weight_pct=5.0,
        raw_file="quant.xlsx",
        sheet_name="qSCF",
        source_url="https://quantmutual.com/Admin/disclouser/Monthly_Portfolio_Nov_30112026.xlsx",
        benchmark_name="Nifty Smallcap 250 TRI",
    ),
]

BENCHMARKS: dict[str, dict] = {
    "nifty500": {
        "benchmark_id": "nifty500",
        "scheme_code": "147625",
        "name": "Nifty 500 TRI (Motilal Oswal Nifty 500 Index Direct)",
        "short_name": "Nifty 500 TRI",
    },
    "nifty50": {
        "benchmark_id": "nifty50",
        "scheme_code": "120716",
        "name": "Nifty 50 TRI (UTI Nifty 50 Index Direct)",
        "short_name": "Nifty 50 TRI",
    },
}

AS_OF_PORTFOLIO_DATE = "2026-11-30"
DEFAULT_RISK_FREE_RATE = 0.065
