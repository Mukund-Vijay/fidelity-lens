import { Bar, BarChart, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

function FactorTip({ active, payload }) {
  if (!active || !payload?.length) return null
  const d = payload[0].payload
  return (
    <div className="card" style={{ padding: 10, fontSize: 13 }}>
      <b>{d.factor}</b><br />
      β = {d.beta.toFixed(2)} · t = {d.t_stat.toFixed(1)}<br />
      <span className="muted">{d.significant ? 'statistically significant' : 'not significant'}</span>
    </div>
  )
}

export default function FactorChart({ factors }) {
  if (!factors?.available) {
    return <div className="card"><h3>Factor Exposure</h3><p className="muted">Factor data unavailable for this book.</p></div>
  }
  return (
    <div className="card">
      <h3>Factor Exposure (β) · R² {factors.r_squared.toFixed(2)}</h3>
      <ResponsiveContainer width="100%" height={220}>
        <BarChart data={factors.exposures} margin={{ top: 8, right: 8, bottom: 0, left: -18 }}>
          <XAxis dataKey="factor" tick={{ fill: '#8a97ad', fontSize: 12 }} axisLine={false} tickLine={false} />
          <YAxis tick={{ fill: '#8a97ad', fontSize: 12 }} axisLine={false} tickLine={false} />
          <ReferenceLine y={0} stroke="#232c3d" />
          <Tooltip content={<FactorTip />} cursor={{ fill: 'rgba(255,255,255,0.04)' }} />
          <Bar dataKey="beta" radius={[4, 4, 0, 0]}>
            {factors.exposures.map((e, i) => (
              <Cell key={i} fill={e.significant ? (e.beta >= 0 ? '#4c8dff' : '#f87171') : '#3a4a63'} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
      <p className="muted" style={{ fontSize: 12, marginTop: 4 }}>
        Alpha (annualized): {(factors.alpha_annualized * 100).toFixed(1)}% · bars faded = not significant (|t| &lt; 1.96)
      </p>
    </div>
  )
}
