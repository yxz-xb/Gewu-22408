<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft, Clock3, CheckCircle2, XCircle, Loader2, Lightbulb, RotateCcw,
  Sparkles, AlertCircle, Send, BookOpen, Timer, ListChecks,
} from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { subjectMeta, typeLabel } from '@/utils/subjects'
import { formatTimer } from '@/utils/format'
import QuestionCard from '@/components/QuestionCard.vue'
import SubjectBadge from '@/components/SubjectBadge.vue'
import EmptyState from '@/components/EmptyState.vue'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()

const qid = computed(() => String(route.params.questionId || ''))
const loading = ref(true)
const error = ref('')
const item = ref(null)
const answerValue = ref('')
const result = ref(null)
const submitting = ref(false)
const elapsed = ref(0)
const resultRef = ref(null)
let timer = null
let startedAt = 0

const meta = computed(() => subjectMeta(item.value?.subject || '408'))
const question = computed(() => item.value ? {
  id: item.value.questionId,
  type: item.value.type || (item.value.options?.length ? 'single' : 'essay'),
  stem: item.value.stem,
  options: item.value.options || [],
  score: 2,
} : null)
const answered = computed(() => {
  const v = answerValue.value
  if (Array.isArray(v)) return v.length > 0
  return v !== null && v !== undefined && String(v).trim() !== ''
})

function stopTimer() {
  if (timer) { clearInterval(timer); timer = null }
}
function startTimer() {
  stopTimer()
  startedAt = Date.now() - elapsed.value * 1000
  timer = setInterval(() => {
    elapsed.value = Math.max(0, Math.floor((Date.now() - startedAt) / 1000))
  }, 250)
}

async function load() {
  loading.value = true
  error.value = ''
  result.value = null
  elapsed.value = 0
  answerValue.value = ''
  try {
    const res = await api.get(`/wrongs/${encodeURIComponent(qid.value)}`)
    item.value = res.item
    document.title = `错题重做 · ${item.value.paperTitle || '我的错题'} · 格物 22408`
    startTimer()
  } catch (e) {
    error.value = e.message || '错题加载失败'
  } finally {
    loading.value = false
  }
}

async function submit() {
  if (submitting.value || !item.value) return
  if (!answered.value) {
    ui.toast('请先作答再提交', 'error')
    return
  }
  submitting.value = true
  try {
    const res = await api.post(`/wrongs/${encodeURIComponent(qid.value)}/redo`, {
      answer: answerValue.value, elapsedSec: elapsed.value,
    })
    stopTimer()
    result.value = res
    item.value = res.item
    ui.toast(res.isCorrect ? '回答正确，已更新掌握度记录' : '回答有误，已记入错题并附上解析', res.isCorrect ? 'success' : 'info')
    await nextTick()
    resultRef.value?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  } catch (e) {
    ui.toast(e.message || '提交失败，请稍后重试', 'error')
  } finally {
    submitting.value = false
  }
}

