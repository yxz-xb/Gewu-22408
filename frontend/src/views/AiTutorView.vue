<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import {
  Plus,
  MessageSquare,
  Trash2,
  Sparkles,
  BrainCircuit,
  CalendarDays,
  BookOpen,
  GraduationCap,
  Lightbulb,
  PanelLeft,
  ArrowUpRight,
  ChevronRight,
  ShieldCheck,
} from 'lucide-vue-next'
import api, { streamChat } from '@/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { relativeTime, formatDate } from '@/utils/format'
import BrandMark from '@/components/BrandMark.vue'
import ChatMessage from '@/components/ai/ChatMessage.vue'
import ChatComposer from '@/components/ai/ChatComposer.vue'

const route = useRoute()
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
const composerRef = ref(null)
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
  try {
    localStorage.setItem('yantu_ai_model', id)
  } catch {
    /* ignore */
  }
}

const starters = [
  {
    icon: BrainCircuit,
    title: '学情诊断',
    desc: '结合水平与进度分析薄弱点',
    prompt: '分析我最近的薄弱点',
    cls: 'primary',
  },
  {
    icon: CalendarDays,
    title: '本周计划',
    desc: '结合剩余天数生成可执行计划',
    prompt: '给我一份本周学习计划',
    cls: 'green',
  },
  { icon: Lightbulb, title: '错题复盘', desc: '逐题复盘最近的错题与错因', prompt: '复盘我最近的错题', cls: 'gold' },
  {
    icon: GraduationCap,
    title: '择校建议',
    desc: '22408 院校梯度对比',
    prompt: '22408 有哪些 211 院校？',
    cls: 'blue',
  },
  {
    icon: Sparkles,
    title: '自由问答',
    desc: '检索真题与笔记后作答并附来源',
    prompt: '请用通俗的话解释操作系统的 PV 操作，并举一个例子',
    cls: 'primary',
  },
  {
    icon: BookOpen,
    title: '解题讲解',
    desc: '贴出不会的题，一步步讲清楚',
    prompt: '我有一道不会的题，请帮我一步步讲解：',
    cls: 'green',
  },
]

const currentSession = computed(() => sessions.value.find((s) => s.id === currentSessionId.value) || null)
const quickPrompts = [
  '给我一份本周学习计划',
  '分析我最近的薄弱点',
  '复盘我最近的错题',
  '操作系统 PV 操作怎么学？',
  '帮我讲讲 Cache 地址划分',
]
const showWelcome = computed(() => !messages.value.length && !loadingMessages.value)
const providerLabel = computed(() => aiStatus.value?.provider?.label || '免费大模型 + 教研引擎')
const userStats = computed(() => auth.user?.stats || {})
const useScore = computed(() => {
  const s = userStats.value
  if (!s.questionsDone) return '尚未开始刷题'
  return `已做 ${s.questionsDone} 题 · 正确率 ${Math.round((s.accuracy || 0) * 100)}%`
})

function scrollBottom() {
  nextTick(() => {
    if (scrollRef.value) scrollRef.value.scrollTop = scrollRef.value.scrollHeight
  })
}

function upsertSession(sess) {
  if (!sess) return
  const idx = sessions.value.findIndex((s) => s.id === sess.id)
  const merged = { ...sess, messageCount: idx >= 0 ? (sessions.value[idx].messageCount || 0) + 2 : 2 }
  if (idx >= 0) sessions.value.splice(idx, 1, merged)
  else sessions.value.unshift(merged)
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
  nextTick(() => composerRef.value?.focus?.())
}

async function fallbackNonStream(message, idx) {
  const res = await api.post(
    '/ai/chat',
    { message, sessionId: currentSessionId.value || null, provider: modelChoice.value },
    { timeout: 90000 }
  )
  currentSessionId.value = res.sessionId
  if (res.messages?.[0]) {
    for (let j = messages.value.length - 1; j >= 0; j--) {
      if (messages.value[j].role === 'user') {
        messages.value[j].createdAt = res.messages[0].createdAt
        break
      }
    }
  }
  const assistant = res.messages?.[1] || {
    role: 'assistant',
    content: res.reply,
    mode: res.mode,
    provider: res.provider,
    sources: res.sources || [],
    rag: Boolean(res.sources?.length),
    createdAt: new Date().toISOString(),
  }
  messages.value.splice(idx, 1, { ...assistant, streaming: false })
  suggestions.value = res.suggestions || []
  upsertSession(res.session)
  scrollBottom()
}

