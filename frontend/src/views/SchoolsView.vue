<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Search, MapPin, Star, X, TrendingUp, Users, GraduationCap, LayoutGrid, List,
  AlertCircle, ArrowUpRight, BookOpen, Loader2, Sparkles, Check,
} from 'lucide-vue-next'
import api from '@/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { LEVEL_BADGE, tierClass } from '@/utils/subjects'
import Sparkline from '@/components/Sparkline.vue'
import LineChart from '@/components/LineChart.vue'
import EmptyState from '@/components/EmptyState.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const loading = ref(true)
const error = ref('')
const data = ref({ items: [], total: 0, facets: { regions: [], levels: [], tiers: [] }, stats: {}, targetIds: [] })
const filters = reactive({ keyword: '', region: '', level: '', tier: '', sort: 'default' })
function photoSrcset(photo) {
  if (!photo) return ''
  const small = photo.replace(/\.webp$/, '-480.webp')
  return `${small} 480w, ${photo} 800w`
}

const viewMode = ref('card')
const selected = ref(null)
const modalOpen = ref(false)
const modalLoading = ref(false)
const targetBusy = ref('')
let timer = null
let seq = 0

const regions = computed(() => data.value.facets?.regions || [])
const levels = computed(() => data.value.facets?.levels || [])
const tiers = computed(() => data.value.facets?.tiers || [])
const stats = computed(() => data.value.stats || {})
const meta = computed(() => stats.value.meta || {})
const scoreYears = computed(() => {
  const ys = meta.value?.years
  if (Array.isArray(ys) && ys.length) return [...ys].map(Number).filter(Boolean).sort((a, b) => a - b).slice(-3)
  const first = data.value.items?.[0]
  if (first?.scoreSeries?.length) return first.scoreSeries.map((x) => x.year).slice(-3)
  return [2024, 2025, 2026]
})
const latestYear = computed(() => meta.value?.latestYear || scoreYears.value[scoreYears.value.length - 1] || 2026)
function schoolYear(s) {
  return s.latestYear || latestYear.value
}
function schoolLatestScore(s) {
  return s.latestScore ?? s[`score${schoolYear(s)}`] ?? '—'
}
function scoreFor(s, year) {
  if (s[`score${year}`] != null) return s[`score${year}`]
  const row = (s.scoreSeries || []).find((x) => x.year === year)
  return row ? row.score : '—'
}
function scoreSeries(s) {
  if (Array.isArray(s.scoreSeries) && s.scoreSeries.length) return s.scoreSeries.slice(-3)
  return scoreYears.value.map((y) => ({ year: y, score: scoreFor(s, y) }))
}
function scoreRangeLabel(s) {
  const ys = scoreSeries(s)
  return ys.length ? `${ys[0].year} — ${ys[ys.length - 1].year}` : `${scoreYears.value[0]} — ${scoreYears.value[scoreYears.value.length - 1]}`
}
function latestSingleLines(s) {
  return s.singleLinesLatest || s[`singleLines${schoolYear(s)}`] || s.singleLines2026
}
const hasFilter = computed(() => Boolean(filters.keyword || filters.region || filters.level || filters.tier))
const targetCount = computed(() => (data.value.targetIds || []).length)
const targetSet = computed(() => new Set(data.value.targetIds || []))

async function load() {
  loading.value = true
  error.value = ''
  const mySeq = ++seq
  try {
    const res = await api.get('/schools', {
      keyword: filters.keyword.trim(), region: filters.region, level: filters.level, tier: filters.tier,
      sort: filters.sort,
    })
    if (mySeq !== seq) return
    data.value = res
    if (selected.value) {
      const updated = res.items.find((s) => s.id === selected.value.id)
      if (updated) selected.value = { ...selected.value, ...updated }
    }
  } catch (e) {
    if (mySeq === seq) error.value = e.message || '院校库加载失败'
  } finally {
    if (mySeq === seq) loading.value = false
  }
}

function onKeywordInput() {
  clearTimeout(timer)
  timer = setTimeout(load, 300)
}

function setFilter(key, value) {
  filters[key] = filters[key] === value ? '' : value
  load()
}

function clearFilters() {
  filters.keyword = ''
  filters.region = ''
  filters.level = ''
  filters.tier = ''
  filters.sort = 'default'
  load()
}

function historyValues(s) {
  const h = s.history || []
  if (h.length) return h.map((x) => x.score)
  return scoreSeries(s).map((x) => x.score)
}

function trendDelta(s) {
  if (s.prevScore != null && s.latestScore != null) return s.latestScore - s.prevScore
  const h = s.history || []
  if (h.length < 2) return 0
  return h[h.length - 1].score - h[h.length - 2].score
}

function singleLineText(s) {
  const sl = latestSingleLines(s)
  if (!sl) return '—'
  return `${sl.politics} / ${sl.english} / ${sl.math} / ${sl.major}`
}

function hidePhoto(e) {
  e.currentTarget.style.display = 'none'
  e.currentTarget.closest('.sc-photo, .sm-hero')?.classList.add('no-photo')
}

async function openSchool(id) {
  modalOpen.value = true
  modalLoading.value = true
  selected.value = null
  try {
    selected.value = await api.get(`/schools/${id}`)
    router.replace({ query: { ...route.query, id } })
  } catch (e) {
    ui.toast(e.message || '院校详情加载失败', 'error')
    modalOpen.value = false
  } finally {
    modalLoading.value = false
  }
}

