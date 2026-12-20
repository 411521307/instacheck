const API_BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '')

async function request(path, options = {}) {
  const { auth = true, headers: extraHeaders = {}, ...fetchOptions } = options
  const headers = { 'Content-Type': 'application/json', ...extraHeaders }
  const token = auth ? getAccessToken() : null
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(`${API_BASE}${path}`, { ...fetchOptions, headers })
  const text = await res.text()
  let data = null
  try { data = text ? JSON.parse(text) : null } catch { data = text }
  if (!res.ok) {
    if (res.status === 401 && auth) {
      clearAccessToken()
      window.dispatchEvent(new CustomEvent('ailab-auth-expired'))
    }
    const detail = data && typeof data === 'object' && data.detail ? data.detail : `Request failed (${res.status})`
    const err = new Error(typeof detail === 'string' ? detail : JSON.stringify(detail))
    err.status = res.status
    err.data = data
    throw err
  }
  return data
}

const TOKEN_KEY = 'ailab_access_token'

export function getAccessToken() {
  return window.sessionStorage.getItem(TOKEN_KEY)
}

export function clearAccessToken() {
  window.sessionStorage.removeItem(TOKEN_KEY)
}

export async function login(password) {
  const result = await request('/api/auth/login', {
    method: 'POST',
    auth: false,
    body: JSON.stringify({ password }),
  })
  window.sessionStorage.setItem(TOKEN_KEY, result.access_token)
  return result
}

export function getAccessSession() {
  return request('/api/auth/session')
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
