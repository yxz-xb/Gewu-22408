import type { ChatMessage, RagSource } from '@/types'
import { createSseReader } from './sse'

const TOKEN_KEY = 'yantu_token'
const BASE = '/api'

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || ''
}

export function setToken(token: string): void {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  status: number

  constructor(message: string, status = 0) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

interface RequestOptions {
  method?: string
  body?: unknown
  params?: Record<string, string | number | boolean | null | undefined>
  timeout?: number
}

function buildUrl(path: string, params?: RequestOptions['params']): string {
  let url = `${BASE}${path}`
  if (params) {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') qs.append(k, String(v))
    })
    const str = qs.toString()
    if (str) url += `?${str}`
  }
  return url
}

function authHeaders(token?: string): Record<string, string> {
  const headers: Record<string, string> = {}
  const t = token ?? getToken()
  if (t) headers.Authorization = `Bearer ${t}`
  return headers
}

function handleUnauthorized(): void {
  setToken('')
  window.dispatchEvent(new CustomEvent('yantu:unauthorized'))
}

async function parseError(resp: Response): Promise<ApiError> {
  let data: any = null
  try {
    const text = await resp.text()
    if (text) data = JSON.parse(text)
  } catch {
    data = null
  }
  let detail = data?.detail
  if (Array.isArray(detail)) detail = detail.map((d: any) => d.msg || JSON.stringify(d)).join('；')
  if (!detail) detail = resp.status === 404 ? '请求的资源不存在' : `请求失败（${resp.status}）`
  if (resp.status === 401) handleUnauthorized()
  return new ApiError(String(detail), resp.status)
}

async function request<T = any>(
  path: string,
  { method = 'GET', body, params, timeout = 45000 }: RequestOptions = {}
): Promise<T> {
  const url = buildUrl(path, params)
  const headers = authHeaders()
  if (body !== undefined) headers['Content-Type'] = 'application/json'

  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeout)
  let resp: Response
  try {
    resp = await fetch(url, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })
  } catch (err: any) {
    clearTimeout(timer)
    if (err?.name === 'AbortError') throw new ApiError('请求超时，请稍后重试', 408)
    throw new ApiError('网络连接失败，请确认后端服务已启动', 0)
  }
  clearTimeout(timer)

  if (!resp.ok) throw await parseError(resp)
  if (resp.status === 204) return null as T
  const text = await resp.text()
  if (!text) return null as T
  try {
    return JSON.parse(text) as T
  } catch {
    return null as T
  }
}

export const api = {
  get: <T = any>(path: string, params?: RequestOptions['params'], opts: RequestOptions = {}) =>
    request<T>(path, { method: 'GET', params, ...opts }),
  post: <T = any>(path: string, body?: unknown, opts: RequestOptions = {}) =>
    request<T>(path, { method: 'POST', body: body ?? {}, ...opts }),
  put: <T = any>(path: string, body?: unknown, opts: RequestOptions = {}) =>
    request<T>(path, { method: 'PUT', body: body ?? {}, ...opts }),
  patch: <T = any>(path: string, body?: unknown, opts: RequestOptions = {}) =>
    request<T>(path, { method: 'PATCH', body: body ?? {}, ...opts }),
  del: <T = any>(path: string, opts: RequestOptions = {}) => request<T>(path, { method: 'DELETE', ...opts }),
}

// ------------------------------------------------------------------ SSE streaming

export interface ChatStreamPayload {
  message: string
  sessionId?: string | null
  provider?: string
}

export interface ChatStreamMeta {
  sessionId: string
  mode: string
  provider: string
  suggestions: string[]
  sources: RagSource[]
}

export interface ChatStreamDone extends ChatStreamMeta {
  reply: string
  session?: Record<string, any>
  messages?: ChatMessage[]
}

export interface ChatStreamHandlers {
  onMeta?: (meta: ChatStreamMeta) => void
  onDelta?: (text: string) => void
  /** 流式中断回退时，要求丢弃已接收的残缺增量 */
  onReset?: (data?: { reason?: string }) => void
  onDone?: (done: ChatStreamDone) => void
}

/**
 * 以 SSE 方式消费 /api/ai/chat/stream。
 * 服务端事件：meta（元信息/来源）、delta（文本增量）、done（完整结果）。
 */
export async function streamChat(
  payload: ChatStreamPayload,
  handlers: ChatStreamHandlers,
  opts: { signal?: AbortSignal; timeout?: number } = {}
): Promise<void> {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), opts.timeout ?? 120000)
  const onExternalAbort = () => controller.abort()
  opts.signal?.addEventListener('abort', onExternalAbort, { once: true })

  let resp: Response
  try {
    resp = await fetch(`${BASE}/ai/chat/stream`, {
      method: 'POST',
      headers: { ...authHeaders(), 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify(payload),
      signal: controller.signal,
    })
  } catch (err: any) {
    clearTimeout(timer)
    opts.signal?.removeEventListener('abort', onExternalAbort)
    if (err?.name === 'AbortError') throw new ApiError('请求超时，请稍后重试', 408)
    throw new ApiError('网络连接失败，请确认后端服务已启动', 0)
  }
  if (!resp.ok) {
    clearTimeout(timer)
    opts.signal?.removeEventListener('abort', onExternalAbort)
    throw await parseError(resp)
  }
  const contentType = resp.headers.get('content-type') || ''
  if (!resp.body || !contentType.includes('text/event-stream')) {
    clearTimeout(timer)
    opts.signal?.removeEventListener('abort', onExternalAbort)
    throw new ApiError('服务端未返回事件流', 0)
  }

  const reader = resp.body.getReader()
  const decoder = new TextDecoder('utf-8')
  const sse = createSseReader(handlers)

  try {
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      sse.push(decoder.decode(value, { stream: true }))
    }
    sse.push(decoder.decode())
    const finished = sse.flush()
    if (!finished) throw new ApiError('回答流意外中断，请重试', 0)
  } finally {
    clearTimeout(timer)
    opts.signal?.removeEventListener('abort', onExternalAbort)
  }
}

export default api
