"""Unit tests for deterministic XIRR, CAGR, drawdown, and cashflow simulation."""

from datetime import date

import numpy as np
import pandas as pd

from backend.analytics.performance import (
    calculate_xirr,
    compute_cagr,
    compute_drawdown,
    simulate_cashflow_xirr,
)


def test_xirr_simple_one_year_exact() -> None:
    cfs = [(date(2024, 1, 1), -10000.0), (date(2025, 1, 1), 11200.0)]
    rate = calculate_xirr(cfs)
    assert rate is not None
    assert abs(rate - 0.11965) < 0.002  # 366/365 leap year adjustment


def test_xirr_multi_cashflow_sip() -> None:
    # 12 monthly deposits of 1000 earning ~12% annualized
    cfs = [(date(2024, m, 1), -1000.0) for m in range(1, 13)]
    cfs.append((date(2025, 1, 1), 12780.0))
    rate = calculate_xirr(cfs)
    assert rate is not None
    assert 0.10 < rate < 0.15


def test_xirr_rejects_one_sided_cashflows() -> None:
    assert calculate_xirr([(date(2024, 1, 1), -1000.0), (date(2024, 2, 1), -1000.0)]) is None
    assert calculate_xirr([(date(2024, 1, 1), 1000.0)]) is None


def test_cagr_and_drawdown() -> None:
    dates = pd.date_range("2023-01-01", periods=253, freq="B")
    vals = np.linspace(100.0, 120.0, len(dates))
    vals[100:120] = np.linspace(108.0, 90.0, 20)
    s = pd.Series(vals, index=dates)

    cagr = compute_cagr(s)
    assert cagr is not None and cagr > 0.15

    dd_curve, dd_res = compute_drawdown(s)
    assert dd_res.max_drawdown < -0.15
    assert dd_res.peak_date is not None
    assert dd_res.trough_date is not None
    assert dd_res.recovery_date is not None
    assert len(dd_curve) == len(s)


def test_simulate_cashflow_xirr_identical_series_zero_alpha() -> None:
    dates = pd.date_range("2022-01-01", "2025-01-01", freq="B")
    nav = pd.Series(100.0 * np.exp(0.0004 * np.arange(len(dates))), index=dates)
    res = simulate_cashflow_xirr(nav, nav, mode="sip", amount_inr=10000.0, years=3)
    assert abs(res["wealth_alpha_inr"]) < 1e-4
    assert abs(res["xirr_spread_pct"]) < 1e-4
    assert res["portfolio_xirr_pct"] > 5.0

    lump = simulate_cashflow_xirr(nav, nav, mode="lump_sum", amount_inr=100000.0, years=3)
    assert lump["installment_count"] == 1
    assert len(lump["timeline"]) >= 30
    assert lump["timeline"][-1]["portfolio_value_inr"] > 100000.0
