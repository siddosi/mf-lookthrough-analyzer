"""Deterministic stress-test scenarios based on combined look-through exposure."""

from __future__ import annotations


def run_stress_scenarios(lookthrough: dict) -> list[dict]:
    """Evaluate portfolio sensitivity to sector, market-cap, and concentration shocks."""
    stocks = lookthrough.get("stocks", [])
    sectors = lookthrough.get("sectors", [])
    mcap = {row["bucket"]: row["weight_pct"] for row in lookthrough.get("market_cap", [])}

    scenarios: list[dict] = []

    # 1. Top Sector -20% Shock
    equity_sectors = [s for s in sectors if s["sector"] != "Cash, Debt & Other"]
    if equity_sectors:
        top_sec = equity_sectors[0]
        impact = -(top_sec["portfolio_pct"] * 0.20)
        scenarios.append(
            {
                "id": "top_sector_shock",
                "title": f"{top_sec['sector']} -20% Drawdown",
                "description": f"Simulates a 20% sector correction in your largest sector exposure ({top_sec['portfolio_pct']}% of portfolio).",
                "estimated_portfolio_impact_pct": round(impact, 2),
                "severity": "High" if abs(impact) >= 4.0 else "Moderate",
            }
        )

    # 2. Top 5 Combined Stocks -25% Idiosyncratic Shock
    top5_pct = float(lookthrough.get("top5_concentration_pct", 0.0))
    top5_names = ", ".join(s["name"] for s in stocks[:3])
    top5_impact = -(top5_pct * 0.25)
    scenarios.append(
        {
            "id": "top5_stock_shock",
            "title": "Top 5 Holdings -25% Shock",
            "description": f"25% drop across your top 5 look-through stocks (led by {top5_names}), representing {top5_pct}% of portfolio.",
            "estimated_portfolio_impact_pct": round(top5_impact, 2),
            "severity": "High" if abs(top5_impact) >= 5.0 else "Moderate",
        }
    )

    # 3. Broad Market Risk-Off (Large -10%, Mid -20%, Small -30%)
    large = mcap.get("Large Cap", 0.0)
    mid = mcap.get("Mid Cap", 0.0)
    small = mcap.get("Small Cap", 0.0)
    intl = mcap.get("International", 0.0)
    risk_off_impact = -(large * 0.10 + mid * 0.20 + small * 0.30 + intl * 0.10)
    scenarios.append(
        {
            "id": "smid_risk_off",
            "title": "SMID Risk-Off (Large -10% / Mid -20% / Small -30%)",
            "description": f"Stress test across {large:.1f}% Large, {mid:.1f}% Mid, and {small:.1f}% Small-Cap look-through weights.",
            "estimated_portfolio_impact_pct": round(risk_off_impact, 2),
            "severity": "High" if abs(risk_off_impact) >= 18.0 else "Moderate",
        }
    )

    # 4. International & Currency Hedge (+15% Overseas Equity / INR weakness)
    if intl > 0:
        intl_impact = intl * 0.15
        scenarios.append(
            {
                "id": "global_tech_rally",
                "title": "Global Equity +15% / INR Depreciation Hedge",
                "description": f"Gain contribution from {intl:.1f}% international look-through exposure.",
                "estimated_portfolio_impact_pct": round(intl_impact, 2),
                "severity": "Positive Hedge",
            }
        )

    return scenarios
