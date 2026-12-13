"""ISIN market-cap classification and canonical sector normalization."""

from __future__ import annotations

import re

ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")


def canonicalize_sector(raw_industry: str, asset_class: str = "Equity") -> str:
    """Map heterogeneous AMC, NSE, and NASDAQ industry strings into canonical sectors."""
    if asset_class in ("Debt & Cash", "REIT/InvIT"):
        return "Cash, Debt & REITs"

    s = (raw_industry or "").strip().lower()
    if not s or s in ("n.a.", "na", "-", "nil"):
        return "Diversified / Other"

    if any(k in s for k in ("bank", "finance", "fintech", "financial", "insurance", "capital market", "broking")):
        return "Financial Services"
    if any(
        k in s
        for k in (
            "information technology",
            "software",
            "it -",
            "it services",
            "computer",
            "programming",
            "data processing",
            "hardware",
        )
    ):
        return "IT & Technology"
    if any(k in s for k in ("pharma", "healthcare", "hospital", "biotech", "diagnostic", "medical")):
        return "Healthcare & Pharma"
    if any(
        k in s
        for k in (
            "fast moving consumer",
            "fmcg",
            "food",
            "beverage",
            "tobacco",
            "personal products",
            "household products",
            "agricultural",
            "consumer non durable",
        )
    ):
        return "FMCG & Staples"
    if any(k in s for k in ("auto", "tyre", "tractor")):
        return "Auto & Mobility"
    if any(
        k in s
        for k in (
            "retail",
            "consumer durable",
            "consumer services",
            "leisure",
            "textile",
            "footwear",
            "hotel",
            "e-commerce",
            "catalog/specialty",
        )
    ):
        return "Consumer & Retail"
    if any(k in s for k in ("telecom", "media", "entertainment", "movies", "broadcasting")):
        return "Telecom & Media"
    if any(k in s for k in ("power", "oil", "gas", "petroleum", "consumable fuel", "energy", "coal", "utilities")):
        return "Energy & Utilities"
    if any(
        k in s
        for k in (
            "capital good",
            "industrial",
            "electrical",
            "aerospace",
            "defense",
            "defence",
            "engineering",
            "construction",
            "infrastructure",
        )
    ):
        return "Industrials & Defense"
    if any(
        k in s
        for k in (
            "chemical",
            "petrochemical",
            "metal",
            "steel",
            "aluminium",
            "cement",
            "mining",
            "paper",
            "fertilizer",
            "forest material",
        )
    ):
        return "Materials & Chemicals"
    if any(k in s for k in ("realty", "real estate")):
        return "Real Estate"
    if any(k in s for k in ("transport", "logistics", "aviation", "shipping", "port")):
        return "Logistics & Transport"
    if "diversified" in s:
        return "Diversified / Other"
    if "services" in s:
        return "Commercial Services"
    return "Diversified / Other"


def classify_market_cap(
    isin: str,
    asset_class: str,
    isin_master: dict[str, dict],
) -> str:
    """Resolve SEBI market-cap bucket from ISIN using NSE/AMFI master."""
    if asset_class == "International Equity":
        return "International"
    if asset_class in ("Debt & Cash", "REIT/InvIT"):
        return "Debt & Cash"

    clean_isin = (isin or "").strip().upper()
    if clean_isin and not clean_isin.startswith("IN"):
        return "International"
    if clean_isin in isin_master:
        return isin_master[clean_isin]["market_cap"]
    if clean_isin.startswith("INE"):
        return "Small Cap"
    return "Small Cap"


def normalize_nifty500_sector_benchmark(raw_sector_weights: dict[str, float]) -> dict[str, float]:
    """Aggregate Nifty 500 constituent industries into canonical sectors."""
    out: dict[str, float] = {}
    for raw_sec, pct in raw_sector_weights.items():
        canon = canonicalize_sector(raw_sec, "Equity")
        out[canon] = round(out.get(canon, 0.0) + pct, 2)
    return out
