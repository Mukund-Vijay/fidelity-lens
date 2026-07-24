"""Fama-French-style factor exposure via OLS regression.

We regress the portfolio's daily returns on a set of long/short factor return series
built from liquid ETF proxies. Constructing each style factor as (style ETF - market)
approximates the academic long-short factors and cuts the multicollinearity you'd get
from regressing on five highly market-correlated ETFs directly.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from .config import FACTOR_PROXIES

_TRADING_DAYS = 252


def build_factor_returns(factor_prices: pd.DataFrame) -> pd.DataFrame:
    """Turn factor-proxy ETF prices into long/short factor return series."""
    rets = factor_prices.pct_change().dropna(how="any")
    mkt = rets[FACTOR_PROXIES["Market"]]
    factors = pd.DataFrame(index=rets.index)
    factors["Market"] = mkt  # market excess return (RF approximated at 0 for daily)
    for name, etf in FACTOR_PROXIES.items():
        if name == "Market":
            continue
        factors[name] = rets[etf] - mkt  # style tilt, net of the market
    return factors


def compute_factor_exposure(port_returns: pd.Series, factor_prices: pd.DataFrame) -> dict:
    """OLS regression of portfolio returns on the factor set. Returns betas, t-stats, R²."""
    factors = build_factor_returns(factor_prices)
    df = pd.concat([port_returns.rename("port"), factors], axis=1).dropna(how="any")
    if len(df) < 30:
        return {"available": False, "reason": "insufficient overlapping factor history"}

    y = df["port"]
    x = sm.add_constant(df[factors.columns])
    model = sm.OLS(y, x).fit()

    exposures = []
    for name in factors.columns:
        exposures.append({
            "factor": name,
            "beta": float(model.params[name]),
            "t_stat": float(model.tvalues[name]),
            "significant": bool(abs(model.tvalues[name]) >= 1.96),
        })

    return {
        "available": True,
        "alpha_annualized": float(model.params["const"] * _TRADING_DAYS),
        "r_squared": float(model.rsquared),
        "exposures": exposures,
        "market_beta": float(model.params["Market"]),
    }