async function send(text, opts = {}) {
  if (sending.value) return
  const message = String(text ?? input.value).trim()
  if (!message) return
  input.value = ''
  composerRef.value?.resetHeight?.()
  suggestions.value = []
  if (!opts.skipUser) messages.value.push({ role: 'user', content: message, createdAt: new Date().toISOString() })
  sending.value = true
  const idx = messages.value.length
  messages.value.push({
    role: 'assistant',
    content: '',
    mode: 'local',
    provider: '',
    sources: [],
    suggestions: [],
    rag: false,
    streaming: true,
    createdAt: new Date().toISOString(),
  })
  const target = messages.value[idx]
  scrollBottom()
  try {
    await streamChat(
      { message, sessionId: currentSessionId.value || null, provider: modelChoice.value },
      {
        onMeta(meta) {
          target.mode = meta.mode
          target.provider = meta.provider
          target.sources = meta.sources || []
          target.suggestions = meta.suggestions || []
          target.rag = Boolean(meta.sources?.length)
          scrollBottom()
        },
        onDelta(delta) {
          target.content += delta
          scrollBottom()
        },
        onReset() {
          // 流式中断后服务端回退本地引擎：清空已收到的残缺增量，等待完整兜底回答
          target.content = ''
          scrollBottom()
        },
        onDone(done) {
          currentSessionId.value = done.sessionId
          const serverMsg = done.messages?.[1]
          const finalMsg = serverMsg || {
            role: 'assistant',
            content: done.reply,
            mode: done.mode,
            provider: done.provider,
            sources: done.sources || [],
            suggestions: done.suggestions || [],
            rag: Boolean(done.sources?.length),
            createdAt: target.createdAt,
          }
          messages.value.splice(idx, 1, { ...finalMsg, streaming: false })
          if (done.messages?.[0]) {
            for (let j = idx - 1; j >= 0; j--) {
              if (messages.value[j].role === 'user') {
                messages.value[j].createdAt = done.messages[0].createdAt
                break
              }
            }
          }
          suggestions.value = done.suggestions || []
          upsertSession(done.session)
          scrollBottom()
        },
      },
      { timeout: 180000 }
    )
  } catch (e) {
    // 流式不可用或中途断开：尚未产出内容时回退到非流式接口
    if (!target.content) {
      messages.value.splice(idx, 1)
      try {
        await fallbackNonStream(message, idx)
        return
      } catch (err2) {
        messages.value.push({
          role: 'assistant',
          error: true,
          createdAt: new Date().toISOString(),
          content: `抱歉，我暂时无法回答：${err2.message || '服务异常'}。请稍后重试，或检查后端服务是否正常运行。`,
        })
        ui.toast(err2.message || '发送失败', 'error')
        return
      }
    }
    target.streaming = false
    target.error = true
    ui.toast(e.message || '回答流中断，请点击重新回答', 'error')
  } finally {
    sending.value = false
    nextTick(() => composerRef.value?.focus?.())
  }
}

async function regenerate(index) {
  if (sending.value) return
  const target = messages.value[index]
  if (!target || target.role !== 'assistant') return
  let userText = ''
  for (let j = index - 1; j >= 0; j--) {
    if (messages.value[j].role === 'user') {
      userText = messages.value[j].content
      break
    }
  }
  if (!userText) return
  messages.value.splice(index, 1)
  suggestions.value = []
  await send(userText, { skipUser: true })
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
    setTimeout(() => {
      if (copiedIndex.value === i) copiedIndex.value = -1
    }, 1600)
  } catch {
    ui.toast('复制失败，请手动选择文本', 'error')
  }
}

onMounted(async () => {
  api
    .get('/ai/status')
    .then((res) => {
      aiStatus.value = res
    })
    .catch(() => {})
  await loadSessions()
  const q = String(route.query.q || '').trim()
  if (q) {
    await send(q)
  } else if (sessions.value.length) {
    await loadSession(sessions.value[0].id)
  }
  nextTick(() => composerRef.value?.focus?.())
})
</script>

