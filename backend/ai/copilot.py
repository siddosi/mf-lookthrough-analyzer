"""Grounded tool-calling Portfolio Copilot powered by Gemini 2.5 Flash (with deterministic fallback)."""

from __future__ import annotations

import json
from typing import Callable

import pandas as pd
from google.genai import types

from backend.ai.llm_client import DEFAULT_GEMINI_MODEL, get_gemini_client
from backend.analytics.lookthrough import FundSnapshot, HoldingRecord, compute_lookthrough_analysis, normalize_weights
from backend.analytics.overlap import compute_overlap_analysis, optimize_consolidated_portfolio
from backend.analytics.performance import (
    align_nav_matrix,
    build_portfolio_nav_index,
    compute_risk_metrics,
    compute_rolling_returns,
    simulate_cashflow_xirr,
)
from backend.analytics.stress import run_stress_scenarios


def build_fund_snapshots(snapshot_dict: dict) -> list[FundSnapshot]:
    """Convert JSON snapshot dictionary into typed FundSnapshot dataclasses."""
    out: list[FundSnapshot] = []
    for f in snapshot_dict["funds"]:
        holdings = [
            HoldingRecord(
                isin=h["isin"],
                name=h["name"],
                sector=h["sector"],
                market_cap=h["market_cap"],
                asset_class=h["asset_class"],
                pct_nav=float(h["pct_nav"]),
            )
            for h in f["holdings"]
        ]
        out.append(
            FundSnapshot(
                fund_id=f["fund_id"],
                scheme_name=f["scheme_name"],
                amc=f["amc"],
                category=f["category"],
                expense_ratio=float(f["expense_ratio"]),
                as_of=f["as_of"],
                holdings=holdings,
            )
        )
    return out