function retry() {
  result.value = null
  answerValue.value = ''
  elapsed.value = 0
  startTimer()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

onMounted(load)
onBeforeUnmount(stopTimer)
</script>

<template>
  <div class="page redo-page">
    <button class="back-link" @click="router.push('/wrongs')"><ArrowLeft :size="15" /> 返回我的错题</button>

    <div v-if="loading" class="redo-skeleton">
      <div class="skeleton" style="height: 78px; width: 50%; border-radius: 18px" />
      <div class="skeleton" style="height: 420px; border-radius: 22px" />
    </div>

    <div v-else-if="error" class="card card-pad">
      <EmptyState :icon="AlertCircle" title="错题暂时无法加载" :text="error">
        <button class="btn btn-primary" @click="load">重新加载</button>
      </EmptyState>
    </div>

    <template v-else-if="item">
      <header class="redo-head">
        <div class="redo-head-main">
          <div class="row gap-8 wrap">
            <SubjectBadge :subject="item.subject" />
            <span class="tag">{{ item.subSubjectName || subjectMeta(item.subject).name }}</span>
            <span class="tag">{{ typeLabel(item.type) }}</span>
            <span class="tag solid-primary">{{ item.difficulty || '中等' }}</span>
            <span v-if="item.mastered" class="tag solid-green"><CheckCircle2 :size="11" /> 已掌握</span>
            <span v-else class="tag solid-gold"><RotateCcw :size="11" /> 待攻克</span>
          </div>
          <h1>错题重做</h1>
          <p class="redo-sub">
            <BookOpen :size="13" /> {{ item.paperTitle || '错题本' }}
            <span class="dot-sep">·</span> 做错 <b>{{ item.occurrenceCount }}</b> 次
            <span class="dot-sep">·</span> 已练习 <b>{{ item.practiceCount }}</b> 次
            <template v-if="item.knowledgePoints?.length"><span class="dot-sep">·</span> 考点：{{ item.knowledgePoints.join('、') }}</template>
          </p>
        </div>
        <div class="redo-timer" :class="{ running: !result }">
          <span class="rt-label"><Timer :size="13" /> 本题用时</span>
          <b class="rt-value latin">{{ formatTimer(elapsed) }}</b>
          <small>{{ result ? `本次用时 ${formatTimer(elapsed)}` : '作答计时中…' }}</small>
        </div>
      </header>

      <div class="redo-grid">
        <section class="card card-pad redo-card">
          <div class="redo-card-head">
            <span class="kicker no-line">REDO THIS QUESTION</span>
            <span class="redo-count">重新作答 · 独立计时</span>
          </div>
          <QuestionCard
            v-model="answerValue" :question="question"
            :readonly="Boolean(result)" :result="result"
          />
          <div class="redo-actions">
            <button v-if="!result" class="btn btn-primary btn-lg" :disabled="submitting || !answered" @click="submit">
              <Loader2 v-if="submitting" :size="17" class="spin" /><Send v-else :size="16" />
              {{ submitting ? '判分中…' : '提交答案并查看解析' }}
            </button>
            <template v-else>
              <button class="btn btn-soft" @click="router.push('/wrongs')"><ArrowLeft :size="15" /> 返回错题本</button>
              <button class="btn btn-primary" @click="retry"><RotateCcw :size="15" /> 再做一次（重新计时）</button>
            </template>
          </div>
        </section>

        <aside v-if="result" ref="resultRef" class="card card-pad result-card" :class="{ ok: result.isCorrect, bad: !result.isCorrect }">
          <div class="rc-top">
            <div class="rc-icon">
              <CheckCircle2 v-if="result.isCorrect" :size="24" />
              <XCircle v-else :size="24" />
            </div>
            <div>
              <h2>{{ result.isCorrect ? '回答正确' : '回答错误' }}</h2>
              <p>{{ result.isCorrect ? '已记录本次练习，连续答对 2 次将自动标记为已掌握。' : '已记入错题，查看解析后可以稍后再练一次。' }}</p>
            </div>
          </div>

          <div class="ans-grid">
            <div class="ans-box wrong">
              <span>你的答案</span>
              <b>{{ result.userAnswer || '未作答' }}</b>
            </div>
            <div class="ans-box right">
              <span>正确答案</span>
              <b>{{ result.correctAnswer || '—' }}</b>
            </div>
          </div>

          <div class="ex-block" v-if="result.explanation?.approach">
            <div class="ex-label"><Sparkles :size="12" /> 解题思路</div>
            <p>{{ result.explanation.approach }}</p>
          </div>
          <div class="ex-block" v-if="result.explanation?.process">
            <div class="ex-label"><ListChecks :size="12" /> 解题过程</div>
            <p class="pre-line">{{ result.explanation.process }}</p>
          </div>
          <div class="ex-block tip" v-if="result.explanation?.pitfalls">
            <div class="ex-label"><Lightbulb :size="12" /> 难点与易错点</div>
            <p>{{ result.explanation.pitfalls }}</p>
          </div>

          <div class="rc-stats">
            <div><b class="latin">{{ result.item?.occurrenceCount ?? 0 }}</b><span>累计做错</span></div>
            <div><b class="latin">{{ result.item?.practiceCount ?? 0 }}</b><span>累计练习</span></div>
            <div><b class="latin">{{ result.item?.correctStreak ?? 0 }}</b><span>连续答对</span></div>
            <div><b class="latin">{{ formatTimer(result.elapsedSec) }}</b><span>本次用时</span></div>
          </div>
          <div v-if="item.note" class="wrong-note"><Lightbulb :size="13" /> {{ item.note }}</div>
        </aside>
      </div>
    </template>
  </div>
</template>

<style scoped>
.back-link { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; font-weight: 600; color: var(--ink-3); margin-bottom: 14px; padding: 5px 10px 5px 6px; border-radius: 9px; transition: all 0.2s; }
.back-link:hover { color: var(--ink); background: rgba(27, 41, 38, 0.06); }
.redo-skeleton { display: flex; flex-direction: column; gap: 18px; }
.redo-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 18px; flex-wrap: wrap; margin-bottom: 18px; }
.redo-head h1 { margin-top: 8px; font-family: var(--font-serif); font-size: clamp(24px, 3vw, 32px); font-weight: 800; color: var(--ink); line-height: 1.25; }
.redo-sub { display: flex; align-items: center; flex-wrap: wrap; gap: 5px; margin-top: 8px; font-size: 12px; color: var(--ink-3); }
.redo-sub svg { color: var(--primary); }
.redo-sub b { color: var(--ink); font-weight: 700; }
.dot-sep { margin: 0 3px; color: var(--line-strong); }
.redo-timer { flex: none; min-width: 150px; padding: 12px 16px; border-radius: 18px; background: var(--surface-2); border: 1px solid var(--line); text-align: center; box-shadow: var(--shadow-xs); }
.redo-timer.running { background: linear-gradient(135deg, #1b2f29, #14231f); color: #f6efe1; border-color: transparent; }
.rt-label { display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; color: var(--ink-3); letter-spacing: 0.04em; }
.redo-timer.running .rt-label { color: rgba(246, 239, 225, 0.65); }
.redo-timer.running .rt-label svg { color: #f0b07c; }
.rt-value { display: block; margin-top: 3px; font-family: var(--font-latin); font-size: 30px; font-weight: 800; line-height: 1.1; color: var(--ink); }
.redo-timer.running .rt-value { color: #fbf4e6; }
.redo-timer small { display: block; margin-top: 2px; font-size: 10px; color: var(--muted); }
.redo-timer.running small { color: rgba(246, 239, 225, 0.5); }

.redo-grid { display: grid; grid-template-columns: minmax(0, 1.35fr) minmax(0, 1fr); gap: 18px; align-items: start; }
.redo-card-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.redo-count { font-size: 11px; font-weight: 700; color: var(--primary-dark); background: var(--primary-soft); padding: 3px 9px; border-radius: 99px; }
.redo-actions { display: flex; align-items: center; justify-content: flex-end; gap: 10px; margin-top: 18px; padding-top: 16px; border-top: 1px dashed var(--line); flex-wrap: wrap; }

.result-card { position: sticky; top: calc(var(--topbar-h) + 16px); border-top: 4px solid var(--green); }
.result-card.bad { border-top-color: var(--danger); }
.rc-top { display: flex; align-items: center; gap: 12px; }
.rc-icon { width: 48px; height: 48px; border-radius: 15px; display: grid; place-items: center; background: var(--green-soft); color: var(--green); flex: none; }
.result-card.bad .rc-icon { background: var(--danger-soft); color: var(--danger); }
.rc-top h2 { font-family: var(--font-serif); font-size: 20px; font-weight: 800; color: var(--ink); }
.rc-top p { margin-top: 3px; font-size: 11.5px; line-height: 1.6; color: var(--ink-3); }
.ans-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; margin-top: 14px; }
.ans-box { padding: 10px 12px; border-radius: 12px; border: 1px solid var(--line); background: var(--surface-2); }
.ans-box span { display: block; font-size: 10px; font-weight: 700; letter-spacing: 0.06em; color: var(--ink-3); }
.ans-box b { display: block; margin-top: 3px; font-size: 14px; color: var(--ink); word-break: break-word; }
.ans-box.wrong { border-color: color-mix(in srgb, var(--danger) 30%, var(--line)); background: color-mix(in srgb, var(--danger-soft) 45%, var(--surface)); }
.ans-box.right { border-color: color-mix(in srgb, var(--green) 30%, var(--line)); background: color-mix(in srgb, var(--green-soft) 45%, var(--surface)); }
.ex-block { margin-top: 11px; padding: 11px 12px; border-radius: 12px; background: var(--surface-2); border: 1px solid var(--line); }
.ex-block.tip { background: color-mix(in srgb, var(--gold) 10%, var(--surface)); border-color: color-mix(in srgb, var(--gold) 30%, var(--line)); }
.ex-label { display: flex; align-items: center; gap: 5px; font-size: 10.5px; font-weight: 700; letter-spacing: 0.05em; color: var(--primary-dark); margin-bottom: 5px; }
.ex-label svg { color: var(--primary); }
.ex-block p { font-size: 12.5px; line-height: 1.8; color: var(--ink-2); }
.pre-line { white-space: pre-line; }
.rc-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 7px; margin-top: 13px; }
.rc-stats > div { padding: 8px 4px; border-radius: 10px; background: var(--surface-2); border: 1px solid var(--line); text-align: center; }
.rc-stats b { display: block; font-family: var(--font-display); font-size: 18px; font-weight: 600; color: var(--ink); line-height: 1.1; }
.rc-stats span { display: block; margin-top: 2px; font-size: 9.5px; color: var(--ink-3); }
.wrong-note { display: flex; align-items: flex-start; gap: 6px; margin-top: 11px; font-size: 11.5px; line-height: 1.65; color: var(--ink-3); }

@media (max-width: 980px) {
  .redo-grid { grid-template-columns: 1fr; }
  .result-card { position: static; }
}
@media (max-width: 640px) {
  .redo-timer { width: 100%; }
  .ans-grid { grid-template-columns: 1fr; }
  .rc-stats { grid-template-columns: repeat(2, 1fr); }
}
</style>
