"""Fetch daily historical NAV series for all 10 funds and benchmarks via MFAPI (AMFI data)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pandas as pd

from backend.config import BENCHMARKS, DATA_PROCESSED_DIR, FUND_UNIVERSE


def fetch_scheme_nav_series(scheme_code: str, years: int = 6) -> pd.Series:
    """Fetch daily NAV history for one AMFI scheme code."""
    url = f"https://api.mfapi.in/mf/{scheme_code}"
    resp = httpx.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    resp.raise_for_status()
    payload = resp.json()
    rows = payload.get("data", [])
    if not rows:
        return pd.Series(dtype=float, name=scheme_code)

    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    df = df.dropna(subset=["date", "nav"]).sort_values("date")
    df = df.drop_duplicates(subset=["date"], keep="last")

    cutoff = df["date"].max() - pd.DateOffset(years=years)
    df = df[df["date"] >= cutoff]
    s = df.set_index("date")["nav"]
    s.name = scheme_code
    return s


def build_nav_cache(output_path: Path | None = None) -> pd.DataFrame:
    """Fetch and cache aligned daily NAV panel for all 10 funds + Nifty 500/50 TRI benchmarks."""
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    out = output_path or (DATA_PROCESSED_DIR / "nav_history.csv.gz")

    series_map: dict[str, pd.Series] = {}
    meta: dict[str, dict] = {}

    for fund in FUND_UNIVERSE:
        s = fetch_scheme_nav_series(fund.scheme_code)
        series_map[fund.fund_id] = s
        meta[fund.fund_id] = {
            "scheme_code": fund.scheme_code,
            "scheme_name": fund.scheme_name,
            "start_date": s.index.min().strftime("%Y-%m-%d") if not s.empty else None,
            "end_date": s.index.max().strftime("%Y-%m-%d") if not s.empty else None,
            "points": int(len(s)),
        }

    for key, b in BENCHMARKS.items():
        s = fetch_scheme_nav_series(b["scheme_code"])
        col = f"bench_{key}"
        series_map[col] = s
        meta[col] = {
            "scheme_code": b["scheme_code"],
            "scheme_name": b["name"],
            "start_date": s.index.min().strftime("%Y-%m-%d") if not s.empty else None,
            "end_date": s.index.max().strftime("%Y-%m-%d") if not s.empty else None,
            "points": int(len(s)),
        }

    panel = pd.DataFrame(series_map).sort_index()
    panel.index.name = "date"
    panel.to_csv(out, compression="gzip")

    (DATA_PROCESSED_DIR / "nav_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return panel


def load_nav_panel() -> pd.DataFrame:
    path = DATA_PROCESSED_DIR / "nav_history.csv.gz"
    if path.exists():
        df = pd.read_csv(path, parse_dates=["date"], index_col="date")
        return df.sort_index()
    return build_nav_cache(path)
