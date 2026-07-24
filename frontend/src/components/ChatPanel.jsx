import { useRef, useState } from 'react'
import { api } from '../api'

const SUGGESTIONS = [
  'What if I trim NVDA by half?',
  'What is my biggest risk?',
  'Sell all AMD',
  'What if I increase JPM by 50%?',
]

export default function ChatPanel({ positions, portfolioValue }) {
  const [messages, setMessages] = useState([
    { role: 'bot', text: 'Ask me about your portfolio’s risk, or try a what-if like “trim NVDA by half”. Every answer is re-simulated on live price data.' },
  ])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const logRef = useRef(null)

  const send = async (text) => {
    const q = (text ?? input).trim()
    if (!q || busy) return
    setInput('')
    setMessages((m) => [...m, { role: 'user', text: q }])
    setBusy(true)
    try {
      const res = await api.chat(positions, q, parseFloat(portfolioValue))
      setMessages((m) => [...m, { role: 'bot', text: res.answer, kind: res.kind, adj: res.adjustments }])
    } catch (e) {
      setMessages((m) => [...m, { role: 'bot', text: `Error: ${e.message}`, kind: 'error' }])
    } finally {
      setBusy(false)
      requestAnimationFrame(() => { if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight })
    }
  }

  return (
    <div className="card">
      <h3>Ask Fidelity Lens</h3>
      <div className="chat">
        <div className="chat-log" ref={logRef}>
          {messages.map((m, i) => (
            <div className={`msg ${m.role}`} key={i}>
              {m.kind && m.kind !== 'error' && <div className="kind">{m.kind === 'whatif' ? `re-simulated · ${m.adj || ''}` : m.kind}</div>}
              {m.text}
            </div>
          ))}
          {busy && <div className="msg bot"><span className="spinner" /> re-simulating…</div>}
        </div>
        <div className="suggestions">
          {SUGGESTIONS.map((s) => <button className="chip" key={s} onClick={() => send(s)}>{s}</button>)}
        </div>
        <div className="chat-input">
          <input value={input} placeholder="Ask a question…" onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && send()} />
          <button className="primary" onClick={() => send()} disabled={busy}>Send</button>
        </div>
      </div>
    </div>
  )
}
