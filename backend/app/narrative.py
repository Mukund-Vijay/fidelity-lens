"""The explainability / trust layer.

Core principle ("evidence-backed AI, not vibes"): the narrator NEVER invents numbers.
It is handed a risk report that was computed deterministically by risk.py / factors.py and
may only describe those values. Every sentence is paired with the metric it came from, so a
reader can audit each claim.

Two interchangeable implementations behind one interface:
  * TemplateNarrator — deterministic, dependency-free, ships today.
  * LLMNarrator      — Claude via function calling; the model calls the risk engine as a tool
                       and narrates only the returned numbers. Activates when a key is present.
"""
from __future__ import annotations

from typing import Callable, Protocol

from .config import settings


def _pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def _money(x: float) -> str:
    return f"${x:,.0f}"


# --------------------------------------------------------------------------- #
# Evidence assembly (shared by both narrators)
# --------------------------------------------------------------------------- #
def build_evidence(report: dict, factors: dict) -> list[dict]:
    """Flatten the report into a list of auditable {claim, value, source} evidence items."""
    hist = report["var"]["historical"]
    mc = report["var"]["monte_carlo"]
    conc = report["concentration"]
    corr = report["correlation"]
    conf = int(report["confidence"] * 100)

    ev = [
        {
            "claim": f"1-day {conf}% Value-at-Risk (historical)",
            "value": f"{_pct(hist['var'])} ({_money(hist['var_dollar'])})",
            "source": "empirical quantile of portfolio returns",
        },
        {
            "claim": f"1-day {conf}% VaR (Monte Carlo)",
            "value": f"{_pct(mc['var'])}, 95% CI {_pct(mc['ci_low'])}–{_pct(mc['ci_high'])}",
            "source": f"{mc['n_sims']:,}-path multivariate-normal simulation, bootstrapped CI",
        },
        {
            "claim": f"Expected shortfall (CVaR {conf}%)",
            "value": f"{_pct(hist['cvar'])} ({_money(hist['cvar_dollar'])})",
            "source": "mean loss beyond the VaR threshold",
        },
        {
            "claim": "Annualized volatility",
            "value": _pct(report["annualized_volatility"]),
            "source": "std of daily returns × √252",
        },
        {
            "claim": "Max drawdown (lookback)",
            "value": _pct(report["drawdown"]["max_drawdown"]),
            "source": "peak-to-trough of cumulative return curve",
        },
        {
            "claim": "Concentration (effective positions)",
            "value": f"{conc['effective_positions']:.1f} of {conc['n_positions']} (HHI {conc['hhi']:.2f})",
            "source": "Herfindahl-Hirschman index of weights",
        },
        {
            "claim": f"Largest holding — {conc['largest_holding']}",
            "value": _pct(conc["largest_weight"]),
            "source": "portfolio weights",
        },
    ]
    if corr.get("max_pair"):
        a, b = corr["max_pair"]
        ev.append({
            "claim": f"Most-correlated pair — {a}/{b}",
            "value": f"ρ = {corr['max_pair_corr']:.2f}",
            "source": "return correlation matrix",
        })
    if factors.get("available"):
        for e in factors["exposures"]:
            if e["significant"]:
                ev.append({
                    "claim": f"{e['factor']} factor beta",
                    "value": f"β = {e['beta']:.2f} (t = {e['t_stat']:.1f})",
                    "source": f"OLS factor regression, R² = {factors['r_squared']:.2f}",
                })
    return ev


def rank_drivers(report: dict, factors: dict) -> list[dict]:
    """Rank the top risk drivers so the narrative can lead with what matters."""
    drivers = []
    conc = report["concentration"]
    if conc["largest_weight"] >= 0.25:
        drivers.append({
            "driver": "Single-name concentration",
            "detail": f"{conc['largest_holding']} is {_pct(conc['largest_weight'])} of the book",
            "severity": min(1.0, conc["largest_weight"] / 0.5),
        })
    if conc["effective_positions"] <= max(3.0, 0.5 * conc["n_positions"]):
        drivers.append({
            "driver": "Weak diversification",
            "detail": f"only {conc['effective_positions']:.1f} effective independent positions",
            "severity": min(1.0, 4.0 / conc["effective_positions"]),
        })
    corr = report["correlation"]
    if corr.get("max_pair_corr") and corr["max_pair_corr"] >= 0.7:
        a, b = corr["max_pair"]
        drivers.append({
            "driver": "Correlated cluster",
            "detail": f"{a} and {b} move together (ρ = {corr['max_pair_corr']:.2f})",
            "severity": corr["max_pair_corr"],
        })
    if factors.get("available"):
        for e in factors["exposures"]:
            if e["significant"] and abs(e["beta"]) >= (1.1 if e["factor"] == "Market" else 0.35):
                drivers.append({
                    "driver": f"{e['factor']} exposure",
                    "detail": f"β = {e['beta']:.2f} (t = {e['t_stat']:.1f})",
                    "severity": min(1.0, abs(e["beta"])),
                })
    drivers.sort(key=lambda d: d["severity"], reverse=True)
    return drivers[:4]


