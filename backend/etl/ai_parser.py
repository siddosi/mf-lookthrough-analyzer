"""Schema-adaptive Excel portfolio disclosure parser (Gemini 2.5 Flash + deterministic verifier)."""

from __future__ import annotations

import io
import json
import re
from typing import Literal

import openpyxl
import xlrd
from pydantic import BaseModel, Field

from backend.ai.llm_client import generate_structured, resolve_api_key
from backend.etl.normalize import ISIN_RE, canonicalize_sector, classify_market_cap


class SheetSchemaSpec(BaseModel):
    header_row_idx: int = Field(description="0-based row index containing column headers like ISIN and % to NAV.")
    name_col_idx: int = Field(description="0-based column index of the security / instrument name.")
    isin_col_idx: int = Field(description="0-based column index of the 12-character ISIN code.")
    industry_col_idx: int = Field(description="0-based column index of the Industry or Rating column.")
    pct_nav_col_idx: int = Field(description="0-based column index of the % to NAV / % to Net Assets / % to AUM column.")
    value_lakhs_col_idx: int | None = Field(default=None, description="0-based column index of Market Value in Rs. Lakhs.")
    pct_format: Literal["decimal_0_to_1", "percent_0_to_100"] = Field(
        description="Whether % to NAV is stored as 0.0859 (decimal_0_to_1) or 8.59 (percent_0_to_100)."
    )


def _read_sheet_rows(file_bytes: bytes, sheet_name: str | None = None) -> tuple[str, list[list]]:
    """Read raw rows preserving exact 0-based column indices regardless of .xls vs .xlsx extension."""
    is_xlsx = file_bytes[:2] == b"PK"
    if is_xlsx:
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
        chosen = sheet_name if (sheet_name and sheet_name in wb.sheetnames) else _pick_best_sheet(wb.sheetnames)
        ws = wb[chosen]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        wb.close()
        return chosen, rows

    wb = xlrd.open_workbook(file_contents=file_bytes, on_demand=True)
    names = wb.sheet_names()
    chosen = sheet_name if (sheet_name and sheet_name in names) else _pick_best_sheet(names)
    ws = wb.sheet_by_name(chosen)
    rows = [[ws.cell_value(r, c) for c in range(ws.ncols)] for r in range(ws.nrows)]
    return chosen, rows


def _pick_best_sheet(sheet_names: list[str]) -> str:
    for s in sheet_names:
        if s.lower() not in ("index", "summary", "contents", "disclaimer"):
            return s
    return sheet_names[0]


def _parse_float(val) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip()
    if not s or s.lower() in ("nil", "na", "n.a.", "-", "^", "$0.00%", "0.00%"):
        if "0.00%" in s:
            return 0.0
        return None
    s = s.replace("$", "").replace("%", "").replace(",", "").replace("#", "").replace("*", "").replace("^", "").replace("@", "").strip()
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    try:
        return float(s)
    except ValueError:
        return None


