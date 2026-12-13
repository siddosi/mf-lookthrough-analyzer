"""Deterministic look-through exposure engine: stocks, sectors, market-cap, and concentration."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class HoldingRecord:
    isin: str
    name: str
    sector: str
    market_cap: str  # Large Cap | Mid Cap | Small Cap | International | Debt & Cash
    asset_class: str  # Equity | International Equity | Debt & Cash | REIT/InvIT
    pct_nav: float


@dataclass(frozen=True)
class FundSnapshot:
    fund_id: str
    scheme_name: str
    amc: str
    category: str
    expense_ratio: float
    as_of: str
    holdings: list[HoldingRecord]


def normalize_weights(fund_ids: list[str], raw_weights: dict[str, float] | None) -> dict[str, float]:
    """Normalize positive fund weights so active funds sum exactly to 1.0."""
    if not fund_ids:
        return {}
    if not raw_weights:
        w = 1.0 / len(fund_ids)
        return {fid: w for fid in fund_ids}

    cleaned = {fid: max(0.0, float(raw_weights.get(fid, 0.0))) for fid in fund_ids}
    total = sum(cleaned.values())
    if total <= 0:
        w = 1.0 / len(fund_ids)
        return {fid: w for fid in fund_ids}
    return {fid: val / total for fid, val in cleaned.items()}


def compute_lookthrough_analysis(
    funds: list[FundSnapshot],
    weights: dict[str, float] | None = None,
    benchmark_sector_weights: dict[str, float] | None = None,
) -> dict:
    """Compute combined stock-wise, sector, market-cap, and concentration exposure."""
    fund_map = {f.fund_id: f for f in funds}
    norm_w = normalize_weights(list(fund_map.keys()), weights)
    active_funds = [f for f in funds if norm_w.get(f.fund_id, 0.0) > 1e-9]

    stock_agg: dict[str, dict] = {}
    sector_totals: dict[str, float] = defaultdict(float)
    mcap_totals: dict[str, float] = defaultdict(float)
    asset_totals: dict[str, float] = defaultdict(float)
    weighted_ter = 0.0

    for fund in active_funds:
        fw = norm_w[fund.fund_id]
        weighted_ter += fw * fund.expense_ratio

        for h in fund.holdings:
            contrib = fw * h.pct_nav  # already in percentage points (0..100)
            asset_totals[h.asset_class] += contrib
            mcap_totals[h.market_cap] += contrib

            if h.asset_class in ("Equity", "International Equity"):
                sector_totals[h.sector] += contrib
                key = h.isin.strip().upper() if h.isin and h.isin.strip() not in ("", "-", "N/A") else f"NAME:{h.name.upper()}"
                if key not in stock_agg:
                    stock_agg[key] = {
                        "isin": h.isin,
                        "name": h.name,
                        "sector": h.sector,
                        "market_cap": h.market_cap,
                        "asset_class": h.asset_class,
                        "combined_weight_pct": 0.0,
                        "contributors": [],
                    }
                stock_agg[key]["combined_weight_pct"] += contrib
                stock_agg[key]["contributors"].append(
                    {
                        "fund_id": fund.fund_id,
                        "scheme_name": fund.scheme_name,
                        "fund_weight_pct": round(fw * 100.0, 2),
                        "stock_in_fund_pct": round(h.pct_nav, 2),
                        "contribution_pct": round(contrib, 3),
                    }
                )
            else:
                sector_totals["Cash, Debt & Other"] += contrib

    # Aggregate duplicate occurrences of the same stock within a single fund if any
    stocks_list = []
    for entry in stock_agg.values():
        by_fund: dict[str, dict] = {}
        for c in entry["contributors"]:
            fid = c["fund_id"]
            if fid not in by_fund:
                by_fund[fid] = dict(c)
            else:
                by_fund[fid]["stock_in_fund_pct"] = round(
                    by_fund[fid]["stock_in_fund_pct"] + c["stock_in_fund_pct"], 2
                )
                by_fund[fid]["contribution_pct"] = round(
                    by_fund[fid]["contribution_pct"] + c["contribution_pct"], 3
                )
        contributors = sorted(by_fund.values(), key=lambda x: x["contribution_pct"], reverse=True)
        stocks_list.append(
            {
                "isin": entry["isin"],
                "name": entry["name"],
                "sector": entry["sector"],
                "market_cap": entry["market_cap"],
                "asset_class": entry["asset_class"],
                "combined_weight_pct": round(entry["combined_weight_pct"], 3),
                "fund_count": len(contributors),
                "contributors": contributors,
            }
        )

    stocks_list.sort(key=lambda x: x["combined_weight_pct"], reverse=True)

    # Effective number of stocks (Herfindahl inverse on equity slice)
    equity_weights = np.array([s["combined_weight_pct"] for s in stocks_list], dtype=float)
    equity_sum = float(equity_weights.sum())
    if equity_sum > 0:
        rel = equity_weights / equity_sum
        effective_n = float(1.0 / np.sum(rel**2))
    else:
        effective_n = 0.0

    top5_pct = round(sum(s["combined_weight_pct"] for s in stocks_list[:5]), 2)
    top10_pct = round(sum(s["combined_weight_pct"] for s in stocks_list[:10]), 2)
    top20_pct = round(sum(s["combined_weight_pct"] for s in stocks_list[:20]), 2)

    stealth_heavyweights = [
        s for s in stocks_list if s["fund_count"] >= max(3, min(5, len(active_funds) // 2))
    ][:12]
    concentration_alerts = [s for s in stocks_list if s["combined_weight_pct"] >= 3.5]

    # Sector breakdown vs benchmark (default equal-ish or provided Nifty 500 sector benchmark)
    b_sec = benchmark_sector_weights or {}
    sector_rows = []
    all_sectors = set(sector_totals.keys()) | set(b_sec.keys())
    for sec in all_sectors:
        p_w = round(sector_totals.get(sec, 0.0), 2)
        b_w = round(b_sec.get(sec, 0.0), 2)
        if p_w == 0 and b_w == 0:
            continue
        sector_rows.append(
            {
                "sector": sec,
                "portfolio_pct": p_w,
                "benchmark_pct": b_w,
                "active_diff_pct": round(p_w - b_w, 2),
            }
        )
    sector_rows.sort(key=lambda x: x["portfolio_pct"], reverse=True)

    mcap_order = ["Large Cap", "Mid Cap", "Small Cap", "International", "Debt & Cash"]
    mcap_rows = [
        {"bucket": b, "weight_pct": round(mcap_totals.get(b, 0.0), 2)}
        for b in mcap_order
        if mcap_totals.get(b, 0.0) > 0.005 or b in ("Large Cap", "Mid Cap", "Small Cap")
    ]
    for b, val in mcap_totals.items():
        if b not in mcap_order and val > 0.005:
            mcap_rows.append({"bucket": b, "weight_pct": round(val, 2)})

    asset_rows = [
        {"asset_class": k, "weight_pct": round(v, 2)}
        for k, v in sorted(asset_totals.items(), key=lambda x: x[1], reverse=True)
        if v > 0.005
    ]

    return {
        "active_fund_count": len(active_funds),
        "weights_pct": {fid: round(w * 100.0, 2) for fid, w in norm_w.items()},
        "weighted_expense_ratio_pct": round(weighted_ter, 3),
        "total_unique_stocks": len(stocks_list),
        "effective_number_of_stocks": round(effective_n, 1),
        "total_equity_pct": round(equity_sum, 2),
        "top5_concentration_pct": top5_pct,
        "top10_concentration_pct": top10_pct,
        "top20_concentration_pct": top20_pct,
        "stocks": stocks_list,
        "stealth_heavyweights": stealth_heavyweights,
        "concentration_alerts": concentration_alerts,
        "sectors": sector_rows,
        "market_cap": mcap_rows,
        "asset_classes": asset_rows,
    }
