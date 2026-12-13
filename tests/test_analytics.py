"""Unit tests for look-through exposure, overlap matrix, optimization, and stress testing."""

from backend.analytics.lookthrough import FundSnapshot, HoldingRecord, compute_lookthrough_analysis
from backend.analytics.overlap import compute_overlap_analysis, optimize_consolidated_portfolio
from backend.analytics.stress import run_stress_scenarios
from backend.ai.copilot import ask_copilot
from backend.etl.fetch_navs import load_nav_panel
from backend.etl.pipeline import load_holdings_snapshot


def _sample_funds() -> list[FundSnapshot]:
    return [
        FundSnapshot(
            fund_id="f1",
            scheme_name="Fund One",
            amc="AMC1",
            category="Large Cap",
            expense_ratio=0.6,
            as_of="2026-11-30",
            holdings=[
                HoldingRecord("INE001A01001", "Alpha Bank", "Financial Services", "Large Cap", "Equity", 50.0),
                HoldingRecord("INE002A01002", "Beta Tech", "IT & Technology", "Large Cap", "Equity", 40.0),
                HoldingRecord("CASH", "TREPS", "Cash, Debt & REITs", "Debt & Cash", "Debt & Cash", 10.0),
            ],
        ),
        FundSnapshot(
            fund_id="f2",
            scheme_name="Fund Two",
            amc="AMC2",
            category="Flexi Cap",
            expense_ratio=0.9,
            as_of="2026-11-30",
            holdings=[
                HoldingRecord("INE001A01001", "Alpha Bank", "Financial Services", "Large Cap", "Equity", 30.0),
                HoldingRecord("INE003A01003", "Gamma Pharma", "Healthcare & Pharma", "Mid Cap", "Equity", 60.0),
                HoldingRecord("US001", "Global Cloud", "IT & Technology", "International", "International Equity", 10.0),
            ],
        ),
        FundSnapshot(
            fund_id="f3",
            scheme_name="Fund Three",
            amc="AMC3",
            category="Small Cap",
            expense_ratio=0.8,
            as_of="2026-11-30",
            holdings=[
                HoldingRecord("INE004A01004", "Delta Industrials", "Industrials & Defense", "Small Cap", "Equity", 100.0),
            ],
        ),
    ]


def test_lookthrough_combined_exposure_math() -> None:
    funds = _sample_funds()
    lt = compute_lookthrough_analysis(funds, weights={"f1": 50.0, "f2": 50.0, "f3": 0.0})
    by_isin = {s["isin"]: s for s in lt["stocks"]}
    # Alpha Bank = 0.5*50 + 0.5*30 = 40.0%
    assert abs(by_isin["INE001A01001"]["combined_weight_pct"] - 40.0) < 1e-6
    assert by_isin["INE001A01001"]["fund_count"] == 2
    # International bucket = 0.5*10 = 5.0%
    mcap = {m["bucket"]: m["weight_pct"] for m in lt["market_cap"]}
    assert abs(mcap["International"] - 5.0) < 1e-6


def test_overlap_matrix_and_symmetry() -> None:
    funds = _sample_funds()
    ov = compute_overlap_analysis(funds, weights={"f1": 50.0, "f2": 50.0, "f3": 0.0})
    mat = ov["overlap_matrix_pct"]
    # f1 vs f2 only shares Alpha Bank -> min(50, 30) = 30%
    assert abs(mat[0][1] - 30.0) < 1e-6
    assert abs(mat[1][0] - 30.0) < 1e-6
    # f1 vs f3 disjoint -> 0%
    assert abs(mat[0][2]) < 1e-6


def test_consolidation_and_stress() -> None:
    funds = _sample_funds()
    lt = compute_lookthrough_analysis(funds, weights={"f1": 40.0, "f2": 40.0, "f3": 20.0})
    opt = optimize_consolidated_portfolio(funds, current_weights={"f1": 40.0, "f2": 40.0, "f3": 20.0}, target_fund_count=2)
    assert len(opt["recommended_funds"]) == 2
    total_w = sum(r["recommended_weight_pct"] for r in opt["recommended_funds"])
    assert abs(total_w - 100.0) < 0.2

    stress = run_stress_scenarios(lt)
    assert len(stress) >= 3


def test_deterministic_copilot_what_if_simulation() -> None:
    snap = load_holdings_snapshot()
    navs = load_nav_panel()
    weights = {f["fund_id"]: float(f["default_weight_pct"]) for f in snap["funds"]}
    res = ask_copilot(
        "What happens if I exit Axis Large Cap & Quant Small Cap and put 25% into Parag Parikh?",
        snapshot=snap,
        nav_panel=navs,
        weights=weights,
        benchmark_id="nifty500",
    )
    assert "What-If Rebalancing Simulation" in res["answer"]
    assert any(tc["tool"] == "simulate_weight_change" for tc in res["tools_called"])
    assert "Mid Cap: 2." not in res["answer"]  # ensures 25% overrides on 0..100 scale, not 25x over 0..1

