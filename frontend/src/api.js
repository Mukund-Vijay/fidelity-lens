// Thin client for the Fidelity Lens backend. Requests are proxied to :8000 by Vite.

async function post(path, body) {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}))
    throw new Error(detail.detail || `Request failed (${res.status})`)
  }
  return res.json()
}

export const api = {
  sample: () => fetch('/api/sample').then((r) => r.json()),
  health: () => fetch('/api/health').then((r) => r.json()),
  analyze: (positions, portfolio_value, name) =>
    post('/api/analyze', { positions, portfolio_value, name }),
  whatif: (positions, adjustments, portfolio_value) =>
    post('/api/whatif', { positions, adjustments, portfolio_value }),
  chat: (positions, question, portfolio_value) =>
    post('/api/chat', { positions, question, portfolio_value }),
}