class PortfolioTools:
    """Deterministic Python toolset exposed to the AI Copilot so no math is ever guessed."""

    def __init__(
        self,
        funds: list[FundSnapshot],
        nav_panel: pd.DataFrame,
        weights: dict[str, float],
        benchmark_id: str,
        benchmark_sectors: dict[str, float],
    ) -> None:
        self.funds = funds
        self.fund_map = {f.fund_id: f for f in funds}
        self.nav_panel = nav_panel
        self.weights = normalize_weights([f.fund_id for f in funds], weights)
        self.benchmark_id = benchmark_id
        self.benchmark_sectors = benchmark_sectors
        self.calls_made: list[dict] = []

    def _log(self, name: str, args: dict) -> None:
        self.calls_made.append({"tool": name, "args": args})

    def get_portfolio_summary(self) -> dict:
        """Return combined stock count, effective N, weighted TER, market-cap split, top 10 stocks, and stealth heavyweights."""
        self._log("get_portfolio_summary", {})
        lt = compute_lookthrough_analysis(self.funds, self.weights, self.benchmark_sectors)
        return {
            "active_fund_count": lt["active_fund_count"],
            "weights_pct": lt["weights_pct"],
            "weighted_expense_ratio_pct": lt["weighted_expense_ratio_pct"],
            "total_unique_stocks": lt["total_unique_stocks"],
            "effective_number_of_stocks": lt["effective_number_of_stocks"],
            "top5_concentration_pct": lt["top5_concentration_pct"],
            "top10_concentration_pct": lt["top10_concentration_pct"],
            "market_cap": lt["market_cap"],
            "top_10_stocks": [
                {
                    "name": s["name"],
                    "isin": s["isin"],
                    "sector": s["sector"],
                    "market_cap": s["market_cap"],
                    "combined_weight_pct": s["combined_weight_pct"],
                    "fund_count": s["fund_count"],
                }
                for s in lt["stocks"][:10]
            ],
            "stealth_heavyweights": [
                {
                    "name": s["name"],
                    "combined_weight_pct": s["combined_weight_pct"],
                    "fund_count": s["fund_count"],
                }
                for s in lt["stealth_heavyweights"][:8]
            ],
        }

    def get_sector_and_stress_breakdown(self) -> dict:
        """Return sector allocations vs Nifty 500 benchmark and scenario stress-test impacts."""
        self._log("get_sector_and_stress_breakdown", {})
        lt = compute_lookthrough_analysis(self.funds, self.weights, self.benchmark_sectors)
        stress = run_stress_scenarios(lt)
        return {"sectors": lt["sectors"], "stress_scenarios": stress}

    def get_overlap_and_consolidation(self, target_fund_count: int = 5) -> dict:
        """Return highest overlapping fund pairs and the math-optimal consolidated K-fund allocation."""
        self._log("get_overlap_and_consolidation", {"target_fund_count": target_fund_count})
        ov = compute_overlap_analysis(self.funds, self.weights)
        opt = optimize_consolidated_portfolio(self.funds, self.weights, target_fund_count=target_fund_count)
        return {
            "avg_weighted_overlap_pct": ov["avg_weighted_overlap_pct"],
            "top_overlapping_pairs": [
                {
                    "fund_a": p["fund_a_name"],
                    "fund_b": p["fund_b_name"],
                    "overlap_pct": p["overlap_pct"],
                    "shared_stock_count": p["shared_stock_count"],
                    "avg_ter_pct": p["avg_ter_pct"],
                    "top_shared_stocks": p["top_shared_stocks"][:5],
                }
                for p in ov["all_pairs"][:8]
            ],
            "consolidation_plan": opt,
        }

    def get_performance_and_xirr(
        self, mode: str = "sip", amount_inr: float = 25000.0, years: int = 5
    ) -> dict:
        """Compute exact CAGR, Sharpe, Sortino, Max Drawdown, Alpha, Beta, and Cashflow XIRR vs Benchmark."""
        self._log("get_performance_and_xirr", {"mode": mode, "amount_inr": amount_inr, "years": years})
        bench_col = f"bench_{self.benchmark_id}"
        series_map = {f.fund_id: self.nav_panel[f.fund_id].dropna() for f in self.funds if f.fund_id in self.nav_panel}
        series_map["__bench__"] = self.nav_panel[bench_col].dropna()
        aligned = align_nav_matrix(series_map)
        port_idx = build_portfolio_nav_index(aligned.drop(columns=["__bench__"]), self.weights)
        bench_idx = aligned["__bench__"]

        risk = compute_risk_metrics(port_idx, bench_idx)
        roll_1y = compute_rolling_returns(port_idx, bench_idx, window_years=1)
        roll_3y = compute_rolling_returns(port_idx, bench_idx, window_years=3)
        xirr = simulate_cashflow_xirr(
            port_idx,
            bench_idx,
            mode="lump_sum" if mode == "lump_sum" else "sip",
            amount_inr=amount_inr,
            years=years,
        )
        return {
            "benchmark_id": self.benchmark_id,
            "risk_metrics": risk,
            "rolling_1y_beat_rate_pct": roll_1y.get("beat_rate"),
            "rolling_3y_beat_rate_pct": roll_3y.get("beat_rate"),
            "xirr_summary": {k: v for k, v in xirr.items() if k != "timeline"},
        }

    def search_stock_exposure(self, stock_query: str) -> dict:
        """Find combined exposure and fund-by-fund breakdown for stocks matching stock_query."""
        self._log("search_stock_exposure", {"stock_query": stock_query})
        lt = compute_lookthrough_analysis(self.funds, self.weights, self.benchmark_sectors)
        q = stock_query.strip().lower()
        matches = [
            s for s in lt["stocks"] if q in s["name"].lower() or q in s["isin"].lower()
        ][:8]
        return {"query": stock_query, "matches": matches}

    def simulate_weight_change(self, new_weights_json: str) -> dict:
        """Simulate a hypothetical reallocation. Pass JSON object mapping fund_id -> percentage weight (e.g. '{\"ppfas_flexi\": 40, \"axis_large\": 0}')."""
        self._log("simulate_weight_change", {"new_weights_json": new_weights_json})
        try:
            overrides = json.loads(new_weights_json)
        except Exception as e:
            return {"error": f"Invalid JSON weights: {e}"}

        updated = {k: v * 100.0 for k, v in self.weights.items()}
        for k, v in overrides.items():
            if k in updated:
                updated[k] = max(0.0, float(v))
        new_norm = normalize_weights([f.fund_id for f in self.funds], updated)

        lt_old = compute_lookthrough_analysis(self.funds, self.weights, self.benchmark_sectors)
        lt_new = compute_lookthrough_analysis(self.funds, new_norm, self.benchmark_sectors)

        bench_col = f"bench_{self.benchmark_id}"
        series_map = {f.fund_id: self.nav_panel[f.fund_id].dropna() for f in self.funds if f.fund_id in self.nav_panel}
        series_map["__bench__"] = self.nav_panel[bench_col].dropna()
        aligned = align_nav_matrix(series_map)
        nav_cols = aligned.drop(columns=["__bench__"])
        risk_old = compute_risk_metrics(build_portfolio_nav_index(nav_cols, self.weights), aligned["__bench__"])
        risk_new = compute_risk_metrics(build_portfolio_nav_index(nav_cols, new_norm), aligned["__bench__"])

        return {
            "new_weights_pct": lt_new["weights_pct"],
            "ter_change_pct": {
                "before": lt_old["weighted_expense_ratio_pct"],
                "after": lt_new["weighted_expense_ratio_pct"],
            },
            "unique_stocks": {
                "before": lt_old["total_unique_stocks"],
                "after": lt_new["total_unique_stocks"],
            },
            "top_5_stocks_after": [
                {"name": s["name"], "weight_pct": s["combined_weight_pct"]} for s in lt_new["stocks"][:5]
            ],
            "market_cap_after": lt_new["market_cap"],
            "risk_comparison": {
                "before": {k: risk_old.get(k) for k in ("cagr_3y_pct", "cagr_5y_pct", "sharpe", "max_drawdown_pct", "beta")},
                "after": {k: risk_new.get(k) for k in ("cagr_3y_pct", "cagr_5y_pct", "sharpe", "max_drawdown_pct", "beta")},
            },
        }


