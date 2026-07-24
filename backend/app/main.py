"""FastAPI application — serves computed risk metrics and evidence-backed narratives."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import services
from .config import settings
from .narrative import get_narrator
from .portfolio import parse_whatif
from .schemas import Adjustment, ChatRequest, PortfolioRequest, WhatIfRequest

app = FastAPI(
    title="Fidelity Lens API",
    version="0.1.0",
    description="AI-powered portfolio risk & explainability engine.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # dev only; restrict in production
    allow_methods=["*"],
    allow_headers=["*"],
)

SAMPLE_PORTFOLIO = {
    "name": "Tech-Heavy Growth",
    "portfolio_value": 100_000,
    "positions": [
        {"ticker": "NVDA", "weight": 0.30},
        {"ticker": "MSFT", "weight": 0.20},
        {"ticker": "AAPL", "weight": 0.15},
        {"ticker": "AMD", "weight": 0.15},
        {"ticker": "GOOGL", "weight": 0.10},
        {"ticker": "JPM", "weight": 0.10},
    ],
}


def _describe(adjustments: list[Adjustment]) -> str:
    verbs = {"trim": "trim", "increase": "increase", "set": "set", "sell": "sell all", "add": "add"}
    bits = []
    for a in adjustments:
        if a.action in ("trim", "increase"):
            bits.append(f"{verbs[a.action]} {a.ticker} by {a.amount:g}%")
        elif a.action == "set":
            bits.append(f"set {a.ticker} to {a.amount:g}%")
        elif a.action == "add":
            bits.append(f"add {a.amount:g}% {a.ticker}")
        else:
            bits.append(f"sell all {a.ticker}")
    return " and ".join(bits)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "narrator": "llm" if settings.use_llm else "template"}


@app.get("/api/sample")
def sample() -> dict:
    return SAMPLE_PORTFOLIO


@app.post("/api/analyze")
def analyze(req: PortfolioRequest) -> dict:
    try:
        report, factors = services.analyze_positions(req.positions, req.portfolio_value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Analysis failed: {exc}")

    narration = get_narrator().narrate_report(report, factors)
    return {"name": req.name, "report": report, "factors": factors, **narration}


@app.post("/api/whatif")
def whatif(req: WhatIfRequest) -> dict:
    if not req.adjustments:
        raise HTTPException(status_code=400, detail="No adjustments provided.")
    try:
        base, base_f, new, new_f = services.whatif_positions(
            req.positions, req.adjustments, req.portfolio_value
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Simulation failed: {exc}")

    desc = _describe(req.adjustments)
    narrator = get_narrator()
    return {
        "adjustments": desc,
        "base": {"report": base, "factors": base_f},
        "scenario": {"report": new, "factors": new_f},
        "narrative": narrator.narrate_whatif(base, new, desc),
    }


@app.post("/api/chat")
def chat(req: ChatRequest) -> dict:
    """Free-form Q&A. Parses what-if intent, re-simulates on real data, and narrates."""
    tickers = [p.ticker for p in req.positions]
    adjustments = parse_whatif(req.question, tickers)

    try:
        if adjustments:
            base, _bf, new, new_f = services.whatif_positions(
                req.positions, adjustments, req.portfolio_value
            )
            desc = _describe(adjustments)
            answer = get_narrator().narrate_whatif(base, new, desc)
            return {
                "answer": answer,
                "kind": "whatif",
                "adjustments": desc,
                "scenario": {"report": new, "factors": new_f},
            }
        # No what-if intent: narrate the current book.
        report, factors = services.analyze_positions(req.positions, req.portfolio_value)
        narration = get_narrator().narrate_report(report, factors)
        return {"answer": narration["narrative"], "kind": "summary",
                "evidence": narration["evidence"], "drivers": narration["drivers"]}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Chat failed: {exc}")
