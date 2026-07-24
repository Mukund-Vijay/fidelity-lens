// Render **bold** spans without pulling in a markdown library.
function RichText({ text }) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g)
  return parts.map((p, i) =>
    p.startsWith('**') && p.endsWith('**') ? <strong key={i}>{p.slice(2, -2)}</strong> : <span key={i}>{p}</span>
  )
}

export default function NarrativePanel({ narrative, drivers, evidence, engine }) {
  const maxSev = Math.max(1e-6, ...(drivers || []).map((d) => d.severity))
  return (
    <div className="card">
      <h3>Risk Narrative
        <span className="tag" style={{ marginLeft: 10, textTransform: 'none' }}>
          {engine === 'llm' ? '🧠 LLM (evidence-grounded)' : '📊 evidence-backed'}
        </span>
      </h3>
      <p className="narrative"><RichText text={narrative} /></p>

      {drivers?.length > 0 && (
        <div className="drivers">
          {drivers.map((d, i) => (
            <div className="driver" key={i}>
              <div className="bar" style={{ width: `${20 + (d.severity / maxSev) * 90}px`,
                background: d.severity > 0.66 ? 'var(--danger)' : d.severity > 0.4 ? 'var(--warn)' : 'var(--accent)' }} />
              <div className="txt"><b>{d.driver}</b> <span>— {d.detail}</span></div>
            </div>
          ))}
        </div>
      )}

      {evidence?.length > 0 && (
        <details className="evidence">
          <summary>Show evidence ({evidence.length} audited metrics)</summary>
          <table>
            <tbody>
              {evidence.map((e, i) => (
                <tr key={i}>
                  <td>{e.claim}<span className="src">{e.source}</span></td>
                  <td>{e.value}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}
    </div>
  )
}
