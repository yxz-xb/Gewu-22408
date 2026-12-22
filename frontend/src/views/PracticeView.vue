<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import {
  ArrowLeft, Clock3, Send, Flag, ChevronLeft, ChevronRight, CheckCircle2, Circle, ListChecks, Timer,
  Loader2, AlertCircle, Sparkles, RotateCcw, ArrowRight, BookOpen, PlayCircle, XCircle,
} from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { subjectMeta, typeLabel } from '@/utils/subjects'
import { formatTimer, formatDate } from '@/utils/format'
import QuestionCard from '@/components/QuestionCard.vue'
import ReadingPassage from '@/components/ReadingPassage.vue'
import ExplanationPanel from '@/components/ExplanationPanel.vue'
import Modal from '@/components/Modal.vue'
import EmptyState from '@/components/EmptyState.vue'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()

const paperId = computed(() => String(route.params.paperId))
const mode = ref(route.query.mode === 'single' ? 'single' : 'paper')
const loading = ref(true)
const error = ref('')
const paper = ref(null)
const attempt = ref(null)
const answers = reactive({})
const marked = ref(new Set())
const currentIndex = ref(0)
const singleQid = ref('')
const singleResult = ref(null)
const singleStarting = ref(false)
const submitting = ref(false)
const confirmOpen = ref(false)
const submitted = ref(false)
const autoSubmitted = ref(false)
const doneSingles = ref(new Set())
const wrongSingles = ref(new Set())
const explainRef = ref(null)
const nowMs = ref(Date.now())

let clockTimer = null
let offsetMs = 0

const meta = computed(() => subjectMeta(paper.value?.subject || '408'))
const questions = computed(() => paper.value?.questions || [])
const qTotal = computed(() => questions.value.length)
const currentQuestion = computed(() => {
  if (mode.value === 'paper') return questions.value[currentIndex.value] || null
  return questions.value.find((q) => q.id === singleQid.value) || null
})
const currentPassage = computed(() => {
  const pid = currentQuestion.value?.passageId
  if (!pid) return null
  return (paper.value?.passages || []).find((p) => p.id === pid) || null
})
const answerValue = computed({
  get: () => (currentQuestion.value ? answers[currentQuestion.value.id] ?? '' : ''),
  set: (v) => { if (currentQuestion.value) answers[currentQuestion.value.id] = v },
})
const elapsed = computed(() => {
  if (!attempt.value) return 0
  return Math.max(0, (nowMs.value + offsetMs - new Date(attempt.value.startedAt).getTime()) / 1000)
})
const remaining = computed(() => (attempt.value?.durationSec ? Math.max(0, attempt.value.durationSec - elapsed.value) : 0))
const timerText = computed(() => (mode.value === 'paper' ? formatTimer(remaining.value) : formatTimer(elapsed.value)))
const timerWarn = computed(() => mode.value === 'paper' && remaining.value <= 900)
const answeredCount = computed(() => questions.value.filter((q) => hasAnswer(answers[q.id])).length)
const unansweredCount = computed(() => Math.max(0, qTotal.value - answeredCount.value))
const markedCount = computed(() => marked.value.size)
const currentGlobalIndex = computed(() => questions.value.findIndex((q) => q.id === currentQuestion.value?.id))
const singleResultItem = computed(() => singleResult.value?.items?.[0] || null)

const sectionGroups = computed(() => {
  if (!paper.value) return []
  return (paper.value.sections || []).map((sec) => ({
    name: sec.name,
    type: sec.type,
    items: (sec.questionIds || []).map((qid) => {
      const idx = questions.value.findIndex((q) => q.id === qid)
      return idx >= 0 ? { q: questions.value[idx], idx } : null
    }).filter(Boolean),
  }))
})

function hasAnswer(v) {
  if (Array.isArray(v)) return v.length > 0
  return String(v ?? '').trim().length > 0
}

function startClock() {
  clearInterval(clockTimer)
  nowMs.value = Date.now()
  clockTimer = setInterval(() => {
    nowMs.value = Date.now()
    if (mode.value === 'paper' && attempt.value && !submitted.value && !submitting.value && !autoSubmitted.value && remaining.value <= 0) {
      autoSubmitted.value = true
      submitPaper(true)
    }
  }, 500)
}