<template>
  <div class="page ai-page">
    <div class="page-head ai-head">
      <div>
        <div class="kicker">AI TUTOR · RAG 检索增强</div>
        <h1>AI 问答</h1>
        <p class="lead">
          检索 2754 道真题、精讲视频、教研知识点以及你的笔记与错题本后再作答，回答附可点击来源；支持 SSE
          流式输出，大模型不可用时自动回退内置教研引擎。
        </p>
      </div>
      <div class="ai-head-right">
        <div class="ai-status">
          <span class="pulse" /> 助教在线 <span class="tag">{{ providerLabel }}</span>
        </div>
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
            v-for="s in sessions"
            :key="s.id"
            class="session-item"
            :class="{ active: currentSessionId === s.id }"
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
          <span>回答基于检索到的真题/视频/知识点与你的学习数据生成，仅供备考参考。</span>
        </div>
      </aside>

      <!-- Chat main -->
      <section class="chat-main">
        <header class="chat-head">
          <button class="chat-menu icon-btn" aria-label="会话列表" @click="sideOpen = !sideOpen">
            <PanelLeft :size="18" />
          </button>
          <div class="chat-title-wrap">
            <span class="chat-avatar"><Sparkles :size="17" /></span>
            <div>
              <div class="chat-title">{{ currentSession?.title || '新的对话' }}</div>
              <div class="chat-sub">
                格物 AI 助教 ·
                {{ currentSession ? `更新于 ${formatDate(currentSession.updatedAt, true)}` : '随时准备为你解答' }}
              </div>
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
            <p>
              我会先在你的真题、视频、教研知识点与个人笔记/错题本中检索相关资料，再结合你的做题记录、水平评估与学习进度作答；每条回答都会标注来源，方便你回到原题或原课复习。
            </p>
            <div class="context-strip">
              <span
                ><b>{{ userStats.completedPapers || 0 }}</b> 套真题</span
              >
              <span
                ><b>{{ userStats.notesCount || 0 }}</b> 条笔记</span
              >
              <span>{{ useScore }}</span>
              <span v-if="auth.user?.targetSchoolName">目标：{{ auth.user.targetSchoolName }}</span>
              <span v-if="aiStatus?.mode === 'free-llm' && !aiStatus?.provider?.freeReady" class="warn"
                >免费模型暂不可用，已自动切换教研引擎</span
              >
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
              <button
                v-for="p in ['TCP 拥塞控制怎么算？', 'Cache 地址划分怎么做？', '英语阅读主旨题有什么技巧？']"
                :key="p"
                @click="send(p)"
              >
                {{ p }}
              </button>
            </div>
          </div>

          <!-- Loading messages -->
          <div v-else-if="loadingMessages" class="msg-loading">
            <div class="skeleton" style="height: 54px; width: 62%; border-radius: 16px" />
            <div class="skeleton" style="height: 180px; width: 84%; border-radius: 18px; margin-left: auto" />
          </div>

          <!-- Messages -->
          <template v-else>
            <ChatMessage
              v-for="(m, i) in messages"
              :key="i"
              :message="m"
              :copied="copiedIndex === i"
              :can-retry="i === messages.length - 1 && m.role === 'assistant' && !sending"
              :sending="sending"
              @copy="copyMessage(m, i)"
              @regenerate="regenerate(i)"
            />

            <!-- Suggestions -->
            <div v-if="!sending && suggestions.length" class="suggest-row">
              <span class="suggest-label"><Lightbulb :size="13" /> 继续追问</span>
              <button v-for="s in suggestions" :key="s" class="suggest-chip" @click="send(s)">
                {{ s }} <ChevronRight :size="13" />
              </button>
            </div>
          </template>
        </div>

        <ChatComposer
          ref="composerRef"
          v-model="input"
          :sending="sending"
          :model-choice="modelChoice"
          :model-options="modelOptions"
          :quick-prompts="quickPrompts"
          @send="send"
          @set-model="setModel"
        />
        <p class="ai-notice">
          <ShieldCheck :size="12" />
          内容由 AI 生成，仅供参考；请以教材、真题与院校官网信息为准。
        </p>
      </section>
    </div>
  </div>
