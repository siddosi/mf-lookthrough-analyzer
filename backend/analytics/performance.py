"""Deterministic performance, XIRR, rolling return, and benchmark risk analytics."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

import numpy as np
import pandas as pd
from scipy.optimize import brentq


TRADING_DAYS_PER_YEAR = 252


@dataclass(frozen=True)
class DrawdownResult:
    max_drawdown: float
    peak_date: str | None
    trough_date: str | None
    recovery_date: str | None
    days_to_recover: int | None


def calculate_xirr(cashflows: list[tuple[date, float]]) -> float | None:
    """Compute exact XIRR using ACT/365 day count and Brent's root-finding method.

    Args:
        cashflows: Sequence of (date, amount) where investments are negative and
            redemptions / terminal portfolio value are positive.

    Returns:
        Annualized IRR as a decimal (e.g., 0.145 for 14.5%), or None if invalid.
    """
    if len(cashflows) < 2:
        return None

    sorted_cf = sorted(cashflows, key=lambda x: x[0])
    amounts = [amt for _, amt in sorted_cf]
    if not (any(a < 0 for a in amounts) and any(a > 0 for a in amounts)):
        return None

    d0 = sorted_cf[0][0]
    years = np.array([(d - d0).days / 365.0 for d, _ in sorted_cf], dtype=float)
    cf = np.array(amounts, dtype=float)

    def npv(rate: float) -> float:
        return float(np.sum(cf / np.power(1.0 + rate, years)))

    brackets = [(-0.99, 5.0), (-0.999, 20.0), (-0.9999, 100.0)]
    for low, high in brackets:
        try:
            f_low = npv(low)
            f_high = npv(high)
            if np.isfinite(f_low) and np.isfinite(f_high) and f_low * f_high <= 0:
                return float(brentq(npv, low, high, xtol=1e-7, maxiter=200))
        except (ValueError, ZeroDivisionError, FloatingPointError):
            continue
    return None


def align_nav_matrix(
    fund_navs: dict[str, pd.Series],
    start_date: pd.Timestamp | None = None,
    end_date: pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Align heterogeneous mutual fund NAV date series onto a clean business-day panel."""
    if not fund_navs:
        return pd.DataFrame()

    df = pd.DataFrame({k: v.sort_index() for k, v in fund_navs.items()})
    df.index = pd.to_datetime(df.index)
    df = df.sort_index().ffill()

    # Start from the latest inception across selected series so portfolio math is apples-to-apples
    first_valid = df.apply(lambda s: s.first_valid_index()).max()
    if first_valid is not None:
        df = df.loc[first_valid:]
    if start_date is not None:
        df = df.loc[df.index >= start_date]
    if end_date is not None:
        df = df.loc[df.index <= end_date]
    return df.dropna()


def build_portfolio_nav_index(
    aligned_navs: pd.DataFrame,
    weights: dict[str, float],
    rebalance: Literal["none", "annual"] = "annual",
) -> pd.Series:
    """Construct a base-100 daily portfolio wealth index from fund NAVs and target weights."""
    cols = [c for c in aligned_navs.columns if weights.get(c, 0.0) > 0]
    if not cols or aligned_navs.empty:
        return pd.Series(dtype=float)

    w = np.array([weights[c] for c in cols], dtype=float)
    w = w / w.sum()
    returns = aligned_navs[cols].pct_change().fillna(0.0)

    if rebalance == "none":
        norm_prices = aligned_navs[cols] / aligned_navs[cols].iloc[0]
        wealth = (norm_prices * w).sum(axis=1) * 100.0
        wealth.name = "portfolio"
        return wealth

    # Annual calendar-year rebalancing (realistic Indian MF review cadence)
    portfolio_vals = np.zeros(len(returns), dtype=float)
    current_holdings = w * 100.0
    prev_year = returns.index[0].year

    for i, (dt, row) in enumerate(returns.iterrows()):
        if i == 0:
            portfolio_vals[i] = float(current_holdings.sum())
            continue
        current_holdings = current_holdings * (1.0 + row.values)
        total_val = float(current_holdings.sum())
        if dt.year != prev_year:
            current_holdings = w * total_val
            prev_year = dt.year
        portfolio_vals[i] = total_val

    return pd.Series(portfolio_vals, index=returns.index, name="portfolio")


