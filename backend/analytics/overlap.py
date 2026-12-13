"""Deterministic fund overlap matrix, fee-waste detection, and portfolio consolidation optimizer."""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations

import numpy as np
from scipy.optimize import minimize

from backend.analytics.lookthrough import FundSnapshot, normalize_weights


def _equity_vector(fund: FundSnapshot) -> tuple[dict[str, float], dict[str, str]]:
    """Aggregate equity holdings per canonical ISIN inside one fund."""
    vec: dict[str, float] = defaultdict(float)
    names: dict[str, str] = {}
    for h in fund.holdings:
        if h.asset_class not in ("Equity", "International Equity"):
            continue
        key = h.isin.strip().upper() if h.isin and h.isin.strip() not in ("", "-", "N/A") else f"NAME:{h.name.upper()}"
        vec[key] += h.pct_nav
        names[key] = h.name
    return dict(vec), names


def compute_overlap_analysis(
    funds: list[FundSnapshot],
    weights: dict[str, float] | None = None,
) -> dict:
    """Compute pairwise holdings overlap, Jaccard similarity, cosine similarity, and fee-waste alerts."""
    vecs: dict[str, dict[str, float]] = {}
    stock_names: dict[str, str] = {}
    for f in funds:
        v, names = _equity_vector(f)
        vecs[f.fund_id] = v
        stock_names.update(names)

    n = len(funds)
    matrix_pct: list[list[float]] = [[0.0] * n for _ in range(n)]
    jaccard_pct: list[list[float]] = [[0.0] * n for _ in range(n)]
    pair_details: list[dict] = []

    for i in range(n):
        fi = funds[i]
        vi = vecs[fi.fund_id]
        keys_i = set(vi.keys())
        norm_i = float(np.sqrt(sum(val * val for val in vi.values())))
        for j in range(i, n):
            fj = funds[j]
            vj = vecs[fj.fund_id]
            keys_j = set(vj.keys())
            shared = keys_i & keys_j
            union = keys_i | keys_j

            if i == j:
                ov = round(sum(vi.values()), 2)
                jac = 100.0
                cos = 100.0
            else:
                ov = round(sum(min(vi[k], vj[k]) for k in shared), 2)
                jac = round((len(shared) / len(union) * 100.0) if union else 0.0, 1)
                norm_j = float(np.sqrt(sum(val * val for val in vj.values())))
                dot = sum(vi[k] * vj[k] for k in shared)
                cos = round((dot / (norm_i * norm_j) * 100.0) if (norm_i > 0 and norm_j > 0) else 0.0, 1)

            matrix_pct[i][j] = ov
            matrix_pct[j][i] = ov
            jaccard_pct[i][j] = jac
            jaccard_pct[j][i] = jac

            if i < j:
                shared_stocks = sorted(
                    [
                        {
                            "isin": k,
                            "name": stock_names.get(k, k),
                            "fund_a_pct": round(vi[k], 2),
                            "fund_b_pct": round(vj[k], 2),
                            "overlap_pct": round(min(vi[k], vj[k]), 2),
                        }
                        for k in shared
                    ],
                    key=lambda x: x["overlap_pct"],
                    reverse=True,
                )
                avg_ter = round((fi.expense_ratio + fj.expense_ratio) / 2.0, 2)
                pair_details.append(
                    {
                        "fund_a_id": fi.fund_id,
                        "fund_a_name": fi.scheme_name,
                        "fund_b_id": fj.fund_id,
                        "fund_b_name": fj.scheme_name,
                        "overlap_pct": ov,
                        "jaccard_pct": jac,
                        "cosine_pct": cos,
                        "shared_stock_count": len(shared),
                        "avg_ter_pct": avg_ter,
                        "redundancy_flag": ov >= 30.0,
                        "top_shared_stocks": shared_stocks[:10],
                    }
                )

    pair_details.sort(key=lambda x: x["overlap_pct"], reverse=True)

    # Portfolio-level average pairwise overlap weighted by allocation
    norm_w = normalize_weights([f.fund_id for f in funds], weights)
    weighted_pair_sum = 0.0
    pair_weight_denom = 0.0
    for i in range(n):
        for j in range(i + 1, n):
            pw = norm_w[funds[i].fund_id] * norm_w[funds[j].fund_id]
            weighted_pair_sum += pw * matrix_pct[i][j]
            pair_weight_denom += pw
    avg_weighted_overlap = round(
        weighted_pair_sum / pair_weight_denom if pair_weight_denom > 0 else 0.0, 2
    )

    return {
        "funds": [{"fund_id": f.fund_id, "scheme_name": f.scheme_name, "amc": f.amc} for f in funds],
        "overlap_matrix_pct": matrix_pct,
        "jaccard_matrix_pct": jaccard_pct,
        "avg_weighted_overlap_pct": avg_weighted_overlap,
        "high_overlap_pairs": [p for p in pair_details if p["overlap_pct"] >= 25.0],
        "all_pairs": pair_details,
    }


