"""Pydantic API schemas."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    weights: dict[str, float] | None = Field(default=None, description="Fund ID -> weight percentage.")
    benchmark_id: Literal["nifty500", "nifty50"] = "nifty500"
    sip_mode: Literal["sip", "lump_sum"] = "sip"
    sip_amount_inr: float = Field(default=25000.0, gt=0)
    sip_years: int = Field(default=5, ge=1, le=6)
    step_up_pct: float = Field(default=0.0, ge=0.0, le=50.0)
    target_consolidated_funds: int = Field(default=5, ge=2, le=9)
    risk_free_rate_pct: float = Field(default=6.5, ge=0.0, le=15.0)


class CopilotRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1200)
    weights: dict[str, float] | None = None
    benchmark_id: Literal["nifty500", "nifty50"] = "nifty500"
    api_key: str | None = None


class MemoRequest(BaseModel):
    analysis_request: AnalyzeRequest = Field(default_factory=AnalyzeRequest)
    api_key: str | None = None
