<script setup>
import { ref, computed, onMounted, nextTick, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Plus, MessageSquare, Trash2, Send, Sparkles, BrainCircuit, CalendarDays, BookOpen, GraduationCap,
  Loader2, ChevronRight, Lightbulb, Copy, Check, PanelLeft, X, Target, ListChecks, ArrowUpRight, Bot, RotateCcw,
} from 'lucide-vue-next'
import api from '@/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { relativeTime, formatDate } from '@/utils/format'
import MarkdownView from '@/components/MarkdownView.vue'
import BrandMark from '@/components/BrandMark.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const sessions = ref([])
const sessionsLoading = ref(true)
const currentSessionId = ref('')
const messages = ref([])
const loadingMessages = ref(false)
const sending = ref(false)
const input = ref('')
const suggestions = ref([])
const scrollRef = ref(null)
const inputRef = ref(null)
const sideOpen = ref(false)
const copiedIndex = ref(-1)
const aiStatus = ref(null)
const modelChoice = ref(localStorage.getItem('yantu_ai_model') || 'auto')
const modelOptions = [
  { id: 'auto', label: '自动切换', desc: '豆包 → 千问 → Kilo' },
  { id: 'doubao', label: '豆包', desc: '免费模型' },
  { id: 'qwen', label: '千问', desc: '免费模型' },
  { id: 'kilo', label: 'Kilo', desc: '免费模型' },
]

function setModel(id) {
  modelChoice.value = id
  try { localStorage.setItem('yantu_ai_model', id) } catch { /* ignore */ }
}

const starters = [
  { icon: BrainCircuit, title: '学情诊断', desc: '结合水平与进度分析薄弱点', prompt: '分析我最近的薄弱点', cls: 'primary' },
  { icon: CalendarDays, title: '本周计划', desc: '结合剩余天数生成可执行计划', prompt: '给我一份本周学习计划', cls: 'green' },
  { icon: ListChecks, title: '错题复盘', desc: '逐题复盘最近的错题与错因', prompt: '复盘我最近的错题', cls: 'gold' },
  { icon: GraduationCap, title: '择校建议', desc: '22408 / 11408 院校梯度对比', prompt: '22408 有哪些 211 院校？', cls: 'blue' },
  { icon: Sparkles, title: '自由问答', desc: '像网页版 AI 一样问任意问题', prompt: '请用通俗的话解释操作系统的 PV 操作，并举一个例子', cls: 'primary' },
  { icon: BookOpen, title: '解题讲解', desc: '贴出不会的题，一步步讲清楚', prompt: '我有一道不会的题，请帮我一步步讲解：', cls: 'green' },
]

const currentSession = computed(() => sessions.value.find((s) => s.id === currentSessionId.value) || null)
const quickPrompts = ['给我一份本周学习计划', '分析我最近的薄弱点', '复盘我最近的错题', '操作系统 PV 操作怎么学？', '帮我讲讲 Cache 地址划分']
const showWelcome = computed(() => !messages.value.length && !loadingMessages.value)
const providerLabel = computed(() => aiStatus.value?.provider?.label || '免费大模型 + 教研引擎')
const userStats = computed(() => auth.user?.stats || {})
const useScore = computed(() => {
  const s = userStats.value
  if (!s.questionsDone) return '尚未开始刷题'
  return `已做 ${s.questionsDone} 题 · 正确率 ${Math.round((s.accuracy || 0) * 100)}%`
})
function providerTag(mode) {
  if (mode === 'llm') return '大模型'
  if (mode === 'free-llm') return '免费大模型'
  return '教研知识引擎'
}
function providerTagClass(mode) {
  return mode === 'local' ? 'solid-green' : 'solid-purple'
}

function scrollBottom() {
  nextTick(() => {
    if (scrollRef.value) scrollRef.value.scrollTop = scrollRef.value.scrollHeight
  })
}

async function loadSessions() {
  sessionsLoading.value = true
  try {
    const res = await api.get('/ai/sessions')
    sessions.value = res.items || []
  } catch (e) {
    ui.toast(e.message || '会话列表加载失败', 'error')
  } finally {
    sessionsLoading.value = false
  }
}

