const TOKEN_KEY = 'yantu_token'
const BASE = '/api'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  constructor(message, status = 0) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request(path, { method = 'GET', body, params, timeout = 45000 } = {}) {
  let url = `${BASE}${path}`
  if (params) {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.append(k, v)
    })
    const str = qs.toString()
    if (str) url += `?${str}`
  }
  const headers = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'

  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeout)
  let resp
  try {
    resp = await fetch(url, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })
  } catch (err) {
    clearTimeout(timer)
    if (err.name === 'AbortError') throw new ApiError('请求超时，请稍后重试', 408)
    throw new ApiError('网络连接失败，请确认后端服务已启动', 0)
  }
  clearTimeout(timer)

  let data = null
  const text = await resp.text()
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = null
    }
  }
  if (!resp.ok) {
    let detail = data?.detail
    if (Array.isArray(detail)) detail = detail.map((d) => d.msg || JSON.stringify(d)).join('；')
    if (!detail) detail = resp.status === 404 ? '请求的资源不存在' : `请求失败（${resp.status}）`
    if (resp.status === 401) {
      setToken('')
      window.dispatchEvent(new CustomEvent('yantu:unauthorized'))
    }
    throw new ApiError(detail, resp.status)
  }
  return data
}

export const api = {
  get: (path, params, opts = {}) => request(path, { method: 'GET', params, ...opts }),
  post: (path, body, opts = {}) => request(path, { method: 'POST', body: body ?? {}, ...opts }),
  put: (path, body, opts = {}) => request(path, { method: 'PUT', body: body ?? {}, ...opts }),
  patch: (path, body, opts = {}) => request(path, { method: 'PATCH', body: body ?? {}, ...opts }),
  del: (path, opts = {}) => request(path, { method: 'DELETE', ...opts }),
}

export default api
