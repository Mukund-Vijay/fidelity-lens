"""Market-data access: fetch adjusted prices via yfinance, with a small disk cache."""
from __future__ import annotations

import datetime as dt
import pickle
from pathlib import Path

import pandas as pd
import yfinance as yf

_CACHE_DIR = Path(__file__).resolve().parent.parent / ".pricecache"
_CACHE_DIR.mkdir(exist_ok=True)


def _cache_path(key: str) -> Path:
    today = dt.date.today().isoformat()
    safe = key.replace("/", "_")
    return _CACHE_DIR / f"{safe}_{today}.pkl"


def fetch_prices(tickers: list[str], lookback_days: int) -> pd.DataFrame:
    """Return a DataFrame of adjusted close prices (columns = tickers), NaNs dropped.

    Results are cached to disk per (tickers, lookback, day) so repeated analysis of the
    same book during a session doesn't re-hit the data provider.
    """
    tickers = sorted({t.strip().upper() for t in tickers})
    if not tickers:
        raise ValueError("No tickers provided.")

    key = f"{'-'.join(tickers)}_{lookback_days}"
    cache = _cache_path(key)
    if cache.exists():
        try:
            return pickle.loads(cache.read_bytes())
        except Exception:
            cache.unlink(missing_ok=True)

    # pad calendar days to cover ~lookback_days of *trading* days
    start = dt.date.today() - dt.timedelta(days=int(lookback_days * 1.6) + 10)
    raw = yf.download(
        tickers,
        start=start.isoformat(),
        auto_adjust=True,
        progress=False,
        threads=True,
    )
    if raw is None or raw.empty:
        raise ValueError(f"No price data returned for: {', '.join(tickers)}")

    # Normalize to a flat frame of Close prices regardless of yfinance's column shape.
    if isinstance(raw.columns, pd.MultiIndex):
        close = raw["Close"].copy()
    else:  # single ticker -> flat columns
        close = raw[["Close"]].copy()
        close.columns = [tickers[0]]

    close = close.reindex(columns=tickers)
    missing = [t for t in tickers if close[t].isna().all()]
    if missing:
        raise ValueError(f"No data found for ticker(s): {', '.join(missing)}")

    close = close.dropna(how="any").tail(lookback_days)
    if len(close) < 30:
        raise ValueError("Not enough overlapping history to compute risk (need >= 30 days).")

    try:
        cache.write_bytes(pickle.dumps(close))
    except Exception:
        pass
    return close


def daily_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Simple daily returns."""
    return prices.pct_change().dropna(how="any")


def fetch_sectors(tickers: list[str]) -> dict[str, str]:
    """Best-effort sector lookup. Never raises — falls back to 'Unknown'."""
    out: dict[str, str] = {}
    for t in tickers:
        sector = "Unknown"
        try:
            info = yf.Ticker(t).info
            sector = info.get("sector") or info.get("quoteType", "Unknown") or "Unknown"
        except Exception:
            sector = "Unknown"
        out[t] = sector
    return out