def compute_cagr(series: pd.Series, years: float | None = None) -> float | None:
    """Compute CAGR over the full series or trailing `years` lookback."""
    s = series.dropna()
    if len(s) < 2:
        return None
    end_dt = s.index[-1]
    if years is not None:
        target_start = end_dt - pd.DateOffset(days=int(round(years * 365.25)))
        sub = s.loc[s.index >= target_start]
        if len(sub) < 2 or (end_dt - sub.index[0]).days < int(years * 300):
            return None
        s = sub
    elapsed_years = (s.index[-1] - s.index[0]).days / 365.25
    if elapsed_years <= 0 or s.iloc[0] <= 0:
        return None
    return float((s.iloc[-1] / s.iloc[0]) ** (1.0 / elapsed_years) - 1.0)


def compute_drawdown(series: pd.Series) -> tuple[pd.Series, DrawdownResult]:
    """Compute underwater drawdown curve and max drawdown recovery stats."""
    s = series.dropna()
    if s.empty:
        return s, DrawdownResult(0.0, None, None, None, None)

    running_max = s.cummax()
    dd = s / running_max - 1.0
    trough_dt = dd.idxmin()
    max_dd = float(dd.loc[trough_dt])

    pre_trough = s.loc[:trough_dt]
    peak_dt = pre_trough.idxmax()
    peak_val = float(s.loc[peak_dt])

    post_trough = s.loc[trough_dt:]
    recovered = post_trough[post_trough >= peak_val]
    if not recovered.empty:
        rec_dt = recovered.index[0]
        rec_str = rec_dt.strftime("%Y-%m-%d")
        rec_days = int((rec_dt - peak_dt).days)
    else:
        rec_str = None
        rec_days = None

    return dd, DrawdownResult(
        max_drawdown=max_dd,
        peak_date=peak_dt.strftime("%Y-%m-%d"),
        trough_date=trough_dt.strftime("%Y-%m-%d"),
        recovery_date=rec_str,
        days_to_recover=rec_days,
    )


def compute_rolling_returns(
    portfolio: pd.Series,
    benchmark: pd.Series,
    window_years: int = 1,
) -> dict:
    """Compute rolling CAGR series and benchmark outperformance rate."""
    df = pd.DataFrame({"portfolio": portfolio, "benchmark": benchmark}).dropna()
    if df.empty:
        return {"points": [], "beat_rate": None, "avg_alpha": None}

    # Resample to month-end for clean rolling return charting
    monthly = df.resample("ME").last().dropna()
    months = window_years * 12
    if len(monthly) <= months:
        return {"points": [], "beat_rate": None, "avg_alpha": None}

    p_roll = (monthly["portfolio"] / monthly["portfolio"].shift(months)) ** (1.0 / window_years) - 1.0
    b_roll = (monthly["benchmark"] / monthly["benchmark"].shift(months)) ** (1.0 / window_years) - 1.0
    valid = pd.DataFrame({"portfolio": p_roll, "benchmark": b_roll}).dropna()
    if valid.empty:
        return {"points": [], "beat_rate": None, "avg_alpha": None}

    beat_rate = float((valid["portfolio"] > valid["benchmark"]).mean())
    avg_alpha = float((valid["portfolio"] - valid["benchmark"]).mean())

    points = [
        {
            "date": dt.strftime("%Y-%m-%d"),
            "portfolio_pct": round(float(row["portfolio"] * 100.0), 2),
            "benchmark_pct": round(float(row["benchmark"] * 100.0), 2),
        }
        for dt, row in valid.iterrows()
    ]
    return {
        "points": points,
        "beat_rate": round(beat_rate * 100.0, 2),
        "avg_alpha_pct": round(avg_alpha * 100.0, 2),
    }


