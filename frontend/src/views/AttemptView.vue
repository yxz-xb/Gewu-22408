<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft, RotateCcw, ListChecks, CheckCircle2, XCircle, ChevronDown, ChevronUp, Sparkles, AlertCircle,
  Clock3, CalendarDays, FileText, Filter, Timer, NotebookPen, ArrowRight,
} from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { subjectMeta, typeLabel } from '@/utils/subjects'
import { formatDate, formatDuration, formatMinutes, formatTimer } from '@/utils/format'
import AiReport from '@/components/AiReport.vue'
import ReadingPassage from '@/components/ReadingPassage.vue'
import QuestionCard from '@/components/QuestionCard.vue'
import ExplanationPanel from '@/components/ExplanationPanel.vue'
import EmptyState from '@/components/EmptyState.vue'
import SubjectBadge from '@/components/SubjectBadge.vue'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()

const loading = ref(true)
const error = ref('')
const attempt = ref(null)
const result = ref(null)
const passages = ref([])
const paper = ref(null)
const expanded = ref(new Set())
const filter = ref('all')
const retaking = ref(false)

const meta = computed(() => subjectMeta(paper.value?.subject || attempt.value?.subject || '408'))
const items = computed(() => result.value?.items || [])
const wrongCount = computed(() => items.value.filter((i) => !i.isCorrect).length)
const correctCount = computed(() => items.value.filter((i) => i.isCorrect).length)
const isPaper = computed(() => attempt.value?.mode === 'paper')
const filteredItems = computed(() => {
  if (filter.value === 'wrong') return items.value.filter((i) => !i.isCorrect)
  if (filter.value === 'correct') return items.value.filter((i) => i.isCorrect)
  return items.value
})

function passageFor(item) {
  if (!item.passageId) return null
  return passages.value.find((p) => p.id === item.passageId) || null
}

function toggleExpand(qid) {
  const next = new Set(expanded.value)
  if (next.has(qid)) next.delete(qid)
  else next.add(qid)
  expanded.value = next
}
function expandAll() {
  expanded.value = new Set(filteredItems.value.map((i) => i.questionId))
}
function collapseAll() {
  expanded.value = new Set()
}

function excerpt(text, len = 88) {
  const s = String(text || '').replace(/\s+/g, ' ').trim()
  return s.length > len ? s.slice(0, len) + '…' : s
}

function answerBrief(v) {
  const s = String(v || '').replace(/\s+/g, ' ').trim()
  if (!s) return '未作答'
  return s.length > 26 ? s.slice(0, 26) + '…' : s
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await api.get(`/practice/attempts/${route.params.attemptId}`)
    attempt.value = res.attempt
    result.value = res.result
    passages.value = res.passages || []
    paper.value = res.paper || { id: attempt.value.paperId, title: attempt.value.paperTitle, subject: attempt.value.subject }
    const initial = new Set()
    if (res.attempt.mode === 'paper') {
      ;(res.result?.items || []).filter((i) => !i.isCorrect).forEach((i) => initial.add(i.questionId))
    }
    expanded.value = initial
    document.title = `${res.attempt.paperTitle} · 做题报告`
  } catch (e) {
    error.value = e.message || '做题报告加载失败'
  } finally {
    loading.value = false
  }
}

async function retakePaper() {
  if (retaking.value) return
  retaking.value = true
  try {
    await api.post('/practice/start', { paperId: attempt.value.paperId, mode: 'paper' })
    router.push({ path: `/papers/${attempt.value.paperId}/practice`, query: { mode: 'paper' } })
  } catch (e) {
    ui.toast(e.message || '操作失败', 'error')
  } finally {
    retaking.value = false
  }
}

function retrySingle() {
  router.push({ path: `/papers/${attempt.value.paperId}/practice`, query: { mode: 'single', q: attempt.value.questionId } })
}

function goSingleMode() {
  router.push({ path: `/papers/${attempt.value.paperId}/practice`, query: { mode: 'single' } })
}

onMounted(load)
</script>

