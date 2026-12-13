"""FastAPI backend exposing look-through, overlap, XIRR, custom upload parsing, AI copilot, and IC memo."""

from __future__ import annotations

from functools import lru_cache

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from backend.ai.copilot import ask_copilot, build_fund_snapshots
from backend.ai.llm_client import resolve_api_key
from backend.ai.memo import generate_ic_memo
from backend.analytics.lookthrough import compute_lookthrough_analysis, normalize_weights
from backend.analytics.overlap import compute_overlap_analysis, optimize_consolidated_portfolio
from backend.analytics.performance import (
    align_nav_matrix,
    build_portfolio_nav_index,
    compute_drawdown,
    compute_risk_metrics,
    compute_rolling_returns,
    simulate_cashflow_xirr,
)
from backend.analytics.stress import run_stress_scenarios
from backend.api.schemas import AnalyzeRequest, CopilotRequest, MemoRequest
from backend.config import BENCHMARKS
from backend.etl.ai_parser import parse_amc_sheet
from backend.etl.fetch_amfi_mcap import load_market_cap_master
from backend.etl.fetch_navs import load_nav_panel
from backend.etl.pipeline import load_holdings_snapshot

app = FastAPI(
    title="AI Mutual Fund Look-Through Analyzer API",
    version="1.0.0",
    description="Deterministic quant & look-through engine paired with grounded Gemini 2.5 Flash intelligence.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@lru_cache(maxsize=1)
def get_cached_snapshot() -> dict:
    return load_holdings_snapshot()


@lru_cache(maxsize=1)
def get_cached_navs() -> pd.DataFrame:
    return load_nav_panel()


@lru_cache(maxsize=1)
def get_cached_mcap() -> dict:
    return load_market_cap_master()


def _run_full_analysis(req: AnalyzeRequest) -> dict:
    snapshot = get_cached_snapshot()
    nav_panel = get_cached_navs()
    funds = build_fund_snapshots(snapshot)

    default_weights = {f["fund_id"]: float(f["default_weight_pct"]) for f in snapshot["funds"]}
    raw_weights = req.weights if req.weights is not None else default_weights
    norm_w = normalize_weights([f.fund_id for f in funds], raw_weights)

    lookthrough = compute_lookthrough_analysis(
        funds=funds,
        weights=norm_w,
        benchmark_sector_weights=snapshot.get("benchmark_sectors_pct", {}),
    )
    overlap = compute_overlap_analysis(funds=funds, weights=norm_w)
    consolidation = optimize_consolidated_portfolio(
        funds=funds,
        current_weights=norm_w,
        target_fund_count=req.target_consolidated_funds,
    )
    stress = run_stress_scenarios(lookthrough)

    # Performance & Benchmark analytics
    bench_meta = BENCHMARKS[req.benchmark_id]
    bench_col = f"bench_{req.benchmark_id}"
    series_map = {f.fund_id: nav_panel[f.fund_id].dropna() for f in funds if f.fund_id in nav_panel}
    series_map["__bench__"] = nav_panel[bench_col].dropna()
    aligned = align_nav_matrix(series_map)

    nav_funds_only = aligned.drop(columns=["__bench__"])
    bench_series = aligned["__bench__"]
    port_index = build_portfolio_nav_index(nav_funds_only, norm_w, rebalance="annual")
    bench_index = (bench_series / bench_series.iloc[0]) * 100.0

    rf = req.risk_free_rate_pct / 100.0
    port_metrics = compute_risk_metrics(port_index, bench_index, risk_free_rate=rf)
    dd_port, _ = compute_drawdown(port_index)
    dd_bench, _ = compute_drawdown(bench_index)

    # Sample weekly points for smooth fast frontend charting
    perf_df = pd.DataFrame(
        {
            "portfolio": port_index,
            "benchmark": bench_index,
            "portfolio_dd_pct": dd_port * 100.0,
            "benchmark_dd_pct": dd_bench * 100.0,
        }
    ).resample("W-FRI").last().dropna()

    growth_curve = [
        {
            "date": dt.strftime("%Y-%m-%d"),
            "portfolio": round(float(r["portfolio"]), 2),
            "benchmark": round(float(r["benchmark"]), 2),
            "portfolio_dd_pct": round(float(r["portfolio_dd_pct"]), 2),
            "benchmark_dd_pct": round(float(r["benchmark_dd_pct"]), 2),
        }
        for dt, r in perf_df.iterrows()
    ]

    # Per-fund metrics table
    per_fund_metrics = []
    for f in funds:
        if f.fund_id not in nav_funds_only.columns:
            continue
        f_series = nav_funds_only[f.fund_id]
        fm = compute_risk_metrics(f_series, bench_index, risk_free_rate=rf)
        per_fund_metrics.append(
            {
                "fund_id": f.fund_id,
                "scheme_name": f.scheme_name,
                "amc": f.amc,
                "category": f.category,
                "weight_pct": round(norm_w[f.fund_id] * 100.0, 2),
                "expense_ratio_pct": f.expense_ratio,
                **fm,
            }
        )

    rolling_1y = compute_rolling_returns(port_index, bench_index, window_years=1)
    rolling_3y = compute_rolling_returns(port_index, bench_index, window_years=3)
    xirr = simulate_cashflow_xirr(
        port_index,
        bench_index,
        mode=req.sip_mode,
        amount_inr=req.sip_amount_inr,
        years=req.sip_years,
        step_up_pct=req.step_up_pct,
    )

    return {
        "as_of": snapshot["as_of"],
        "benchmark_id": req.benchmark_id,
        "benchmark_name": bench_meta["name"],
        "lookthrough": lookthrough,
        "overlap": overlap,
        "consolidation": consolidation,
        "stress_scenarios": stress,
        "performance": {
            "portfolio_metrics": port_metrics,
            "per_fund_metrics": per_fund_metrics,
            "growth_curve": growth_curve,
            "rolling_1y": rolling_1y,
            "rolling_3y": rolling_3y,
            "xirr": xirr,
            "nav_date_range": [
                aligned.index.min().strftime("%Y-%m-%d"),
                aligned.index.max().strftime("%Y-%m-%d"),
            ],
        },
    }


@app.get("/api/health")
def health() -> dict:
    snap = get_cached_snapshot()
    return {
        "status": "ok",
        "as_of": snap["as_of"],
        "fund_count": snap["fund_count"],
        "gemini_env_configured": bool(resolve_api_key()),
    }


@app.get("/api/funds")
def get_funds() -> dict:
    snap = get_cached_snapshot()
    return {
        "as_of": snap["as_of"],
        "benchmarks": list(BENCHMARKS.values()),
        "validation_report": snap["validation_report"],
        "funds": [
            {
                "fund_id": f["fund_id"],
                "scheme_code": f["scheme_code"],
                "isin": f["isin"],
                "scheme_name": f["scheme_name"],
                "amc": f["amc"],
                "category": f["category"],
                "expense_ratio": f["expense_ratio"],
                "default_weight_pct": f["default_weight_pct"],
                "benchmark_name": f["benchmark_name"],
                "source_url": f["source_url"],
                "checksum": f["checksum"],
                "holding_count": len(f["holdings"]),
            }
            for f in snap["funds"]
        ],
    }


@app.post("/api/analyze")
def analyze(req: AnalyzeRequest) -> dict:
    return _run_full_analysis(req)


@app.post("/api/parse-upload")
async def parse_upload(
    file: UploadFile = File(...),
    sheet_name: str | None = Form(default=None),
    api_key: str | None = Form(default=None),
) -> dict:
    """Parse any custom uploaded AMC monthly portfolio Excel (.xlsx/.xls) using the AI schema mapper."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    mcap = get_cached_mcap()
    try:
        parsed = parse_amc_sheet(
            file_bytes=content,
            sheet_name=sheet_name or None,
            isin_master=mcap.get("isin_map", {}),
            api_key=api_key,
        )
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Failed to parse Excel disclosure: {exc}") from exc

    return {
        "filename": file.filename,
        **parsed,
    }


@app.post("/api/copilot")
def copilot(req: CopilotRequest) -> dict:
    snap = get_cached_snapshot()
    navs = get_cached_navs()
    default_weights = {f["fund_id"]: float(f["default_weight_pct"]) for f in snap["funds"]}
    weights = req.weights if req.weights is not None else default_weights
    return ask_copilot(
        question=req.question,
        snapshot=snap,
        nav_panel=navs,
        weights=weights,
        benchmark_id=req.benchmark_id,
        api_key=req.api_key,
    )


@app.post("/api/memo")
def memo(req: MemoRequest) -> dict:
    analysis = _run_full_analysis(req.analysis_request)
    return generate_ic_memo(analysis, api_key=req.api_key)
