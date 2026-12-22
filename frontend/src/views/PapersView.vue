<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Search, FileText, Clock3, Layers3, ArrowRight, ChevronRight, CheckCircle2, Sparkles, ListChecks,
  X, AlertCircle, Trophy, Timer, BookOpen, RotateCcw, Target,
} from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { SUBJECT_ORDER, subjectMeta, typeLabel } from '@/utils/subjects'
import { formatDate, formatDuration, formatMinutes } from '@/utils/format'
import SubjectBadge from '@/components/SubjectBadge.vue'
import EmptyState from '@/components/EmptyState.vue'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()

const loading = ref(true)
const error = ref('')
const data = ref({ items: [], total: 0, facets: { subjects: [], years: [] }, stats: {} })
const filters = reactive({ subject: '', year: '', keyword: '' })
let timer = null
let seq = 0

const subjects = computed(() => data.value.facets?.subjects || [])
const years = computed(() => data.value.facets?.years || [])
const yearRange = computed(() => {
  const ys = years.value.map((y) => Number(y.year)).filter(Boolean)
  if (!ys.length) return '2009 — 2026'
  return `${Math.min(...ys)} — ${Math.max(...ys)}`
})
const hasFilter = computed(() => Boolean(filters.subject || filters.year || filters.keyword.trim()))
const stats = computed(() => data.value.stats || {})
const doneCount = computed(() => (data.value.items || []).filter((p) => p.attemptsCount > 0).length)
const totalPapers = computed(() => stats.value.total ?? data.value.total ?? 0)
const totalQuestions = computed(() => stats.value.questions ?? (data.value.items || []).reduce((s, p) => s + (p.questionCount || 0), 0))

async function load() {
  loading.value = true
  error.value = ''
  const mySeq = ++seq
  try {
    const res = await api.get('/papers', {
      subject: filters.subject, year: filters.year, keyword: filters.keyword.trim(),
    })
    if (mySeq !== seq) return
    data.value = res
  } catch (e) {
    if (mySeq === seq) error.value = e.message || '真题列表加载失败'
  } finally {
    if (mySeq === seq) loading.value = false
  }
}

function setSubject(v) {
  filters.subject = filters.subject === v ? '' : v
  load()
}
function setYear(v) {
  filters.year = filters.year === v ? '' : v
  load()
}
function onKeywordInput() {
  clearTimeout(timer)
  timer = setTimeout(load, 300)
}
function clearFilters() {
  filters.subject = ''
  filters.year = ''
  filters.keyword = ''
  load()
}

function startPaper(paper) {
  router.push({ path: `/papers/${paper.id}/practice`, query: { mode: 'paper' } })
}
function startSingle(paper) {
  router.push({ path: `/papers/${paper.id}/practice`, query: { mode: 'single' } })
}

function bestRateText(paper) {
  if (paper.bestScore === undefined) return ''
  return `${paper.bestScore} / ${paper.totalScore}`
}

