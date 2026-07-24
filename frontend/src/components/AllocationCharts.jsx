import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'

const COLORS = ['#4c8dff', '#34d399', '#fbbf24', '#f87171', '#a78bfa', '#22d3ee', '#f472b6', '#94a3b8']

export default function AllocationCharts({ report }) {
  const sectors = (report.sector_exposure || []).map((s) => ({ name: s.sector, value: +(s.weight * 100).toFixed(1) }))
  const weights = Object.entries(report.weights)
    .map(([name, w]) => ({ name, value: +(w * 100).toFixed(1) }))
    .sort((a, b) => b.value - a.value)

  return (
    <div className="card">
      <h3>Allocation & Sector Exposure</h3>
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
        <Donut title="By holding" data={weights} />
        <Donut title="By sector" data={sectors} />
      </div>
    </div>
  )
}

function Donut({ title, data }) {
  if (!data.length) return <div className="muted" style={{ fontSize: 12 }}>{title}: n/a</div>
  return (
    <div>
      <div className="muted" style={{ fontSize: 12, textAlign: 'center', marginBottom: 4 }}>{title}</div>
      <ResponsiveContainer width="100%" height={170}>
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" innerRadius={38} outerRadius={64} paddingAngle={2}>
            {data.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
          </Pie>
          <Tooltip formatter={(v, n) => [`${v}%`, n]}
            contentStyle={{ background: '#131824', border: '1px solid #232c3d', borderRadius: 8, fontSize: 12 }} />
        </PieChart>
      </ResponsiveContainer>
    </div>
  )
}
