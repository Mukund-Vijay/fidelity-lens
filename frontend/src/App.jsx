import { useEffect, useState } from 'react'
import { api } from './api'
import PortfolioInput from './components/PortfolioInput'
import RiskSummary from './components/RiskSummary'
import NarrativePanel from './components/NarrativePanel'
import FactorChart from './components/FactorChart'
import CorrelationHeatmap from './components/CorrelationHeatmap'
import AllocationCharts from './components/AllocationCharts'
import ChatPanel from './components/ChatPanel'

export default function App() {
  const [positions, setPositions] = useState([
    { ticker: 'NVDA', weight: 30 }, { ticker: 'MSFT', weight: 20 },
    { ticker: 'AAPL', weight: 15 }, { ticker: 'AMD', weight: 15 },
    { ticker: 'GOOGL', weight: 10 }, { ticker: 'JPM', weight: 10 },
  ])
  const [portfolioValue, setPortfolioValue] = useState(100000)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const analyze = async () => {
    setLoading(true); setError(null)
    try {
      const clean = positions.filter((p) => p.ticker.trim())
        .map((p) => ({ ticker: p.ticker.trim().toUpperCase(), weight: parseFloat(p.weight) || 0 }))
      const res = await api.analyze(clean, parseFloat(portfolioValue), 'My Portfolio')
      setResult(res)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  const loadSample = async () => {
    const s = await api.sample()
    setPositions(s.positions.map((p) => ({ ticker: p.ticker, weight: p.weight * 100 })))
    setPortfolioValue(s.portfolio_value)
  }

  // Auto-analyze the default portfolio on first load.
  useEffect(() => { analyze() /* eslint-disable-next-line */ }, [])

  const report = result?.report
  const cleanPositions = positions.filter((p) => p.ticker.trim())
    .map((p) => ({ ticker: p.ticker.trim().toUpperCase(), weight: parseFloat(p.weight) || 0 }))

  return (
    <div className="app">
      <div className="header">
        <h1>Fidelity<span className="lens"> Lens</span></h1>
        <span className="tag">Portfolio Risk & Explainability Engine</span>
      </div>
      <p className="subtitle">Real quant risk analytics — VaR, factor exposure, concentration — with an evidence-backed AI narrative. Numbers are computed, never hallucinated.</p>

      <div className="grid cols-2">
        <PortfolioInput
          positions={positions} setPositions={setPositions}
          portfolioValue={portfolioValue} setPortfolioValue={setPortfolioValue}
          onAnalyze={analyze} onLoadSample={loadSample} loading={loading}
        />

        <div className="grid">
          {error && <div className="card error">⚠ {error}</div>}
          {!report && !error && <div className="card muted">Analyzing portfolio…</div>}
          {report && (
            <>
              <RiskSummary report={report} />
              <NarrativePanel narrative={result.narrative} drivers={result.drivers}
                evidence={result.evidence} engine={result.engine} />
            </>
          )}
        </div>
      </div>

      {report && (
        <>
          <div className="section-title">Risk Decomposition</div>
          <div className="grid" style={{ gridTemplateColumns: '1fr 1fr', alignItems: 'start' }}>
            <FactorChart factors={result.factors} />
            <CorrelationHeatmap correlation={report.correlation} />
            <AllocationCharts report={report} />
            <ChatPanel positions={cleanPositions} portfolioValue={portfolioValue} />
          </div>
        </>
      )}

      <p className="muted" style={{ fontSize: 12, marginTop: 28, textAlign: 'center' }}>
        Fidelity Lens · educational tool, not investment advice · data via Yahoo Finance
      </p>
    </div>
  )
}