async function init() {
  loading.value = true
  error.value = ''
  mode.value = route.query.mode === 'single' ? 'single' : 'paper'
  try {
    paper.value = await api.get(`/papers/${paperId.value}`)
    document.title = `${mode.value === 'single' ? '逐题练习' : '套卷模考'} · ${paper.value.title}`
    if (mode.value === 'paper') {
      await startPaper()
    } else {
      const q = String(route.query.q || '')
      if (q && questions.value.some((x) => x.id === q)) await selectSingle(q, false)
      else loading.value = false
    }
  } catch (e) {
    error.value = e.message || '试卷加载失败'
    loading.value = false
  }
}

async function startPaper() {
  const res = await api.post('/practice/start', { paperId: paperId.value, mode: 'paper' })
  attempt.value = res
  offsetMs = new Date(res.serverNow).getTime() - Date.now()
  currentIndex.value = 0
  loading.value = false
  startClock()
}

async function selectSingle(qid, push = true) {
  if (singleStarting.value) return
  singleStarting.value = true
  singleResult.value = null
  singleQid.value = qid
  delete answers[qid]
  try {
    const res = await api.post('/practice/start', { paperId: paperId.value, mode: 'single', questionId: qid })
    attempt.value = res
    offsetMs = new Date(res.serverNow).getTime() - Date.now()
    nowMs.value = Date.now()
    loading.value = false
    startClock()
    if (push) router.replace({ path: route.path, query: { ...route.query, mode: 'single', q: qid } })
    await nextTick()
    window.scrollTo({ top: 0, behavior: 'smooth' })
  } catch (e) {
    ui.toast(e.message || '开始练习失败', 'error')
    if (!attempt.value) singleQid.value = ''
  } finally {
    singleStarting.value = false
  }
}

function toggleMark() {
  if (!currentQuestion.value) return
  const next = new Set(marked.value)
  if (next.has(currentQuestion.value.id)) next.delete(currentQuestion.value.id)
  else next.add(currentQuestion.value.id)
  marked.value = next
}