</template>

<style scoped>
.ai-page {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 0px);
  max-height: calc(100vh - 0px);
  padding-bottom: 26px;
}
.ai-head {
  flex: none;
  margin-bottom: 16px;
}
.ai-head-right {
  display: flex;
  align-items: center;
  gap: 10px;
}
.ai-status {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 8px 13px;
  border-radius: 99px;
  background: var(--surface);
  border: 1px solid var(--line);
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-2);
}
.ai-notice {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  margin-top: 8px;
  font-size: 11px;
  color: var(--ink-3);
}
.ai-status .pulse {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--green);
  box-shadow: 0 0 0 4px rgba(46, 107, 87, 0.16);
}
.ai-status .tag {
  padding: 1px 7px;
  font-size: 10px;
}

.ai-shell {
  position: relative;
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 274px minmax(0, 1fr);
  overflow: hidden;
  border-radius: 24px;
}
.ai-side-overlay {
  display: none;
}
.ai-side {
  display: flex;
  flex-direction: column;
  min-height: 0;
  background: var(--surface-2);
  border-right: 1px solid var(--line);
}
.side-top {
  padding: 16px 14px 10px;
}
.side-label {
  font-family: var(--font-latin);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.16em;
  color: var(--muted);
  margin-bottom: 9px;
  padding-left: 2px;
}
.new-chat {
  border-radius: 11px;
  height: 38px;
}
.session-list {
  flex: 1;
  overflow-y: auto;
  padding: 4px 9px 10px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.session-loading {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 4px;
}
.session-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 34px 10px;
  text-align: center;
  color: var(--muted);
  font-size: 12px;
  line-height: 1.7;
}
.session-item {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  padding: 10px 9px;
  border-radius: 12px;
  text-align: left;
  border: 1px solid transparent;
  transition: all 0.18s;
  position: relative;
}
.session-item:hover {
  background: rgba(27, 41, 38, 0.05);
}
.session-item.active {
  background: var(--surface);
  border-color: var(--line-strong);
  box-shadow: var(--shadow-xs);
}
.si-ico {
  width: 28px;
  height: 28px;
  border-radius: 9px;
  display: grid;
  place-items: center;
  background: var(--surface-3);
  color: var(--ink-3);
  flex: none;
  margin-top: 1px;
}
.session-item.active .si-ico {
  background: var(--ink);
  color: #f0b07c;
}
.si-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.si-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink);
}
.si-preview {
  font-size: 11px;
  color: var(--ink-3);
}
.si-time {
  font-size: 10px;
  color: var(--muted);
  margin-top: 1px;
}
.si-del {
  width: 24px;
  height: 24px;
  border-radius: 7px;
  display: grid;
  place-items: center;
  color: var(--muted);
  opacity: 0;
  flex: none;
  transition: all 0.18s;
}
.session-item:hover .si-del {
  opacity: 1;
}
.si-del:hover {
  background: var(--danger-soft);
  color: var(--danger);
}
.side-foot {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 12px 14px 14px;
  border-top: 1px solid var(--line);
  font-size: 10.5px;
  line-height: 1.6;
  color: var(--muted);
}
.side-foot :deep(.brand-text) {
  display: none;
}

