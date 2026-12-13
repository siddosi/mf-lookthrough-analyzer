"""Regression tests for real AMC Excel portfolio disclosure parsing."""

from pathlib import Path

from backend.etl.ai_parser import parse_amc_sheet
from backend.etl.fetch_amfi_mcap import load_market_cap_master
from backend.etl.normalize import canonicalize_sector


def test_canonical_sector_mapping() -> None:
    assert canonicalize_sector("Banks") == "Financial Services"
    assert canonicalize_sector("Information Technology") == "IT & Technology"
    assert canonicalize_sector("Fast Moving Consumer Goods") == "FMCG & Staples"
    assert canonicalize_sector("Computer Software: Programming, Data Processing ##") == "IT & Technology"
    assert canonicalize_sector("Reverse Repo", asset_class="Debt & Cash") == "Cash, Debt & REITs"


def test_parse_real_ppfas_and_icici_disclosures() -> None:
    raw_dir = Path(__file__).resolve().parent.parent / "data" / "raw"
    ppfas_path = raw_dir / "ppfas.xls"
    icici_path = raw_dir / "icici_value.xlsx"
    if not ppfas_path.exists() or not icici_path.exists():
        return

    isin_master = load_market_cap_master().get("isin_map", {})

    ppfas = parse_amc_sheet(ppfas_path.read_bytes(), "PPFCF", isin_master)
    assert ppfas["checksum"]["valid"] is True
    assert ppfas["checksum"]["international_pct"] > 5.0
    assert abs(ppfas["checksum"]["total_pct"] - 100.0) < 0.5

    icici = parse_amc_sheet(icici_path.read_bytes(), "DISCO", isin_master)
    assert icici["checksum"]["valid"] is True
    assert abs(icici["checksum"]["total_pct"] - 100.0) < 0.5

    kotak_path = raw_dir / "kotak.xlsx"
    if kotak_path.exists():
        kotak = parse_amc_sheet(kotak_path.read_bytes(), "EME", isin_master)
        assert kotak["checksum"]["valid"] is True
        assert all(h["name"] not in ("", "None") for h in kotak["holdings"])

