/** 跨模块共享的前端类型定义 */

export interface User {
  id: string
  name: string
  studentId: string
  school: string
  email?: string
  bio?: string
  avatarColor?: string
  targetSchoolId?: string
  targetSchoolName?: string
  targetMajor?: string
  examYear?: number
  examDate?: string
  dailyGoalMinutes?: number
  weeklyGoalQuestions?: number
  role: 'admin' | 'user' | string
  isDemo?: boolean
  initial?: string
  createdAt?: string
  updatedAt?: string
  stats?: Record<string, number>
  preferences?: Record<string, boolean>
}

export interface AuthPayload {
  token: string
  user: User
}

export interface RagSource {
  id: string
  type: 'knowledge' | 'video' | 'question' | 'note' | 'wrong' | string
  typeLabel?: string
  title: string
  snippet: string
  url: string
  subject?: string
  score?: number
  paperId?: string
  questionId?: string
  videoId?: string
  noteId?: string
  knowledgePoints?: string[]
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  createdAt?: string
  mode?: string
  provider?: string
  suggestions?: string[]
  sources?: RagSource[]
  rag?: boolean
  error?: boolean
  streaming?: boolean
}

export interface AiSession {
  id: string
  title: string
  preview?: string
  createdAt?: string
  updatedAt?: string
  messageCount?: number
}

export interface AdminUserRow {
  id: string
  studentId: string
  name: string
  school: string
  email?: string
  role: 'admin' | 'user' | string
  isDemo?: boolean
  createdAt?: string
  updatedAt?: string
  stats?: { notes: number; vocab: number }
}

export interface ContentOverride {
  kind: 'school' | 'question' | 'video'
  targetId: string
  patch: Record<string, unknown>
  deleted: boolean
  updatedBy: string
  updatedAt: string
}

export interface AuditLog {
  id?: number
  actorId: string
  actorName: string
  action: string
  targetKind: string
  targetId: string
  detail: Record<string, unknown>
  createdAt: string
}

export interface WebVitalSummary {
  name: string
  count: number
  p50: number
  p75: number
  p95: number
  samples: number
}

export interface RagEmbeddingInfo {
  provider: 'api' | 'hash' | string
  configured?: string
  model: string
  dim: number
  hybridAlpha?: number
  rerank?: boolean
}

export interface AiCallRecord {
  ts: string
  provider: string
  mode: string
  model?: string
  stream: boolean
  ok: boolean
  fallback: boolean
  latencyMs: number
  promptTokens: number
  completionTokens: number
  totalTokens: number
  estimated: boolean
  error?: string
  promptVersion?: string
}

export interface AiObservability {
  calls: number
  ok: number
  failed: number
  fallbacks: number
  streamCalls: number
  successRate: number
  avgLatencyMs: number
  tokens: { prompt: number; completion: number; total: number; estimated: number }
  lastCallAt?: string
  lastError?: string
  byProvider?: Record<string, any>
  byMode?: Record<string, any>
  recent: AiCallRecord[]
  promptVersion?: string
}

export interface AdminOverview {
  users: { total: number; admins: number }
  data: {
    mysql: Record<string, number>
    redis: { notes: number; vocab: number }
    sync: {
      pending: number
      dead: number
      flushedTotal: number
      failedTotal: number
      deadTotal: number
      lastFlushAt: string
      lastError: string
    }
  }
  content: { overrides: number; byKind: Record<string, number> }
  rag: {
    built: boolean
    docs: number
    dim: number
    builtAt: number
    byType: Record<string, number>
    embedding?: RagEmbeddingInfo
  }
  ai?: AiObservability
  mysql: { enabled: boolean; connected: boolean; database: string; host: string }
  metrics: { counters: Record<string, number>; routes: Array<Record<string, any>>; uptimeSec: number }
  webVitals: WebVitalSummary[]
  recentAudit: AuditLog[]
}

export interface School {
  id: string
  name: string
  province?: string
  city?: string
  level?: string
  tier?: string
  score2026?: number
  scoreLines?: Array<{ year: number; score: number }>
  tags?: string[]
  description?: string
  photo?: string
  hasOverride?: boolean
  [key: string]: any
}

export interface PaperSummary {
  id: string
  title: string
  shortTitle?: string
  subject: string
  subjectName?: string
  year?: number
  questionCount?: number
  [key: string]: any
}

export interface PaperQuestion {
  id: string
  number?: number
  type?: string
  stem: string
  answer?: string
  difficulty?: string
  knowledgePoints?: string[]
  module?: string
  options?: Array<{ key: string; text: string }>
  explanation?: Record<string, string>
  hasOverride?: boolean
  [key: string]: any
}

export interface VideoItem {
  id: string
  title: string
  subject?: string
  instructor?: string
  difficulty?: string
  summary?: string
  tags?: string[]
  hasOverride?: boolean
  [key: string]: any
}