<template>
  <div class="page attempt-page">
    <button class="back-link" @click="router.push('/papers')"><ArrowLeft :size="15" /> 返回真题模考</button>

    <div v-if="loading" class="att-skeleton">
      <div class="skeleton" style="height: 220px; border-radius: 26px" />
      <div class="skeleton" style="height: 300px; border-radius: 20px" />
      <div class="skeleton" style="height: 420px; border-radius: 20px" />
    </div>

    <div v-else-if="error" class="card card-pad">
      <EmptyState :icon="AlertCircle" title="做题报告暂时无法加载" :text="error">
        <button class="btn btn-primary" @click="load">重新加载</button>
        <button class="btn btn-soft" @click="router.push('/papers')">返回真题列表</button>
      </EmptyState>
    </div>

    <template v-else-if="attempt && result">
      <!-- Header -->
      <header class="att-head">
        <div class="att-head-main">
          <div class="row gap-8 wrap">
            <SubjectBadge :subject="paper.subject || attempt.subject" variant="solid" size="sm" />
            <span class="tag">{{ attempt.mode === 'paper' ? '套卷模考报告' : '逐题练习记录' }}</span>
            <span v-if="paper.year" class="tag">{{ paper.year }} 年</span>
            <span v-if="attempt.mode === 'single' && attempt.questionNumber" class="tag">第 {{ attempt.questionNumber }} 题</span>
          </div>
          <h1>{{ attempt.paperTitle }}</h1>
          <div class="att-meta">
            <span><CalendarDays :size="14" /> 提交于 {{ formatDate(attempt.submittedAt, true) }}</span>
            <span><Clock3 :size="14" /> 用时 {{ formatDuration(attempt.elapsedSec) }}</span>
            <span><FileText :size="14" /> 得分 {{ result.score }} / {{ result.totalScore }}</span>
          </div>
        </div>
        <div class="att-actions">
          <template v-if="isPaper">
            <button class="btn btn-soft" @click="goSingleMode"><ListChecks :size="15" /> 逐题练习</button>
            <button class="btn btn-primary" :disabled="retaking" @click="retakePaper">
              <RotateCcw :size="15" /> {{ retaking ? '准备中…' : '再做一次' }}
            </button>
          </template>
          <template v-else>
            <button class="btn btn-primary" @click="retrySingle"><RotateCcw :size="15" /> 再做一次</button>
            <button class="btn btn-soft" @click="goSingleMode"><ListChecks :size="15" /> 练习其他题目</button>
          </template>
        </div>
      </header>

      <!-- Paper mode: AI report + full review -->
      <template v-if="isPaper">
        <AiReport :report="result.report" :result="result" :paper="paper" :attempt="attempt" />

        <section class="review-section">
          <div class="review-head">
            <div>
              <div class="kicker">FULL REVIEW</div>
              <h2>逐题解析 <span class="rh-count">{{ items.length }} 题</span></h2>
              <p class="rh-sub">答案、解题思路、解题过程、易错点与 AI 错因分析；英语阅读可展开逐段翻译并点击单词查释义。</p>
            </div>
            <div class="review-tools">
              <div class="filter-tabs">
                <button :class="{ active: filter === 'all' }" @click="filter = 'all'">全部 {{ items.length }}</button>
                <button :class="{ active: filter === 'wrong' }" @click="filter = 'wrong'">只看错题 {{ wrongCount }}</button>
                <button :class="{ active: filter === 'correct' }" @click="filter = 'correct'">已答对 {{ correctCount }}</button>
              </div>
              <div class="expand-tools">
                <button class="btn btn-ghost btn-sm" @click="expandAll"><ChevronDown :size="14" /> 展开全部</button>
                <button class="btn btn-ghost btn-sm" @click="collapseAll"><ChevronUp :size="14" /> 收起全部</button>
              </div>
            </div>
          </div>

          <div v-if="!filteredItems.length" class="card card-pad">
            <EmptyState :icon="CheckCircle2" title="没有符合条件的题目" text="当前筛选下没有题目，切换筛选查看全部解析。" />
          </div>

          <div v-else class="review-list">
            <article
              v-for="it in filteredItems" :id="`review-${it.questionId}`" :key="it.questionId"
              class="review-item card" :class="{ wrong: !it.isCorrect, open: expanded.has(it.questionId) }"
            >
              <button class="ri-head" @click="toggleExpand(it.questionId)">
                <span class="ri-num display" :class="{ wrong: !it.isCorrect }">{{ String(it.number).padStart(2, '0') }}</span>
                <div class="ri-main">
                  <div class="row gap-8 wrap">
                    <span class="badge" :class="it.isCorrect ? 'badge-green' : 'badge-primary'">
                      <component :is="it.isCorrect ? CheckCircle2 : XCircle" :size="12" />
                      {{ it.isCorrect ? '正确' : '错误' }}
                    </span>
                    <span class="tag">{{ typeLabel(it.type) }}</span>
                    <span class="tag">{{ it.scoreAwarded }} / {{ it.maxScore }} 分</span>
                    <span v-for="kp in (it.knowledgePoints || []).slice(0, 2)" :key="kp" class="tag">{{ kp }}</span>
                    <span v-if="!it.isCorrect" class="ri-error">{{ it.errorType }}</span>
                  </div>
                  <div class="ri-stem">{{ excerpt(it.stem) }}</div>
                  <div class="ri-answers">
                    <span>你的答案：<b :class="it.isCorrect ? 'ok' : 'bad'">{{ answerBrief(it.userAnswer) }}</b></span>
                    <span>正确答案：<b class="ok">{{ answerBrief(it.correctAnswer) }}</b></span>
                  </div>
                </div>
                <span class="ri-toggle">
                  {{ expanded.has(it.questionId) ? '收起解析' : '展开解析' }}
                  <component :is="expanded.has(it.questionId) ? ChevronUp : ChevronDown" :size="16" />
                </span>
              </button>

              <transition name="slide-up">
                <div v-if="expanded.has(it.questionId)" class="ri-body">
                  <div v-if="passageFor(it)" class="ri-passage">
                    <ReadingPassage :passage="passageFor(it)" :paper-id="attempt.paperId" />
                  </div>
                  <div class="ri-question card">
                    <QuestionCard
                      :question="{ ...it, section: it.section, score: it.maxScore }" :model-value="it.userAnswer" readonly
                      :result="{ userAnswer: it.userAnswer, correctAnswer: it.correctAnswer, isCorrect: it.isCorrect }" :hide-meta="true"
                    />
                  </div>
                  <ExplanationPanel
                    :item="it" :paper-id="attempt.paperId" :paper-title="attempt.paperTitle" :subject="attempt.subject"
                    :fetch-lesson="true"
                  />
                </div>
              </transition>
            </article>
          </div>
        </section>
      </template>

      <!-- Single mode record -->
      <template v-else>
        <div class="single-wrap">
          <div v-if="passageFor(items[0])" class="single-passage">
            <ReadingPassage :passage="passageFor(items[0])" :paper-id="attempt.paperId" />
          </div>
          <div class="single-q card card-pad">
            <QuestionCard
              :question="items[0]" :model-value="items[0].userAnswer" readonly
              :result="{ userAnswer: items[0].userAnswer, correctAnswer: items[0].correctAnswer, isCorrect: items[0].isCorrect }"
            />
          </div>
          <div class="single-explain-head">
            <span class="seh-ico"><Sparkles :size="19" /></span>
            <div><h2>AI 批改与解析</h2><p>答案 · 解题思路 · 解题过程 · 错因分析 · AI 讲解视频</p></div>
          </div>
          <ExplanationPanel
            :item="items[0]" :paper-id="attempt.paperId" :paper-title="attempt.paperTitle" :subject="attempt.subject"
            :micro-lesson="result.microLesson" :fetch-lesson="!result.microLesson"
          />
          <div class="single-nav card">
            <button class="btn btn-soft" @click="router.push('/papers')"><ArrowLeft :size="15" /> 返回真题模考</button>
            <button class="btn btn-primary" @click="retrySingle"><RotateCcw :size="15" /> 再做一次</button>
          </div>
        </div>
      </template>
    </template>
  </div>
