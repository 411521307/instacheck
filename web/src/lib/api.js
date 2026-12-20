const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '')

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  const text = await res.text()
  let data = null
  try { data = text ? JSON.parse(text) : null } catch { data = text }
  if (!res.ok) {
    const detail = data && typeof data === 'object' && data.detail ? data.detail : `Request failed (${res.status})`
    const err = new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
    err.status = res.status
    err.data = data
    throw err
  }
  return data
}

export function getApiBase() {
  return API_BASE
}

export async function getHealth() {
  return request('/api/health')
}

export async function postCheck(payload) {
  return request('/api/check', { method: 'POST', body: JSON.stringify(payload) })
}

export async function getHistory(limit = 20) {
  return request(`/api/history?limit=${encodeURIComponent(limit)}`)
}

export async function getCheck(id) {
  return request(`/api/checks/${encodeURIComponent(id)}`)
}

export async function postInvestigate(payload) {
  return request('/api/investigate', { method: 'POST', body: JSON.stringify(payload) })
}

export async function postScamCheck(payload) {
  return request('/api/scam-check', { method: 'POST', body: JSON.stringify(payload) })
}

export async function postSmartCheck(payload) {
  return request('/api/smart-check', { method: 'POST', body: JSON.stringify(payload) })
}
