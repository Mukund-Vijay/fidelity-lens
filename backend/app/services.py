"""Orchestration: turn a set of positions into a full, narrated risk report.

Kept separate from the web layer so the same functions back both the REST endpoints and
the LLM narrator's function-calling tools — guaranteeing the model narrates the exact same
numbers the API returns.
"""
from __future__ import annotations

from . import data, factors as factor_mod, portfolio, risk
from .config import FACTOR_PROXIES, settings
from .schemas import Adjustment, Position


def _analyze_weights(weights: dict[str, float], portfolio_value: float) -> tuple[dict, dict]:
    """Compute (risk_report, factor_exposure) for normalized weights."""
    tickers = list(weights)
    prices = data.fetch_prices(tickers, settings.lookback_days)
    asset_rets = prices.pct_change().dropna(how="any")
    port_rets = risk.portfolio_returns(asset_rets, weights)

    factors = {"available": False}
    market_beta = None
    try:
        factor_prices = data.fetch_prices(list(FACTOR_PROXIES.values()), settings.lookback_days)
        factors = factor_mod.compute_factor_exposure(port_rets, factor_prices)
        market_beta = factors.get("market_beta") if factors.get("available") else None
    except Exception as exc:  # factor feed is best-effort; risk report still stands
        factors = {"available": False, "reason": str(exc)}

    report = risk.compute_risk(
        prices, weights, portfolio_value,
        settings.var_confidence, settings.mc_simulations, market_beta,
    )
    report["sector_exposure"] = _sector_exposure(weights)
    return report, factors


def _sector_exposure(weights: dict[str, float]) -> list[dict]:
    """Aggregate weight by GICS sector (best-effort; empty on data failure)."""
    try:
        sectors = data.fetch_sectors(list(weights))
    except Exception:
        return []
    agg: dict[str, float] = {}
    for ticker, w in weights.items():
        agg[sectors.get(ticker, "Unknown")] = agg.get(sectors.get(ticker, "Unknown"), 0.0) + w
    return sorted(
        ({"sector": s, "weight": w} for s, w in agg.items()),
        key=lambda d: d["weight"], reverse=True,
    )


def analyze_positions(positions: list[Position], portfolio_value: float) -> tuple[dict, dict]:
    weights = portfolio.normalize(positions)
    return _analyze_weights(weights, portfolio_value)


def whatif_positions(
    positions: list[Position], adjustments: list[Adjustment], portfolio_value: float
) -> tuple[dict, dict, dict, dict]:
    """Return (base_report, base_factors, new_report, new_factors)."""
    base_w = portfolio.normalize(positions)
    new_w = portfolio.apply_adjustments(base_w, adjustments)
    base_report, base_factors = _analyze_weights(base_w, portfolio_value)
    new_report, new_factors = _analyze_weights(new_w, portfolio_value)
    return base_report, base_factors, new_report, new_factors