</template>

<style scoped>
.back-link { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; font-weight: 600; color: var(--ink-3); margin-bottom: 14px; padding: 5px 10px 5px 6px; border-radius: 9px; transition: all 0.2s; }
.back-link:hover { color: var(--ink); background: rgba(27, 41, 38, 0.06); }
.att-skeleton { display: flex; flex-direction: column; gap: 18px; }
.att-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 18px; margin-bottom: 20px; flex-wrap: wrap; }
.att-head-main { flex: 1; min-width: 0; }
.att-head h1 { margin-top: 10px; font-family: var(--font-serif); font-size: clamp(24px, 3vw, 32px); font-weight: 800; letter-spacing: -0.02em; color: var(--ink); line-height: 1.3; }
.att-meta { display: flex; flex-wrap: wrap; gap: 7px 18px; margin-top: 10px; font-size: 12.5px; color: var(--ink-3); }
.att-meta span { display: inline-flex; align-items: center; gap: 5px; }
.att-meta svg { color: var(--primary); }
.att-actions { display: flex; gap: 8px; flex-wrap: wrap; }

.review-section { margin-top: 26px; }
.review-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; margin-bottom: 16px; flex-wrap: wrap; }
.review-head h2 { font-family: var(--font-serif); font-size: 24px; font-weight: 800; color: var(--ink); margin-top: 4px; }
.rh-count { font-family: var(--font-latin); font-size: 13px; font-weight: 700; color: var(--primary-dark); background: var(--primary-soft); padding: 3px 9px; border-radius: 8px; margin-left: 6px; vertical-align: middle; }
.rh-sub { margin-top: 5px; font-size: 12.5px; color: var(--ink-3); max-width: 640px; }
.review-tools { display: flex; flex-direction: column; align-items: flex-end; gap: 8px; }
.filter-tabs { display: inline-flex; padding: 3px; border-radius: 11px; background: var(--surface-3); gap: 2px; }
.filter-tabs button { padding: 6px 12px; border-radius: 9px; font-size: 12px; font-weight: 600; color: var(--ink-3); white-space: nowrap; }
.filter-tabs button.active { background: var(--surface); color: var(--ink); box-shadow: var(--shadow-xs); }
.expand-tools { display: flex; gap: 2px; }

