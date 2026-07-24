const pct = (x) => `${(x * 100).toFixed(1)}%`
const money = (x) => `$${Math.round(x).toLocaleString()}`

function Tile({ label, value, sub, tone }) {
  return (
    <div className={`metric ${tone || ''}`}>
      <div className="label">{label}</div>
      <div className="value">{value}</div>
      {sub && <div className="sub">{sub}</div>}
    </div>
  )
}

export default function RiskSummary({ report }) {
  const h = report.var.historical
  const mc = report.var.monte_carlo
  const conf = Math.round(report.confidence * 100)
  return (
    <div className="grid cols-metrics">
      <Tile label={`1-Day VaR (${conf}%, historical)`} value={pct(h.var)} sub={money(h.var_dollar)} tone="danger" />
      <Tile label="1-Day VaR (Monte Carlo)" value={pct(mc.var)} sub={`95% CI ${pct(mc.ci_low)}–${pct(mc.ci_high)}`} tone="danger" />
      <Tile label={`Expected Shortfall (CVaR)`} value={pct(h.cvar)} sub={money(h.cvar_dollar)} tone="warn" />
      <Tile label="Annualized Volatility" value={pct(report.annualized_volatility)} tone="warn" />
      <Tile label="Max Drawdown" value={pct(report.drawdown.max_drawdown)} tone="danger" />
      <Tile label="Sharpe (lookback)" value={report.sharpe.toFixed(2)} tone={report.sharpe >= 1 ? 'good' : ''} />
      <Tile label="Effective Positions" value={report.concentration.effective_positions.toFixed(1)}
        sub={`of ${report.concentration.n_positions} · HHI ${report.concentration.hhi.toFixed(2)}`} />
      <Tile label={`Top Holding · ${report.concentration.largest_holding}`}
        value={pct(report.concentration.largest_weight)} tone={report.concentration.largest_weight > 0.3 ? 'warn' : ''} />
    </div>
  )
}