function closeDrawer() {
  modalOpen.value = false
  selected.value = null
  const q = { ...route.query }
  delete q.id
  router.replace({ query: q })
}

async function toggleTarget(school, event) {
  event?.stopPropagation?.()
  if (targetBusy.value) return
  targetBusy.value = school.id
  try {
    const res = await api.post(`/schools/${school.id}/target`, { action: 'toggle' })
    data.value.targetIds = res.targetIds
    data.value.targetSchoolId = res.targetSchoolId
    data.value.items.forEach((s) => {
      s.isTarget = res.targetIds.includes(s.id)
      s.isPrimaryTarget = s.id === res.targetSchoolId
    })
    if (selected.value) {
      selected.value.isTarget = res.isTarget
      selected.value.isPrimaryTarget = selected.value.id === res.targetSchoolId
    }
    await auth.refresh()
    ui.toast(res.isTarget ? (res.targetSchoolId === school.id ? `已将 ${school.name} 设为目标院校` : `已加入意向院校：${school.name}`) : `已移出 ${school.name}`, res.isTarget ? 'success' : 'info')
  } catch (e) {
    ui.toast(e.message || '操作失败', 'error')
  } finally {
    targetBusy.value = ''
  }
}

function onKey(e) {
  if (e.key === 'Escape' && modalOpen.value) closeDrawer()
}

watch(modalOpen, (open) => {
  document.body.style.overflow = open ? 'hidden' : ''
})

watch(() => route.query.id, (id) => {
  if (id && (!selected.value || selected.value.id !== id)) openSchool(id)
})

onMounted(async () => {
  window.addEventListener('keydown', onKey)
  await load()
  if (route.query.id) openSchool(route.query.id)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  clearTimeout(timer)
  document.body.style.overflow = ''
})
</script>

