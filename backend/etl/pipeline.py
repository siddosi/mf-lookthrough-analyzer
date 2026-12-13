"""End-to-end ETL pipeline: builds market-cap master, parses all 10 AMC holdings, and caches NAV history."""

from __future__ import annotations

import json
from pathlib import Path

from backend.config import AS_OF_PORTFOLIO_DATE, DATA_PROCESSED_DIR, DATA_RAW_DIR, FUND_UNIVERSE
from backend.etl.ai_parser import parse_amc_sheet
from backend.etl.fetch_amfi_mcap import build_market_cap_master, load_market_cap_master
from backend.etl.fetch_navs import build_nav_cache
from backend.etl.normalize import normalize_nifty500_sector_benchmark


def run_holdings_etl(api_key: str | None = None, refresh_master: bool = False) -> dict:
    """Parse all 10 raw AMC Excel files into a validated holdings snapshot."""
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    mcap_master = build_market_cap_master() if refresh_master else load_market_cap_master()
    isin_master = mcap_master.get("isin_map", {})

    funds_out = []
    validation_report = []

    for fund in FUND_UNIVERSE:
        raw_path = DATA_RAW_DIR / fund.raw_file
        if not raw_path.exists():
            raise FileNotFoundError(f"Missing raw AMC file: {raw_path}")

        parsed = parse_amc_sheet(
            file_bytes=raw_path.read_bytes(),
            sheet_name=fund.sheet_name,
            isin_master=isin_master,
            api_key=api_key,
        )
        funds_out.append(
            {
                "fund_id": fund.fund_id,
                "scheme_code": fund.scheme_code,
                "isin": fund.isin,
                "scheme_name": fund.scheme_name,
                "amc": fund.amc,
                "category": fund.category,
                "expense_ratio": fund.expense_ratio,
                "default_weight_pct": fund.default_weight_pct,
                "benchmark_name": fund.benchmark_name,
                "source_url": fund.source_url,
                "as_of": AS_OF_PORTFOLIO_DATE,
                "mapping_source": parsed["mapping_source"],
                "checksum": parsed["checksum"],
                "holdings": parsed["holdings"],
            }
        )
        validation_report.append(
            {
                "fund_id": fund.fund_id,
                "scheme_name": fund.scheme_name,
                "holdings": parsed["holding_count"],
                **parsed["checksum"],
                "mapping_source": parsed["mapping_source"],
            }
        )

    bench_sectors = normalize_nifty500_sector_benchmark(
        mcap_master.get("nifty500_constituent_sector_weights_pct", {})
    )
    snapshot = {
        "as_of": AS_OF_PORTFOLIO_DATE,
        "fund_count": len(funds_out),
        "benchmark_sectors_pct": bench_sectors,
        "validation_report": validation_report,
        "funds": funds_out,
    }
    out_path = DATA_PROCESSED_DIR / "holdings_snapshot.json"
    out_path.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    return snapshot


def run_full_etl(api_key: str | None = None) -> dict:
    """Run market-cap master, holdings parsing, and NAV history caching."""
    mcap = build_market_cap_master()
    snapshot = run_holdings_etl(api_key=api_key, refresh_master=False)
    nav_df = build_nav_cache()
    return {
        "isin_master_count": mcap["isin_count"],
        "validation_report": snapshot["validation_report"],
        "nav_rows": int(len(nav_df)),
        "nav_date_range": [
            nav_df.index.min().strftime("%Y-%m-%d"),
            nav_df.index.max().strftime("%Y-%m-%d"),
        ],
    }


def load_holdings_snapshot() -> dict:
    path = DATA_PROCESSED_DIR / "holdings_snapshot.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return run_holdings_etl()


if __name__ == "__main__":
    summary = run_full_etl()
    print(json.dumps(summary, indent=2))