onMounted(() => {
  if (route.query.subject && SUBJECT_ORDER.includes(route.query.subject)) filters.subject = route.query.subject
  load()
})
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <div class="page papers-page">
    <div class="page-head">
      <div>
        <div class="kicker">PAST PAPERS · {{ yearRange }}</div>
        <h1>真题模考</h1>
        <p class="lead">收录 22408 组合 2009—2026 年全部可获取统考真题：政治、数学二、408 各 18 届，英语二自 2010 年开考起共 17 届；共 71 套全卷、2754 道真题。套卷模考严格计时，提交后生成 AI 成绩报告；逐题练习即时批改并给出完整解析。</p>
      </div>
      <div class="paper-stats">
        <div class="pstat"><b class="display">{{ totalPapers }}</b><span>套历年真题</span></div>
        <div class="pstat"><b class="display">{{ totalQuestions }}</b><span>道真题</span></div>
        <div class="pstat"><b class="display">{{ doneCount }}<small>/{{ totalPapers }}</small></b><span>已练套卷</span></div>
      </div>
    </div>

    <!-- Filters -->
    <section class="filter-card card">
      <div class="frow">
        <span class="flabel">科目</span>
        <div class="fchips">
          <button class="chip" :class="{ active: !filters.subject }" @click="setSubject('')">全部 <span class="count">{{ totalPapers }}</span></button>
          <button v-for="s in subjects" :key="s.id" class="chip" :class="{ active: filters.subject === s.id }" @click="setSubject(s.id)">
            {{ s.name }} <span class="count">{{ s.count }}</span>
          </button>
        </div>
      </div>
      <div class="frow">
        <span class="flabel">年份</span>
        <div class="fchips">
          <button class="chip" :class="{ active: !filters.year }" @click="setYear('')">全部</button>
          <button v-for="y in years" :key="y.year" class="chip" :class="{ active: String(filters.year) === String(y.year) }" @click="setYear(String(y.year))">
            {{ y.year }} <span class="count">{{ y.count }}</span>
          </button>
        </div>
      </div>
      <div class="frow search-row">
        <div class="input-icon f-search">
          <Search :size="16" />
          <input v-model="filters.keyword" class="input" placeholder="搜索科目、年份、考点（如 2025、英语、Cache）…" @input="onKeywordInput" />
        </div>
        <button v-if="hasFilter" class="btn btn-ghost btn-sm" @click="clearFilters"><X :size="14" /> 清空筛选</button>
        <span class="result-count">共 <b class="latin">{{ data.total }}</b> 套试卷</span>
      </div>
    </section>

    <!-- Info banner -->
    <div class="mode-banner">
      <div class="mb-item">
        <span class="mb-ico primary"><Timer :size="17" /></span>
        <div><b>套卷模考</b><p>180 分钟倒计时，中途可标记、跳题；提交后 AI 分析错因、知识漏洞与薄弱方向。</p></div>
      </div>
      <div class="mb-divider" />
      <div class="mb-item">
        <span class="mb-ico green"><ListChecks :size="17" /></span>
        <div><b>逐题练习</b><p>每道题独立计时，提交即纠正答案，给出解析、错因分析，并生成 AI 讲解视频。</p></div>
      </div>
      <div class="mb-divider" />
      <div class="mb-item">
        <span class="mb-ico gold"><BookOpen :size="17" /></span>
        <div><b>英语阅读专属</b><p>逐段 AI 翻译、点击单词即查释义并自动收入生词本，做完即可复盘。</p></div>
      </div>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="paper-grid">
      <div v-for="i in 4" :key="i" class="skeleton" style="height: 360px; border-radius: 22px" />
    </div>

    <div v-else-if="error" class="card">
      <EmptyState :icon="AlertCircle" title="真题列表暂时无法加载" :text="error">
        <button class="btn btn-primary" @click="load">重新加载</button>
      </EmptyState>
    </div>

    <div v-else-if="!data.items.length" class="card">
      <EmptyState :icon="Search" title="没有找到符合条件的试卷" text="试试切换科目或年份，或清空搜索关键词。">
        <button class="btn btn-soft" @click="clearFilters">清空筛选</button>
      </EmptyState>
    </div>

    <!-- Paper cards -->
    <div v-else class="paper-grid">
      <article v-for="p in data.items" :key="p.id" class="paper-card card card-hover" :style="{ '--c': subjectMeta(p.subject).color, '--c-soft': subjectMeta(p.subject).soft, '--c-deep': subjectMeta(p.subject).deep }">
        <div class="paper-spine" />
        <div class="paper-inner">
          <div class="paper-top">
            <div class="row gap-8 wrap">
              <SubjectBadge :subject="p.subject" variant="solid" size="sm" />
              <span class="tag">{{ p.difficulty }}</span>
              <span class="tag" :title="p.source">{{ (p.source || '').split('·')[0].trim() }}</span>
            </div>
            <div class="paper-year-wrap">
              <span class="paper-year display">{{ p.year }}</span>
            </div>
          </div>

          <h3 class="paper-title">{{ p.title }}</h3>
          <p class="paper-desc clamp-3">{{ p.description }}</p>

          <div class="paper-tags">
            <span v-for="t in (p.tags || []).slice(0, 5)" :key="t" class="tag">{{ t }}</span>
          </div>

          <div class="paper-sections">
            <div v-for="sec in p.sections" :key="sec.name" class="ps-item">
              <span class="ps-dot" />
              <span class="ps-name ellipsis">{{ sec.name }}</span>
              <span class="ps-count latin">{{ sec.count }} 题</span>
            </div>
          </div>

          <div class="paper-meta">
            <span><FileText :size="13" /> {{ p.questionCount }} 题</span>
            <span><Trophy :size="13" /> 满分 {{ p.totalScore }}</span>
            <span><Clock3 :size="13" /> {{ p.durationMin }} 分钟</span>
            <span v-if="p.passageCount"><BookOpen :size="13" /> 阅读 {{ p.passageCount }} 篇</span>
          </div>

          <div class="paper-foot">
            <div class="attempt-info">
              <template v-if="p.lastAttempt">
                <div class="ai-score">
                  <span class="ai-label">最佳</span>
                  <b class="display">{{ bestRateText(p) }}</b>
                  <span class="ai-rate latin">{{ Math.round((p.bestScoreRate || 0) * 100) }}%</span>
                </div>
                <div class="ai-last">
                  上次 {{ p.lastAttempt.score }}/{{ p.lastAttempt.totalScore }} · {{ formatMinutes(p.lastAttempt.elapsedSec / 60) }} · 已练 {{ p.attemptsCount }} 次
                  <router-link :to="`/attempts/${p.lastAttempt.id}`" class="ai-link">查看报告 <ChevronRight :size="13" /></router-link>
                </div>
              </template>
              <template v-else>
                <div class="ai-none"><span class="dot" /> 尚未练习，建议先做套卷摸底</div>
              </template>
            </div>
            <div class="paper-actions">
              <button class="btn btn-soft btn-sm" @click="startSingle(p)"><ListChecks :size="14" /> 逐题练习</button>
              <button class="btn btn-primary btn-sm" @click="startPaper(p)"><Timer :size="14" /> {{ p.attemptsCount ? '再测一次' : '开始套卷' }}</button>
            </div>
          </div>
        </div>

        <div v-if="p.attemptsCount" class="paper-stamp done">
          <span>已练</span>
          <b class="latin">{{ Math.round((p.bestScoreRate || 0) * 100) }}%</b>
        </div>
        <div v-else class="paper-stamp"><span>未做</span><b>NEW</b></div>
      </article>
    </div>

    <p class="paper-disclaimer"><AlertCircle :size="13" /> 题库已按年份逐卷核对：政治、数学二、408 覆盖 2009—2026 年全部 18 届，英语二覆盖 2010—2026 年全部 17 届；408 图示题按公开整理版本文字化还原，政治分析题与英语写作提供参考答案/范文，仅供学习参考；各卷来源标注于卡片与详情中，请以教育部考试院官方原卷为准。</p>
  </div>