<template>
  <div class="page schools-page">
    <div class="page-head">
      <div>
        <div class="kicker">22408 SCHOOL DATABASE · 择校</div>
        <h1>院校库</h1>
        <p class="lead">只收录 <b>22408</b>（101 政治 + 204 英语二 + 302 数学二 + 408）组合的院校，共 <b>{{ data.total || 82 }} 所</b>；点击任意院校，居中查看该校实景照片、学校特色与近三年复试线趋势。</p>
      </div>
      <div class="school-stats">
        <div class="sstat"><b class="display">{{ stats.total || data.total || '—' }}</b><span>所 22408 院校</span></div>
        <div class="sstat"><b class="display">{{ data.facets.levels?.find(l => l.value === '985')?.count ?? '—' }}</b><span>985 院校</span></div>
        <div class="sstat"><b class="display">{{ data.facets.levels?.find(l => l.value === '211')?.count ?? '—' }}</b><span>211 院校</span></div>
        <div class="sstat"><b class="display">{{ data.facets.levels?.find(l => l.value === '双非')?.count ?? '—' }}</b><span>双非院校</span></div>
      </div>
    </div>

    <!-- Filters -->
    <section class="filter-card card">
      <div class="filter-top">
        <div class="input-icon f-search">
          <Search :size="16" />
          <input v-model="filters.keyword" class="input" placeholder="搜索院校名称、城市、专业方向…" @input="onKeywordInput" />
        </div>
        <div class="filter-right">
          <select v-model="filters.sort" class="select sort-select" @change="load">
            <option value="default">默认排序：精选优先</option>
            <option value="score_desc">{{ latestYear }} 平均复试线从高到低</option>
            <option value="score_asc">{{ latestYear }} 平均复试线从低到高</option>
            <option value="name">按院校名称</option>
          </select>
          <div class="view-toggle">
            <button :class="{ active: viewMode === 'card' }" title="卡片视图" @click="viewMode = 'card'"><LayoutGrid :size="16" /></button>
            <button :class="{ active: viewMode === 'table' }" title="表格视图" @click="viewMode = 'table'"><List :size="17" /></button>
          </div>
        </div>
      </div>
      <div class="filter-rows">
        <div class="frow">
          <span class="flabel">地区</span>
          <div class="fchips">
            <button class="chip" :class="{ active: !filters.region }" @click="filters.region = ''; load()">全部</button>
            <button v-for="r in regions" :key="r.value" class="chip" :class="{ active: filters.region === r.value }" @click="setFilter('region', r.value)">
              {{ r.value }} <span class="count">{{ r.count }}</span>
            </button>
          </div>
        </div>
        <div class="frow">
          <span class="flabel">层次</span>
          <div class="fchips">
            <button class="chip" :class="{ active: !filters.level }" @click="filters.level = ''; load()">全部</button>
            <button v-for="l in levels" :key="l.value" class="chip" :class="{ active: filters.level === l.value }" @click="setFilter('level', l.value)">
              {{ l.value }} <span class="count">{{ l.count }}</span>
            </button>
          </div>
        </div>
        <div class="frow">
          <span class="flabel">定位</span>
          <div class="fchips">
            <button class="chip" :class="{ active: !filters.tier }" @click="filters.tier = ''; load()">全部</button>
            <button v-for="t in tiers" :key="t.value" class="chip" :class="{ active: filters.tier === t.value }" @click="setFilter('tier', t.value)">
              {{ t.value }} <span class="count">{{ t.count }}</span>
            </button>
          </div>
        </div>
      </div>
    </section>

    <div class="result-bar">
      <div class="row gap-8 wrap">
        <span class="result-count">共找到 <b class="latin">{{ data.total }}</b> 所 22408 院校</span>
        <span v-if="targetCount" class="tag solid-primary"><Star :size="11" fill="currentColor" /> 已关注 {{ targetCount }} 所</span>
        <span v-if="hasFilter" class="result-filter">已应用筛选</span>
        <button v-if="hasFilter" class="btn btn-ghost btn-sm" @click="clearFilters"><X :size="13" /> 清空筛选</button>
      </div>
      <div class="result-note">划线口径：{{ latestYear }} 年 22408 平均复试线 · {{ latestYear }} 国家线 A 区 {{ meta.nationalLine?.A?.total || meta.nationalLine2026?.A?.total || 264 }} 分 · B 区 {{ meta.nationalLine?.B?.total || meta.nationalLine2026?.B?.total || 254 }} 分</div>
    </div>

    <!-- Loading -->
    <div v-if="loading" class="school-grid">
      <div v-for="i in 6" :key="i" class="skeleton" style="height: 350px; border-radius: 22px" />
    </div>

    <div v-else-if="error" class="card">
      <EmptyState :icon="AlertCircle" title="院校库暂时无法加载" :text="error">
        <button class="btn btn-primary" @click="load">重新加载</button>
      </EmptyState>
    </div>

    <div v-else-if="!data.items.length" class="card">
      <EmptyState :icon="Search" title="没有找到符合条件的院校" text="试试放宽筛选条件，或搜索其他城市与院校名称。">
        <button class="btn btn-soft" @click="clearFilters">清空筛选</button>
      </EmptyState>
    </div>

    <!-- Card view -->
    <div v-else-if="viewMode === 'card'" class="school-grid">
      <article v-for="(s, index) in data.items" :key="s.id" class="school-card card card-hover" @click="openSchool(s.id)">
        <div class="sc-photo">
          <img v-if="s.photo" :src="s.photo" :srcset="photoSrcset(s.photo)" sizes="(max-width: 640px) 92vw, (max-width: 1100px) 46vw, 320px" width="800" height="503" :loading="index < 4 ? 'eager' : 'lazy'" :fetchpriority="index < 2 ? 'high' : 'auto'" decoding="async" :alt="`${s.name}校园实景`" @error="hidePhoto" />
          <div class="sc-photo-mask" />
          <div class="sc-photo-top">
            <div class="row gap-6 wrap">
              <span class="badge on-photo" :class="LEVEL_BADGE[s.level]?.cls || 'badge-neutral'">{{ s.level }}</span>
              <span class="badge on-photo" :class="tierClass(s.tier)">{{ s.tier }}</span>
              <span class="badge on-photo">{{ s.exam || '22408' }}</span>
              <span class="badge on-photo">{{ s.csRating }}</span>
            </div>
            <button class="star-btn on-photo" :class="{ active: targetSet.has(s.id) }" :title="targetSet.has(s.id) ? '移出目标院校' : '加入目标院校'" @click="toggleTarget(s, $event)">
              <Loader2 v-if="targetBusy === s.id" :size="16" class="spin" />
              <Star v-else :size="17" :fill="targetSet.has(s.id) ? 'currentColor' : 'none'" />
            </button>
          </div>
          <div class="sc-photo-cap"><MapPin :size="12" /> {{ s.province }} · {{ s.city }} <span class="sc-cap-org ellipsis">{{ s.college }}</span></div>
        </div>

        <div class="sc-body">
          <div class="sc-name-row">
            <h3 class="sc-name">{{ s.name }}</h3>
            <span v-if="s.id === data.targetSchoolId" class="primary-target">目标</span>
          </div>
          <div class="sc-program ellipsis">{{ s.program }}</div>
          <p v-if="s.features?.length" class="sc-feature"><Sparkles :size="12" /> {{ s.features[0] }}</p>

          <div class="sc-score-row">
            <div class="sc-score">
              <span class="sc-score-num display">{{ schoolLatestScore(s) }}</span>
              <div class="sc-score-label">
                <span>{{ schoolYear(s) }} 平均复试线</span>
                <small :class="trendDelta(s) > 0 ? 'up' : trendDelta(s) < 0 ? 'down' : ''">
                  <TrendingUp :size="11" /> 较 {{ schoolYear(s) - 1 }} {{ trendDelta(s) > 0 ? '+' : '' }}{{ trendDelta(s) }} 分 · 均值 {{ s.avgScore3y || '—' }}
                </small>
              </div>
            </div>
            <div class="sc-spark">
              <Sparkline :values="historyValues(s)" :color="tierClass(s.tier).includes('primary') ? '#C9502C' : '#2E6B57'" />
              <span class="latin">{{ scoreRangeLabel(s) }}</span>
            </div>
          </div>

          <div class="sc-years">
            <div v-for="h in scoreSeries(s)" :key="h.year">
              <span>{{ h.year }}</span>
              <b class="latin">{{ h.score }}</b>
            </div>
            <div class="avg">
              <span>三年均值</span>
              <b class="latin">{{ s.avgScore3y }}</b>
            </div>
          </div>

          <div class="sc-foot">
            <span><Users :size="13" /> 招生 {{ s.enrollment }} 人</span>
            <span><GraduationCap :size="13" /> 复录比 {{ s.reExamRatio }}</span>
            <span class="sc-more">查看实景照片 <ArrowUpRight :size="13" /></span>
          </div>
        </div>
      </article>
    </div>

    <!-- Table view -->
    <div v-else class="card table-wrap">
      <table class="school-table">
        <thead>
          <tr>
            <th>院校</th><th>地区</th><th>层次</th><th>定位</th><th v-for="y in scoreYears" :key="y">{{ y }} 平均线</th><th>三年均值</th><th>{{ latestYear }} 单科线</th><th>招生</th><th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in data.items" :key="s.id" @click="openSchool(s.id)">
            <td>
              <div class="t-name">{{ s.name }} <span v-if="s.id === data.targetSchoolId" class="primary-target">目标</span></div>
              <div class="t-sub ellipsis">{{ s.program }}</div>
            </td>
            <td class="nowrap">{{ s.province }} · {{ s.city }}</td>
            <td><span class="badge" :class="LEVEL_BADGE[s.level]?.cls">{{ s.level }}</span></td>
            <td><span class="badge" :class="tierClass(s.tier)">{{ s.tier }}</span></td>
            <td v-for="y in scoreYears" :key="y" class="latin nowrap">
              <b v-if="y === schoolYear(s)" class="t-score display">{{ scoreFor(s, y) }}</b>
              <template v-else>{{ scoreFor(s, y) }}</template>
            </td>
            <td><span class="tag solid-primary">{{ s.avgScore3y }} 分</span></td>
            <td class="latin nowrap">{{ singleLineText(s) }}</td>
            <td class="latin nowrap">{{ s.enrollment }} 人</td>
            <td>
              <button class="star-btn small" :class="{ active: targetSet.has(s.id) }" @click="toggleTarget(s, $event)">
                <Star :size="16" :fill="targetSet.has(s.id) ? 'currentColor' : 'none'" />
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <p class="data-disclaimer"><AlertCircle :size="13" /> {{ meta.note || '院校名单与分数线为公开信息整理，仅用于择校参考，请以各院校研究生院官网公布为准。' }}</p>

    <!-- Centered school modal -->
    <teleport to="body">
      <transition name="modal">
        <div v-if="modalOpen" class="school-modal-backdrop" @click.self="closeDrawer">
          <div class="school-modal" role="dialog" aria-modal="true" aria-label="院校详情">
            <button class="sm-close" aria-label="关闭" @click="closeDrawer"><X :size="18" /></button>
            <div v-if="modalLoading || !selected" class="sm-loading">
              <div class="skeleton" style="height: 230px; width: 100%" />
              <div class="sm-loading-body">
                <div class="skeleton" style="height: 120px; border-radius: 18px" />
                <div class="skeleton" style="height: 180px; border-radius: 18px" />
              </div>
            </div>
            <template v-else>
              <div class="sm-hero">
                <img v-if="selected.photo" :src="selected.photo" :srcset="photoSrcset(selected.photo)" sizes="(max-width: 900px) 92vw, 760px" width="800" height="503" decoding="async" :alt="`${selected.name}校园实景`" @error="hidePhoto" />
                <div class="sm-hero-mask" />
                <div class="sm-hero-top">
                  <span class="badge on-photo" :class="LEVEL_BADGE[selected.level]?.cls">{{ selected.level }}</span>
                  <span class="badge on-photo" :class="tierClass(selected.tier)">{{ selected.tier }}</span>
                  <span class="badge on-photo">22408</span>
                  <span class="badge on-photo">{{ selected.csRating }}</span>
                  <span v-if="selected.id === data.targetSchoolId" class="badge on-photo gold">目标院校</span>
                </div>
                <div class="sm-hero-info">
                  <div class="sm-hero-kicker">{{ selected.province }} · {{ selected.city }} · {{ selected.college }}</div>
                  <h2>{{ selected.name }}</h2>
                  <div class="sm-hero-sub">{{ selected.program }} · {{ schoolYear(selected) }} 招生约 {{ selected.enrollment }} 人</div>
                </div>
                <div v-if="selected.photoSource" class="sm-photo-credit">校园实景 · {{ selected.photoSource }}</div>
              </div>

              <div class="sm-body">
                <div class="sm-grid">
                  <div class="d-score-card sm-span">
                    <div class="d-score-main">
                      <span class="d-score-kicker">{{ schoolYear(selected) }} 年 22408 平均复试线</span>
                      <div class="d-score-num"><span class="display">{{ schoolLatestScore(selected) }}</span><small>分</small></div>
                      <span class="d-score-prog">近三年（{{ scoreRangeLabel(selected) }}）均值 {{ selected.avgScore3y }} 分 · 建议目标分 {{ selected.avgScore3y + 12 }}+ 分</span>
                    </div>
                    <div class="d-score-side">
                      <div class="d-suggest">
                        <span>建议目标分</span>
                        <b class="display">{{ selected.avgScore3y + 12 }}<small>+</small></b>
                        <em>在三年平均线上 +12 分更稳妥</em>
                      </div>
                      <div class="d-trend-chip" :class="selected.trend?.delta > 0 ? 'up' : selected.trend?.delta < 0 ? 'down' : ''">
                        <TrendingUp :size="13" /> 三年趋势 {{ selected.trend?.delta > 0 ? '+' : '' }}{{ selected.trend?.delta ?? 0 }} 分
                      </div>
                    </div>
                  </div>

                  <section class="sm-block">
                    <div class="row-between">
                      <h3 class="d-title">近三年 22408 平均复试线</h3>
                      <span class="small muted">{{ scoreRangeLabel(selected) }}</span>
                    </div>
                    <div class="d-chart">
                      <LineChart :data="(selected.history || []).map(h => ({ label: String(h.year), value: h.score }))" :color="selected.tier === '冲刺' ? '#C9502C' : '#2E6B57'" :height="190" />
                    </div>
                    <div class="d-history-table">
                      <div class="dht-row dht-head"><span>年份</span><span>平均线</span><span>政治</span><span>英语二</span><span>数学二</span><span>408</span></div>
                      <div v-for="h in [...(selected.history || [])].reverse()" :key="h.year" class="dht-row">
                        <span class="latin">{{ h.year }}</span><b class="latin">{{ h.score }}</b><span class="latin">{{ h.politics }}</span><span class="latin">{{ h.english }}</span><span class="latin">{{ h.math }}</span><span class="latin">{{ h.major }}</span>
                      </div>
                    </div>
                  </section>

                  <section class="sm-block">
                    <h3 class="d-title">单科线与招生信息</h3>
                    <div class="d-lines">
                      <div><span>政治</span><b class="latin">{{ latestSingleLines(selected)?.politics }}</b></div>
                      <div><span>英语二</span><b class="latin">{{ latestSingleLines(selected)?.english }}</b></div>
                      <div><span>数学二</span><b class="latin">{{ latestSingleLines(selected)?.math }}</b></div>
                      <div><span>408</span><b class="latin">{{ latestSingleLines(selected)?.major }}</b></div>
                    </div>
                    <div class="d-facts">
                      <div><span>初试科目</span><b>22408</b></div>
                      <div><span>复录比</span><b>{{ selected.reExamRatio }} : 1</b></div>
                      <div><span>学科评估</span><b>{{ selected.csRating }}</b></div>
                      <div><span>招生人数</span><b>约 {{ selected.enrollment }} 人</b></div>
                    </div>
                  </section>

                  <section v-if="selected.features?.length" class="sm-block sm-span">
                    <h3 class="d-title"><Sparkles :size="14" /> 学校特色</h3>
                    <div class="sm-features">
                      <div v-for="(f, i) in selected.features" :key="i" class="sm-feature">
                        <span class="sm-feat-idx display">{{ String(i + 1).padStart(2, '0') }}</span>
                        <span>{{ f }}</span>
                      </div>
                    </div>
                  </section>

                  <section class="sm-block sm-span">
                    <h3 class="d-title">院校简介</h3>
                    <p class="d-intro">{{ selected.intro }}</p>
                    <div class="d-tags"><span v-for="t in selected.tags" :key="t" class="tag">{{ t }}</span></div>
                    <div class="d-note"><AlertCircle :size="14" /> {{ selected.dataNote }}</div>
                  </section>
                </div>
              </div>

              <footer class="sm-foot">
                <button class="btn btn-soft" @click="router.push({ path: '/papers', query: { subject: '408' } }); closeDrawer()"><BookOpen :size="16" /> 408 真题</button>
                <button class="btn btn-primary grow" :disabled="targetBusy === selected.id" @click="toggleTarget(selected, $event)">
                  <Loader2 v-if="targetBusy === selected.id" :size="16" class="spin" />
                  <Star v-else :size="16" :fill="selected.isTarget ? 'currentColor' : 'none'" />
                  {{ selected.isTarget ? (selected.isPrimaryTarget ? '已设为目标院校（点击移出）' : '已关注（点击移出）') : '设为目标院校' }}
                </button>
              </footer>
            </template>
          </div>
        </div>
      </transition>
    </teleport>
  </div>