def optimize_consolidated_portfolio(
    funds: list[FundSnapshot],
    current_weights: dict[str, float] | None = None,
    target_fund_count: int = 5,
    ter_penalty: float = 0.35,
) -> dict:
    """Find the best K-fund subset & weights preserving look-through stock exposure while cutting TER & clutter."""
    if len(funds) <= 1:
        return {}

    k = max(2, min(target_fund_count, len(funds)))
    norm_w = normalize_weights([f.fund_id for f in funds], current_weights)

    vecs = {}
    all_keys: set[str] = set()
    for f in funds:
        v, _ = _equity_vector(f)
        vecs[f.fund_id] = v
        all_keys.update(v.keys())
    key_list = sorted(all_keys)
    key_idx = {key: idx for idx, key in enumerate(key_list)}

    # Build matrix M of shape (n_funds, n_stocks) and cap-mix matrix C of shape (n_funds, 4)
    cap_buckets = ["Large Cap", "Mid Cap", "Small Cap", "International"]
    cap_idx = {b: idx for idx, b in enumerate(cap_buckets)}
    m = np.zeros((len(funds), len(key_list)), dtype=float)
    c_mat = np.zeros((len(funds), len(cap_buckets)), dtype=float)
    ters = np.zeros(len(funds), dtype=float)
    w_cur = np.zeros(len(funds), dtype=float)
    for i, f in enumerate(funds):
        ters[i] = f.expense_ratio
        w_cur[i] = norm_w[f.fund_id]
        for stock_key, pct in vecs[f.fund_id].items():
            m[i, key_idx[stock_key]] = pct
        for h in f.holdings:
            if h.market_cap in cap_idx:
                c_mat[i, cap_idx[h.market_cap]] += h.pct_nav

    target_exposure = w_cur @ m
    target_cap = w_cur @ c_mat
    target_norm = float(np.linalg.norm(target_exposure))
    target_cap_norm = float(np.linalg.norm(target_cap))
    current_ter = float(w_cur @ ters)

    best_score = float("inf")
    best_indices: tuple[int, ...] | None = None
    best_sub_w: np.ndarray | None = None
    best_cosine = 0.0

    # Combinatorial search + convex weight solve preserving stock breadth AND Large/Mid/Small balance
    for idx_tuple in combinations(range(len(funds)), k):
        sub_m = m[list(idx_tuple), :]
        sub_c = c_mat[list(idx_tuple), :]
        sub_ters = ters[list(idx_tuple)]
        w0 = np.full(k, 1.0 / k)

        def objective(w: np.ndarray) -> float:
            diff_stock = (w @ sub_m) - target_exposure
            diff_cap = (w @ sub_c) - target_cap
            rel_stock_err = float(np.sum(diff_stock**2)) / max(target_norm**2, 1e-6)
            rel_cap_err = float(np.sum(diff_cap**2)) / max(target_cap_norm**2, 1e-6)
            ter_cost = float(w @ sub_ters) * ter_penalty
            return rel_stock_err + 0.65 * rel_cap_err + 0.05 * ter_cost

        res = minimize(
            objective,
            w0,
            method="SLSQP",
            bounds=[(0.05, 0.50)] * k,
            constraints={"type": "eq", "fun": lambda w: float(np.sum(w) - 1.0)},
            options={"maxiter": 60, "ftol": 1e-7},
        )
        w_sol = res.x if res.success else w0
        w_sol = np.maximum(0.0, w_sol)
        w_sol = w_sol / w_sol.sum()

        approx = w_sol @ sub_m
        approx_cap = w_sol @ sub_c
        approx_norm = float(np.linalg.norm(approx))
        cos_sim = (
            float((approx @ target_exposure) / (approx_norm * target_norm))
            if approx_norm > 0 and target_norm > 0
            else 0.0
        )
        score = (
            float(np.sum((approx - target_exposure) ** 2)) / max(target_norm**2, 1e-6)
            + 0.65 * float(np.sum((approx_cap - target_cap) ** 2)) / max(target_cap_norm**2, 1e-6)
            + 0.04 * float(w_sol @ sub_ters)
        )

        if score < best_score:
            best_score = score
            best_indices = idx_tuple
            best_sub_w = w_sol
            best_cosine = cos_sim

    if best_indices is None or best_sub_w is None:
        return {}

    new_ter = float(best_sub_w @ ters[list(best_indices)])
    recommended = [
        {
            "fund_id": funds[idx].fund_id,
            "scheme_name": funds[idx].scheme_name,
            "category": funds[idx].category,
            "expense_ratio_pct": funds[idx].expense_ratio,
            "current_weight_pct": round(norm_w[funds[idx].fund_id] * 100.0, 2),
            "recommended_weight_pct": round(float(best_sub_w[pos]) * 100.0, 2),
        }
        for pos, idx in enumerate(best_indices)
    ]
    recommended.sort(key=lambda x: x["recommended_weight_pct"], reverse=True)

    dropped = [
        {
            "fund_id": funds[i].fund_id,
            "scheme_name": funds[i].scheme_name,
            "category": funds[i].category,
            "expense_ratio_pct": funds[i].expense_ratio,
        }
        for i in range(len(funds))
        if i not in best_indices
    ]

    return {
        "original_fund_count": len(funds),
        "target_fund_count": k,
        "exposure_retention_cosine_pct": round(best_cosine * 100.0, 2),
        "current_weighted_ter_pct": round(current_ter, 3),
        "optimized_weighted_ter_pct": round(new_ter, 3),
        "ter_savings_bps": round((current_ter - new_ter) * 100.0, 1),
        "recommended_funds": recommended,
        "dropped_funds": dropped,
    }