def _deterministic_copilot_reply(question: str, tools: PortfolioTools) -> str:
    """Fallback grounded advisor when no Gemini API key is active."""
    import re

    q = question.lower()
    summary = tools.get_portfolio_summary()

    # Handle What-If exit / rebalance / shift prompts deterministically
    if any(k in q for k in ("what if", "what happens", "exit", "replace", "shift", "rebalance", "put ")):
        aliases = {
            "ppfas_flexi": ["parag parikh", "ppfas", "flexi"],
            "sbi_large": ["sbi large", "sbi bluechip"],
            "axis_large": ["axis large", "axis bluechip"],
            "icici_value": ["icici", "value discovery", "icici value"],
            "mirae_large_mid": ["mirae", "emerging bluechip"],
            "hdfc_mid": ["hdfc mid"],
            "kotak_mid": ["kotak mid", "kotak emerging"],
            "motilal_mid": ["motilal", "motilal mid"],
            "nippon_small": ["nippon", "nippon small"],
            "quant_small": ["quant", "quant small"],
        }
        overrides: dict[str, float] = {}
        # Check clauses separated by 'and' / ',' so "exit A & B and put 25% into C" parses cleanly
        clauses = re.split(r"\band\b|,|;", q)
        for clause in clauses:
            pct_match = re.search(r"(\d+(?:\.\d+)?)\s*%", clause)
            is_exit = any(w in clause for w in ("exit", "drop", "remove", "sell", "zero"))
            for fid, kws in aliases.items():
                if any(kw in clause for kw in kws):
                    if is_exit and not pct_match:
                        overrides[fid] = 0.0
                    elif pct_match:
                        overrides[fid] = float(pct_match.group(1))

        # Handle "exit A & B" in one clause
        if not overrides:
            for fid, kws in aliases.items():
                if any(kw in q for kw in kws):
                    if any(w in q for w in ("exit", "drop", "remove")):
                        overrides[fid] = 0.0

        if overrides:
            sim = tools.simulate_weight_change(json.dumps(overrides))
            if "error" not in sim:
                rc = sim["risk_comparison"]
                bef, aft = rc["before"], rc["after"]
                mcap_str = " | ".join(f"**{m['bucket']}**: {m['weight_pct']}%" for m in sim["market_cap_after"])
                top3 = ", ".join(f"**{s['name']}** ({s['weight_pct']}%)" for s in sim["top_5_stocks_after"][:3])
                return (
                    f"### What-If Rebalancing Simulation\n\n"
                    f"- **Unique Stocks:** **{sim['unique_stocks']['before']}** → **{sim['unique_stocks']['after']}**\n"
                    f"- **Weighted Expense Ratio:** **{sim['ter_change_pct']['before']}%** → **{sim['ter_change_pct']['after']}%**\n"
                    f"- **3Y / 5Y CAGR:** **{bef.get('cagr_3y_pct')}% / {bef.get('cagr_5y_pct')}%** → **{aft.get('cagr_3y_pct')}% / {aft.get('cagr_5y_pct')}%**\n"
                    f"- **Sharpe / Max Drawdown:** **{bef.get('sharpe')} / {bef.get('max_drawdown_pct')}%** → **{aft.get('sharpe')} / {aft.get('max_drawdown_pct')}%**\n"
                    f"- **New Top 3 Stocks:** {top3}\n"
                    f"- **New Market-Cap Mix:** {mcap_str}"
                )

    if any(k in q for k in ("overlap", "consolidat", "simplif", "reduce", "trim", "redundant", "drop", "fee", "ter")):
        ov = tools.get_overlap_and_consolidation(5)
        top_pair = ov["top_overlapping_pairs"][0]
        opt = ov["consolidation_plan"]
        rec_lines = "\n".join(
            f"- **{r['scheme_name']}**: `{r['recommended_weight_pct']}%` (TER {r['expense_ratio_pct']}%)"
            for r in opt["recommended_funds"]
        )
        return (
            f"### Overlap & Consolidation Analysis\n\n"
            f"- **Highest Pairwise Overlap:** **{top_pair['fund_a']}** vs **{top_pair['fund_b']}** share **{top_pair['overlap_pct']}%** weight across **{top_pair['shared_stock_count']}** common stocks.\n"
            f"- **Average Portfolio Overlap:** **{ov['avg_weighted_overlap_pct']}%** across all active pairs.\n\n"
            f"#### Style-Balanced 10 → {opt['target_fund_count']} Fund Consolidation\n"
            f"Retains **{opt['exposure_retention_cosine_pct']}%** of your exact look-through stock exposure while adjusting weighted TER from "
            f"**{opt['current_weighted_ter_pct']}%** to **{opt['optimized_weighted_ter_pct']}%** (**{opt['ter_savings_bps']} bps** saved):\n"
            f"{rec_lines}"
        )

    if any(k in q for k in ("xirr", "sip", "return", "sharpe", "drawdown", "risk", "alpha", "beta", "benchmark")):
        perf = tools.get_performance_and_xirr()
        rm = perf["risk_metrics"]
        xr = perf["xirr_summary"]
        return (
            f"### Risk, Return & XIRR vs Benchmark ({perf['benchmark_id'].upper()})\n\n"
            f"- **CAGR (1Y / 3Y / 5Y):** **{rm.get('cagr_1y_pct')}% / {rm.get('cagr_3y_pct')}% / {rm.get('cagr_5y_pct')}%** "
            f"vs Benchmark **{rm.get('benchmark_cagr_1y_pct')}% / {rm.get('benchmark_cagr_3y_pct')}% / {rm.get('benchmark_cagr_5y_pct')}%**\n"
            f"- **5Y Monthly ₹25,000 SIP XIRR:** **{xr.get('portfolio_xirr_pct')}%** vs Benchmark **{xr.get('benchmark_xirr_pct')}%** "
            f"(Wealth Alpha: **₹{xr.get('wealth_alpha_inr'):,.0f}**)\n"
            f"- **Risk Ratios:** Sharpe **{rm.get('sharpe')}** (Bench {rm.get('benchmark_sharpe')}), Sortino **{rm.get('sortino')}**, "
            f"Beta **{rm.get('beta')}**, Jensen's Alpha **{rm.get('jensen_alpha_pct')}%**, Max Drawdown **{rm.get('max_drawdown_pct')}%**."
        )

    if any(k in q for k in ("sector", "stress", "crash", "banking", "tech", "it")):
        sec_data = tools.get_sector_and_stress_breakdown()
        top_secs = ", ".join(f"**{s['sector']}** ({s['portfolio_pct']}%)" for s in sec_data["sectors"][:4])
        worst = min(sec_data["stress_scenarios"], key=lambda x: x["estimated_portfolio_impact_pct"])
        return (
            f"### Sector Exposure & Stress Test\n\n"
            f"- **Top Sectors:** {top_secs}\n"
            f"- **Largest Stress Scenario:** **{worst['title']}** → estimated **{worst['estimated_portfolio_impact_pct']}%** portfolio impact.\n"
            f"- **Top Holding:** **{summary['top_10_stocks'][0]['name']}** at **{summary['top_10_stocks'][0]['combined_weight_pct']}%** "
            f"(held across {summary['top_10_stocks'][0]['fund_count']} funds)."
        )

    # Check if user asked about a specific stock name
    words = [w.strip("?,.") for w in question.split() if len(w.strip("?,.")) >= 3]
    for w in words:
        if w.lower() not in ("what", "how", "much", "which", "fund", "funds", "stock", "stocks", "have", "this", "that", "with", "exposure", "portfolio"):
            res = tools.search_stock_exposure(w)
            if res["matches"]:
                m = res["matches"][0]
                holders = ", ".join(f"{c['scheme_name']} ({c['stock_in_fund_pct']}%)" for c in m["contributors"][:5])
                return (
                    f"### Stock Look-Through: {m['name']} (`{m['isin']}`)\n\n"
                    f"- **Combined Portfolio Exposure:** **{m['combined_weight_pct']}%** ({m['sector']}, {m['market_cap']})\n"
                    f"- **Held by {m['fund_count']} funds:** {holders}"
                )

    top3 = ", ".join(f"**{s['name']}** ({s['combined_weight_pct']}%)" for s in summary["top_10_stocks"][:3])
    mcap = ", ".join(f"{m['bucket']}: **{m['weight_pct']}%**" for m in summary["market_cap"])
    return (
        f"### Portfolio Look-Through Summary\n\n"
        f"- **Breadth:** **{summary['total_unique_stocks']}** unique stocks (**{summary['effective_number_of_stocks']}** effective holdings) across **{summary['active_fund_count']}** funds; weighted TER **{summary['weighted_expense_ratio_pct']}%**.\n"
        f"- **Top 3 Combined Holdings:** {top3}\n"
        f"- **Look-Through Market Cap:** {mcap}"
    )