def _infer_schema_deterministic(rows: list[list]) -> SheetSchemaSpec:
    """Detect header row and column positions deterministically from AMC disclosure table structure."""
    header_row_idx = 0
    best_score = -1

    for i, row in enumerate(rows[:30]):
        cells = [str(c).strip().lower() if c is not None else "" for c in row]
        score = 0
        joined = " ".join(cells)
        if "isin" in joined:
            score += 3
        if any(k in joined for k in ("name of the instrument", "name of instrument", "instrument name", "company/issuer")):
            score += 3
        if any(k in joined for k in ("% to nav", "% to net", "% to aum", "percentage to net")):
            score += 3
        if any(k in joined for k in ("industry", "rating")):
            score += 2
        if "quantity" in joined:
            score += 1
        if score > best_score:
            best_score = score
            header_row_idx = i

    hdr = [str(c).strip().lower() if c is not None else "" for c in rows[header_row_idx]]
    isin_col = name_col = ind_col = pct_col = val_col = None

    for c_idx, h in enumerate(hdr):
        if not h:
            continue
        if "isin" in h and isin_col is None:
            isin_col = c_idx
        elif any(k in h for k in ("instrument", "company", "issuer")) and name_col is None:
            name_col = c_idx
        elif any(k in h for k in ("industry", "sector", "rating")) and "sector / rating" not in h and ind_col is None:
            ind_col = c_idx
        elif any(k in h for k in ("% to nav", "% to net", "% to aum")) and pct_col is None:
            pct_col = c_idx
        elif any(k in h for k in ("market value", "fair value", "exposure/market")) and val_col is None:
            val_col = c_idx

    # Validate / refine column indices against actual data rows (handles hidden leading code cols or merged headers)
    sample_rows = rows[header_row_idx + 1 : header_row_idx + 40]
    if isin_col is None or not any(
        len(r) > isin_col and ISIN_RE.match(str(r[isin_col] or "").strip().upper()) for r in sample_rows
    ):
        for r in sample_rows:
            for c_idx, cell in enumerate(r):
                if ISIN_RE.match(str(cell or "").strip().upper()):
                    isin_col = c_idx
                    break
            if isin_col is not None:
                break

    isin_col = isin_col if isin_col is not None else 2
    name_col = name_col if name_col is not None else (1 if isin_col != 1 else 2)
    ind_col = ind_col if ind_col is not None else max(isin_col, name_col) + 1
    pct_col = pct_col if pct_col is not None else ind_col + 3

    # Verify name_col actually contains text names in data rows (handles merged Excel header cells like Kotak B:C)
    isin_sample_rows = [
        r for r in sample_rows
        if len(r) > isin_col and ISIN_RE.match(str(r[isin_col] or "").strip().upper())
    ]
    if isin_sample_rows:
        def _alpha_hits(col_idx: int) -> int:
            return sum(
                1
                for r in isin_sample_rows
                if len(r) > col_idx and r[col_idx] is not None and len(str(r[col_idx]).strip()) >= 3
            )

        if _alpha_hits(name_col) < max(1, len(isin_sample_rows) // 2):
            max_cols = max(len(r) for r in isin_sample_rows)
            candidates = [
                c for c in range(min(max_cols, 6))
                if c not in (isin_col, ind_col, pct_col)
            ]
            if candidates:
                best_name_col = max(candidates, key=_alpha_hits)
                if _alpha_hits(best_name_col) > _alpha_hits(name_col):
                    name_col = best_name_col

    # Verify pct_col actually holds numbers in the first data rows
    sample_pcts = []
    for r in sample_rows:
        if len(r) > isin_col and ISIN_RE.match(str(r[isin_col] or "").strip().upper()):
            if len(r) > pct_col:
                v = _parse_float(r[pct_col])
                if v is not None:
                    sample_pcts.append(abs(v))

    avg_pct = sum(sample_pcts) / len(sample_pcts) if sample_pcts else 1.0
    pct_format: Literal["decimal_0_to_1", "percent_0_to_100"] = (
        "decimal_0_to_1" if avg_pct < 0.35 else "percent_0_to_100"
    )

    return SheetSchemaSpec(
        header_row_idx=header_row_idx,
        name_col_idx=name_col,
        isin_col_idx=isin_col,
        industry_col_idx=ind_col,
        pct_nav_col_idx=pct_col,
        value_lakhs_col_idx=val_col,
        pct_format=pct_format,
    )


def _infer_schema_with_ai(rows: list[list], api_key: str | None = None) -> tuple[SheetSchemaSpec, str]:
    """Use Gemini 2.5 Flash structured output to map sheet columns, verified deterministically."""
    det = _infer_schema_deterministic(rows)
    if not resolve_api_key(api_key):
        return det, "deterministic-verifier"

    preview_lines = []
    for i, r in enumerate(rows[:22]):
        indexed = [(c, str(v)[:45]) for c, v in enumerate(r[:10]) if v is not None and str(v).strip() != ""]
        if indexed:
            preview_lines.append(f"row {i}: {indexed}")

    prompt = (
        "Inspect these first rows of an Indian mutual fund monthly portfolio Excel sheet. "
        "Each tuple is (0_based_col_index, cell_value). Ignore side-by-side summary tables to the right of '% to Net Assets'. "
        "Identify the main holdings table schema.\n\n" + "\n".join(preview_lines)
    )
    try:
        ai_spec = generate_structured(prompt, SheetSchemaSpec, api_key=api_key)
        if ai_spec is not None:
            # Verify AI ISIN column against actual rows so hallucinations cannot slip through
            sample_rows = rows[ai_spec.header_row_idx + 1 : ai_spec.header_row_idx + 35]
            isin_hits = sum(
                1
                for r in sample_rows
                if len(r) > ai_spec.isin_col_idx
                and ISIN_RE.match(str(r[ai_spec.isin_col_idx] or "").strip().upper())
            )
            if isin_hits >= 2:
                return ai_spec, "gemini-2.5-flash"
    except Exception:
        pass
    return det, "deterministic-verifier"


def parse_amc_sheet(
    file_bytes: bytes,
    sheet_name: str | None,
    isin_master: dict[str, dict],
    api_key: str | None = None,
) -> dict:
    """Parse an official AMC portfolio Excel sheet into normalized holdings with checksum validation."""
    chosen_sheet, rows = _read_sheet_rows(file_bytes, sheet_name)
    schema, mapping_source = _infer_schema_with_ai(rows, api_key=api_key)

    section: Literal["equity", "foreign_equity", "reit", "debt", "cash_mm", "derivatives"] = "equity"
    holdings: list[dict] = []

    stop_markers = (
        "grand total",
        "total net assets",
        "portfolio classification",
        "quantitative indicators",
        "sip investment performance",
        "this product is suitable",
        "scheme riskometer",
        "notes:",
        "1. total value provided",
    )

    for r_idx in range(schema.header_row_idx + 1, len(rows)):
        row = rows[r_idx]
        # Only inspect up to main table columns (prevents side-by-side summary tables like Motilal cols 9-10)
        max_col = max(schema.name_col_idx, schema.isin_col_idx, schema.industry_col_idx, schema.pct_nav_col_idx)
        main_cells = [str(c).strip() for c in row[: max_col + 1] if c is not None and str(c).strip() != ""]
        if not main_cells:
            continue

        joined = " ".join(main_cells).lower()

        if any(m in joined for m in stop_markers):
            break

        has_row_isin = any(ISIN_RE.match(c.upper()) for c in main_cells)
        raw_pct_cell = row[schema.pct_nav_col_idx] if len(row) > schema.pct_nav_col_idx else None
        has_row_pct = _parse_float(raw_pct_cell) is not None

        # Only treat rows WITHOUT a valid security ISIN as section headers (skip them even if ICICI prints a group subtotal on the header line)
        if not has_row_isin:
            if any(k in joined for k in ("foreign investment", "foreign securities", "overseas", "adr / gdr")) and "total investment in foreign" not in joined:
                section = "foreign_equity"
                continue
            elif (re.search(r"\breits?\b", joined) or re.search(r"\binvit\b", joined)) and not has_row_pct:
                section = "reit"
                continue
            elif any(k in joined for k in ("derivative", "futures", "put option", "call option")) and "cash margin" not in joined and not has_row_pct:
                section = "derivatives"
                continue
            elif any(k in joined for k in ("debt instruments", "securitized debt", "securitised debt")):
                section = "debt"
                continue
            elif any(
                k in joined
                for k in (
                    "money market instruments",
                    "treasury bills",
                    "certificate of deposits",
                    "commercial papers",
                    "mutual fund units",
                    "tri party repo",
                    "reverse repo / treps",
                    "treps / reverse repo",
                )
            ) or ("net current assets/(liabilities)" in joined and not has_row_pct) or re.match(r"^(?:\([a-z0-9]+\)\s*)?(?:others|money market|reverse repo)\b", joined):
                section = "cash_mm"
                continue

        # Skip subtotals and section sub-headers (only when row has no ISIN, or matches explicit subtotal label)
        first_text = " ".join(main_cells[:2]).lower()
        is_cash_line_header = any(
            k in first_text
            for k in (
                "net receivable",
                "net current",
                "treps",
                "tri-party",
                "tri party",
                "triparty",
                "reverse repo",
                "cash margin",
                "margin deposit",
                "clearing corporation",
                "money market instruments",
            )
        )
        if not has_row_isin and not is_cash_line_header and any(
            re.search(pat, first_text)
            for pat in (
                r"\bsub\s*total\b",
                r"\btotal\b",
                r"equity\s*&\s*equity\s*related",
                r"listed\s*/\s*awaiting",
                r"\bequity shares\b",
                r"\bunlisted\b",
                r"\bprivately placed\b",
                r"^\([a-z0-9]+\)$",
            )
        ):
            continue

        if section == "derivatives":
            continue

        raw_name_cell = row[schema.name_col_idx] if len(row) > schema.name_col_idx else None
        raw_isin_cell = row[schema.isin_col_idx] if len(row) > schema.isin_col_idx else None
        raw_ind_cell = row[schema.industry_col_idx] if len(row) > schema.industry_col_idx else None

        raw_name = str(raw_name_cell).strip() if raw_name_cell is not None else ""
        raw_isin = str(raw_isin_cell).strip().upper() if raw_isin_cell is not None else ""
        raw_ind = str(raw_ind_cell).strip() if raw_ind_cell is not None else ""
        pct_val = _parse_float(raw_pct_cell)

        is_valid_isin = bool(ISIN_RE.match(raw_isin))
        master_info = isin_master.get(raw_isin, {})
        if not raw_name and is_valid_isin:
            raw_name = master_info.get("company_name", "")

        if pct_val is None or not raw_name:
            continue
        if re.fullmatch(r"(?:sub\s*total|total|grand\s*total)", raw_name.lower()):
            continue

        name_low = raw_name.lower()
        is_cash_line = any(
            k in name_low or k in raw_isin.lower()
            for k in (
                "treps",
                "tri-party",
                "tri party",
                "triparty",
                "reverse repo",
                "net receivable",
                "net current asset",
                "cash & cash",
                "cash margin",
                "margin deposit",
                "clearing corporation",
                "money market instruments",
                "nca-",
                "cblo",
            )
        )

        if not is_valid_isin and not is_cash_line and section != "cash_mm":
            continue

        if section == "foreign_equity" or (is_valid_isin and not raw_isin.startswith("IN")):
            asset_class = "International Equity"
        elif section == "reit" or "reit" in name_low or "invit" in name_low:
            asset_class = "REIT/InvIT"
        elif section in ("debt", "cash_mm") or is_cash_line or (is_valid_isin and (raw_isin.startswith("IN00") or raw_isin.startswith("INF"))):
            asset_class = "Debt & Cash"
        else:
            asset_class = "Equity"

        # Prefer NSE canonical industry when domestic ISIN matches, else AMC industry mapped cleanly
        raw_sector_str = master_info.get("industry") or raw_ind
        sector = canonicalize_sector(raw_sector_str, asset_class)
        mcap = classify_market_cap(raw_isin, asset_class, isin_master)

        holdings.append(
            {
                "isin": raw_isin if is_valid_isin else ("CASH" if is_cash_line else ""),
                "name": raw_name,
                "raw_industry": raw_ind,
                "sector": sector,
                "market_cap": mcap,
                "asset_class": asset_class,
                "pct_nav": pct_val,
            }
        )

    # Auto-calibrate decimal fraction vs percentage points using total physical holdings sum
    raw_sum = sum(h["pct_nav"] for h in holdings)
    scale = 100.0 if (0.50 <= raw_sum <= 1.35) else 1.0
    for h in holdings:
        h["pct_nav"] = round(h["pct_nav"] * scale, 4)

    total_pct = round(sum(h["pct_nav"] for h in holdings), 2)
    equity_pct = round(sum(h["pct_nav"] for h in holdings if h["asset_class"] == "Equity"), 2)
    intl_pct = round(sum(h["pct_nav"] for h in holdings if h["asset_class"] == "International Equity"), 2)
    debt_cash_pct = round(sum(h["pct_nav"] for h in holdings if h["asset_class"] in ("Debt & Cash", "REIT/InvIT")), 2)

    return {
        "sheet_name": chosen_sheet,
        "mapping_source": mapping_source,
        "schema": schema.model_dump(),
        "scale_applied": scale,
        "checksum": {
            "equity_pct": equity_pct,
            "international_pct": intl_pct,
            "debt_cash_reit_pct": debt_cash_pct,
            "total_pct": total_pct,
            "valid": 94.0 <= total_pct <= 106.0,
        },
        "holding_count": len(holdings),
        "holdings": holdings,
    }