def compute_risk_metrics(
    portfolio: pd.Series,
    benchmark: pd.Series,
    risk_free_rate: float = 0.065,
) -> dict:
    """Compute full suite of risk-adjusted and benchmark-relative metrics."""
    df = pd.DataFrame({"p": portfolio, "b": benchmark}).dropna()
    if len(df) < 30:
        return {}

    rets = df.pct_change().dropna()
    rp = rets["p"]
    rb = rets["b"]

    ann_ret_p = compute_cagr(df["p"])
    ann_ret_b = compute_cagr(df["b"])
    vol_p = float(rp.std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR))
    vol_b = float(rb.std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR))

    sharpe_p = ((ann_ret_p - risk_free_rate) / vol_p) if (ann_ret_p is not None and vol_p > 0) else None
    sharpe_b = ((ann_ret_b - risk_free_rate) / vol_b) if (ann_ret_b is not None and vol_b > 0) else None

    daily_rf = (1.0 + risk_free_rate) ** (1.0 / TRADING_DAYS_PER_YEAR) - 1.0
    downside = np.minimum(0.0, rp.values - daily_rf)
    downside_dev = float(np.sqrt(np.mean(downside**2)) * np.sqrt(TRADING_DAYS_PER_YEAR))
    sortino_p = ((ann_ret_p - risk_free_rate) / downside_dev) if (ann_ret_p is not None and downside_dev > 0) else None

    var_b = float(np.var(rb.values, ddof=1))
    cov_pb = float(np.cov(rp.values, rb.values, ddof=1)[0, 1])
    beta = (cov_pb / var_b) if var_b > 0 else None

    jensen_alpha = None
    if ann_ret_p is not None and ann_ret_b is not None and beta is not None:
        jensen_alpha = ann_ret_p - (risk_free_rate + beta * (ann_ret_b - risk_free_rate))

    active = rp - rb
    tracking_error = float(active.std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR))
    info_ratio = (
        ((ann_ret_p - ann_ret_b) / tracking_error)
        if (ann_ret_p is not None and ann_ret_b is not None and tracking_error > 0)
        else None
    )

    # Monthly Up/Down Capture Ratios
    monthly = df.resample("ME").last().pct_change().dropna()
    up_months = monthly[monthly["b"] > 0]
    down_months = monthly[monthly["b"] < 0]
    up_capture = (
        float((up_months["p"].mean() / up_months["b"].mean()) * 100.0)
        if not up_months.empty and up_months["b"].mean() != 0
        else None
    )
    down_capture = (
        float((down_months["p"].mean() / down_months["b"].mean()) * 100.0)
        if not down_months.empty and down_months["b"].mean() != 0
        else None
    )

    _, dd_p = compute_drawdown(df["p"])
    _, dd_b = compute_drawdown(df["b"])

    def pct_or_none(val: float | None) -> float | None:
        return round(float(val * 100.0), 2) if val is not None else None

    def num_or_none(val: float | None) -> float | None:
        return round(float(val), 2) if val is not None else None

    return {
        "cagr_1y_pct": pct_or_none(compute_cagr(df["p"], 1)),
        "cagr_3y_pct": pct_or_none(compute_cagr(df["p"], 3)),
        "cagr_5y_pct": pct_or_none(compute_cagr(df["p"], 5)),
        "benchmark_cagr_1y_pct": pct_or_none(compute_cagr(df["b"], 1)),
        "benchmark_cagr_3y_pct": pct_or_none(compute_cagr(df["b"], 3)),
        "benchmark_cagr_5y_pct": pct_or_none(compute_cagr(df["b"], 5)),
        "full_period_cagr_pct": pct_or_none(ann_ret_p),
        "benchmark_full_cagr_pct": pct_or_none(ann_ret_b),
        "volatility_pct": pct_or_none(vol_p),
        "benchmark_volatility_pct": pct_or_none(vol_b),
        "sharpe": num_or_none(sharpe_p),
        "benchmark_sharpe": num_or_none(sharpe_b),
        "sortino": num_or_none(sortino_p),
        "beta": num_or_none(beta),
        "jensen_alpha_pct": pct_or_none(jensen_alpha),
        "tracking_error_pct": pct_or_none(tracking_error),
        "information_ratio": num_or_none(info_ratio),
        "up_capture_pct": num_or_none(up_capture),
        "down_capture_pct": num_or_none(down_capture),
        "max_drawdown_pct": pct_or_none(dd_p.max_drawdown),
        "max_drawdown_peak": dd_p.peak_date,
        "max_drawdown_trough": dd_p.trough_date,
        "max_drawdown_recovery": dd_p.recovery_date,
        "benchmark_max_drawdown_pct": pct_or_none(dd_b.max_drawdown),
        "risk_free_rate_pct": round(risk_free_rate * 100.0, 2),
    }


