"""Investment Committee (IC) diagnostic memo generator grounded strictly in computed metrics."""

from __future__ import annotations

import json

from google.genai import types

from backend.ai.llm_client import DEFAULT_GEMINI_MODEL, get_gemini_client


def _deterministic_memo(analysis: dict) -> str:
    lt = analysis["lookthrough"]
    ov = analysis["overlap"]
    opt = analysis["consolidation"]
    perf = analysis["performance"]["portfolio_metrics"]
    xirr = analysis["performance"]["xirr"]
    stress = analysis["stress_scenarios"]

    top_stocks = "\n".join(
        f"| {i+1} | {s['name']} | {s['sector']} | {s['market_cap']} | {s['combined_weight_pct']:.2f}% | {s['fund_count']} |"
        for i, s in enumerate(lt["stocks"][:5])
    )
    high_ov = ov["all_pairs"][:3]
    ov_bullets = "\n".join(
        f"- **{p['fund_a_name']} ↔ {p['fund_b_name']}**: **{p['overlap_pct']}%** weight overlap ({p['shared_stock_count']} common stocks, avg TER {p['avg_ter_pct']}%)."
        for p in high_ov
    )
    mcap_str = " | ".join(f"**{m['bucket']}**: {m['weight_pct']}%" for m in lt["market_cap"])
    rec_list = "\n".join(
        f"- **{r['scheme_name']}** ({r['category']}): **{r['recommended_weight_pct']}%** (from {r['current_weight_pct']}%, TER {r['expense_ratio_pct']}%)"
        for r in opt.get("recommended_funds", [])
    )
    worst_stress = min(stress, key=lambda x: x["estimated_portfolio_impact_pct"]) if stress else None
    stress_line = (
        f"- **Primary Tail Risk:** {worst_stress['title']} yields **{worst_stress['estimated_portfolio_impact_pct']}%** portfolio impact."
        if worst_stress
        else ""
    )

    mode_label = "Monthly SIP" if xirr.get("mode") == "sip" else "Lump Sum"

    return f"""# Investment Committee Diagnostic Memo

**Portfolio Scope:** {lt['active_fund_count']} Active Mutual Funds | **Holdings As-Of:** {analysis['as_of']} | **Benchmark:** {analysis['benchmark_name']}

## 1. Executive Verdict
- **True Look-Through Breadth:** Your {lt['active_fund_count']} funds hold **{lt['total_unique_stocks']} unique stocks**, yet effective diversification is only **{lt['effective_number_of_stocks']} equivalent stocks** because top holdings recur across multiple schemes.
- **Weighted Expense Ratio:** **{lt['weighted_expense_ratio_pct']}%** across the active portfolio.
- **Market-Cap Footprint:** {mcap_str}

## 2. Top 5 Combined Stock Exposures
| Rank | Company | Sector | Cap | Combined Weight | Funds Holding |
|---:|---|---|---|---:|---:|
{top_stocks}

## 3. Overlap & Redundancy Hotspots
- **Average Pairwise Overlap:** **{ov['avg_weighted_overlap_pct']}%**
{ov_bullets}

## 4. Risk-Adjusted Return & Cashflow XIRR vs Benchmark
- **Trailing CAGR (1Y / 3Y / 5Y):** **{perf.get('cagr_1y_pct')}% / {perf.get('cagr_3y_pct')}% / {perf.get('cagr_5y_pct')}%** vs Benchmark **{perf.get('benchmark_cagr_1y_pct')}% / {perf.get('benchmark_cagr_3y_pct')}% / {perf.get('benchmark_cagr_5y_pct')}%**
- **Cashflow XIRR ({xirr.get('years')}Y {mode_label}):** **{xirr.get('portfolio_xirr_pct')}%** vs Benchmark **{xirr.get('benchmark_xirr_pct')}%** (Rupee Wealth Alpha: **₹{xirr.get('wealth_alpha_inr', 0):,.0f}**)
- **Risk Profile:** Sharpe **{perf.get('sharpe')}** (Bench {perf.get('benchmark_sharpe')}), Sortino **{perf.get('sortino')}**, Beta **{perf.get('beta')}**, Jensen's Alpha **{perf.get('jensen_alpha_pct')}%**, Max Drawdown **{perf.get('max_drawdown_pct')}%** (Bench {perf.get('benchmark_max_drawdown_pct')}%).
{stress_line}

## 5. Actionable Consolidation Recommendation ({opt.get('original_fund_count')} → {opt.get('target_fund_count')} Funds)
Optimizing down to **{opt.get('target_fund_count')} core funds** preserves **{opt.get('exposure_retention_cosine_pct')}%** of your exact stock-level positioning while cutting weighted TER from **{opt.get('current_weighted_ter_pct')}%** to **{opt.get('optimized_weighted_ter_pct')}%** (**{opt.get('ter_savings_bps')} bps saved**):
{rec_list}
"""


def generate_ic_memo(analysis: dict, api_key: str | None = None) -> dict:
    """Generate an Investment Committee memo via Gemini 2.5 Flash or deterministic template."""
    client = get_gemini_client(api_key)
    if client is None:
        return {"memo_markdown": _deterministic_memo(analysis), "mode": "deterministic-template"}

    compact_payload = {
        "as_of": analysis["as_of"],
        "benchmark_name": analysis["benchmark_name"],
        "lookthrough_kpis": {
            k: analysis["lookthrough"][k]
            for k in (
                "active_fund_count",
                "weighted_expense_ratio_pct",
                "total_unique_stocks",
                "effective_number_of_stocks",
                "top5_concentration_pct",
                "top10_concentration_pct",
                "market_cap",
            )
        },
        "top_10_stocks": analysis["lookthrough"]["stocks"][:10],
        "sectors": analysis["lookthrough"]["sectors"][:8],
        "top_overlaps": analysis["overlap"]["all_pairs"][:5],
        "avg_weighted_overlap_pct": analysis["overlap"]["avg_weighted_overlap_pct"],
        "consolidation": analysis["consolidation"],
        "portfolio_metrics": analysis["performance"]["portfolio_metrics"],
        "xirr": {k: v for k, v in analysis["performance"]["xirr"].items() if k != "timeline"},
        "stress_scenarios": analysis["stress_scenarios"],
    }

    prompt = (
        "Write an institutional Investment Committee (IC) Portfolio Diagnostic & Consolidation Memo in crisp Markdown "
        "for an Indian mutual fund investor based ONLY on the verified JSON metrics below. "
        "Include sections: Executive Verdict, Hidden Stock & Sector Concentration, Overlap & Fee-Waste Audit, "
        "Risk/XIRR vs Benchmark, and a concrete Rebalancing Action Plan. "
        "Do NOT invent any numbers outside this JSON:\n\n"
        + json.dumps(compact_payload, indent=2)
    )
    try:
        resp = client.models.generate_content(
            model=DEFAULT_GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        if resp.text:
            return {"memo_markdown": resp.text, "mode": DEFAULT_GEMINI_MODEL}
    except Exception:
        pass
    return {"memo_markdown": _deterministic_memo(analysis), "mode": "deterministic-fallback"}
