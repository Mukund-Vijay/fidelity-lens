"""Central configuration, loaded from environment / .env."""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    lookback_days: int = _int("LOOKBACK_DAYS", 504)
    mc_simulations: int = _int("MC_SIMULATIONS", 20_000)
    var_confidence: float = _float("VAR_CONFIDENCE", 0.95)
    anthropic_api_key: str | None = os.getenv("ANTHROPIC_API_KEY")
    narrator_mode: str = os.getenv("NARRATOR", "auto").lower()  # auto | template | llm

    @property
    def has_llm_key(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def use_llm(self) -> bool:
        if self.narrator_mode == "template":
            return False
        if self.narrator_mode == "llm":
            return True
        return self.has_llm_key  # auto


settings = Settings()

# Factor proxies: liquid ETFs standing in for classic academic factors.
# Regressing portfolio returns on these yields interpretable factor betas
# without depending on the (sometimes flaky) Ken French data feed.
FACTOR_PROXIES = {
    "Market": "SPY",     # broad US equity market
    "Size": "IWM",       # small caps (size premium)
    "Value": "VLUE",     # value tilt
    "Momentum": "MTUM",  # momentum tilt
    "Quality": "QUAL",   # quality tilt
}
