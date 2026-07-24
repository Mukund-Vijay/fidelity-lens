"""Portfolio normalization and what-if transformations (structured + natural language)."""
from __future__ import annotations

import re

from .schemas import Adjustment, Position


def normalize(positions: list[Position]) -> dict[str, float]:
    """Return weights summing to 1.0 (accepts raw fractions or percentages)."""
    total = sum(p.weight for p in positions)
    if total <= 0:
        raise ValueError("Position weights must sum to a positive number.")
    return {p.ticker: p.weight / total for p in positions}


def apply_adjustments(weights: dict[str, float], adjustments: list[Adjustment]) -> dict[str, float]:
    """Apply structured what-if actions, then renormalize to 1.0."""
    w = dict(weights)
    for adj in adjustments:
        t = adj.ticker
        if adj.action == "trim":
            w[t] = w.get(t, 0.0) * (1.0 - adj.amount / 100.0)
        elif adj.action == "increase":
            w[t] = w.get(t, 0.0) * (1.0 + adj.amount / 100.0)
        elif adj.action == "set":
            w[t] = adj.amount / 100.0
        elif adj.action == "add":
            w[t] = w.get(t, 0.0) + adj.amount / 100.0
        elif adj.action == "sell":
            w[t] = 0.0
    w = {k: v for k, v in w.items() if v > 1e-9}
    if not w:
        raise ValueError("Adjustments removed every position.")
    total = sum(w.values())
    return {k: v / total for k, v in w.items()}


_NUM = r"(\d+(?:\.\d+)?)"


def parse_whatif(question: str, known_tickers: list[str]) -> list[Adjustment]:
    """Best-effort natural-language -> structured adjustments.

    Handles patterns like: "trim NVDA by half", "cut AAPL by 30%", "sell all TSLA",
    "increase MSFT by 20%", "set NVDA to 10%". Returns [] if nothing parses.
    """
    q = question.lower()
    out: list[Adjustment] = []
    known = {t.upper() for t in known_tickers}

    # ticker candidates: known tickers mentioned, else all-caps 2-5 letter tokens
    mentioned = [t for t in known if re.search(rf"\b{t.lower()}\b", q)]
    if not mentioned:
        mentioned = re.findall(r"\b[A-Z]{2,5}\b", question)

    for t in mentioned:
        seg = q
        if re.search(rf"\bsell\s+(all\s+)?{t.lower()}\b", q) or re.search(rf"\bdrop\s+{t.lower()}\b", q):
            out.append(Adjustment(action="sell", ticker=t))
            continue
        m = re.search(rf"(trim|cut|reduce)\s+{t.lower()}.*?(?:by\s+)?(half|{_NUM}%?)", seg)
        if m:
            amt = 50.0 if m.group(2) == "half" else float(m.group(3))
            out.append(Adjustment(action="trim", ticker=t, amount=amt))
            continue
        m = re.search(rf"(increase|boost|add\s+to|raise)\s+{t.lower()}.*?(?:by\s+)?(double|{_NUM}%?)", seg)
        if m:
            amt = 100.0 if m.group(2) == "double" else float(m.group(3))
            out.append(Adjustment(action="increase", ticker=t, amount=amt))
            continue
        m = re.search(rf"set\s+{t.lower()}\s+to\s+{_NUM}%?", seg)
        if m:
            out.append(Adjustment(action="set", ticker=t, amount=float(m.group(1))))
            continue
    return out
