import { useState } from 'react'

export default function PortfolioInput({ positions, setPositions, portfolioValue, setPortfolioValue, onAnalyze, onLoadSample, loading }) {
  const [name, setName] = useState('My Portfolio')

  const update = (i, field, val) => {
    const next = positions.slice()
    next[i] = { ...next[i], [field]: field === 'weight' ? val : val.toUpperCase() }
    setPositions(next)
  }
  const remove = (i) => setPositions(positions.filter((_, j) => j !== i))
  const add = () => setPositions([...positions, { ticker: '', weight: 5 }])

  const totalWeight = positions.reduce((s, p) => s + (parseFloat(p.weight) || 0), 0)

  return (
    <div className="card">
      <h3>Portfolio</h3>
      <input value={name} onChange={(e) => setName(e.target.value)} style={{ width: '100%', marginBottom: 12 }} />

      <div className="pos-row" style={{ color: 'var(--muted)', fontSize: 12 }}>
        <span>Ticker</span><span>Weight %</span><span></span>
      </div>
      {positions.map((p, i) => (
        <div className="pos-row" key={i}>
          <input value={p.ticker} placeholder="AAPL" onChange={(e) => update(i, 'ticker', e.target.value)} />
          <input type="number" value={p.weight} onChange={(e) => update(i, 'weight', e.target.value)} />
          <button className="icon-btn" onClick={() => remove(i)} title="Remove">×</button>
        </div>
      ))}
      <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
        Total: {totalWeight.toFixed(0)}% <span style={{ opacity: 0.7 }}>(auto-normalized)</span>
      </div>

      <div className="row-actions">
        <button className="ghost" onClick={add}>+ Add position</button>
        <button className="ghost" onClick={onLoadSample}>Load sample</button>
      </div>

      <label className="field-label">Portfolio value ($)</label>
      <input type="number" value={portfolioValue} onChange={(e) => setPortfolioValue(e.target.value)} style={{ width: '100%' }} />

      <button className="primary" onClick={() => onAnalyze(name)} disabled={loading} style={{ width: '100%', marginTop: 16 }}>
        {loading ? <span className="spinner" /> : 'Analyze Risk'}
      </button>
    </div>
  )
}