def ask_copilot(
    question: str,
    snapshot: dict,
    nav_panel: pd.DataFrame,
    weights: dict[str, float],
    benchmark_id: str = "nifty500",
    api_key: str | None = None,
) -> dict:
    """Answer user portfolio questions using live Python analytics tools via Gemini 2.5 Flash."""
    funds = build_fund_snapshots(snapshot)
    tools_obj = PortfolioTools(
        funds=funds,
        nav_panel=nav_panel,
        weights=weights,
        benchmark_id=benchmark_id,
        benchmark_sectors=snapshot.get("benchmark_sectors_pct", {}),
    )

    client = get_gemini_client(api_key)
    if client is None:
        answer = _deterministic_copilot_reply(question, tools_obj)
        return {
            "answer": answer,
            "mode": "deterministic-advisor",
            "tools_called": tools_obj.calls_made,
        }

    tool_fns: list[Callable] = [
        tools_obj.get_portfolio_summary,
        tools_obj.get_sector_and_stress_breakdown,
        tools_obj.get_overlap_and_consolidation,
        tools_obj.get_performance_and_xirr,
        tools_obj.search_stock_exposure,
        tools_obj.simulate_weight_change,
    ]
    fn_map = {fn.__name__: fn for fn in tool_fns}

    fund_id_list = ", ".join(f"{f.fund_id} ({f.scheme_name})" for f in funds)
    system_instruction = (
        "You are an institutional Indian Mutual Fund Portfolio Analyst (CFA/quant style). "
        "NEVER guess or invent any percentage, stock weight, XIRR, CAGR, or Sharpe ratio. "
        "ALWAYS call the provided Python tools to compute exact figures from the verified November 2026 AMC disclosures and AMFI NAV history. "
        f"Available fund_ids for simulate_weight_change: {fund_id_list}. "
        "Keep answers concise, crisp, data-cited, and highlight actionable portfolio decisions."
    )

    contents: list = [types.Content(role="user", parts=[types.Part.from_text(text=question)])]
    try:
        for _ in range(5):
            resp = client.models.generate_content(
                model=DEFAULT_GEMINI_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    tools=tool_fns,
                    temperature=0.15,
                ),
            )
            if not resp.function_calls:
                return {
                    "answer": resp.text or "No response generated.",
                    "mode": DEFAULT_GEMINI_MODEL,
                    "tools_called": tools_obj.calls_made,
                }

            model_content = resp.candidates[0].content
            contents.append(model_content)
            fn_responses = []
            for fc in resp.function_calls:
                fn = fn_map.get(fc.name)
                args = dict(fc.args) if fc.args else {}
                result = fn(**args) if fn else {"error": f"Unknown tool {fc.name}"}
                fn_responses.append(
                    types.Part.from_function_response(
                        name=fc.name,
                        response={"result": result},
                    )
                )
            contents.append(types.Content(role="tool", parts=fn_responses))
    except Exception as exc:
        fallback = _deterministic_copilot_reply(question, tools_obj)
        return {
            "answer": f"{fallback}\n\n*(Gemini fallback triggered: {exc})*",
            "mode": "deterministic-fallback",
            "tools_called": tools_obj.calls_made,
        }

    return {
        "answer": _deterministic_copilot_reply(question, tools_obj),
        "mode": "deterministic-fallback",
        "tools_called": tools_obj.calls_made,
    }