async function loadSession(id) {
  if (sending.value) return
  sideOpen.value = false
  currentSessionId.value = id
  loadingMessages.value = true
  messages.value = []
  suggestions.value = []
  try {
    const res = await api.get(`/ai/sessions/${id}`)
    messages.value = res.messages || []
    const last = [...messages.value].reverse().find((m) => m.role === 'assistant')
    suggestions.value = last?.suggestions || []
    scrollBottom()
  } catch (e) {
    ui.toast(e.message || '会话加载失败', 'error')
  } finally {
    loadingMessages.value = false
  }
}

function newChat() {
  if (sending.value) return
  currentSessionId.value = ''
  messages.value = []
  suggestions.value = []
  input.value = ''
  sideOpen.value = false
  nextTick(() => inputRef.value?.focus())
}

async function send(text, opts = {}) {
  if (sending.value) return
  const message = String(text ?? input.value).trim()
  if (!message) return
  input.value = ''
  suggestions.value = []
  if (!opts.skipUser) messages.value.push({ role: 'user', content: message, createdAt: new Date().toISOString() })
  sending.value = true
  scrollBottom()
  try {
    const res = await api.post('/ai/chat', { message, sessionId: currentSessionId.value || null, provider: modelChoice.value }, { timeout: 80000 })
    currentSessionId.value = res.sessionId
    // 用服务端时间戳替换本地用户消息
    if (res.messages?.[0]) messages.value[messages.value.length - 1] = res.messages[0]
    messages.value.push(res.messages?.[1] || { role: 'assistant', content: res.reply, mode: res.mode, createdAt: new Date().toISOString() })
    suggestions.value = res.suggestions || []
    const sess = res.session
    if (sess) {
      const idx = sessions.value.findIndex((s) => s.id === sess.id)
      const merged = { ...sess, messageCount: (sessions.value[idx]?.messageCount || 0) + 2 }
      if (idx >= 0) sessions.value.splice(idx, 1, merged)
      else sessions.value.unshift(merged)
    }
    scrollBottom()
  } catch (e) {
    messages.value.push({
      role: 'assistant', error: true, createdAt: new Date().toISOString(),
      content: `抱歉，我暂时无法回答：${e.message || '服务异常'}。请稍后重试，或检查后端服务是否正常运行。`,
    })
    ui.toast(e.message || '发送失败', 'error')
  } finally {
    sending.value = false
    nextTick(() => inputRef.value?.focus())
  }
}

async function regenerate(index) {
  if (sending.value) return
  const target = messages.value[index]
  if (!target || target.role !== 'assistant') return
  let userText = ''
  for (let j = index - 1; j >= 0; j--) {
    if (messages.value[j].role === 'user') { userText = messages.value[j].content; break }
  }
  if (!userText) return
  messages.value.splice(index, 1)
  suggestions.value = []
  await send(userText, { skipUser: true })
}

function onKeydown(e) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    send()
  }
}

async function deleteSession(s, event) {
  event?.stopPropagation?.()
  if (!window.confirm(`确定删除会话「${s.title}」吗？`)) return
  try {
    await api.del(`/ai/sessions/${s.id}`)
    sessions.value = sessions.value.filter((x) => x.id !== s.id)
    if (currentSessionId.value === s.id) newChat()
    ui.toast('会话已删除', 'info')
  } catch (e) {
    ui.toast(e.message || '删除失败', 'error')
  }
}

async function copyMessage(m, i) {
  try {
    await navigator.clipboard.writeText(m.content || '')
    copiedIndex.value = i
    setTimeout(() => { if (copiedIndex.value === i) copiedIndex.value = -1 }, 1600)
  } catch {
    ui.toast('复制失败，请手动选择文本', 'error')
  }
}

function formatMsgTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

function autoGrow() {
  const el = inputRef.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(132, Math.max(24, el.scrollHeight)) + 'px'
}

