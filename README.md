# Fidelity Lens — AI-Powered Portfolio Risk & Explainability Engine

Most portfolio tools tell you *that* a book is risky. **Fidelity Lens explains *why*** — with real quant analytics and an AI narrative layer that is only ever allowed to cite numbers the risk engine actually computed. No hallucinated figures, no confident-sounding guesses.

> **The thesis:** an evidence-backed AI trust layer on top of hard quant. The model narrates; it never invents.

![status](https://img.shields.io/badge/status-MVP-blue) ![python](https://img.shields.io/badge/python-3.11-blue) ![react](https://img.shields.io/badge/react-18-61dafb)

---

## What it does

- **Ingests a portfolio** (tickers + weights, any scale — auto-normalized) and a dollar value.
- **Runs real risk analytics** on live price history:
  - **Value-at-Risk** — both *historical* (empirical quantile) and *Monte Carlo* (20k-path multivariate-normal simulation) — the Monte Carlo VaR ships with a **bootstrapped 95% confidence interval**, so risk is reported as a *range*, not false precision.
  - **CVaR / Expected Shortfall**, annualized volatility, Sharpe, and max drawdown.
  - **Factor exposure** via an OLS regression (a Fama-French-style model) on Market / Size / Value / Momentum / Quality factors, reporting betas, t-stats and R².
  - **Concentration** (Herfindahl index → *effective number of independent positions*), **correlation clustering**, and **sector exposure**.
  - Transparent **stress scenarios** (historical worst day + beta-scaled market shocks).
- **Generates a plain-English risk narrative** with **cited evidence** — every claim is paired with the metric and method it came from, auditable in the UI.
- **Answers follow-up questions** ("*what if I trim NVDA by half?*") by **re-simulating on real data** and reporting the deltas — not a canned response.

## Why it's built this way — the trust layer

The narrative layer sits behind one interface with two swappable implementations:

| Narrator | How it works | When |
|---|---|---|
| `TemplateNarrator` | Deterministic prose assembled directly from computed metrics. Zero dependencies, fully auditable. | Ships today (default). |
| `LLMNarrator` | Claude via **function calling** — the model calls the risk engine as a tool and may *only* state numbers the tools return. | Drops in when you add `ANTHROPIC_API_KEY`. |

Because `/api/chat`, `/api/analyze` and the LLM's tools all route through the **same `services.py`**, the model is structurally incapable of citing a number the API wouldn't also return. That's the "evidence-backed AI, not vibes" guarantee, enforced in architecture rather than in a prompt.

---

## Architecture

```
                 ┌──────────────────────────── React + Recharts (Vite) ───────────────────────────┐
                 │  Portfolio input · VaR tiles · Factor chart · Correlation heatmap · Chat panel   │
                 └───────────────────────────────────────┬────────────────────────────────────────┘
                                                          │  /api/analyze  /api/whatif  /api/chat
                 ┌────────────────────────────────────────▼───────────────────────────────────────┐
                 │                              FastAPI  (app/main.py)                              │
                 │   services.py  ──►  risk.py (VaR/CVaR/MC/drawdown/HHI)                           │
                 │        │            factors.py (statsmodels OLS factor model)                    │
                 │        │            data.py (yfinance + disk cache)                              │
                 │        └──────────► narrative.py  ──►  TemplateNarrator | LLMNarrator            │
                 └──────────────────────────────────────────────────────────────────────────────── ┘
```

### Backend (Python · FastAPI)
| File | Responsibility |
|---|---|
| `app/risk.py` | VaR (historical + Monte Carlo w/ bootstrapped CI), CVaR, volatility, drawdown, HHI concentration, correlation, stress. |
| `app/factors.py` | Long/short factor construction + OLS factor-exposure regression (`statsmodels`). |
| `app/data.py` | Adjusted price fetch via `yfinance`, with a per-day disk cache. |
| `app/narrative.py` | The explainability layer: `TemplateNarrator` + function-calling `LLMNarrator`. |
| `app/services.py` | Orchestration shared by the REST API and the LLM's tools. |
| `app/main.py` | REST endpoints + CORS. |

### Frontend (React · Vite · Recharts)
VaR/CVaR tiles, factor-beta bar chart, correlation heatmap, allocation & sector donuts, and a re-simulating chat panel.

---

## Quick start

**Prerequisites:** Python 3.11+, Node 18+.

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API is now at `http://localhost:8000` (interactive docs at `/docs`).

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. The default portfolio auto-analyzes on load.

### 3. (Optional) Activate the real LLM narrator
```bash
cd backend
cp .env.example .env          # then add ANTHROPIC_API_KEY
pip install anthropic
```
Restart the backend — the narrator auto-detects the key. With no key, the deterministic template narrator runs and everything still works.

---

## API

| Endpoint | Body | Returns |
|---|---|---|
| `POST /api/analyze` | `{positions, portfolio_value}` | Full risk report + factors + narrative + evidence. |
| `POST /api/whatif` | `+ adjustments[]` | Base vs. scenario reports + delta narrative. |
| `POST /api/chat` | `+ question` | Parses what-if intent, re-simulates, narrates. |
| `GET /api/sample` | — | A sample portfolio to try. |
| `GET /api/health` | — | Status + active narrator. |

---

## Notes, honesty & next steps

This is an MVP built to demonstrate the architecture, not a production risk system. Deliberate simplifications:

- **Factor model** uses liquid ETF proxies (SPY/IWM/VLUE/MTUM/QUAL) rather than the academic Ken French dataset — swappable in `factors.py`.
- **Monte Carlo VaR** assumes multivariate-normal daily returns (no fat tails / regime shifts yet); historical VaR is provided alongside as a non-parametric cross-check.
- **Risk-free rate** is approximated at 0 for daily factor regression.
- Data via Yahoo Finance (`yfinance`); swap in Polygon.io in `data.py` for production data quality.

**Roadmap:** Student-t / EWMA Monte Carlo · true Fama-French factors · geographic exposure · position-level marginal-VaR contribution · caching layer for the LLM narrator.

> **Disclaimer:** Educational tool. Not investment advice.