def simulate_cashflow_xirr(
    portfolio: pd.Series,
    benchmark: pd.Series,
    mode: Literal["sip", "lump_sum"] = "sip",
    amount_inr: float = 25000.0,
    years: int = 5,
    step_up_pct: float = 0.0,
) -> dict:
    """Simulate real rupee cashflows on actual NAV dates and compute Portfolio vs Benchmark XIRR."""
    df = pd.DataFrame({"p": portfolio, "b": benchmark}).dropna()
    if df.empty or amount_inr <= 0:
        return {}

    end_dt = df.index[-1]
    start_dt = end_dt - pd.DateOffset(years=years)
    sub = df.loc[df.index >= start_dt]
    if len(sub) < 5:
        sub = df
        start_dt = sub.index[0]

    cf_dates: list[pd.Timestamp] = []
    cf_amounts: list[float] = []

    if mode == "lump_sum":
        cf_dates.append(sub.index[0])
        cf_amounts.append(float(amount_inr))
    else:
        # Monthly SIP on the same day-of-month, stepping up annually if configured
        cur = sub.index[0]
        month_idx = 0
        while cur <= end_dt:
            idx_pos = sub.index.searchsorted(cur)
            if idx_pos < len(sub.index):
                trade_dt = sub.index[idx_pos]
                if not cf_dates or trade_dt > cf_dates[-1]:
                    year_num = month_idx // 12
                    installment = amount_inr * ((1.0 + step_up_pct / 100.0) ** year_num)
                    cf_dates.append(trade_dt)
                    cf_amounts.append(float(installment))
                    month_idx += 1
            cur = cur + pd.DateOffset(months=1)

    if not cf_dates:
        return {}

    p_units = 0.0
    b_units = 0.0
    p_cashflows: list[tuple[date, float]] = []
    b_cashflows: list[tuple[date, float]] = []
    cum_invested = 0.0

    # Map cashflows by exact trade date, then record mark-to-market monthly timeline for both SIP and Lump Sum
    cf_by_date: dict[pd.Timestamp, float] = {}
    for dt, amt in zip(cf_dates, cf_amounts):
        cf_by_date[dt] = cf_by_date.get(dt, 0.0) + amt
        p_cashflows.append((dt.date(), -amt))
        b_cashflows.append((dt.date(), -amt))

    # Build monthly mark-to-market sampling points across the entire simulation window
    sample_dates: list[pd.Timestamp] = []
    cur_m = sub.index[0]
    while cur_m <= end_dt:
        pos = sub.index.searchsorted(cur_m)
        if pos < len(sub.index):
            d_pt = sub.index[pos]
            if not sample_dates or d_pt > sample_dates[-1]:
                sample_dates.append(d_pt)
        cur_m = cur_m + pd.DateOffset(months=1)
    if sample_dates[-1] != sub.index[-1]:
        sample_dates.append(sub.index[-1])

    all_events = sorted(set(cf_by_date.keys()) | set(sample_dates))
    sample_set = set(sample_dates)
    timeline: list[dict] = []

    for dt in all_events:
        p_nav = float(sub.loc[dt, "p"])
        b_nav = float(sub.loc[dt, "b"])
        if dt in cf_by_date:
            amt = cf_by_date[dt]
            p_units += amt / p_nav
            b_units += amt / b_nav
            cum_invested += amt
        if dt in sample_set:
            timeline.append(
                {
                    "date": dt.strftime("%Y-%m-%d"),
                    "invested_inr": round(cum_invested, 2),
                    "portfolio_value_inr": round(p_units * p_nav, 2),
                    "benchmark_value_inr": round(b_units * b_nav, 2),
                }
            )

    final_p_val = float(p_units * sub["p"].iloc[-1])
    final_b_val = float(b_units * sub["b"].iloc[-1])
    final_date = sub.index[-1].date()
    p_cashflows.append((final_date, final_p_val))
    b_cashflows.append((final_date, final_b_val))

    p_xirr = calculate_xirr(p_cashflows)
    b_xirr = calculate_xirr(b_cashflows)

    return {
        "mode": mode,
        "years": years,
        "total_invested_inr": round(cum_invested, 2),
        "portfolio_value_inr": round(final_p_val, 2),
        "benchmark_value_inr": round(final_b_val, 2),
        "wealth_alpha_inr": round(final_p_val - final_b_val, 2),
        "portfolio_xirr_pct": round(p_xirr * 100.0, 2) if p_xirr is not None else None,
        "benchmark_xirr_pct": round(b_xirr * 100.0, 2) if b_xirr is not None else None,
        "xirr_spread_pct": (
            round((p_xirr - b_xirr) * 100.0, 2)
            if (p_xirr is not None and b_xirr is not None)
            else None
        ),
        "installment_count": len(cf_dates),
        "start_date": cf_dates[0].strftime("%Y-%m-%d"),
        "end_date": final_date.strftime("%Y-%m-%d"),
        "timeline": timeline,
    }
