"""Fetch NSE Nifty 100 / Midcap 150 / Smallcap 250 / Nifty 500 constituents for market-cap and sector mapping."""

from __future__ import annotations

import csv
import io
import json
from collections import Counter
from pathlib import Path

import httpx

from backend.config import DATA_PROCESSED_DIR

INDEX_CSV_URLS = {
    "Large Cap": "https://www.niftyindices.com/IndexConstituent/ind_nifty100list.csv",
    "Mid Cap": "https://www.niftyindices.com/IndexConstituent/ind_niftymidcap150list.csv",
    "Small Cap": "https://www.niftyindices.com/IndexConstituent/ind_niftysmallcap250list.csv",
    "Nifty 500": "https://www.niftyindices.com/IndexConstituent/ind_nifty500list.csv",
}


def build_market_cap_master(output_path: Path | None = None) -> dict:
    """Download index constituent CSVs and save canonical ISIN -> market-cap & industry map."""
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out = output_path or (DATA_PROCESSED_DIR / "market_cap_master.json")

    isin_map: dict[str, dict] = {}
    nifty500_industries: Counter[str] = Counter()
    headers = {"User-Agent": "Mozilla/5.0"}

    # Process from largest cap bucket down so priority is deterministic
    for bucket in ("Large Cap", "Mid Cap", "Small Cap", "Nifty 500"):
        url = INDEX_CSV_URLS[bucket]
        resp = httpx.get(url, headers=headers, follow_redirects=True, timeout=30)
        resp.raise_for_status()
        reader = csv.DictReader(io.StringIO(resp.text))
        for row in reader:
            isin = (row.get("ISIN Code") or "").strip().upper()
            industry = (row.get("Industry") or "").strip()
            company = (row.get("Company Name") or "").strip()
            symbol = (row.get("Symbol") or "").strip()
            if not isin:
                continue
            if bucket == "Nifty 500":
                if industry:
                    nifty500_industries[industry] += 1
                if isin not in isin_map:
                    isin_map[isin] = {
                        "company_name": company,
                        "symbol": symbol,
                        "industry": industry,
                        "market_cap": "Small Cap",
                    }
            elif isin not in isin_map:
                isin_map[isin] = {
                    "company_name": company,
                    "symbol": symbol,
                    "industry": industry,
                    "market_cap": bucket,
                }

    # Approximate Nifty 500 broad sector composition benchmark (free-float sector weights proxy from Nifty 500 constituents
    # or can be overridden by actual Nifty 500 index fund portfolio if ingested)
    total_n500 = sum(nifty500_industries.values()) or 1
    sector_benchmark = {
        sec: round(cnt / total_n500 * 100.0, 2)
        for sec, cnt in nifty500_industries.most_common()
    }

    payload = {
        "source": "NSE Indices Official Constituent CSVs (Nifty 100 / Midcap 150 / Smallcap 250 / Nifty 500)",
        "isin_count": len(isin_map),
        "isin_map": isin_map,
        "nifty500_constituent_sector_weights_pct": sector_benchmark,
    }
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def load_market_cap_master() -> dict:
    path = DATA_PROCESSED_DIR / "market_cap_master.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return build_market_cap_master(path)
