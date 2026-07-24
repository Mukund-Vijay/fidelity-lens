"""Quant risk core: VaR (historical + Monte Carlo), CVaR, volatility, drawdown, concentration.

Every number the narrative layer cites is produced here. Nothing is estimated by an LLM.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

_TRADING_DAYS = 252


def portfolio_returns(asset_returns: pd.DataFrame, weights: dict[str, float]) -> pd.Series:
    """Daily portfolio return series from per-asset returns and weights."""
    w = pd.Series(weights).reindex(asset_returns.columns).fillna(0.0)
    return asset_returns.mul(w, axis=1).sum(axis=1)


def historical_var(returns: pd.Series, confidence: float) -> dict:
    """Historical (empirical) VaR and CVaR at a confidence level, as positive loss fractions."""
    alpha = 1.0 - confidence
    q = float(np.quantile(returns, alpha))
    var = -q
    tail = returns[returns <= q]
    cvar = -float(tail.mean()) if len(tail) else var
    return {"var": var, "cvar": cvar}


def monte_carlo_var(
    asset_returns: pd.DataFrame,
    weights: dict[str, float],
    confidence: float,
    n_sims: int,
    seed: int = 42,
) -> dict:
    """Parametric Monte Carlo VaR via the assets' mean vector and covariance matrix.

    Simulates correlated 1-day asset returns from a multivariate normal, forms the
    portfolio P&L distribution, and returns VaR/CVaR plus a bootstrapped 95% confidence
    band on the VaR estimate itself — so we report uncertainty, not a false-precision point.
    """
    cols = list(asset_returns.columns)
    w = np.array([weights.get(c, 0.0) for c in cols])
    mu = asset_returns.mean().values
    cov = asset_returns.cov().values

    rng = np.random.default_rng(seed)
    sims = rng.multivariate_normal(mu, cov, size=n_sims)  # (n_sims, n_assets)
    port = sims @ w  # simulated 1-day portfolio returns

    alpha = 1.0 - confidence
    var = -float(np.quantile(port, alpha))
    tail = port[port <= -var]
    cvar = -float(tail.mean()) if len(tail) else var

    # Bootstrap a confidence interval on the VaR estimate.
    boot = []
    for _ in range(400):
        sample = rng.choice(port, size=len(port), replace=True)
        boot.append(-np.quantile(sample, alpha))
    lo, hi = np.percentile(boot, [2.5, 97.5])

    return {
        "var": var,
        "cvar": cvar,
        "ci_low": float(lo),
        "ci_high": float(hi),
        "n_sims": n_sims,
    }


def drawdown_stats(returns: pd.Series) -> dict:
    """Max drawdown and the current drawdown from the running peak."""
    curve = (1.0 + returns).cumprod()
    peak = curve.cummax()
    dd = curve / peak - 1.0
    return {
        "max_drawdown": float(dd.min()),
        "current_drawdown": float(dd.iloc[-1]),
    }


def concentration(weights: dict[str, float]) -> dict:
    """Herfindahl-Hirschman concentration and effective number of independent positions."""
    w = np.array(list(weights.values()), dtype=float)
    w = w / w.sum()
    hhi = float((w ** 2).sum())
    ranked = sorted(weights.items(), key=lambda kv: kv[1], reverse=True)
    return {
        "hhi": hhi,
        "effective_positions": float(1.0 / hhi),
        "n_positions": len(w),
        "largest_weight": float(w.max()),
        "largest_holding": ranked[0][0],
        "top3_weight": float(sum(v for _, v in ranked[:3])),
    }


def correlation_summary(asset_returns: pd.DataFrame) -> dict:
    """Correlation matrix plus the most-correlated pair (a proxy for hidden clustering)."""
    corr = asset_returns.corr()
    matrix = corr.round(3).to_dict()

    max_pair, max_val = None, -1.0
    cols = list(corr.columns)
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            v = corr.iloc[i, j]
            if v > max_val:
                max_val, max_pair = v, (cols[i], cols[j])
    avg = float(corr.values[np.triu_indices_from(corr.values, k=1)].mean()) if len(cols) > 1 else 0.0
    return {
        "matrix": matrix,
        "tickers": cols,
        "avg_correlation": avg,
        "max_pair": list(max_pair) if max_pair else None,
        "max_pair_corr": float(max_val) if max_pair else None,
    }


def stress_scenarios(returns: pd.Series, market_beta: float | None) -> list[dict]:
    """Simple, transparent stress tests: historical worst day + beta-scaled market shocks."""
    scenarios = [{
        "name": "Worst historical day (lookback)",
        "portfolio_impact": float(returns.min()),
        "basis": "empirical",
    }]
    if market_beta is not None:
        for shock in (-0.05, -0.10, -0.20):
            scenarios.append({
                "name": f"Market drops {int(abs(shock) * 100)}%",
                "portfolio_impact": float(market_beta * shock),
                "basis": f"market beta {market_beta:.2f}",
            })
    return scenarios


def compute_risk(
    prices: pd.DataFrame,
    weights: dict[str, float],
    portfolio_value: float,
    confidence: float,
    mc_simulations: int,
    market_beta: float | None = None,
) -> dict:
    """Assemble the full risk report from adjusted prices and normalized weights."""
    asset_rets = prices.pct_change().dropna(how="any")
    port_rets = portfolio_returns(asset_rets, weights)

    ann_vol = float(port_rets.std() * np.sqrt(_TRADING_DAYS))
    ann_ret = float(port_rets.mean() * _TRADING_DAYS)
    sharpe = float(ann_ret / ann_vol) if ann_vol else 0.0

    hist = historical_var(port_rets, confidence)
    mc = monte_carlo_var(asset_rets, weights, confidence, mc_simulations)
    dd = drawdown_stats(port_rets)
    conc = concentration(weights)
    corr = correlation_summary(asset_rets)

    pv = portfolio_value
    return {
        "as_of": str(prices.index[-1].date()),
        "lookback_days": int(len(prices)),
        "confidence": confidence,
        "portfolio_value": pv,
        "annualized_return": ann_ret,
        "annualized_volatility": ann_vol,
        "sharpe": sharpe,
        "var": {
            "historical": {**hist, "var_dollar": hist["var"] * pv, "cvar_dollar": hist["cvar"] * pv},
            "monte_carlo": {
                **mc,
                "var_dollar": mc["var"] * pv,
                "cvar_dollar": mc["cvar"] * pv,
                "ci_low_dollar": mc["ci_low"] * pv,
                "ci_high_dollar": mc["ci_high"] * pv,
            },
        },
        "drawdown": dd,
        "concentration": conc,
        "correlation": corr,
        "stress": stress_scenarios(port_rets, market_beta),
        "weights": {k: float(v) for k, v in weights.items()},
    }