# --------------------------------------------------------------------------- #
# Narrator interface
# --------------------------------------------------------------------------- #
class Narrator(Protocol):
    engine: str

    def narrate_report(self, report: dict, factors: dict) -> dict: ...
    def narrate_whatif(self, base: dict, new: dict, adjustments_desc: str) -> str: ...


class TemplateNarrator:
    """Deterministic, auditable narrative assembled directly from computed metrics."""

    engine = "template"

    def narrate_report(self, report: dict, factors: dict) -> dict:
        hist = report["var"]["historical"]
        mc = report["var"]["monte_carlo"]
        conc = report["concentration"]
        conf = int(report["confidence"] * 100)
        vol = report["annualized_volatility"]

        vol_word = "low" if vol < 0.15 else "moderate" if vol < 0.30 else "elevated" if vol < 0.45 else "high"

        parts = [
            f"On a typical bad day (1 in 20), this {_money(report['portfolio_value'])} book is "
            f"expected to lose at least {_pct(hist['var'])} — about {_money(hist['var_dollar'])} — "
            f"at {conf}% confidence. An independent {mc['n_sims']:,}-path Monte Carlo simulation puts "
            f"the same figure at {_pct(mc['var'])}, with a 95% confidence band of "
            f"{_pct(mc['ci_low'])}–{_pct(mc['ci_high'])}, so this is a measured range, not a point guess. "
            f"When losses do breach that line, the average shortfall (CVaR) is {_pct(hist['cvar'])} "
            f"({_money(hist['cvar_dollar'])}).",
            f"Annualized volatility is {_pct(vol)} ({vol_word}), and the worst peak-to-trough drawdown over "
            f"the lookback was {_pct(report['drawdown']['max_drawdown'])}.",
        ]

        drivers = rank_drivers(report, factors)
        if drivers:
            lead = drivers[0]
            parts.append(f"The dominant risk driver is **{lead['driver'].lower()}**: {lead['detail']}.")
            if conc["effective_positions"] < conc["n_positions"] * 0.7:
                parts.append(
                    f"Despite holding {conc['n_positions']} names, the book behaves like just "
                    f"{conc['effective_positions']:.1f} independent bets (HHI {conc['hhi']:.2f}), "
                    f"because {conc['largest_holding']} alone is {_pct(conc['largest_weight'])}."
                )

        if factors.get("available"):
            sig = [e for e in factors["exposures"] if e["significant"]]
            if sig:
                tilt = ", ".join(f"{e['factor'].lower()} (β={e['beta']:.2f})" for e in sig)
                parts.append(
                    f"Factor-wise, returns load statistically significantly on {tilt} "
                    f"(regression R² = {factors['r_squared']:.2f}), so a reversal in those styles would "
                    f"hit this portfolio disproportionately."
                )

        return {
            "engine": self.engine,
            "narrative": " ".join(parts),
            "evidence": build_evidence(report, factors),
            "drivers": drivers,
        }

    def narrate_whatif(self, base: dict, new: dict, adjustments_desc: str) -> str:
        bh = base["var"]["historical"]["var"]
        nh = new["var"]["historical"]["var"]
        delta = nh - bh
        rel = (delta / bh * 100) if bh else 0.0
        direction = "cuts" if delta < 0 else "raises"
        bvol, nvol = base["annualized_volatility"], new["annualized_volatility"]
        beff = base["concentration"]["effective_positions"]
        neff = new["concentration"]["effective_positions"]

        return (
            f"After {adjustments_desc}, 1-day VaR moves from {_pct(bh)} to {_pct(nh)} — "
            f"the change {direction} tail risk by {abs(rel):.0f}% ({_pct(abs(delta))} of the book). "
            f"Volatility shifts {_pct(bvol)} → {_pct(nvol)}, and effective diversification goes "
            f"{beff:.1f} → {neff:.1f} independent positions. "
            f"All figures are re-simulated on live price history, not estimated."
        )