onMounted(async () => {
  api.get('/ai/status').then((res) => { aiStatus.value = res }).catch(() => {})
  await loadSessions()
  const q = String(route.query.q || '').trim()
  if (q) {
    await send(q)
  } else if (sessions.value.length) {
    await loadSession(sessions.value[0].id)
  }
  nextTick(() => inputRef.value?.focus())
})
</script>

<template>
  <div class="page ai-page">
    <div class="page-head ai-head">
      <div>
        <div class="kicker">AI TUTOR · 你的备考搭子</div>
        <h1>AI 问答</h1>
        <p class="lead">自动调用免费大模型（已配置自有模型时优先使用），并带着你的水平、进度、薄弱点与错题上下文回答；保留教研知识引擎兜底，支持自由问答、概念讲解、解题辅导与规划诊断。</p>
      </div>
      <div class="ai-head-right">
        <div class="ai-status"><span class="pulse" /> 助教在线 <span class="tag">{{ providerLabel }}</span></div>
      </div>
    </div>

    <div class="ai-shell card">
      <transition name="fade">
        <div v-if="sideOpen" class="ai-side-overlay" @click="sideOpen = false" />
      </transition>

      <!-- Sessions sidebar -->
      <aside class="ai-side" :class="{ open: sideOpen }">
        <div class="side-top">
          <div class="side-label">CONVERSATIONS</div>
          <button class="btn btn-primary btn-sm btn-block new-chat" @click="newChat"><Plus :size="15" /> 新对话</button>
        </div>
        <div class="session-list">
          <div v-if="sessionsLoading" class="session-loading">
            <div v-for="i in 4" :key="i" class="skeleton" style="height: 64px; border-radius: 12px" />
          </div>
          <div v-else-if="!sessions.length" class="session-empty">
            <MessageSquare :size="22" />
            <p>还没有对话记录<br />从右侧选一个问题开始吧</p>
          </div>
          <button
            v-for="s in sessions" :key="s.id" class="session-item" :class="{ active: currentSessionId === s.id }"
            @click="loadSession(s.id)"
          >
            <span class="si-ico"><MessageSquare :size="15" /></span>
            <span class="si-main">
              <span class="si-title ellipsis">{{ s.title }}</span>
              <span class="si-preview ellipsis">{{ s.preview || '暂无回复' }}</span>
              <span class="si-time">{{ relativeTime(s.updatedAt) }} · {{ s.messageCount || 2 }} 条消息</span>
            </span>
            <span class="si-del" title="删除会话" @click="deleteSession(s, $event)"><Trash2 :size="14" /></span>
          </button>
        </div>
        <div class="side-foot">
          <BrandMark :size="28" />
          <span>回答基于你的学习数据与内置教研知识库生成，仅供备考参考。</span>
        </div>
      </aside>

      <!-- Chat main -->
      <section class="chat-main">
        <header class="chat-head">
          <button class="chat-menu icon-btn" aria-label="会话列表" @click="sideOpen = !sideOpen"><PanelLeft :size="18" /></button>
          <div class="chat-title-wrap">
            <span class="chat-avatar"><Sparkles :size="17" /></span>
            <div>
              <div class="chat-title">{{ currentSession?.title || '新的对话' }}</div>
              <div class="chat-sub">格物 AI 助教 · {{ currentSession ? `更新于 ${formatDate(currentSession.updatedAt, true)}` : '随时准备为你解答' }}</div>
            </div>
          </div>
          <button class="btn btn-soft btn-sm" @click="newChat"><Plus :size="14" /> 新对话</button>
        </header>

        <div ref="scrollRef" class="chat-scroll">
          <!-- Welcome -->
          <div v-if="showWelcome" class="welcome">
            <div class="welcome-orb"><Sparkles :size="30" /></div>
            <div class="kicker no-line">HELLO, {{ auth.displayName }}</div>
            <h2>今天想先解决哪件事？</h2>
            <p>我可以看到你的做题记录、水平评估、学习进度、薄弱点、错题本与生词本，也能像网页版 AI 一样解答任意考研问题。选一个起点，或者直接提问。</p>
            <div class="context-strip">
              <span><b>{{ userStats.completedPapers || 0 }}</b> 套真题</span>
              <span><b>{{ userStats.notesCount || 0 }}</b> 条笔记</span>
              <span>{{ useScore }}</span>
              <span v-if="auth.user?.targetSchoolName">目标：{{ auth.user.targetSchoolName }}</span>
              <span v-if="aiStatus?.mode === 'free-llm' && !aiStatus?.provider?.freeReady" class="warn">免费模型暂不可用，已自动切换教研引擎</span>
            </div>
            <div class="starter-grid">
              <button v-for="s in starters" :key="s.title" class="starter-card" :class="s.cls" @click="send(s.prompt)">
                <span class="sc-ico"><component :is="s.icon" :size="19" /></span>
                <span class="sc-main">
                  <b>{{ s.title }}</b>
                  <small>{{ s.desc }}</small>
                </span>
                <ArrowUpRight :size="15" class="sc-arrow" />
              </button>
            </div>
            <div class="welcome-examples">
              <span>也可以这样问：</span>
              <button v-for="p in ['TCP 拥塞控制怎么算？', 'Cache 地址划分怎么做？', '英语阅读主旨题有什么技巧？']" :key="p" @click="send(p)">{{ p }}</button>
            </div>
          </div>

          <!-- Loading messages -->
          <div v-else-if="loadingMessages" class="msg-loading">
            <div class="skeleton" style="height: 54px; width: 62%; border-radius: 16px" />
            <div class="skeleton" style="height: 180px; width: 84%; border-radius: 18px; margin-left: auto" />
          </div>

          <!-- Messages -->
          <template v-else>
            <div v-for="(m, i) in messages" :key="i" class="msg-row" :class="m.role">
              <template v-if="m.role === 'user'">
                <div class="msg-user">
                  <div class="msg-bubble user-bubble">{{ m.content }}</div>
                  <div class="msg-time">{{ formatMsgTime(m.createdAt) }}</div>
                </div>
                <span class="msg-avatar user-avatar" :style="{ background: auth.user?.avatarColor || '#C9502C' }">{{ auth.initial }}</span>
              </template>
              <template v-else>
                <span class="msg-avatar ai-avatar"><Sparkles :size="16" /></span>
                <div class="msg-ai">
                  <div class="msg-ai-head">
                    <b>格物 AI 助教</b>
                    <span class="tag" :class="providerTagClass(m.mode)">{{ m.provider || providerTag(m.mode) }}</span>
                    <span class="msg-time">{{ formatMsgTime(m.createdAt) }}</span>
                    <button class="copy-btn" :title="copiedIndex === i ? '已复制' : '复制回答'" @click="copyMessage(m, i)">
                      <component :is="copiedIndex === i ? Check : Copy" :size="13" /> {{ copiedIndex === i ? '已复制' : '复制' }}
                    </button>
                    <button v-if="i === messages.length - 1" class="copy-btn retry-msg-btn" :disabled="sending" title="重新生成回答" @click="regenerate(i)">
                      <RotateCcw :size="13" /> 重新回答
                    </button>
                  </div>
                  <div class="msg-bubble ai-bubble" :class="{ 'error-bubble': m.error }">
                    <MarkdownView :content="m.content" />
                  </div>
                </div>
              </template>
            </div>

            <!-- Typing -->
            <div v-if="sending" class="msg-row assistant">
              <span class="msg-avatar ai-avatar"><Sparkles :size="16" /></span>
              <div class="msg-ai">
                <div class="msg-ai-head"><b>格物 AI 助教</b><span class="tag solid-green">正在思考</span></div>
                <div class="msg-bubble ai-bubble typing-bubble">
                  <span class="typing-dots"><i /><i /><i /></span>
                  正在结合你的学习数据组织回答…
                </div>
              </div>
            </div>

            <!-- Suggestions -->
            <div v-if="!sending && suggestions.length" class="suggest-row">
              <span class="suggest-label"><Lightbulb :size="13" /> 继续追问</span>
              <button v-for="s in suggestions" :key="s" class="suggest-chip" @click="send(s)">{{ s }} <ChevronRight :size="13" /></button>
            </div>
          </template>
        </div>

        <!-- Composer -->
        <footer class="composer">
          <div class="model-row">
            <span class="model-label">模型</span>
            <button
              v-for="m in modelOptions" :key="m.id" class="model-chip" :class="{ active: modelChoice === m.id }"
              :disabled="sending" :title="m.desc" @click="setModel(m.id)"
            >
              {{ m.label }} <small>{{ m.desc }}</small>
            </button>
            <span class="model-tip">超时可切换豆包 / 千问</span>
          </div>
          <div class="quick-row">
            <button v-for="p in quickPrompts" :key="p" class="quick-chip" :disabled="sending" @click="send(p)">{{ p }}</button>
          </div>
          <div class="composer-box">
            <textarea
              ref="inputRef" v-model="input" class="composer-input" rows="1" maxlength="2000"
              placeholder="问点什么… 例如：帮我分析最近的薄弱点，或「Cache 组相联怎么算」" @keydown="onKeydown" @input="autoGrow"
            />
            <button class="send-btn" :disabled="sending || !input.trim()" aria-label="发送" @click="send()">
              <Loader2 v-if="sending" :size="18" class="spin" /><Send v-else :size="18" />
            </button>
          </div>
          <div class="composer-hint">Enter 发送 · Shift + Enter 换行 · AI 回答仅供备考参考，院校与政策信息请以官方为准</div>
        </footer>
      </section>
    </div>
  </div>