</template>

<style scoped>
.paper-stats { display: flex; gap: 26px; }
.pstat { text-align: right; }
.pstat b { display: block; font-family: var(--font-display); font-size: 30px; font-weight: 600; line-height: 1; color: var(--ink); }
.pstat b small { font-size: 13px; opacity: 0.55; }
.pstat span { display: block; margin-top: 4px; font-size: 11.5px; color: var(--ink-3); }

.filter-card { padding: 16px 18px; display: flex; flex-direction: column; gap: 9px; margin-bottom: 16px; }
.frow { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.flabel { width: 34px; flex: none; font-size: 12px; font-weight: 600; color: var(--ink-3); }
.fchips { display: flex; flex-wrap: wrap; gap: 6px; }
.fchips .chip { height: 30px; padding: 0 12px; font-size: 12px; background: var(--surface-2); }
.fchips .chip.active { background: var(--ink); color: #fbf6ec; }
.search-row { margin-top: 2px; padding-top: 11px; border-top: 1px dashed var(--line); }
.f-search { flex: 1; min-width: 220px; max-width: 440px; }
.f-search .input { height: 38px; background: var(--surface-2); border-radius: 10px; }
.result-count { margin-left: auto; font-size: 12.5px; color: var(--ink-3); white-space: nowrap; }
.result-count b { color: var(--ink); font-weight: 800; margin: 0 2px; }

.mode-banner { display: flex; align-items: stretch; gap: 18px; padding: 15px 20px; margin-bottom: 18px; border-radius: 18px; background: var(--surface); border: 1px solid var(--line); box-shadow: var(--shadow-xs); }
.mb-item { flex: 1; display: flex; align-items: flex-start; gap: 10px; min-width: 0; }
.mb-ico { width: 36px; height: 36px; border-radius: 11px; display: grid; place-items: center; flex: none; }
.mb-ico.primary { background: var(--primary-soft); color: var(--primary-dark); }
.mb-ico.green { background: var(--green-soft); color: var(--green); }
.mb-ico.gold { background: var(--gold-soft); color: #8a611d; }
.mb-item b { display: block; font-size: 13px; font-weight: 700; color: var(--ink); }
.mb-item p { margin-top: 2px; font-size: 11.5px; line-height: 1.65; color: var(--ink-3); }
.mb-divider { width: 1px; background: var(--line); flex: none; }

.paper-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 18px; }
.paper-card { position: relative; overflow: hidden; padding-left: 6px; display: flex; flex-direction: column; }
.paper-spine { position: absolute; left: 0; top: 0; bottom: 0; width: 6px; background: var(--c); opacity: 0.9; }
.paper-inner { padding: 20px 22px 18px 20px; display: flex; flex-direction: column; flex: 1; min-width: 0; }
.paper-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.paper-year-wrap { flex: none; margin-top: -4px; }
.paper-year { font-family: var(--font-display); font-size: 34px; font-weight: 600; font-style: italic; line-height: 1; color: var(--c); letter-spacing: -0.03em; opacity: 0.9; }
.paper-title { margin-top: 12px; font-family: var(--font-serif); font-size: 20px; font-weight: 800; line-height: 1.35; color: var(--ink); letter-spacing: -0.01em; padding-right: 54px; }
.paper-desc { margin-top: 8px; font-size: 12.5px; line-height: 1.75; color: var(--ink-3); min-height: 44px; }
.paper-tags { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 10px; }
.paper-tags .tag { font-size: 10.5px; padding: 2px 7px; }
.paper-sections { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
.ps-item { display: inline-flex; align-items: center; gap: 5px; padding: 4px 9px; border-radius: 8px; background: var(--surface-2); border: 1px solid var(--line); font-size: 11px; color: var(--ink-2); max-width: 100%; }
.ps-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--c); flex: none; }
.ps-count { color: var(--ink-3); font-weight: 600; }
.paper-meta { display: flex; flex-wrap: wrap; gap: 7px 16px; margin-top: 13px; padding-top: 12px; border-top: 1px dashed var(--line); font-size: 12px; color: var(--ink-3); }
.paper-meta span { display: inline-flex; align-items: center; gap: 4px; white-space: nowrap; }
.paper-meta svg { color: var(--c); opacity: 0.85; }
.paper-foot { margin-top: auto; padding-top: 14px; display: flex; flex-direction: column; gap: 12px; }
.attempt-info { min-height: 42px; }
.ai-score { display: flex; align-items: baseline; gap: 6px; }
.ai-label { font-size: 10.5px; font-weight: 700; color: var(--green); background: var(--green-soft); padding: 2px 7px; border-radius: 6px; }
.ai-score b { font-family: var(--font-display); font-size: 21px; font-weight: 600; color: var(--ink); line-height: 1; }
.ai-rate { font-size: 11.5px; font-weight: 800; color: var(--green); }
.ai-last { margin-top: 4px; font-size: 11px; color: var(--ink-3); display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }
.ai-link { display: inline-flex; align-items: center; color: var(--primary-dark); font-weight: 700; margin-left: 2px; }
.ai-link:hover { text-decoration: underline; }
.ai-none { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ink-3); padding: 9px 0; }
.ai-none .dot { background: var(--muted); }
.paper-actions { display: flex; align-items: center; gap: 8px; justify-content: flex-end; }
.paper-stamp { position: absolute; right: 16px; top: 56px; width: 52px; height: 52px; border-radius: 50%; border: 1.5px dashed var(--line-strong); display: flex; flex-direction: column; align-items: center; justify-content: center; line-height: 1.1; transform: rotate(9deg); color: var(--muted); background: rgba(255, 253, 248, 0.55); pointer-events: none; }
.paper-stamp span { font-family: var(--font-serif); font-size: 12px; font-weight: 700; letter-spacing: 0.08em; }
.paper-stamp b { font-family: var(--font-latin); font-size: 9.5px; letter-spacing: 0.06em; margin-top: 2px; }
.paper-stamp.done { border-color: rgba(46, 107, 87, 0.55); color: var(--green); border-style: solid; background: rgba(220, 233, 225, 0.6); }
.paper-stamp.done b { font-size: 11px; font-weight: 800; }
.paper-disclaimer { display: flex; align-items: flex-start; gap: 6px; margin-top: 18px; font-size: 11.5px; line-height: 1.7; color: var(--ink-3); }
.paper-disclaimer svg { flex: none; margin-top: 3px; }

@media (max-width: 1100px) {
  .paper-grid { grid-template-columns: 1fr; }
  .paper-stats { display: none; }
}
@media (max-width: 800px) {
  .mode-banner { flex-direction: column; gap: 12px; }
  .mb-divider { width: 100%; height: 1px; }
}
@media (max-width: 560px) {
  .paper-title { padding-right: 0; }
  .paper-stamp { top: 14px; right: 12px; width: 46px; height: 46px; }
  .paper-year { font-size: 28px; }
  .paper-actions { justify-content: stretch; }
  .paper-actions .btn { flex: 1; }
}
</style>