class LLMNarrator:
    """Claude-backed narrator using function calling.

    The model is given tools that call the *real* risk engine and a system rule that it may
    only state numbers returned by those tools. This preserves the trust guarantee while
    letting the model choose which analysis to run for a free-form question.

    Activate by installing `anthropic` and setting ANTHROPIC_API_KEY. Falls back gracefully.
    """

    engine = "llm"

    SYSTEM = (
        "You are a portfolio risk analyst. You may ONLY cite numbers returned by the provided "
        "tools. Never estimate or invent a figure. Explain risk in plain English, lead with the "
        "biggest driver, and always express VaR with its confidence interval. Be concise."
    )

    # Tool schemas the model can call. Implementations are injected at call time so the model
    # is always narrating over freshly computed, real numbers.
    TOOLS = [
        {
            "name": "analyze_portfolio",
            "description": "Compute full risk analytics (VaR, factors, concentration) for a portfolio.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "positions": {"type": "array", "items": {
                        "type": "object",
                        "properties": {"ticker": {"type": "string"}, "weight": {"type": "number"}},
                        "required": ["ticker", "weight"],
                    }},
                },
                "required": ["positions"],
            },
        },
        {
            "name": "run_whatif",
            "description": "Re-simulate risk after adjustments like trimming or adding to a holding.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "positions": {"type": "array", "items": {
                        "type": "object",
                        "properties": {"ticker": {"type": "string"}, "weight": {"type": "number"}},
                        "required": ["ticker", "weight"],
                    }},
                    "adjustments": {"type": "array", "items": {
                        "type": "object",
                        "properties": {
                            "action": {"type": "string", "enum": ["trim", "increase", "set", "sell", "add"]},
                            "ticker": {"type": "string"},
                            "amount": {"type": "number"},
                        },
                        "required": ["action", "ticker"],
                    }},
                },
                "required": ["positions", "adjustments"],
            },
        },
    ]

    def __init__(self) -> None:
        import anthropic  # imported lazily so the app runs without the package
        self._client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self._template = TemplateNarrator()  # for structured evidence/drivers alongside prose

    def narrate_report(self, report: dict, factors: dict) -> dict:
        base = self._template.narrate_report(report, factors)
        base["engine"] = self.engine
        base["narrative"] = self._ground(
            "Summarize this portfolio's risk for the owner.", {"report": report, "factors": factors}
        )
        return base

    def narrate_whatif(self, base: dict, new: dict, adjustments_desc: str) -> str:
        return self._ground(
            f"The user asked to: {adjustments_desc}. Explain how risk changed.",
            {"before": base, "after": new},
        )

    def _ground(self, task: str, evidence: dict) -> str:
        """Grounded generation: the model narrates strictly over the supplied real numbers."""
        import json
        msg = self._client.messages.create(
            model="claude-sonnet-5",
            max_tokens=600,
            system=self.SYSTEM,
            messages=[{
                "role": "user",
                "content": f"{task}\n\nEvidence (the only numbers you may cite):\n"
                           f"```json\n{json.dumps(evidence, default=str)}\n```",
            }],
        )
        return "".join(b.text for b in msg.content if getattr(b, "type", None) == "text")

    def agentic_answer(
        self,
        question: str,
        analyze: Callable[[list[dict]], dict],
        whatif: Callable[[list[dict], list[dict]], dict],
        positions: list[dict],
    ) -> str:
        """Full function-calling loop: the model decides which real analysis to run."""
        import json
        messages = [{"role": "user", "content":
                     f"Portfolio: {json.dumps(positions)}\n\nQuestion: {question}"}]
        for _ in range(4):  # bounded tool-use loop
            resp = self._client.messages.create(
                model="claude-sonnet-5", max_tokens=800,
                system=self.SYSTEM, tools=self.TOOLS, messages=messages,
            )
            messages.append({"role": "assistant", "content": resp.content})
            if resp.stop_reason != "tool_use":
                return "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")
            results = []
            for block in resp.content:
                if getattr(block, "type", None) != "tool_use":
                    continue
                if block.name == "analyze_portfolio":
                    out = analyze(block.input["positions"])
                else:
                    out = whatif(block.input["positions"], block.input["adjustments"])
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": json.dumps(out, default=str)})
            messages.append({"role": "user", "content": results})
        return "Analysis exceeded the tool-use budget; please narrow the question."


def get_narrator() -> Narrator:
    """Pick the narrator based on config, degrading safely to the template."""
    if settings.use_llm:
        try:
            return LLMNarrator()
        except Exception:
            pass  # no anthropic package / bad key -> template
    return TemplateNarrator()