</template>

<style scoped>
.school-stats { display: flex; gap: 26px; }
.sstat { text-align: right; }
.sstat b { display: block; font-family: var(--font-display); font-size: 30px; font-weight: 600; line-height: 1; color: var(--ink); }
.sstat span { display: block; margin-top: 4px; font-size: 11.5px; color: var(--ink-3); }

.filter-card { padding: 16px 18px; margin-bottom: 14px; display: flex; flex-direction: column; gap: 12px; }
.filter-top { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.f-search { flex: 1; min-width: 240px; }
.f-search .input { height: 40px; background: var(--surface-2); }
.filter-right { display: flex; align-items: center; gap: 10px; margin-left: auto; }
.sort-select { height: 40px; width: auto; min-width: 190px; background-color: var(--surface-2); font-size: 12.5px; }
.view-toggle { display: inline-flex; padding: 3px; border-radius: 11px; background: var(--surface-3); gap: 2px; }
.view-toggle button { width: 34px; height: 34px; border-radius: 9px; display: grid; place-items: center; color: var(--ink-3); }
.view-toggle button.active { background: var(--surface); color: var(--ink); box-shadow: var(--shadow-xs); }
.filter-rows { display: flex; flex-direction: column; gap: 8px; }
.frow { display: flex; align-items: flex-start; gap: 10px; }
.flabel { font-size: 12px; font-weight: 600; color: var(--ink-3); width: 34px; flex: none; padding-top: 7px; }
.fchips { display: flex; flex-wrap: wrap; gap: 6px; }
.fchips .chip { height: 30px; padding: 0 11px; font-size: 12px; background: var(--surface-2); }
.fchips .chip.active { background: var(--ink); color: #fbf6ec; }

.result-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: 14px 2px 12px; flex-wrap: wrap; }
.result-count { font-size: 13px; color: var(--ink-2); }
.result-count b { color: var(--ink); font-weight: 800; margin: 0 2px; }
.result-filter { font-size: 11.5px; color: var(--muted); }
.result-note { font-size: 11.5px; color: var(--ink-3); }

.school-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; }
.school-card { padding: 0; cursor: pointer; display: flex; flex-direction: column; min-width: 0; overflow: hidden; border-radius: 22px; }
.sc-photo { position: relative; height: 152px; overflow: hidden; background: linear-gradient(135deg, #1d3a33, #c9502c); flex: none; }
.sc-photo::after { content: ""; position: absolute; inset: 0; background: radial-gradient(circle at 25% 20%, rgba(201,80,44,.35), transparent 60%), linear-gradient(135deg, #1d3a33, #2e6b57); z-index: -1; }
.sc-photo img { width: 100%; height: 100%; object-fit: cover; display: block; transition: transform 0.6s var(--ease); }
.school-card:hover .sc-photo img { transform: scale(1.06); }
.sc-photo-mask { position: absolute; inset: 0; background: linear-gradient(180deg, rgba(13, 25, 22, 0.42) 0%, transparent 38%, rgba(13, 25, 22, 0.72) 100%); }
.sc-photo-top { position: absolute; left: 12px; right: 12px; top: 12px; display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; z-index: 2; }
.on-photo { background: rgba(15, 28, 24, 0.5) !important; color: #fbf4e6 !important; border: 1px solid rgba(251, 244, 230, 0.2); backdrop-filter: blur(8px); }
.star-btn { width: 34px; height: 34px; border-radius: 11px; display: grid; place-items: center; color: var(--muted); background: var(--surface-2); border: 1px solid var(--line); transition: all 0.2s; flex: none; }
.star-btn.on-photo { background: rgba(15, 28, 24, 0.5); border-color: rgba(251, 244, 230, 0.2); color: #fbf4e6; }
.star-btn:hover { color: var(--gold); border-color: var(--gold); background: var(--gold-soft); }
.star-btn.active { color: var(--gold); background: rgba(184, 131, 44, 0.26); border-color: rgba(240, 190, 120, 0.55); }
.star-btn.small { width: 30px; height: 30px; border-radius: 9px; }
.sc-photo-cap { position: absolute; left: 14px; right: 14px; bottom: 10px; display: flex; align-items: center; gap: 5px; color: #f7f1e4; font-size: 11.5px; font-weight: 600; z-index: 2; text-shadow: 0 1px 8px rgba(0, 0, 0, 0.45); }
.sc-photo-cap svg { color: #f0b07c; flex: none; }
.sc-cap-org { opacity: 0.78; font-weight: 500; margin-left: 4px; }
.sc-body { padding: 15px 18px 14px; display: flex; flex-direction: column; flex: 1; min-width: 0; }
.sc-name-row { display: flex; align-items: center; gap: 8px; }
.sc-name { font-family: var(--font-serif); font-size: 20px; font-weight: 800; color: var(--ink); line-height: 1.3; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.primary-target { font-size: 10px; font-weight: 700; color: var(--primary-dark); background: var(--primary-soft); padding: 2px 7px; border-radius: 6px; flex: none; }
.sc-program { margin-top: 4px; font-size: 12px; color: var(--ink-2); }
.sc-feature { display: flex; align-items: center; gap: 5px; margin-top: 8px; padding: 6px 9px; border-radius: 9px; background: var(--surface-2); border: 1px solid var(--line); font-size: 11.5px; color: var(--ink-3); overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.sc-feature svg { color: var(--primary); flex: none; }
.sc-score-row { display: flex; align-items: flex-end; justify-content: space-between; gap: 10px; margin-top: 13px; padding-top: 12px; border-top: 1px dashed var(--line); }
.sc-score { display: flex; align-items: flex-end; gap: 9px; }
.sc-score-num { font-family: var(--font-display); font-size: 36px; font-weight: 600; line-height: 0.95; color: var(--ink); letter-spacing: -0.02em; }
.sc-score-label span { display: block; font-size: 11px; color: var(--ink-3); }
.sc-score-label small { display: inline-flex; align-items: center; gap: 3px; margin-top: 3px; font-size: 10.5px; font-weight: 600; color: var(--ink-3); white-space: nowrap; }
.sc-score-label small.up { color: var(--primary-dark); }
.sc-score-label small.down { color: var(--green); }
.sc-spark { display: flex; flex-direction: column; align-items: flex-end; gap: 2px; flex: none; }
.sc-spark span { font-size: 9.5px; color: var(--muted); letter-spacing: 0.03em; }
.sc-years { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; margin-top: 10px; }
.sc-years > div { display: flex; flex-direction: column; align-items: center; gap: 1px; padding: 5px 4px; border-radius: 9px; background: var(--surface-2); border: 1px solid var(--line); }
.sc-years span { font-size: 9.5px; color: var(--ink-3); white-space: nowrap; }
.sc-years b { font-size: 13px; font-weight: 800; color: var(--ink); line-height: 1.2; }
.sc-years .avg { background: var(--primary-soft); border-color: transparent; }
.sc-years .avg b { color: var(--primary-dark); }
.sc-foot { display: flex; align-items: center; gap: 12px; margin-top: 12px; padding-top: 11px; border-top: 1px solid var(--line); font-size: 11.5px; color: var(--ink-3); }
.sc-foot span { display: inline-flex; align-items: center; gap: 4px; white-space: nowrap; }
.sc-foot svg { color: var(--muted); }
.sc-more { margin-left: auto; color: var(--primary-dark); font-weight: 600; }
.row.gap-6 { gap: 6px; }

.table-wrap { overflow-x: auto; padding: 4px 6px; }
.school-table { width: 100%; border-collapse: collapse; min-width: 960px; }
.school-table th { text-align: left; font-size: 11.5px; font-weight: 700; letter-spacing: 0.04em; color: var(--ink-3); padding: 13px 12px; border-bottom: 1px solid var(--line); white-space: nowrap; }
.school-table td { padding: 12px; border-bottom: 1px solid var(--line); font-size: 12.5px; color: var(--ink-2); vertical-align: middle; }
.school-table tbody tr { cursor: pointer; transition: background 0.15s; }
.school-table tbody tr:hover { background: var(--surface-2); }
.school-table tbody tr:last-child td { border-bottom: none; }
.t-name { font-family: var(--font-serif); font-size: 14px; font-weight: 700; color: var(--ink); white-space: nowrap; }
.t-sub { font-size: 11px; color: var(--ink-3); max-width: 220px; margin-top: 1px; }
.t-score { font-family: var(--font-display); font-size: 22px; font-weight: 600; color: var(--ink); }

.data-disclaimer { display: flex; align-items: flex-start; gap: 6px; margin-top: 18px; font-size: 11.5px; line-height: 1.7; color: var(--ink-3); }
.data-disclaimer svg { flex: none; margin-top: 3px; }

/* ============ Centered school modal ============ */
.school-modal-backdrop { position: fixed; inset: 0; z-index: 8000; background: rgba(12, 22, 19, 0.58); backdrop-filter: blur(6px); display: grid; place-items: center; padding: 24px; overflow-y: auto; }
.school-modal { position: relative; width: min(920px, 100%); max-height: calc(100vh - 48px); background: var(--surface); border-radius: 28px; overflow: hidden; display: flex; flex-direction: column; box-shadow: 0 40px 100px -30px rgba(5, 12, 10, 0.75), 0 0 0 1px rgba(255, 255, 255, 0.35); }
.sm-close { position: absolute; right: 14px; top: 14px; z-index: 5; width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center; color: #fbf4e6; background: rgba(15, 28, 24, 0.48); border: 1px solid rgba(251, 244, 230, 0.22); backdrop-filter: blur(8px); transition: all 0.2s; }
.sm-close:hover { background: var(--primary); border-color: var(--primary); }
.sm-loading { display: flex; flex-direction: column; }
.sm-loading-body { padding: 20px 24px 24px; display: flex; flex-direction: column; gap: 14px; }
.sm-hero { position: relative; height: 250px; flex: none; overflow: hidden; background: linear-gradient(135deg, #1d3a33, #2e6b57 55%, #c9502c); }
.sm-hero img { width: 100%; height: 100%; object-fit: cover; display: block; }
.sm-hero-mask { position: absolute; inset: 0; background: linear-gradient(180deg, rgba(12, 22, 19, 0.38) 0%, rgba(12, 22, 19, 0.05) 35%, rgba(12, 22, 19, 0.86) 100%); }
.sm-hero-top { position: absolute; top: 16px; left: 20px; display: flex; flex-wrap: wrap; gap: 6px; z-index: 2; }
.sm-hero-top .badge { padding: 3px 9px; font-size: 11px; }
.on-photo.gold { background: rgba(184, 131, 44, 0.85) !important; color: #fff9ec !important; }
.sm-hero-info { position: absolute; left: 24px; right: 24px; bottom: 18px; z-index: 2; color: #f8f2e5; }
.sm-hero-kicker { font-size: 11.5px; letter-spacing: 0.06em; color: rgba(248, 242, 229, 0.78); }
.sm-hero-info h2 { margin-top: 4px; font-family: var(--font-serif); font-size: clamp(24px, 3.2vw, 34px); font-weight: 800; line-height: 1.2; letter-spacing: -0.01em; }
.sm-hero-sub { margin-top: 4px; font-size: 12.5px; color: rgba(248, 242, 229, 0.82); }
.sm-photo-credit { position: absolute; right: 16px; bottom: 10px; z-index: 2; font-size: 9.5px; color: rgba(248, 242, 229, 0.48); max-width: 46%; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.sm-body { flex: 1; overflow-y: auto; padding: 20px 24px 8px; }
.sm-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; align-items: start; }
.sm-span { grid-column: 1 / -1; }
.sm-block { padding: 16px; border-radius: 18px; background: var(--surface); border: 1px solid var(--line); box-shadow: var(--shadow-xs); min-width: 0; }
.d-title { display: flex; align-items: center; gap: 6px; font-family: var(--font-serif); font-size: 15.5px; font-weight: 700; color: var(--ink); margin-bottom: 10px; }
.d-title svg { color: var(--primary); }

.d-score-card { display: flex; align-items: stretch; justify-content: space-between; gap: 14px; padding: 18px 20px; border-radius: 20px; background: linear-gradient(135deg, #1b2f29, #14231f); color: #f5efe2; position: relative; overflow: hidden; }
.d-score-card::after { content: ""; position: absolute; width: 220px; height: 220px; right: -70px; top: -90px; border-radius: 50%; background: radial-gradient(circle, rgba(201, 80, 44, 0.4), transparent 68%); }
.d-score-main { position: relative; z-index: 1; min-width: 0; }
.d-score-kicker { font-size: 11px; letter-spacing: 0.08em; color: rgba(245, 239, 226, 0.62); }
.d-score-num { display: flex; align-items: baseline; gap: 4px; margin-top: 2px; }
.d-score-num span { font-family: var(--font-display); font-size: 52px; font-weight: 600; line-height: 1; color: #fbf5e8; letter-spacing: -0.03em; }
.d-score-num small { font-size: 14px; color: rgba(245, 239, 226, 0.6); }
.d-score-prog { display: block; margin-top: 6px; font-size: 12px; color: rgba(245, 239, 226, 0.74); line-height: 1.5; }
.d-score-side { position: relative; z-index: 1; display: flex; flex-direction: column; align-items: flex-end; justify-content: space-between; gap: 8px; flex: none; }
.d-suggest { text-align: right; background: rgba(245, 239, 226, 0.09); border: 1px solid rgba(245, 239, 226, 0.12); border-radius: 13px; padding: 9px 12px; }
.d-suggest span { display: block; font-size: 10.5px; color: rgba(245, 239, 226, 0.6); }
.d-suggest b { display: block; font-family: var(--font-display); font-size: 25px; font-weight: 600; color: #f0b07c; line-height: 1.1; }
.d-suggest b small { font-size: 13px; margin-left: 1px; }
.d-suggest em { display: block; font-style: normal; font-size: 9.5px; color: rgba(245, 239, 226, 0.5); margin-top: 2px; white-space: nowrap; }
.d-trend-chip { display: inline-flex; align-items: center; gap: 4px; font-size: 11.5px; font-weight: 600; color: #f0c58f; white-space: nowrap; }
.d-trend-chip.down { color: #9bd3b8; }
.d-chart { padding: 8px 10px 2px; border: 1px solid var(--line); border-radius: 15px; background: var(--surface-2); }
.d-history-table { margin-top: 10px; border: 1px solid var(--line); border-radius: 13px; overflow: hidden; }
.dht-row { display: grid; grid-template-columns: 0.8fr 0.8fr 0.85fr 0.85fr 0.85fr 0.8fr; padding: 7px 10px; font-size: 12px; color: var(--ink-2); text-align: center; align-items: center; }
.dht-row + .dht-row { border-top: 1px solid var(--line); }
.dht-row span:first-child { text-align: left; }
.dht-row.dht-head { background: var(--surface-2); font-size: 11px; font-weight: 600; color: var(--ink-3); }
.dht-row b { color: var(--ink); font-weight: 800; }
.d-lines { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
.d-lines > div { background: var(--surface-2); border: 1px solid var(--line); border-radius: 12px; padding: 10px 6px; text-align: center; }
.d-lines span { display: block; font-size: 10.5px; color: var(--ink-3); }
.d-lines b { display: block; margin-top: 3px; font-family: var(--font-display); font-size: 21px; font-weight: 600; color: var(--ink); line-height: 1.1; }
.d-facts { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 10px; }
.d-facts > div { display: flex; align-items: center; justify-content: space-between; gap: 8px; background: var(--surface-2); border: 1px solid var(--line); border-radius: 11px; padding: 9px 11px; font-size: 12px; }
.d-facts span { color: var(--ink-3); }
.d-facts b { color: var(--ink); font-weight: 600; }
.sm-features { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.sm-feature { display: flex; align-items: flex-start; gap: 8px; padding: 10px 11px; border-radius: 11px; background: var(--surface-2); border: 1px solid var(--line); font-size: 12px; line-height: 1.65; color: var(--ink-2); }
.sm-feat-idx { font-family: var(--font-display); font-size: 14px; font-weight: 600; color: var(--primary); flex: none; line-height: 1.4; }
.d-intro { font-size: 12.5px; line-height: 1.8; color: var(--ink-2); }
.d-tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
.d-note { display: flex; align-items: flex-start; gap: 6px; margin-top: 12px; padding: 10px 12px; border-radius: 11px; background: var(--gold-soft); color: #7a591d; font-size: 11.5px; line-height: 1.65; }
.d-note svg { flex: none; margin-top: 2px; }
.sm-foot { flex: none; display: flex; align-items: center; gap: 10px; padding: 14px 24px 18px; border-top: 1px solid var(--line); background: var(--surface-2); }
.grow { flex: 1; }

.modal-enter-active, .modal-leave-active { transition: opacity 0.26s ease; }
.modal-enter-active .school-modal, .modal-leave-active .school-modal { transition: transform 0.34s var(--ease), opacity 0.26s ease; }
.modal-enter-from, .modal-leave-to { opacity: 0; }
.modal-enter-from .school-modal, .modal-leave-to .school-modal { transform: translateY(18px) scale(0.97); opacity: 0; }

@media (max-width: 1180px) {
  .school-grid { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 900px) {
  .school-stats { display: none; }
  .sm-grid { grid-template-columns: 1fr; }
  .sm-span { grid-column: auto; }
  .sm-features { grid-template-columns: 1fr; }
}
@media (max-width: 680px) {
  .school-grid { grid-template-columns: 1fr; }
  .filter-right { width: 100%; margin-left: 0; }
  .sort-select { flex: 1; min-width: 0; }
  .school-modal-backdrop { padding: 12px; }
  .school-modal { max-height: calc(100vh - 24px); border-radius: 22px; }
  .sm-hero { height: 200px; }
  .sm-body { padding: 14px 14px 6px; }
  .sm-foot { padding: 12px 14px 14px; }
  .d-score-card { flex-direction: column; }
  .d-score-side { flex-direction: row; align-items: center; }
  .d-facts { grid-template-columns: 1fr; }
}
</style>
