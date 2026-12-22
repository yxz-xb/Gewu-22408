<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft, ArrowRight, ArrowUpRight, Check, Clock3, Layers3, Target, ListChecks, PlayCircle,
  BookOpen, GraduationCap, Sparkles, Loader2, AlertCircle, Circle, Flag, ChevronRight,
} from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { subjectMeta } from '@/utils/subjects'
import { formatHours } from '@/utils/format'
import ProgressRing from '@/components/ProgressRing.vue'
import SubjectBadge from '@/components/SubjectBadge.vue'
import EmptyState from '@/components/EmptyState.vue'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()

const TRACK_COLORS = { ds: '#C9502C', co: '#3D5A80', os: '#2E6B57', cn: '#8A5A9E', math: '#2E6B57', english: '#3D5A80', politics: '#B8523B' }

const loading = ref(true)
const error = ref('')
const track = ref(null)
const videoMap = ref({})
const doneIds = ref(new Set())
const busy = reactiveSet()
const activeStageId = ref('')
const toggling = ref('')
let observer = null

function reactiveSet() {
  const s = ref(new Set())
  return {
    get value() { return s.value },
    has(v) { return s.value.has(v) },
    add(v) { const n = new Set(s.value); n.add(v); s.value = n },
    remove(v) { const n = new Set(s.value); n.delete(v); s.value = n },
  }
}

const meta = computed(() => subjectMeta(track.value?.subject || '408'))
const color = computed(() => TRACK_COLORS[track.value?.id] || meta.value.color)
const allNodes = computed(() => (track.value?.stages || []).flatMap((st) => st.nodes || []))
const totalNodes = computed(() => allNodes.value.length)
const doneCount = computed(() => allNodes.value.filter((n) => doneIds.value.has(n.id)).length)
const percent = computed(() => (totalNodes.value ? Math.round((doneCount.value / totalNodes.value) * 100) : 0))
const nextNode = computed(() => allNodes.value.find((n) => !doneIds.value.has(n.id)) || null)

function stageDone(stage) {
  return (stage.nodes || []).filter((n) => doneIds.value.has(n.id)).length
}

function priorityClass(p) {
  return p === '必学' ? 'badge-primary' : p === '重点' ? 'badge-gold' : 'badge-neutral'
}

function videoTitle(id) {
  return videoMap.value[id]?.title || '配套精讲视频'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [t, vids] = await Promise.all([
      api.get(`/routes/${route.params.trackId}`),
      api.get('/videos').catch(() => ({ items: [] })),
    ])
    track.value = t
    doneIds.value = new Set(t.progress?.doneNodeIds || [])
    const map = {}
    ;(vids.items || []).forEach((v) => { map[v.id] = v })
    videoMap.value = map
    activeStageId.value = t.stages?.[0]?.id || ''
    document.title = `${t.name} · 格物 22408`
    await nextTick()
    setupObserver()
  } catch (e) {
    error.value = e.message || '路线加载失败'
  } finally {
    loading.value = false
  }
}

function setupObserver() {
  if (observer) observer.disconnect()
  if (!('IntersectionObserver' in window)) return
  observer = new IntersectionObserver((entries) => {
    const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)
    if (visible.length) {
      const id = visible[0].target.getAttribute('data-stage')
      if (id) activeStageId.value = id
    }
  }, { rootMargin: '-110px 0px -62% 0px', threshold: 0 })
  ;(track.value?.stages || []).forEach((st) => {
    const el = document.getElementById(`stage-${st.id}`)
    if (el) observer.observe(el)
  })
}