.review-list { display: flex; flex-direction: column; gap: 12px; }
.review-item { scroll-margin-top: 92px; overflow: hidden; transition: border-color 0.25s, box-shadow 0.25s; }
.review-item.wrong { border-left: 3px solid var(--primary); }
.review-item.flash { box-shadow: 0 0 0 4px rgba(201, 80, 44, 0.22), var(--shadow); }
.ri-head { width: 100%; display: flex; align-items: flex-start; gap: 14px; padding: 16px 18px; text-align: left; transition: background 0.2s; }
.ri-head:hover { background: var(--surface-2); }
.ri-num { font-family: var(--font-display); font-size: 28px; font-weight: 600; color: var(--green); line-height: 1.1; width: 38px; flex: none; }
.ri-num.wrong { color: var(--primary); }
.ri-main { flex: 1; min-width: 0; }
.ri-error { font-size: 11px; font-weight: 700; color: var(--primary-dark); background: var(--primary-soft); padding: 2px 8px; border-radius: 6px; }
.ri-stem { margin-top: 7px; font-size: 13.5px; font-weight: 500; line-height: 1.65; color: var(--ink); }
.ri-answers { display: flex; flex-wrap: wrap; gap: 6px 18px; margin-top: 5px; font-size: 11.5px; color: var(--ink-3); }
.ri-answers b { font-weight: 700; }
.ri-answers b.ok { color: var(--green); }
.ri-answers b.bad { color: var(--primary-dark); }
.ri-toggle { flex: none; display: inline-flex; align-items: center; gap: 3px; font-size: 12px; font-weight: 600; color: var(--ink-3); padding-top: 4px; white-space: nowrap; }
.review-item.open .ri-toggle { color: var(--primary-dark); }
.ri-body { padding: 4px 18px 20px; display: flex; flex-direction: column; gap: 14px; border-top: 1px dashed var(--line); padding-top: 16px; }
.ri-passage { min-width: 0; }
.ri-question { padding: 18px 20px; background: var(--surface); }

.single-wrap { display: flex; flex-direction: column; gap: 16px; max-width: 1020px; margin: 0 auto; }
.single-passage { min-width: 0; }
.single-q { padding: 24px 26px; }
.single-explain-head { display: flex; align-items: center; gap: 11px; margin-top: 6px; }
.seh-ico { width: 40px; height: 40px; border-radius: 12px; background: var(--ink); color: #f0b07c; display: grid; place-items: center; flex: none; }
.single-explain-head h2 { font-family: var(--font-serif); font-size: 21px; font-weight: 800; color: var(--ink); }
.single-explain-head p { font-size: 12px; color: var(--ink-3); margin-top: 1px; }
.single-nav { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 13px 16px; }

@media (max-width: 720px) {
  .ri-head { padding: 14px 12px; gap: 10px; }
  .ri-toggle { font-size: 0; gap: 0; }
  .ri-body { padding: 14px 12px 16px; }
  .review-tools { align-items: flex-start; }
  .filter-tabs { overflow-x: auto; max-width: 100%; }
  .att-actions { width: 100%; }
  .att-actions .btn { flex: 1; }
}
</style>