</template>

<style scoped>
.ai-page { display: flex; flex-direction: column; height: calc(100vh - 0px); max-height: calc(100vh - 0px); padding-bottom: 26px; }
.ai-head { flex: none; margin-bottom: 16px; }
.ai-head-right { display: flex; align-items: center; gap: 10px; }
.ai-status { display: inline-flex; align-items: center; gap: 7px; padding: 8px 13px; border-radius: 99px; background: var(--surface); border: 1px solid var(--line); font-size: 12px; font-weight: 600; color: var(--ink-2); }
.ai-status .pulse { width: 7px; height: 7px; border-radius: 50%; background: var(--green); box-shadow: 0 0 0 4px rgba(46, 107, 87, 0.16); }
.ai-status .tag { padding: 1px 7px; font-size: 10px; }

.ai-shell { position: relative; flex: 1; min-height: 0; display: grid; grid-template-columns: 274px minmax(0, 1fr); overflow: hidden; border-radius: 24px; }
.ai-side-overlay { display: none; }
.ai-side { display: flex; flex-direction: column; min-height: 0; background: var(--surface-2); border-right: 1px solid var(--line); }
.side-top { padding: 16px 14px 10px; }
.side-label { font-family: var(--font-latin); font-size: 10px; font-weight: 700; letter-spacing: 0.16em; color: var(--muted); margin-bottom: 9px; padding-left: 2px; }
.new-chat { border-radius: 11px; height: 38px; }
.session-list { flex: 1; overflow-y: auto; padding: 4px 9px 10px; display: flex; flex-direction: column; gap: 4px; }
.session-loading { display: flex; flex-direction: column; gap: 8px; padding: 4px; }
.session-empty { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 34px 10px; text-align: center; color: var(--muted); font-size: 12px; line-height: 1.7; }
.session-item { display: flex; align-items: flex-start; gap: 9px; padding: 10px 9px; border-radius: 12px; text-align: left; border: 1px solid transparent; transition: all 0.18s; position: relative; }
.session-item:hover { background: rgba(27, 41, 38, 0.05); }
.session-item.active { background: var(--surface); border-color: var(--line-strong); box-shadow: var(--shadow-xs); }
.si-ico { width: 28px; height: 28px; border-radius: 9px; display: grid; place-items: center; background: var(--surface-3); color: var(--ink-3); flex: none; margin-top: 1px; }
.session-item.active .si-ico { background: var(--ink); color: #f0b07c; }
.si-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.si-title { font-size: 12.5px; font-weight: 700; color: var(--ink); }
.si-preview { font-size: 11px; color: var(--ink-3); }
.si-time { font-size: 10px; color: var(--muted); margin-top: 1px; }
.si-del { width: 24px; height: 24px; border-radius: 7px; display: grid; place-items: center; color: var(--muted); opacity: 0; flex: none; transition: all 0.18s; }
.session-item:hover .si-del { opacity: 1; }
.si-del:hover { background: var(--danger-soft); color: var(--danger); }
.side-foot { display: flex; align-items: flex-start; gap: 8px; padding: 12px 14px 14px; border-top: 1px solid var(--line); font-size: 10.5px; line-height: 1.6; color: var(--muted); }
.side-foot :deep(.brand-text) { display: none; }

.chat-main { display: flex; flex-direction: column; min-width: 0; min-height: 0; background: var(--surface); }
.chat-head { flex: none; display: flex; align-items: center; gap: 11px; padding: 12px 18px; border-bottom: 1px solid var(--line); background: var(--surface); }
.chat-menu { display: none; flex: none; }
.chat-title-wrap { display: flex; align-items: center; gap: 10px; flex: 1; min-width: 0; }
.chat-avatar { width: 36px; height: 36px; border-radius: 11px; background: var(--ink); color: #f0b07c; display: grid; place-items: center; flex: none; }
.chat-title { font-family: var(--font-serif); font-size: 15px; font-weight: 700; color: var(--ink); line-height: 1.3; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.chat-sub { font-size: 11px; color: var(--ink-3); margin-top: 1px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.chat-scroll { flex: 1; overflow-y: auto; padding: 22px 24px 12px; scroll-behavior: smooth; }
.welcome { max-width: 700px; margin: 8px auto 0; text-align: center; display: flex; flex-direction: column; align-items: center; }
.welcome-orb { width: 64px; height: 64px; border-radius: 21px; background: linear-gradient(145deg, #1c2f29, #14221e); color: #f0b07c; display: grid; place-items: center; margin-bottom: 14px; box-shadow: 0 16px 30px -16px rgba(23, 38, 34, 0.6); }
.welcome h2 { font-family: var(--font-serif); font-size: 25px; font-weight: 800; color: var(--ink); margin-top: 7px; letter-spacing: -0.015em; }
.welcome > p { margin-top: 9px; max-width: 560px; font-size: 13px; line-height: 1.8; color: var(--ink-3); }
.context-strip { display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; margin-top: 13px; }
.context-strip span { display: inline-flex; align-items: center; gap: 4px; padding: 4px 10px; border-radius: 99px; background: var(--surface-2); border: 1px solid var(--line); font-size: 11px; color: var(--ink-2); }
.context-strip span b { font-family: var(--font-latin); color: var(--primary-dark); }
.context-strip span.warn { color: #8a611d; background: var(--gold-soft); border-color: transparent; }
.starter-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 11px; width: 100%; margin-top: 22px; text-align: left; }
.starter-card { display: flex; align-items: center; gap: 11px; padding: 14px 14px; border-radius: 16px; border: 1px solid var(--line); background: var(--surface); text-align: left; transition: all 0.25s var(--ease); }
.starter-card:hover { transform: translateY(-2px); box-shadow: var(--shadow-sm); border-color: var(--line-strong); }
.sc-ico { width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center; flex: none; }
.starter-card.primary .sc-ico { background: var(--primary-soft); color: var(--primary-dark); }
.starter-card.green .sc-ico { background: var(--green-soft); color: var(--green); }
.starter-card.gold .sc-ico { background: var(--gold-soft); color: #8a611d; }
.starter-card.blue .sc-ico { background: var(--blue-soft); color: var(--blue); }
.sc-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.sc-main b { font-size: 13.5px; font-weight: 700; color: var(--ink); }
.sc-main small { font-size: 11.5px; color: var(--ink-3); }
.sc-arrow { color: var(--muted); flex: none; }
.welcome-examples { display: flex; align-items: center; justify-content: center; flex-wrap: wrap; gap: 7px; margin-top: 20px; font-size: 11.5px; color: var(--muted); }
.welcome-examples button { padding: 5px 11px; border-radius: 99px; background: var(--surface-2); border: 1px solid var(--line); font-size: 11.5px; color: var(--ink-2); transition: all 0.2s; }
.welcome-examples button:hover { border-color: var(--primary); color: var(--primary-dark); background: var(--primary-soft); }
.msg-loading { display: flex; flex-direction: column; gap: 14px; padding: 10px 0; }

.msg-row { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 18px; }
.msg-row.user { justify-content: flex-end; }
.msg-avatar { width: 34px; height: 34px; border-radius: 11px; display: grid; place-items: center; flex: none; margin-top: 2px; }
.ai-avatar { background: var(--ink); color: #f0b07c; }
.user-avatar { color: #fff8ef; font-family: var(--font-serif); font-weight: 700; font-size: 14px; }
.msg-user { display: flex; flex-direction: column; align-items: flex-end; max-width: 78%; }
.msg-bubble { border-radius: 17px; font-size: 14px; line-height: 1.8; word-break: break-word; }
.user-bubble { background: var(--ink); color: #f6efe1; padding: 11px 15px; border-top-right-radius: 6px; white-space: pre-wrap; }
.ai-bubble { background: var(--surface-2); border: 1px solid var(--line); padding: 13px 16px; border-top-left-radius: 6px; max-width: 100%; }
.error-bubble { background: var(--danger-soft); border-color: rgba(178, 58, 46, 0.25); color: #7c2a20; }
.msg-ai { flex: 1; min-width: 0; max-width: 88%; }
.msg-ai-head { display: flex; align-items: center; gap: 7px; margin-bottom: 5px; flex-wrap: wrap; }
.msg-ai-head b { font-size: 12.5px; color: var(--ink); }
.msg-ai-head .tag { padding: 1px 7px; font-size: 10px; }
.msg-time { font-family: var(--font-latin); font-size: 10.5px; color: var(--muted); }
.msg-user .msg-time { margin-top: 4px; padding-right: 3px; }
.copy-btn { display: inline-flex; align-items: center; gap: 3px; margin-left: auto; font-size: 11px; color: var(--ink-3); padding: 2px 7px; border-radius: 7px; transition: all 0.18s; }
.copy-btn:hover { background: var(--surface-3); color: var(--ink); }
.retry-msg-btn { color: var(--primary-dark); }
.retry-msg-btn:hover { background: var(--primary-soft); color: var(--primary-dark); }
.retry-msg-btn:disabled { opacity: 0.5; cursor: not-allowed; }
.msg-ai .ai-bubble :deep(.prose) { font-size: 13.5px; line-height: 1.85; }
.msg-ai .ai-bubble :deep(.prose h3) { font-size: 16.5px; margin-top: 0.2em; }
.msg-ai .ai-bubble :deep(.prose h4) { font-size: 13.5px; margin-top: 1em; }
.msg-ai .ai-bubble :deep(.prose table) { font-size: 12px; background: var(--surface); }

.typing-bubble { display: flex; align-items: center; gap: 8px; color: var(--ink-3); font-size: 12.5px; }
.typing-dots { display: inline-flex; gap: 3px; }
.typing-dots i { width: 5px; height: 5px; border-radius: 50%; background: var(--primary); animation: typing 1.2s ease-in-out infinite; }
.typing-dots i:nth-child(2) { animation-delay: 0.15s; }
.typing-dots i:nth-child(3) { animation-delay: 0.3s; }
@keyframes typing { 0%, 60%, 100% { opacity: 0.25; transform: translateY(0); } 30% { opacity: 1; transform: translateY(-3px); } }

.suggest-row { display: flex; align-items: center; flex-wrap: wrap; gap: 7px; margin: 2px 0 12px 44px; }
.suggest-label { display: inline-flex; align-items: center; gap: 4px; font-size: 11.5px; font-weight: 600; color: var(--ink-3); margin-right: 2px; }
.suggest-label svg { color: var(--gold); }
.suggest-chip { display: inline-flex; align-items: center; gap: 3px; padding: 6px 11px; border-radius: 99px; background: var(--surface); border: 1px solid var(--line); font-size: 12px; font-weight: 500; color: var(--ink-2); transition: all 0.2s; }
.suggest-chip:hover { border-color: var(--primary); color: var(--primary-dark); background: var(--primary-soft); }

.composer { flex: none; padding: 10px 20px 12px; border-top: 1px solid var(--line); background: var(--surface); }
.model-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; }
.model-label { font-size: 10.5px; font-weight: 700; letter-spacing: 0.08em; color: var(--muted); margin-right: 2px; }
.model-chip { display: inline-flex; align-items: center; gap: 4px; padding: 4px 10px; border-radius: 99px; border: 1px solid var(--line); background: var(--surface-2); font-size: 11px; font-weight: 600; color: var(--ink-2); transition: all 0.2s; }
.model-chip small { font-weight: 500; font-size: 9.5px; opacity: 0.6; }
.model-chip:hover:not(:disabled) { border-color: var(--primary); color: var(--primary-dark); }
.model-chip.active { background: var(--ink); color: #fbf4e6; border-color: var(--ink); }
.model-chip.active small { color: #f0b07c; opacity: 0.9; }
.model-chip:disabled { opacity: 0.55; cursor: not-allowed; }
.model-tip { margin-left: auto; font-size: 10px; color: var(--muted); white-space: nowrap; }
.quick-row { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 8px; }
.quick-chip { padding: 4px 10px; border-radius: 99px; border: 1px solid var(--line); background: var(--surface-2); font-size: 11px; color: var(--ink-3); transition: all 0.2s; }
.quick-chip:hover:not(:disabled) { border-color: var(--primary); color: var(--primary-dark); background: var(--primary-soft); }
.quick-chip:disabled { opacity: 0.5; cursor: not-allowed; }
.composer-box { display: flex; align-items: flex-end; gap: 8px; padding: 7px 8px 7px 15px; border-radius: 18px; border: 1.5px solid var(--line); background: var(--surface-2); transition: border-color 0.2s, box-shadow 0.2s; }
.composer-box:focus-within { border-color: var(--primary); background: var(--surface); box-shadow: 0 0 0 3px rgba(201, 80, 44, 0.11); }
.composer-input { flex: 1; border: none; outline: none; background: transparent; resize: none; font-size: 13.5px; line-height: 1.7; color: var(--ink); padding: 5px 0; max-height: 132px; min-height: 28px; }
.composer-input::placeholder { color: #a3aba3; }
.send-btn { width: 38px; height: 38px; border-radius: 13px; background: var(--primary); color: #fff8ef; display: grid; place-items: center; flex: none; transition: all 0.2s; }
.send-btn:hover:not(:disabled) { background: var(--primary-dark); }
.send-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.composer-hint { margin-top: 7px; text-align: center; font-size: 10.5px; color: var(--muted); }

@media (max-width: 980px) {
  .ai-shell { grid-template-columns: 1fr; }
  .chat-menu { display: inline-flex; }
  .ai-side { position: absolute; inset: 0 auto 0 0; width: 280px; z-index: 20; transform: translateX(-105%); transition: transform 0.32s var(--ease); box-shadow: 16px 0 40px rgba(10, 20, 17, 0.25); }
  .ai-side.open { transform: translateX(0); }
  .ai-side-overlay { display: block; position: absolute; inset: 0; z-index: 15; background: rgba(14, 25, 22, 0.4); }
}
@media (max-width: 720px) {
  .ai-page { height: auto; max-height: none; }
  .ai-shell { height: calc(100vh - 210px); min-height: 560px; }
  .ai-head-right { display: none; }
  .starter-grid { grid-template-columns: 1fr; }
  .chat-scroll { padding: 16px 14px 10px; }
  .msg-ai { max-width: 100%; }
  .msg-user { max-width: 88%; }
  .suggest-row { margin-left: 0; }
  .composer { padding: 8px 12px 10px; }
  .quick-row { display: none; }
  .model-tip { display: none; }
  .copy-btn { margin-left: 0; }
}
</style>