.chat-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  background: var(--surface);
}
.chat-head {
  flex: none;
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 12px 18px;
  border-bottom: 1px solid var(--line);
  background: var(--surface);
}
.chat-menu {
  display: none;
  flex: none;
}
.chat-title-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 1;
  min-width: 0;
}
.chat-avatar {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  background: var(--ink);
  color: #f0b07c;
  display: grid;
  place-items: center;
  flex: none;
}
.chat-title {
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.3;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.chat-sub {
  font-size: 11px;
  color: var(--ink-3);
  margin-top: 1px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-scroll {
  flex: 1;
  overflow-y: auto;
  padding: 22px 24px 12px;
  scroll-behavior: smooth;
}
.welcome {
  max-width: 700px;
  margin: 8px auto 0;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.welcome-orb {
  width: 64px;
  height: 64px;
  border-radius: 21px;
  background: linear-gradient(145deg, #1c2f29, #14221e);
  color: #f0b07c;
  display: grid;
  place-items: center;
  margin-bottom: 14px;
  box-shadow: 0 16px 30px -16px rgba(23, 38, 34, 0.6);
}
.welcome h2 {
  font-family: var(--font-serif);
  font-size: 25px;
  font-weight: 800;
  color: var(--ink);
  margin-top: 7px;
  letter-spacing: -0.015em;
}
.welcome > p {
  margin-top: 9px;
  max-width: 580px;
  font-size: 13px;
  line-height: 1.8;
  color: var(--ink-3);
}
.context-strip {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px;
  margin-top: 13px;
}
.context-strip span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 99px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  font-size: 11px;
  color: var(--ink-2);
}
.context-strip span b {
  font-family: var(--font-latin);
  color: var(--primary-dark);
}
.context-strip span.warn {
  color: #8a611d;
  background: var(--gold-soft);
  border-color: transparent;
}
.starter-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 11px;
  width: 100%;
  margin-top: 22px;
  text-align: left;
}
.starter-card {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 14px 14px;
  border-radius: 16px;
  border: 1px solid var(--line);
  background: var(--surface);
  text-align: left;
  transition: all 0.25s var(--ease);
}
.starter-card:hover {
  transform: translateY(-2px);
  box-shadow: var(--shadow-sm);
  border-color: var(--line-strong);
}
.sc-ico {
  width: 38px;
  height: 38px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  flex: none;
}
.starter-card.primary .sc-ico {
  background: var(--primary-soft);
  color: var(--primary-dark);
}
.starter-card.green .sc-ico {
  background: var(--green-soft);
  color: var(--green);
}
.starter-card.gold .sc-ico {
  background: var(--gold-soft);
  color: #8a611d;
}
.starter-card.blue .sc-ico {
  background: var(--blue-soft);
  color: var(--blue);
}
.sc-main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.sc-main b {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink);
}
.sc-main small {
  font-size: 11.5px;
  color: var(--ink-3);
}
.sc-arrow {
  color: var(--muted);
  flex: none;
}
.welcome-examples {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-wrap: wrap;
  gap: 7px;
  margin-top: 20px;
  font-size: 11.5px;
  color: var(--muted);
}
.welcome-examples button {
  padding: 5px 11px;
  border-radius: 99px;
  background: var(--surface-2);
  border: 1px solid var(--line);
  font-size: 11.5px;
  color: var(--ink-2);
  transition: all 0.2s;
}
.welcome-examples button:hover {
  border-color: var(--primary);
  color: var(--primary-dark);
  background: var(--primary-soft);
}
.msg-loading {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 10px 0;
}

.suggest-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 7px;
  margin: 2px 0 12px 44px;
}
.suggest-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-3);
  margin-right: 2px;
}
.suggest-label svg {
  color: var(--gold);
}
.suggest-chip {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 6px 11px;
  border-radius: 99px;
  background: var(--surface);
  border: 1px solid var(--line);
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-2);
  transition: all 0.2s;
}
.suggest-chip:hover {
  border-color: var(--primary);
  color: var(--primary-dark);
  background: var(--primary-soft);
}

@media (max-width: 980px) {
  .ai-shell {
    grid-template-columns: 1fr;
  }
  .chat-menu {
    display: inline-flex;
  }
  .ai-side {
    position: absolute;
    inset: 0 auto 0 0;
    width: 280px;
    z-index: 20;
    transform: translateX(-105%);
    transition: transform 0.32s var(--ease);
    box-shadow: 16px 0 40px rgba(10, 20, 17, 0.25);
  }
  .ai-side.open {
    transform: translateX(0);
  }
  .ai-side-overlay {
    display: block;
    position: absolute;
    inset: 0;
    z-index: 15;
    background: rgba(14, 25, 22, 0.4);
  }
}
@media (max-width: 720px) {
  .ai-page {
    height: auto;
    max-height: none;
  }
  .ai-shell {
    height: calc(100vh - 210px);
    min-height: 560px;
  }
  .ai-head-right {
    display: none;
  }
  .starter-grid {
    grid-template-columns: 1fr;
  }
  .chat-scroll {
    padding: 16px 14px 10px;
  }
  .suggest-row {
    margin-left: 0;
  }
}
</style>