function goTo(idx) {
  if (idx < 0 || idx >= qTotal.value) return
  currentIndex.value = idx
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function prevQuestion() {
  if (mode.value === 'single') {
    const i = currentGlobalIndex.value
    if (i > 0) selectSingle(questions.value[i - 1].id)
  } else {
    goTo(currentIndex.value - 1)
  }
}
function nextQuestion() {
  if (mode.value === 'single') {
    const i = currentGlobalIndex.value
    if (i < qTotal.value - 1) selectSingle(questions.value[i + 1].id)
    else ui.toast('已经是最后一题了', 'info')
  } else {
    goTo(currentIndex.value + 1)
  }
}

function askSubmit() {
  if (submitting.value) return
  if (unansweredCount.value > 0 || markedCount.value > 0) {
    confirmOpen.value = true
  } else {
    submitPaper(false)
  }
}

async function submitPaper(auto = false) {
  if (submitting.value || !attempt.value) return
  confirmOpen.value = false
  submitting.value = true
  try {
    const res = await api.post(`/practice/${attempt.value.attemptId}/submit`, {
      answers: { ...answers }, elapsedSec: Math.floor(elapsed.value),
    })
    submitted.value = true
    clearInterval(clockTimer)
    ui.toast(auto ? '考试时间到，已自动提交，正在生成 AI 报告' : '已提交，正在生成 AI 成绩报告', 'success')
    router.replace(`/attempts/${attempt.value.attemptId}`)
  } catch (e) {
    ui.toast(e.message || '提交失败，请稍后重试', 'error')
    submitting.value = false
    if (auto) autoSubmitted.value = false
  }
}

async function submitSingle() {
  if (submitting.value || !currentQuestion.value || !attempt.value) return
  if (!hasAnswer(answerValue.value)) {
    ui.toast('请先作答再提交', 'error')
    return
  }
  submitting.value = true
  try {
    const qid = currentQuestion.value.id
    const res = await api.post(`/practice/${attempt.value.attemptId}/submit`, {
      answers: { [qid]: answers[qid] }, elapsedSec: Math.floor(elapsed.value),
    })
    singleResult.value = res.result
    doneSingles.value = new Set([...doneSingles.value, qid])
    const item = res.result?.items?.[0]
    const nextWrong = new Set(wrongSingles.value)
    if (item && item.isCorrect === false) nextWrong.add(qid)
    else nextWrong.delete(qid)
    wrongSingles.value = nextWrong
    await nextTick()
    explainRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  } catch (e) {
    ui.toast(e.message || '提交失败，请稍后重试', 'error')
  } finally {
    submitting.value = false
  }
}

function switchToPaper() {
  router.push({ path: `/papers/${paperId.value}/practice`, query: { mode: 'paper' } })
}

onMounted(init)
onBeforeUnmount(() => clearInterval(clockTimer))

onBeforeRouteLeave(() => {
  if (mode.value === 'paper' && attempt.value && !submitted.value && !submitting.value && answeredCount.value > 0) {
    return window.confirm('离开后本次套卷的作答进度不会保留，确定离开吗？')
  }
  return true
})
</script>

<template>
  <div class="practice-page">
    <!-- Top bar -->
    <div class="practice-top card">
      <button class="pt-back" title="返回真题列表" @click="router.push('/papers')"><ArrowLeft :size="18" /></button>
      <div class="pt-title">
        <div class="row gap-8 wrap">
          <span class="badge" :class="mode === 'paper' ? 'badge-primary' : 'badge-green'">
            <component :is="mode === 'paper' ? Timer : ListChecks" :size="12" />
            {{ mode === 'paper' ? '套卷模考' : '逐题练习' }}
          </span>
          <span v-if="paper" class="tag">{{ paper.year }} 年 · {{ meta.short }}</span>
          <span v-if="paper" class="tag">{{ paper.difficulty }}</span>
        </div>
        <h1 class="ellipsis">{{ paper?.title || '加载中…' }}</h1>
      </div>
      <div class="pt-right">
        <div class="timer" :class="{ warn: timerWarn, countup: mode === 'single' }">
          <Clock3 :size="18" />
          <div>
            <span class="timer-label">{{ mode === 'paper' ? (timerWarn ? '剩余时间 · 即将结束' : '剩余时间') : '本题计时' }}</span>
            <b class="latin">{{ timerText }}</b>
          </div>
        </div>
        <button v-if="mode === 'paper'" class="btn btn-primary" :disabled="submitting || loading || !attempt" @click="askSubmit">
          <Loader2 v-if="submitting" :size="16" class="spin" /><Send v-else :size="16" /> 交卷
        </button>
        <button v-else class="btn btn-soft" @click="switchToPaper"><Timer :size="15" /> 套卷模考</button>
      </div>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="p-loading">
      <div class="skeleton" style="height: 520px; border-radius: 22px" />
      <div class="skeleton" style="height: 520px; border-radius: 22px" />
    </div>

    <!-- Error -->
    <div v-else-if="error" class="card card-pad mt-16">
      <EmptyState :icon="AlertCircle" title="试卷暂时无法加载" :text="error">
        <button class="btn btn-primary" @click="init">重新加载</button>
      </EmptyState>
    </div>

    <div v-else-if="paper" class="practice-grid">
      <!-- Sidebar -->
      <aside class="p-side card">
        <!-- Paper mode answer card -->
        <template v-if="mode === 'paper'">
          <div class="side-head">
            <div>
              <div class="kicker no-line">ANSWER SHEET</div>
              <h3 class="side-title">答题卡</h3>
            </div>
            <div class="side-count"><b class="latin">{{ answeredCount }}</b><span>/ {{ qTotal }}</span></div>
          </div>
          <div class="side-progress">
            <div class="progress-track"><span class="progress-fill" :style="{ width: (answeredCount / Math.max(1, qTotal)) * 100 + '%', background: meta.color }" /></div>
            <div class="row-between tiny muted mt-8"><span>已答 {{ answeredCount }} 题</span><span>未答 {{ unansweredCount }} 题</span></div>
          </div>

          <div class="sheet-sections">
            <div v-for="sec in sectionGroups" :key="sec.name" class="sheet-section">
              <div class="ss-title">{{ sec.name }}</div>
              <div class="sheet-grid">
                <button
                  v-for="it in sec.items" :key="it.q.id" class="sheet-btn"
                  :class="{ current: currentIndex === it.idx, answered: hasAnswer(answers[it.q.id]), marked: marked.has(it.q.id) }"
                  :title="`第 ${it.idx + 1} 题 · ${typeLabel(it.q.type)}`"
                  @click="goTo(it.idx)"
                >
                  {{ it.idx + 1 }}
                  <i v-if="marked.has(it.q.id)" class="mark-dot" />
                </button>
              </div>
            </div>
          </div>

          <div class="sheet-legend">
            <span><i class="lg current" /> 当前</span>
            <span><i class="lg answered" /> 已答</span>
            <span><i class="lg" /> 未答</span>
            <span><i class="lg mark" /> 标记</span>
          </div>

          <div class="side-foot">
            <button class="btn btn-primary btn-block" :disabled="submitting" @click="askSubmit">
              <Send :size="15" /> 提交试卷并生成 AI 报告
            </button>
            <p class="side-note">交卷后将给出答案与解析、错因分析、知识漏洞、薄弱方向与三天补强计划。</p>
          </div>
        </template>

        <!-- Single mode question list -->
        <template v-else>
          <div class="side-head">
            <div>
              <div class="kicker no-line">QUESTION LIST</div>
              <h3 class="side-title">逐题练习</h3>
            </div>
            <div class="side-count"><b class="latin">{{ doneSingles.size }}</b><span>/ {{ qTotal }}</span></div>
          </div>
          <p class="single-tip">选择任意题目开始，每题独立计时；提交后立即批改并生成 AI 讲解视频。</p>
          <div class="single-list">
            <button
              v-for="(q, idx) in questions" :key="q.id" class="single-item"
              :class="{ current: singleQid === q.id, done: doneSingles.has(q.id), wrong: wrongSingles.has(q.id) }"
              @click="selectSingle(q.id)"
            >
              <span class="si-num latin">{{ idx + 1 }}</span>
              <span class="si-main">
                <span class="si-title ellipsis">{{ (q.knowledgePoints || [])[0] || q.module || '题目' }}</span>
                <span class="si-sub">{{ typeLabel(q.type) }} · {{ q.score }} 分 · {{ q.difficulty }}</span>
              </span>
              <XCircle v-if="doneSingles.has(q.id) && wrongSingles.has(q.id)" :size="17" class="si-wrong" />
              <CheckCircle2 v-else-if="doneSingles.has(q.id)" :size="16" class="si-done" />
              <ChevronRight v-else :size="15" class="si-arrow" />
            </button>
          </div>
          <div class="side-foot">
            <button class="btn btn-soft btn-block" @click="switchToPaper"><Timer :size="15" /> 切换到套卷模考</button>
          </div>
        </template>
      </aside>

      <!-- Main -->
      <main class="p-main">
        <!-- Single picker -->
        <template v-if="mode === 'single' && !singleQid">
          <div class="card card-pad picker-card">
            <EmptyState :icon="ListChecks" title="选择一道题，开始逐题练习" :text="`本套《${paper.title}》共 ${qTotal} 题。逐题练习每道题单独计时，提交后立即判分，并生成 AI 错因分析与讲解视频。`">
              <div class="picker-actions">
                <button class="btn btn-primary btn-lg" @click="selectSingle(questions[0]?.id)"><PlayCircle :size="17" /> 从第 1 题开始</button>
                <button class="btn btn-soft btn-lg" @click="switchToPaper"><Timer :size="17" /> 改为套卷模考</button>
              </div>
            </EmptyState>
            <div class="picker-sections">
              <button v-for="(q, idx) in questions.slice(0, 8)" :key="q.id" class="picker-chip" @click="selectSingle(q.id)">
                <span class="pc-num latin">{{ idx + 1 }}</span>
                <span class="pc-text ellipsis">{{ (q.knowledgePoints || [])[0] || q.module }}</span>
                <span class="pc-type">{{ typeLabel(q.type) }}</span>
              </button>
            </div>
          </div>
        </template>

        <!-- Question area -->
        <template v-else-if="currentQuestion">
          <div class="q-toolbar">
            <div class="qt-left">
              <span class="qt-section">{{ currentQuestion.section }}</span>
              <span class="qt-index">第 <b class="latin">{{ currentGlobalIndex + 1 }}</b> / {{ qTotal }} 题</span>
              <span v-if="currentPassage" class="tag solid-blue"><BookOpen :size="11" /> 含阅读文章</span>
            </div>
            <div class="qt-right">
              <button v-if="mode === 'paper'" class="btn btn-ghost btn-sm mark-btn" :class="{ marked: marked.has(currentQuestion.id) }" @click="toggleMark">
                <Flag :size="15" :fill="marked.has(currentQuestion.id) ? 'currentColor' : 'none'" /> {{ marked.has(currentQuestion.id) ? '已标记' : '标记本题' }}
              </button>
              <button class="btn btn-soft btn-sm" :disabled="singleStarting || (mode === 'single' && currentGlobalIndex === 0)" @click="prevQuestion"><ChevronLeft :size="15" /> 上一题</button>
              <button class="btn btn-soft btn-sm" :disabled="singleStarting || (mode === 'single' && currentGlobalIndex === qTotal - 1)" @click="nextQuestion">下一题 <ChevronRight :size="15" /></button>
            </div>
          </div>

          <div v-if="singleStarting" class="card card-pad"><div class="skeleton" style="height: 380px; border-radius: 14px" /></div>
          <div v-else class="q-layout" :class="{ passage: Boolean(currentPassage) }">
            <div v-if="currentPassage" class="passage-col">
              <ReadingPassage :passage="currentPassage" :paper-id="paperId" />
            </div>
            <div class="q-col card card-pad">
              <QuestionCard
                v-model="answerValue" :question="currentQuestion"
                :readonly="mode === 'single' && Boolean(singleResult)" :result="mode === 'single' ? singleResultItem : null"
              />

              <!-- Paper mode footer -->
              <div v-if="mode === 'paper'" class="q-foot">
                <button class="btn btn-soft" :disabled="currentIndex === 0" @click="goTo(currentIndex - 1)"><ChevronLeft :size="16" /> 上一题</button>
                <div class="q-foot-mid">
                  <span v-if="hasAnswer(answerValue)" class="answered-hint"><CheckCircle2 :size="14" /> 已作答，可继续下一题</span>
                  <span v-else class="unanswered-hint"><Circle :size="14" /> 尚未作答</span>
                </div>
                <button v-if="currentIndex < qTotal - 1" class="btn btn-dark" @click="goTo(currentIndex + 1)">下一题 <ChevronRight :size="16" /></button>
                <button v-else class="btn btn-primary" :disabled="submitting" @click="askSubmit"><Send :size="15" /> 交卷</button>
              </div>

              <!-- Single mode footer -->
              <div v-else class="q-foot single-foot">
                <div class="sf-hint">
                  <Clock3 :size="14" /> 本题已用时 <b class="latin">{{ formatTimer(elapsed) }}</b>
                  <span class="sf-sep">·</span>
                  <span>提交后立即判分，并生成 AI 错因分析与讲解视频</span>
                </div>
                <button v-if="!singleResult" class="btn btn-primary btn-lg" :disabled="submitting || !hasAnswer(answerValue)" @click="submitSingle">
                  <Loader2 v-if="submitting" :size="17" class="spin" /><Send v-else :size="16" />
                  {{ submitting ? '正在判分并生成讲解…' : '提交答案' }}
                </button>
                <div v-else class="sf-submitted" :class="{ wrong: singleResultItem && singleResultItem.isCorrect === false }">
                  <XCircle v-if="singleResultItem && singleResultItem.isCorrect === false" :size="16" />
                  <CheckCircle2 v-else :size="16" />
                  {{ singleResultItem && singleResultItem.isCorrect === false ? '已提交 · 本题答错，请查看解析' : '已提交并完成批改' }}
                </div>
              </div>
            </div>
          </div>

          <!-- Single result explanation -->
          <div v-if="mode === 'single' && singleResult && singleResultItem" ref="explainRef" class="single-explain">
            <div class="se-head">
              <span class="se-ico"><Sparkles :size="19" /></span>
              <div>
                <h2>AI 批改与解析</h2>
                <p>答案 · 解题思路 · 解题过程 · 错因分析 · AI 讲解视频</p>
              </div>
            </div>
            <ExplanationPanel
              :item="singleResultItem" :paper-id="paperId" :paper-title="paper.title" :subject="paper.subject"
              :micro-lesson="singleResult.microLesson"
            />
            <div class="se-nav card">
              <button class="btn btn-soft" :disabled="currentGlobalIndex === 0" @click="prevQuestion"><ChevronLeft :size="16" /> 上一题</button>
              <span class="se-nav-mid">已练习 {{ doneSingles.size }} / {{ qTotal }} 题</span>
              <button class="btn btn-primary" :disabled="currentGlobalIndex === qTotal - 1" @click="nextQuestion">下一题 <ArrowRight :size="16" /></button>
            </div>
          </div>
        </template>
      </main>
    </div>

    <!-- Submit confirm -->
    <Modal :open="confirmOpen" title="确认提交套卷？" :subtitle="paper?.title" width="480px" @close="confirmOpen = false">
      <div class="confirm-body">
        <div class="confirm-stats">
          <div><b class="latin">{{ answeredCount }}</b><span>已作答</span></div>
          <div :class="{ warn: unansweredCount > 0 }"><b class="latin">{{ unansweredCount }}</b><span>未作答</span></div>
          <div><b class="latin">{{ markedCount }}</b><span>已标记</span></div>
        </div>
        <p class="confirm-text">
          <template v-if="unansweredCount > 0">还有 <b>{{ unansweredCount }}</b> 题未作答，提交后将按未作答计 0 分。交卷后不可修改答案，系统会立即生成 AI 成绩报告。</template>
          <template v-else>你还有 <b>{{ markedCount }}</b> 题处于标记状态，交卷后不可修改答案。确认现在提交吗？</template>
        </p>
      </div>
      <template #footer>
        <button class="btn btn-ghost" @click="confirmOpen = false">继续检查</button>
        <button class="btn btn-primary" :disabled="submitting" @click="submitPaper(false)">
          <Loader2 v-if="submitting" :size="15" class="spin" /><Send v-else :size="15" /> 确认交卷
        </button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.practice-page { max-width: 1420px; margin: 0 auto; padding: 20px 30px 60px; animation: page-in 0.45s var(--ease) both; }
.practice-top { position: sticky; top: calc(var(--topbar-h) + 10px); z-index: 30; display: flex; align-items: center; gap: 14px; padding: 12px 16px; border-radius: 18px; background: rgba(255, 253, 248, 0.94); backdrop-filter: blur(14px); box-shadow: var(--shadow-sm); }
.pt-back { width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center; background: var(--surface-2); border: 1px solid var(--line); color: var(--ink-2); flex: none; transition: all 0.2s; }
.pt-back:hover { background: var(--surface-3); color: var(--ink); }
.pt-title { flex: 1; min-width: 0; }
.pt-title h1 { margin-top: 4px; font-family: var(--font-serif); font-size: 17px; font-weight: 800; color: var(--ink); line-height: 1.35; }
.pt-right { display: flex; align-items: center; gap: 12px; flex: none; }
.timer { display: flex; align-items: center; gap: 9px; padding: 6px 14px 6px 11px; border-radius: 13px; background: var(--surface-2); border: 1px solid var(--line); color: var(--ink); }
.timer > svg { color: var(--primary); flex: none; }
.timer-label { display: block; font-size: 10px; color: var(--ink-3); letter-spacing: 0.04em; line-height: 1.2; }
.timer b { display: block; font-family: var(--font-latin); font-size: 20px; font-weight: 800; line-height: 1.15; color: var(--ink); font-variant-numeric: tabular-nums; letter-spacing: 0.02em; }
.timer.warn { background: var(--danger-soft); border-color: rgba(178, 58, 46, 0.3); animation: pulse-soft 1.4s ease infinite; }
.timer.warn > svg, .timer.warn b { color: var(--danger); }
.timer.countup { background: var(--green-soft); border-color: rgba(46, 107, 87, 0.2); }
.timer.countup > svg { color: var(--green); }
.timer.countup b { color: var(--green); }

.p-loading { display: grid; grid-template-columns: 300px 1fr; gap: 20px; margin-top: 18px; }
.practice-grid { display: grid; grid-template-columns: 300px minmax(0, 1fr); gap: 20px; align-items: start; margin-top: 18px; }

/* Sidebar */
.p-side { padding: 18px; position: sticky; top: calc(var(--topbar-h) + 88px); max-height: calc(100vh - var(--topbar-h) - 104px); overflow-y: auto; }
.side-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.side-title { font-family: var(--font-serif); font-size: 19px; font-weight: 800; color: var(--ink); margin-top: 2px; }
.side-count { display: flex; align-items: baseline; gap: 2px; }
.side-count b { font-family: var(--font-display); font-size: 26px; font-weight: 600; color: var(--ink); line-height: 1; }
.side-count span { font-size: 12px; color: var(--ink-3); }
.side-progress { margin-top: 12px; }
.side-progress .progress-track { height: 6px; }
.sheet-sections { margin-top: 14px; display: flex; flex-direction: column; gap: 13px; }
.ss-title { font-size: 11px; font-weight: 700; color: var(--ink-3); margin-bottom: 7px; letter-spacing: 0.02em; }
.sheet-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 7px; }
.sheet-btn { position: relative; aspect-ratio: 1; border-radius: 10px; border: 1.5px solid var(--line); background: var(--surface); display: grid; place-items: center; font-family: var(--font-latin); font-size: 12.5px; font-weight: 700; color: var(--ink-2); transition: all 0.18s; }
.sheet-btn:hover { border-color: var(--ink-3); }
.sheet-btn.answered { background: var(--green-soft); border-color: transparent; color: #235343; }
.sheet-btn.current { border-color: var(--ink); box-shadow: 0 0 0 2px rgba(27, 41, 38, 0.12); }
.sheet-btn.current.answered { background: var(--green); border-color: var(--green); color: #fff; }
.sheet-btn.marked { border-style: dashed; border-color: var(--gold); }
.mark-dot { position: absolute; right: 2px; top: 2px; width: 6px; height: 6px; border-radius: 50%; background: var(--gold); }
.sheet-legend { display: flex; flex-wrap: wrap; gap: 8px 12px; margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--line); font-size: 10.5px; color: var(--ink-3); }
.sheet-legend span { display: inline-flex; align-items: center; gap: 4px; }
.lg { width: 12px; height: 12px; border-radius: 4px; border: 1.5px solid var(--line); display: inline-block; background: var(--surface); }
.lg.answered { background: var(--green-soft); border-color: transparent; }
.lg.current { border-color: var(--ink); box-shadow: 0 0 0 1.5px rgba(27, 41, 38, 0.14); }
.lg.mark { border-style: dashed; border-color: var(--gold); }
.side-foot { margin-top: 14px; padding-top: 13px; border-top: 1px solid var(--line); }
.side-note { margin-top: 8px; font-size: 11px; line-height: 1.65; color: var(--ink-3); }
.single-tip { margin-top: 8px; font-size: 11.5px; line-height: 1.65; color: var(--ink-3); }
.single-list { margin-top: 12px; display: flex; flex-direction: column; gap: 4px; }
.single-item { display: flex; align-items: center; gap: 9px; padding: 9px 9px; border-radius: 11px; border: 1px solid transparent; text-align: left; transition: all 0.18s; }
.single-item:hover { background: var(--surface-2); }
.single-item.current { background: var(--surface-2); border-color: var(--line-strong); }
.si-num { width: 24px; height: 24px; border-radius: 8px; background: var(--surface-3); display: grid; place-items: center; font-family: var(--font-latin); font-size: 11px; font-weight: 800; color: var(--ink-2); flex: none; }
.single-item.current .si-num { background: var(--ink); color: #fff; }
.single-item.done .si-num { background: var(--green); color: #fff; }
.single-item.wrong .si-num { background: var(--danger); color: #fff; }
.si-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.si-title { font-size: 12.5px; font-weight: 600; color: var(--ink); }
.si-sub { font-size: 10.5px; color: var(--ink-3); }
.si-done { color: var(--green); flex: none; }
.si-wrong { color: var(--danger); flex: none; }
.si-arrow { color: var(--muted); flex: none; }

/* Main */
.p-main { min-width: 0; }
.q-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px; flex-wrap: wrap; }
.qt-left { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.qt-section { font-family: var(--font-serif); font-size: 14px; font-weight: 700; color: var(--ink); }
.qt-index { font-size: 12px; color: var(--ink-3); }
.qt-index b { color: var(--primary-dark); font-weight: 800; font-size: 13px; }
.qt-right { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.mark-btn.marked { color: var(--gold); background: var(--gold-soft); }
.q-layout { display: grid; grid-template-columns: 1fr; gap: 16px; align-items: start; }
.q-layout.passage { grid-template-columns: minmax(0, 1.02fr) minmax(0, 0.98fr); }
.passage-col { min-width: 0; }
.q-col { min-width: 0; padding: 24px 26px; }
.q-foot { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 22px; padding-top: 16px; border-top: 1px dashed var(--line); flex-wrap: wrap; }
.q-foot-mid { flex: 1; text-align: center; font-size: 12px; }
.answered-hint { display: inline-flex; align-items: center; gap: 4px; color: var(--green); font-weight: 600; }
.unanswered-hint { display: inline-flex; align-items: center; gap: 4px; color: var(--muted); }
.single-foot { align-items: center; }
.sf-hint { flex: 1; min-width: 200px; display: flex; align-items: center; gap: 5px; flex-wrap: wrap; font-size: 12px; color: var(--ink-3); }
.sf-hint b { color: var(--ink); font-weight: 800; }
.sf-hint svg { color: var(--primary); }
.sf-sep { color: var(--line-strong); }
.sf-submitted { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 700; color: var(--green); }
.sf-submitted.wrong { color: var(--danger); }

.picker-card { padding: 20px; }
.picker-actions { display: flex; gap: 10px; flex-wrap: wrap; justify-content: center; }
.picker-sections { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 14px; padding-top: 16px; border-top: 1px dashed var(--line); }
.picker-chip { display: flex; align-items: center; gap: 8px; padding: 9px 11px; border-radius: 11px; border: 1px solid var(--line); background: var(--surface-2); text-align: left; transition: all 0.2s; }
.picker-chip:hover { border-color: var(--primary); background: var(--primary-soft); }
.pc-num { font-family: var(--font-latin); font-size: 11.5px; font-weight: 800; color: var(--primary-dark); width: 20px; flex: none; }
.pc-text { flex: 1; font-size: 12.5px; font-weight: 600; color: var(--ink); }
.pc-type { font-size: 10.5px; color: var(--ink-3); flex: none; }

.single-explain { margin-top: 20px; scroll-margin-top: 150px; display: flex; flex-direction: column; gap: 14px; }
.se-head { display: flex; align-items: center; gap: 11px; }
.se-ico { width: 40px; height: 40px; border-radius: 12px; background: var(--ink); color: #f0b07c; display: grid; place-items: center; flex: none; }
.se-head h2 { font-family: var(--font-serif); font-size: 21px; font-weight: 800; color: var(--ink); line-height: 1.3; }
.se-head p { margin-top: 1px; font-size: 12px; color: var(--ink-3); }
.se-nav { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 13px 16px; flex-wrap: wrap; }
.se-nav-mid { font-size: 12px; color: var(--ink-3); }

.confirm-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.confirm-stats > div { background: var(--surface-2); border: 1px solid var(--line); border-radius: 13px; padding: 12px; text-align: center; }
.confirm-stats b { display: block; font-family: var(--font-display); font-size: 28px; font-weight: 600; color: var(--ink); line-height: 1.1; }
.confirm-stats span { display: block; margin-top: 3px; font-size: 11.5px; color: var(--ink-3); }
.confirm-stats > div.warn { background: var(--primary-soft); border-color: transparent; }
.confirm-stats > div.warn b { color: var(--primary-dark); }
.confirm-text { margin-top: 14px; font-size: 13px; line-height: 1.8; color: var(--ink-2); }
.confirm-text b { color: var(--primary-dark); }

@media (max-width: 1180px) {
  .q-layout.passage { grid-template-columns: 1fr; }
}
@media (max-width: 980px) {
  .practice-page { padding: 16px 16px 48px; }
  .practice-grid, .p-loading { grid-template-columns: 1fr; }
  .p-side { position: static; max-height: none; order: 2; }
  .p-main { order: 1; }
  .pt-title h1 { font-size: 15px; }
}
@media (max-width: 640px) {
  .practice-top { flex-wrap: wrap; top: calc(var(--topbar-h) + 6px); }
  .pt-title { order: 3; flex-basis: 100%; }
  .pt-right { margin-left: auto; }
  .timer b { font-size: 18px; }
  .q-col { padding: 18px 15px; }
  .sheet-grid { grid-template-columns: repeat(6, 1fr); }
  .picker-sections { grid-template-columns: 1fr; }
  .q-foot-mid { display: none; }
}
</style>
