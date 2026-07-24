"""Request/response models (Pydantic v2)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Position(BaseModel):
    ticker: str = Field(..., description="Equity/ETF ticker, e.g. NVDA")
    weight: float = Field(..., gt=0, description="Portfolio weight (fraction or %, auto-normalized)")

    @field_validator("ticker")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()


class PortfolioRequest(BaseModel):
    name: str = "My Portfolio"
    positions: list[Position]
    portfolio_value: float = Field(100_000.0, gt=0)

    @field_validator("positions")
    @classmethod
    def _non_empty(cls, v: list[Position]) -> list[Position]:
        if not v:
            raise ValueError("Portfolio must contain at least one position.")
        return v


class Adjustment(BaseModel):
    """A single what-if action on a holding."""
    action: Literal["trim", "increase", "set", "sell", "add"]
    ticker: str
    amount: float = Field(0.0, description="Percent for trim/increase; target weight for set/add")

    @field_validator("ticker")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.strip().upper()


class WhatIfRequest(PortfolioRequest):
    adjustments: list[Adjustment]


class ChatRequest(PortfolioRequest):
    question: str