async function toggleNode(node) {
  if (toggling.value) return
  toggling.value = node.id
  const wasDone = doneIds.value.has(node.id)
  const next = new Set(doneIds.value)
  if (wasDone) next.delete(node.id)
  else next.add(node.id)
  doneIds.value = next
  try {
    const res = await api.post('/progress/routes/toggle', { nodeId: node.id, done: !wasDone })
    doneIds.value = new Set(res.doneNodeIds || [])
    if (track.value?.progress) {
      track.value.progress.doneNodeIds = res.doneNodeIds
      track.value.progress.doneCount = res.doneCount
      track.value.progress.percent = res.percent
    }
    if (!wasDone) {
      if (res.percent >= 100) ui.toast('恭喜！这条路线已全部点亮 🎉', 'success', 3600)
      else ui.toast(`已完成：${node.title}`, 'success', 1800)
    }
  } catch (e) {
    doneIds.value = new Set(wasDone ? [...doneIds.value, node.id] : [...doneIds.value].filter((x) => x !== node.id))
    ui.toast(e.message || '操作失败', 'error')
  } finally {
    toggling.value = ''
  }
}

function scrollToStage(id) {
  activeStageId.value = id
  document.getElementById(`stage-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function scrollToNext() {
  if (!nextNode.value) return
  const stage = (track.value?.stages || []).find((st) => (st.nodes || []).some((n) => n.id === nextNode.value.id))
  if (stage) activeStageId.value = stage.id
  const el = document.getElementById(`node-${nextNode.value.id}`) || (stage ? document.getElementById(`stage-${stage.id}`) : null)
  el?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}

onMounted(load)
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div class="page route-detail">
    <button class="back-link" @click="router.push('/routes')"><ArrowLeft :size="15" /> 返回全部路线</button>

    <div v-if="loading" class="rd-skeleton">
      <div class="skeleton" style="height: 230px; border-radius: 26px" />
      <div class="rd-grid">
        <div class="skeleton" style="height: 420px; border-radius: 22px" />
        <div class="skeleton" style="height: 620px; border-radius: 22px" />
      </div>
    </div>

    <div v-else-if="error" class="card card-pad">
      <EmptyState :icon="AlertCircle" title="路线暂时无法加载" :text="error">
        <button class="btn btn-primary" @click="load">重新加载</button>
      </EmptyState>
    </div>

    <template v-else-if="track">
      <!-- Hero -->
      <header class="rd-hero" :style="{ '--c': color, '--c-soft': meta.soft, '--c-deep': meta.deep }">
        <div class="rd-hero-bg" />
        <div class="rd-hero-main">
          <div class="row gap-8 wrap">
            <SubjectBadge :subject="track.subject" variant="solid" size="sm" />
            <span class="hero-short">{{ track.shortName }}</span>
            <span class="tag hero-tag">{{ track.difficulty }}</span>
            <span class="tag hero-tag">22408</span>
          </div>
          <h1>{{ track.name }}</h1>
          <p class="rd-desc">{{ track.description }}</p>
          <div class="rd-facts">
            <span><Clock3 :size="14" /> {{ track.totalHours }} 学时</span>
            <span><Layers3 :size="14" /> {{ track.stages.length }} 个阶段</span>
            <span><Flag :size="14" /> {{ totalNodes }} 个学习节点</span>
            <span><Check :size="14" /> 已完成 {{ doneCount }} 个</span>
          </div>
          <div class="rd-teachers">
            <div v-for="t in track.instructors || []" :key="t.name" class="rd-teacher">
              <span class="t-avatar">{{ t.name.slice(0, 1) }}</span>
              <div><b>{{ t.name }}</b><small>{{ t.field }}</small></div>
            </div>
          </div>
        </div>
        <div class="rd-hero-ring">
          <ProgressRing :value="percent" :size="128" :stroke="8" :color="color" track="rgba(27,41,38,.1)">
            <span class="rd-ring-num display">{{ percent }}<small>%</small></span>
            <span class="rd-ring-label">{{ doneCount }} / {{ totalNodes }} 节点</span>
          </ProgressRing>
          <button class="btn btn-primary btn-sm" @click="scrollToNext">
            {{ nextNode ? '继续下一个节点' : '全部完成，回看路线' }} <ArrowRight :size="14" />
          </button>
        </div>
      </header>

      <div class="rd-grid">
        <!-- Sidebar -->
        <aside class="rd-side">
          <section class="card card-pad side-block">
            <div class="side-label">STAGES</div>
            <h3 class="side-title">阶段导航</h3>
            <div class="stage-nav">
              <button
                v-for="(st, i) in track.stages" :key="st.id" class="stage-nav-item"
                :class="{ active: activeStageId === st.id, done: stageDone(st) === st.nodes.length }"
                @click="scrollToStage(st.id)"
              >
                <span class="sn-num display">{{ String(i + 1).padStart(2, '0') }}</span>
                <span class="sn-main">
                  <span class="sn-name">{{ st.name }}</span>
                  <span class="sn-period">{{ st.period }} · {{ stageDone(st) }}/{{ st.nodes.length }} 节点</span>
                </span>
                <Check v-if="st.nodes.length && stageDone(st) === st.nodes.length" :size="14" class="sn-check" />
              </button>
            </div>
          </section>

          <section class="card card-pad side-block">
            <div class="side-label">BOOKS</div>
            <h3 class="side-title">参考书目</h3>
            <ul class="book-list">
              <li v-for="b in track.books || []" :key="b"><BookOpen :size="14" /> <span>{{ b }}</span></li>
            </ul>
            <div class="side-divider" />
            <div class="side-label">TAGS</div>
            <div class="row gap-8 wrap mt-8">
              <span v-for="t in track.tags || []" :key="t" class="tag">{{ t }}</span>
            </div>
          </section>

          <section class="side-cta" :style="{ background: color }">
            <Sparkles :size="18" />
            <div>
              <b>学完一个节点，练一组题</b>
              <p>路线与真题已打通，去「真题模考」检验阶段成果。</p>
            </div>
            <button @click="router.push({ path: '/papers', query: { subject: track.subject } })">去刷题 <ArrowUpRight :size="15" /></button>
          </section>
        </aside>

        <!-- Stages -->
        <div class="rd-stages">
          <section
            v-for="(st, si) in track.stages" :id="`stage-${st.id}`" :key="st.id" :data-stage="st.id"
            class="stage-block card"
          >
            <header class="stage-head">
              <div class="stage-head-top">
                <div class="stage-title-wrap">
                  <span class="stage-big-num display" :style="{ color }">{{ String(si + 1).padStart(2, '0') }}</span>
                  <div>
                    <div class="row gap-8 wrap">
                      <h2>{{ st.name }}</h2>
                      <span class="tag">{{ st.period }}</span>
                      <span class="tag">{{ st.hours }} 学时</span>
                    </div>
                    <p class="stage-goal">{{ st.goal }}</p>
                  </div>
                </div>
                <div class="stage-progress">
                  <b class="latin">{{ stageDone(st) }}<small>/{{ st.nodes.length }}</small></b>
                  <span>节点完成</span>
                </div>
              </div>
              <div class="progress-track stage-bar"><span class="progress-fill" :style="{ width: (stageDone(st) / Math.max(1, st.nodes.length)) * 100 + '%', background: color }" /></div>
            </header>

            <div v-if="st.syllabus?.length" class="stage-syllabus">
              <div class="syllabus-head">
                <span class="syllabus-label"><BookOpen :size="14" /> 本阶段完整学习内容</span>
                <span class="syllabus-count">{{ st.syllabus.length }} 个模块 · {{ st.syllabus.reduce((s, m) => s + (m.points?.length || 0), 0) }} 个考点</span>
              </div>
              <p v-if="st.focus" class="syllabus-focus"><Target :size="13" /> <span>{{ st.focus }}</span></p>
              <div class="syllabus-grid">
                <article v-for="(m, mi) in st.syllabus" :key="mi" class="syllabus-module" :style="{ '--c': color }">
                  <h4><span class="sy-idx display">{{ String(mi + 1).padStart(2, '0') }}</span>{{ m.title }}</h4>
                  <ul>
                    <li v-for="(p, pi) in m.points" :key="pi"><Check :size="12" /><span>{{ p }}</span></li>
                  </ul>
                </article>
              </div>
            </div>

            <div class="node-list">
              <article
                v-for="node in st.nodes" :id="`node-${node.id}`" :key="node.id"
                class="node-card" :class="{ done: doneIds.has(node.id), busy: toggling === node.id }"
              >
                <button class="node-check" :aria-label="doneIds.has(node.id) ? '标记为未完成' : '标记为已完成'" @click="toggleNode(node)">
                  <Loader2 v-if="toggling === node.id" :size="13" class="spin" />
                  <Check v-else-if="doneIds.has(node.id)" :size="14" />
                </button>
                <div class="node-main">
                  <div class="node-head">
                    <h3 class="node-title">{{ node.title }}</h3>
                    <div class="row gap-8 wrap">
                      <span class="badge" :class="priorityClass(node.priority)">{{ node.priority }}</span>
                      <span class="node-hours"><Clock3 :size="13" /> {{ node.hours }} 学时</span>
                    </div>
                  </div>
                  <p class="node-desc">{{ node.description }}</p>
                  <ul v-if="node.topics?.length" class="node-topics">
                    <li v-for="t in node.topics" :key="t"><span class="nt-dot" :style="{ background: color }" />{{ t }}</li>
                  </ul>

                  <div class="node-info-grid">
                    <div class="node-info">
                      <span class="ni-label"><ListChecks :size="13" /> 练习建议</span>
                      <p>{{ node.practice }}</p>
                    </div>
                    <div class="node-info">
                      <span class="ni-label"><Target :size="13" /> 阶段产出</span>
                      <p>{{ node.output }}</p>
                    </div>
                  </div>

                  <div v-if="(node.videoIds || []).length" class="node-videos">
                    <span class="nv-label"><PlayCircle :size="14" /> 配套精讲</span>
                    <button v-for="vid in node.videoIds" :key="vid" class="video-chip" @click="router.push(`/videos/${vid}`)">
                      <span class="vc-dot" :style="{ background: color }" />
                      <span class="ellipsis">{{ videoTitle(vid) }}</span>
                      <ChevronRight :size="13" />
                    </button>
                  </div>
                  <div v-else class="node-videos no-video">
                    <span class="nv-label"><BookOpen :size="14" /> 学习方式</span>
                    <span class="nv-text">本节点以讲义精读与课后练习为主，暂无配套视频。</span>
                  </div>
                </div>
              </article>
            </div>
          </section>

          <div v-if="percent >= 100" class="finish-banner">
            <span class="fb-ico"><GraduationCap :size="24" /></span>
            <div><b>这条路线已全部点亮！</b><p>回到学习总览看看整体进度，或者去真题模考检验一下成果。</p></div>
            <button class="btn btn-primary btn-sm" @click="router.push('/papers')">去真题模考 <ArrowRight :size="14" /></button>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.back-link { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; font-weight: 600; color: var(--ink-3); margin-bottom: 14px; padding: 5px 10px 5px 6px; border-radius: 9px; transition: all 0.2s; }
.back-link:hover { color: var(--ink); background: rgba(27, 41, 38, 0.06); }
.rd-skeleton { display: flex; flex-direction: column; gap: 20px; }
.rd-grid { display: grid; grid-template-columns: 286px minmax(0, 1fr); gap: 22px; align-items: start; margin-top: 20px; }

.rd-hero { position: relative; overflow: hidden; display: flex; align-items: center; justify-content: space-between; gap: 26px; padding: 28px 30px; border-radius: var(--radius-lg); border: 1px solid var(--line); background: linear-gradient(135deg, var(--c-soft) 0%, var(--surface) 62%); box-shadow: var(--shadow-sm); }
.rd-hero-bg { position: absolute; right: -80px; top: -110px; width: 360px; height: 360px; border-radius: 50%; background: radial-gradient(circle, color-mix(in srgb, var(--c) 22%, transparent), transparent 68%); pointer-events: none; }
.rd-hero-main { position: relative; z-index: 1; flex: 1; min-width: 0; }
.hero-short { font-family: var(--font-serif); font-size: 14px; font-weight: 700; color: var(--c-deep); }
.hero-tag { background: rgba(255, 253, 248, 0.7); }
.rd-hero h1 { margin-top: 12px; font-family: var(--font-serif); font-size: clamp(24px, 3vw, 34px); font-weight: 800; letter-spacing: -0.02em; color: var(--ink); line-height: 1.25; }
.rd-desc { margin-top: 10px; max-width: 720px; font-size: 13.5px; line-height: 1.85; color: var(--ink-2); }
.rd-facts { display: flex; flex-wrap: wrap; gap: 8px 20px; margin-top: 16px; font-size: 12.5px; color: var(--ink-2); }
.rd-facts span { display: inline-flex; align-items: center; gap: 5px; }
.rd-facts svg { color: var(--c); }
.rd-teachers { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 16px; }
.rd-teacher { display: flex; align-items: center; gap: 8px; padding: 6px 12px 6px 7px; border-radius: 99px; background: rgba(255, 253, 248, 0.78); border: 1px solid var(--line); }
.t-avatar { width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center; background: var(--c); color: #fff8ef; font-family: var(--font-serif); font-weight: 700; font-size: 12px; }
.rd-teacher b { display: block; font-size: 12px; line-height: 1.3; color: var(--ink); }
.rd-teacher small { display: block; font-size: 10.5px; color: var(--ink-3); }
.rd-hero-ring { position: relative; z-index: 1; flex: none; display: flex; flex-direction: column; align-items: center; gap: 14px; }
.rd-ring-num { font-family: var(--font-display); font-size: 30px; font-weight: 600; color: var(--ink); line-height: 1; }
.rd-ring-num small { font-size: 14px; opacity: 0.6; }
.rd-ring-label { margin-top: 4px; font-size: 10.5px; color: var(--ink-3); }

.rd-side { position: sticky; top: calc(var(--topbar-h) + 16px); display: flex; flex-direction: column; gap: 16px; }
.side-block { padding: 20px; }
.side-label { font-family: var(--font-latin); font-size: 10px; font-weight: 700; letter-spacing: 0.16em; color: var(--primary); }
.side-title { margin-top: 3px; font-family: var(--font-serif); font-size: 17px; font-weight: 700; color: var(--ink); }
.stage-nav { margin-top: 12px; display: flex; flex-direction: column; gap: 4px; }
.stage-nav-item { display: flex; align-items: center; gap: 9px; padding: 9px 9px; border-radius: 12px; text-align: left; transition: all 0.2s; border: 1px solid transparent; }
.stage-nav-item:hover { background: var(--surface-2); }
.stage-nav-item.active { background: var(--surface-2); border-color: var(--line-strong); }
.sn-num { font-family: var(--font-display); font-size: 16px; font-weight: 600; color: var(--muted); flex: none; width: 24px; }
.stage-nav-item.active .sn-num { color: var(--primary); }
.sn-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.sn-name { font-size: 13px; font-weight: 600; color: var(--ink); }
.sn-period { font-size: 10.5px; color: var(--ink-3); }
.sn-check { color: var(--green); flex: none; }
.book-list { margin-top: 10px; display: flex; flex-direction: column; gap: 8px; }
.book-list li { display: flex; align-items: flex-start; gap: 7px; font-size: 12px; line-height: 1.6; color: var(--ink-2); }
.book-list svg { color: var(--ink-3); flex: none; margin-top: 2px; }
.side-divider { height: 1px; background: var(--line); margin: 14px 0; }
.side-cta { border-radius: 18px; padding: 16px 17px; color: #fff8ef; background: var(--primary); display: flex; flex-direction: column; gap: 8px; }
.side-cta > svg { opacity: 0.85; }
.side-cta b { font-size: 13.5px; }
.side-cta p { margin-top: 3px; font-size: 11.5px; line-height: 1.6; opacity: 0.82; }
.side-cta button { align-self: flex-start; display: inline-flex; align-items: center; gap: 4px; margin-top: 2px; font-size: 12px; font-weight: 700; color: #fff; background: rgba(255, 255, 255, 0.16); padding: 6px 12px; border-radius: 99px; transition: background 0.2s; }
.side-cta button:hover { background: rgba(255, 255, 255, 0.26); }

.rd-stages { display: flex; flex-direction: column; gap: 18px; min-width: 0; }
.stage-block { scroll-margin-top: 90px; overflow: hidden; }
.stage-head { padding: 22px 24px 18px; border-bottom: 1px solid var(--line); background: linear-gradient(180deg, var(--surface-2), var(--surface)); }
.stage-head-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 18px; }
.stage-title-wrap { display: flex; align-items: flex-start; gap: 14px; flex: 1; min-width: 0; }
.stage-big-num { font-family: var(--font-display); font-size: 42px; font-weight: 600; line-height: 1; letter-spacing: -0.03em; flex: none; }
.stage-head h2 { font-family: var(--font-serif); font-size: 21px; font-weight: 800; color: var(--ink); }
.stage-goal { margin-top: 6px; font-size: 13px; line-height: 1.75; color: var(--ink-3); }
.stage-progress { flex: none; text-align: right; }
.stage-progress b { display: block; font-family: var(--font-display); font-size: 28px; font-weight: 600; color: var(--ink); line-height: 1; }
.stage-progress b small { font-size: 13px; color: var(--muted); font-weight: 500; }
.stage-progress span { display: block; margin-top: 3px; font-size: 10.5px; color: var(--ink-3); }
.stage-bar { margin-top: 14px; height: 6px; }

.stage-syllabus { padding: 16px 22px 18px; border-bottom: 1px solid var(--line); background: color-mix(in srgb, var(--surface) 86%, var(--surface-2)); }
.syllabus-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.syllabus-label { display: inline-flex; align-items: center; gap: 6px; font-family: var(--font-serif); font-size: 14px; font-weight: 700; color: var(--ink); }
.syllabus-label svg { color: var(--primary); }
.syllabus-count { font-size: 11px; color: var(--ink-3); }
.syllabus-focus { display: flex; align-items: flex-start; gap: 6px; margin-top: 8px; padding: 8px 11px; border-radius: 10px; background: var(--primary-soft); color: var(--primary-dark); font-size: 12px; line-height: 1.65; font-weight: 500; }
.syllabus-focus svg { flex: none; margin-top: 3px; }
.syllabus-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin-top: 12px; }
.syllabus-module { padding: 12px 13px; border-radius: 14px; background: var(--surface); border: 1px solid var(--line); box-shadow: var(--shadow-xs); transition: all 0.25s var(--ease); transform-style: preserve-3d; }
.syllabus-module:hover { transform: translateY(-2px) rotateX(2deg); border-color: color-mix(in srgb, var(--c) 35%, var(--line)); box-shadow: 0 16px 30px -20px rgba(15, 28, 24, 0.35); }
.syllabus-module h4 { display: flex; align-items: baseline; gap: 7px; font-family: var(--font-serif); font-size: 13.5px; font-weight: 700; color: var(--ink); line-height: 1.45; }
.sy-idx { font-family: var(--font-display); font-size: 14px; font-weight: 600; color: var(--c, var(--primary)); flex: none; }
.syllabus-module ul { margin: 8px 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 5px; }
.syllabus-module li { display: flex; align-items: flex-start; gap: 6px; font-size: 12px; line-height: 1.7; color: var(--ink-2); }
.syllabus-module li svg { flex: none; margin-top: 3px; color: var(--c, var(--green)); }
.node-topics { margin: 8px 0 0; padding: 0; list-style: none; display: flex; flex-wrap: wrap; gap: 5px 12px; }
.node-topics li { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; line-height: 1.65; color: var(--ink-3); }
.nt-dot { width: 4px; height: 4px; border-radius: 50%; flex: none; }
@media (max-width: 720px) { .syllabus-grid { grid-template-columns: 1fr; } }

.node-list { padding: 8px 18px 18px; display: flex; flex-direction: column; }
.node-card { display: flex; align-items: flex-start; gap: 13px; padding: 18px 8px; border-radius: 14px; transition: background 0.25s, opacity 0.25s; }
.node-card + .node-card { border-top: 1px dashed var(--line); border-radius: 0 0 14px 14px; }
.node-card:hover { background: var(--surface-2); }
.node-card.done .node-title { color: var(--ink-3); text-decoration: line-through; text-decoration-color: rgba(46, 107, 87, 0.45); }
.node-card.done .node-desc { opacity: 0.7; }
.node-check { width: 24px; height: 24px; border-radius: 8px; border: 1.7px solid var(--line-strong); background: var(--surface); display: grid; place-items: center; color: #fff; flex: none; margin-top: 2px; transition: all 0.2s; }
.node-check:hover { border-color: var(--green); }
.node-card.done .node-check { background: var(--green); border-color: var(--green); }
.node-main { flex: 1; min-width: 0; }
.node-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.node-title { font-family: var(--font-serif); font-size: 16px; font-weight: 700; color: var(--ink); line-height: 1.45; }
.node-hours { display: inline-flex; align-items: center; gap: 4px; font-size: 11.5px; color: var(--ink-3); white-space: nowrap; }
.node-desc { margin-top: 6px; font-size: 13px; line-height: 1.75; color: var(--ink-2); }
.node-info-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 11px; }
.node-info { padding: 10px 12px; border-radius: 11px; background: var(--surface-2); border: 1px solid var(--line); }
.ni-label { display: inline-flex; align-items: center; gap: 5px; font-size: 10.5px; font-weight: 700; letter-spacing: 0.05em; color: var(--primary-dark); }
.ni-label svg { color: var(--primary); }
.node-info p { margin-top: 4px; font-size: 12px; line-height: 1.65; color: var(--ink-2); }
.node-videos { display: flex; align-items: center; gap: 7px; flex-wrap: wrap; margin-top: 11px; }
.nv-label { display: inline-flex; align-items: center; gap: 4px; font-size: 11.5px; font-weight: 600; color: var(--ink-3); margin-right: 2px; }
.nv-label svg { color: var(--primary); }
.video-chip { display: inline-flex; align-items: center; gap: 6px; max-width: 100%; height: 30px; padding: 0 9px; border-radius: 9px; background: var(--surface); border: 1px solid var(--line); font-size: 11.5px; font-weight: 500; color: var(--ink-2); transition: all 0.2s; }
.video-chip:hover { border-color: var(--primary); color: var(--primary-dark); background: var(--primary-soft); }
.video-chip .ellipsis { max-width: 250px; }
.vc-dot { width: 6px; height: 6px; border-radius: 50%; flex: none; }
.no-video .nv-text { font-size: 11.5px; color: var(--ink-3); }

.finish-banner { display: flex; align-items: center; gap: 14px; padding: 18px 20px; border-radius: 18px; background: linear-gradient(135deg, #e9f3ed, #f8f4ea); border: 1px solid rgba(46, 107, 87, 0.25); flex-wrap: wrap; }
.fb-ico { width: 46px; height: 46px; border-radius: 14px; background: var(--green); color: #fff8ef; display: grid; place-items: center; flex: none; }
.finish-banner b { font-family: var(--font-serif); font-size: 16px; color: var(--ink); }
.finish-banner p { margin-top: 2px; font-size: 12.5px; color: var(--ink-3); }
.finish-banner > div { flex: 1; min-width: 200px; }

@media (max-width: 1100px) {
  .rd-grid { grid-template-columns: 1fr; }
  .rd-side { position: static; display: grid; grid-template-columns: 1fr 1fr; align-items: start; }
  .side-cta { grid-column: 1 / -1; }
}
@media (max-width: 820px) {
  .rd-hero { flex-direction: column; align-items: flex-start; padding: 22px 20px; }
  .rd-hero-ring { flex-direction: row; align-self: stretch; justify-content: space-between; }
  .node-info-grid { grid-template-columns: 1fr; }
  .rd-side { grid-template-columns: 1fr; }
  .stage-head { padding: 18px 18px 14px; }
  .stage-progress { display: none; }
  .node-list { padding: 6px 12px 14px; }
}
</style>
