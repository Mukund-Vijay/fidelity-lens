import { Fragment } from 'react'

// Correlation heatmap rendered as a CSS grid (blue = low, red = high correlation).
function color(v) {
  // v in [-1, 1] -> interpolate blue (low) to red (high)
  const t = (v + 1) / 2
  const r = Math.round(76 + t * (248 - 76))
  const g = Math.round(141 - t * (141 - 113))
  const b = Math.round(255 - t * (255 - 113))
  return `rgb(${r},${g},${b})`
}

export default function CorrelationHeatmap({ correlation }) {
  const { tickers, matrix } = correlation
  if (!tickers || tickers.length < 2) {
    return <div className="card"><h3>Correlation</h3><p className="muted">Need ≥ 2 holdings.</p></div>
  }
  const n = tickers.length
  const template = `48px repeat(${n}, 1fr)`
  return (
    <div className="card">
      <h3>Correlation Matrix · avg ρ {correlation.avg_correlation.toFixed(2)}</h3>
      <div className="heatmap" style={{ gridTemplateColumns: template }}>
        <div className="heat-label" />
        {tickers.map((t) => <div key={`h-${t}`} className="heat-label">{t}</div>)}
        {tickers.map((row) => (
          <Fragment key={`row-${row}`}>
            <div className="heat-label">{row}</div>
            {tickers.map((col) => {
              const v = matrix[col]?.[row] ?? 0
              return (
                <div key={`${row}-${col}`} className="heat-cell"
                  style={{ background: color(v), opacity: row === col ? 0.45 : 1 }}>
                  {v.toFixed(2)}
                </div>
              )
            })}
          </Fragment>
        ))}
      </div>
    </div>
  )
}
