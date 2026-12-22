<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ArrowRight, ArrowUpRight, Clock3, Layers3, Route as RouteIcon, Sparkles, AlertCircle, CheckCircle2, BookOpen } from 'lucide-vue-next'
import api from '@/api'
import { SUBJECTS, subjectMeta } from '@/utils/subjects'
import { formatHours } from '@/utils/format'
import SubjectBadge from '@/components/SubjectBadge.vue'
import ProgressRing from '@/components/ProgressRing.vue'
import EmptyState from '@/components/EmptyState.vue'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const tracks = ref([])

const ORDER = ['408', 'math', 'english', 'politics']

const totals = computed(() => {
  const nodes = tracks.value.flatMap((t) => (t.stages || []).flatMap((s) => s.nodes || []))
  const done = tracks.value.reduce((s, t) => s + (t.progress?.doneCount || 0), 0)
  const hours = tracks.value.reduce((s, t) => s + (t.totalHours || 0), 0)
  return { nodes: nodes.length, done, hours, percent: nodes.length ? Math.round((done / nodes.length) * 100) : 0 }
})

const groups = computed(() => ORDER.map((sid) => {
  const list = tracks.value.filter((t) => t.subject === sid)
  const done = list.reduce((s, t) => s + (t.progress?.doneCount || 0), 0)
  const total = list.reduce((s, t) => s + (t.progress?.totalNodes || 0), 0)
  const hours = list.reduce((s, t) => s + (t.totalHours || 0), 0)
  return {
    subject: sid, meta: subjectMeta(sid), tracks: list, done, total, hours,
    percent: total ? Math.round((done / total) * 100) : 0,
  }
}).filter((g) => g.tracks.length > 0))

const mainGroup = computed(() => groups.value.find((g) => g.subject === '408'))
const otherGroups = computed(() => groups.value.filter((g) => g.subject !== '408'))

async function load() {
  loading.value = true
  error.value = ''
  try {
    const res = await api.get('/routes')
    tracks.value = res.tracks || []
  } catch (e) {
    error.value = e.message || '学习路线加载失败'
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="page routes-page">
    <div class="page-head">
      <div>
        <div class="kicker">ROADMAP · 全科学习路线</div>
        <h1>学习路线</h1>
        <p class="lead">政治、英语二、数学二与 408 四门子科目，按「基础 → 强化 → 真题 → 冲刺」四阶段拆解到每个可执行的学习节点，配套精讲视频与练习建议。</p>
      </div>
      <div class="route-stats">
        <div class="rstat"><b class="display">{{ tracks.length }}</b><span>条路线</span></div>
        <div class="rstat"><b class="display">{{ totals.nodes }}</b><span>个学习节点</span></div>
        <div class="rstat"><b class="display">{{ totals.hours }}<small>h</small></b><span>建议总学时</span></div>
        <div class="rstat"><b class="display primary-text">{{ totals.percent }}<small>%</small></b><span>整体完成度</span></div>
      </div>
    </div>

    <div v-if="loading" class="routes-skeleton">
      <div class="skeleton" style="height: 300px; border-radius: 26px" />
      <div class="other-grid">
        <div v-for="i in 3" :key="i" class="skeleton" style="height: 330px; border-radius: 22px" />
      </div>
    </div>

    <div v-else-if="error" class="card">
      <EmptyState :icon="AlertCircle" title="学习路线暂时无法加载" :text="error">
        <button class="btn btn-primary" @click="load">重新加载</button>
      </EmptyState>
    </div>

    <template v-else>
      <!-- 408 main card -->
      <section v-if="mainGroup" class="main-route-card" :style="{ '--c': mainGroup.meta.color, '--c-soft': mainGroup.meta.soft, '--c-deep': mainGroup.meta.deep }">
        <div class="mrc-head">
          <div class="mrc-head-left">
            <div class="row gap-8 wrap">
              <span class="route-badge">408 · 150 分</span>
              <span class="tag">{{ mainGroup.tracks.length }} 门子科目</span>
              <span class="tag">{{ mainGroup.total }} 个节点</span>
              <span class="tag">{{ mainGroup.hours }} 学时</span>
            </div>
            <h2>408 计算机学科专业基础</h2>
            <p>数据结构 45 分、计算机组成原理 45 分、操作系统 35 分、计算机网络 25 分。四门课各有性格：数据结构重算法思维，计组重概念与综合，操作系统重理解与手写，计网性价比最高。</p>
            <div class="mrc-progress">
              <div class="row-between"><span>408 整体进度</span><b class="latin">{{ mainGroup.done }} / {{ mainGroup.total }} 节点 · {{ mainGroup.percent }}%</b></div>
              <div class="progress-track"><span class="progress-fill" :style="{ width: mainGroup.percent + '%', background: mainGroup.meta.color }" /></div>
            </div>
          </div>
          <div class="mrc-ring">
            <ProgressRing :value="mainGroup.percent" :size="118" :stroke="8" :color="mainGroup.meta.color" track="rgba(255,253,248,.35)">
              <span class="ring-num display">{{ mainGroup.percent }}<small>%</small></span>
              <span class="ring-label">已完成</span>
            </ProgressRing>
          </div>
        </div>

        <div class="sub-tracks">
          <button v-for="t in mainGroup.tracks" :key="t.id" class="sub-track-card" @click="router.push(`/routes/${t.id}`)">
            <div class="stc-top">
              <div class="stc-title-wrap">
                <span class="stc-dot" :style="{ background: subjectMeta(t.subject).color }" />
                <span class="stc-name">{{ t.shortName }}</span>
              </div>
              <span class="stc-arrow"><ArrowUpRight :size="16" /></span>
            </div>
            <p class="stc-desc clamp-2">{{ t.description }}</p>
            <div class="stc-progress">
              <div class="row-between small">
                <span>完成 <b class="latin">{{ t.progress?.doneCount || 0 }}</b> / {{ t.progress?.totalNodes || 0 }} 节点</span>
                <b class="latin" :style="{ color: subjectMeta(t.subject).color }">{{ t.progress?.percent || 0 }}%</b>
              </div>
              <div class="progress-track mt-8"><span class="progress-fill" :style="{ width: (t.progress?.percent || 0) + '%', background: subjectMeta(t.subject).color }" /></div>
            </div>
            <div class="stc-foot">
              <span><Clock3 :size="13" /> {{ t.totalHours }} 学时</span>
              <span><Layers3 :size="13" /> {{ t.stages.length }} 个阶段</span>
              <span class="stc-go">进入路线 <ArrowRight :size="13" /></span>
            </div>
          </button>
        </div>
      </section>

      <!-- Other subjects -->
      <section class="other-grid">
        <article
          v-for="g in otherGroups" :key="g.subject" class="subject-route-card card card-hover"
          :style="{ '--c': g.meta.color, '--c-soft': g.meta.soft, '--c-deep': g.meta.deep, '--c-tint': g.meta.tint }"
        >
          <div class="src-top">
            <div class="row gap-8 wrap">
              <span class="src-code latin">{{ g.meta.code }}</span>
              <SubjectBadge :subject="g.subject" />
              <span class="tag">{{ g.tracks[0]?.difficulty }}</span>
            </div>
            <ProgressRing :value="g.percent" :size="58" :stroke="5" :color="g.meta.color">
              <span class="src-ring-num latin">{{ g.percent }}%</span>
            </ProgressRing>
          </div>
          <h2 class="src-name">{{ g.meta.short }} <span>全程学习路线</span></h2>
          <p class="src-desc">{{ g.meta.desc }}。{{ g.tracks[0]?.description }}</p>

          <div class="src-progress">
            <div class="row-between small">
              <span>已点亮 <b class="latin">{{ g.done }}</b> / {{ g.total }} 个节点</span>
              <span class="latin">{{ g.hours }} 学时</span>
            </div>
            <div class="progress-track mt-8"><span class="progress-fill" :style="{ width: g.percent + '%', background: g.meta.color }" /></div>
          </div>

          <div class="src-stages">
            <div v-for="(st, i) in g.tracks[0]?.stages || []" :key="st.id" class="src-stage">
              <span class="ss-num display">{{ String(i + 1).padStart(2, '0') }}</span>
              <span class="ss-name">{{ st.name }}</span>
              <span class="ss-period">{{ st.period }}</span>
            </div>
          </div>

          <div class="src-foot">
            <div class="src-teachers">
              <span v-for="t in (g.tracks[0]?.instructors || []).slice(0, 2)" :key="t.name" class="tag">{{ t.name }}</span>
            </div>
            <button class="btn btn-primary btn-sm" @click="router.push(`/routes/${g.tracks[0].id}`)">
              查看路线 <ArrowRight :size="14" />
            </button>
          </div>
        </article>
      </section>

      <div class="route-tip">
        <Sparkles :size="16" />
        <p><b>怎么用路线？</b> 每个节点都配有「练习建议」与「阶段产出」，完成后勾选即可自动同步到学习总览；建议每周日晚上回看一次未完成节点，按实际进度调整下一周计划。</p>
      </div>
    </template>
  </div>
</template>

<style scoped>
.route-stats { display: flex; gap: 26px; }
.rstat { text-align: right; }
.rstat b { display: block; font-family: var(--font-display); font-size: 30px; font-weight: 600; line-height: 1; color: var(--ink); }
.rstat b small { font-size: 13px; opacity: 0.65; margin-left: 1px; }
.rstat span { display: block; margin-top: 4px; font-size: 11.5px; color: var(--ink-3); }

.routes-skeleton { display: flex; flex-direction: column; gap: 20px; }
.main-route-card {
  border-radius: var(--radius-lg);
  padding: 28px;
  background:
    radial-gradient(500px 280px at 100% 0%, color-mix(in srgb, var(--c) 20%, transparent), transparent 70%),
    linear-gradient(145deg, #1b2e29 0%, #13211d 100%);
  color: #f4eedf;
  position: relative;
  overflow: hidden;
  box-shadow: 0 28px 60px -34px rgba(15, 28, 24, 0.65);
}
.main-route-card::before { content: ""; position: absolute; inset: 0; background-image: radial-gradient(rgba(244, 238, 223, 0.07) 0.7px, transparent 0.7px); background-size: 18px 18px; opacity: 0.5; pointer-events: none; }
.mrc-head { position: relative; z-index: 1; display: flex; align-items: flex-start; justify-content: space-between; gap: 24px; }
.mrc-head-left { flex: 1; min-width: 0; }
.route-badge { display: inline-flex; align-items: center; height: 26px; padding: 0 11px; border-radius: 8px; background: var(--c); color: #1b2926; font-family: var(--font-latin); font-size: 11.5px; font-weight: 800; letter-spacing: 0.04em; }
.mrc-head .tag { background: rgba(244, 238, 223, 0.08); border-color: rgba(244, 238, 223, 0.12); color: rgba(244, 238, 223, 0.78); }
.mrc-head h2 { margin-top: 14px; font-family: var(--font-serif); font-size: clamp(24px, 2.8vw, 34px); font-weight: 800; letter-spacing: -0.015em; color: #fbf5e8; }
.mrc-head p { margin-top: 10px; max-width: 720px; font-size: 13.5px; line-height: 1.85; color: rgba(244, 238, 223, 0.7); }
.mrc-progress { margin-top: 20px; max-width: 520px; }
.mrc-progress .row-between { font-size: 12px; color: rgba(244, 238, 223, 0.65); }
.mrc-progress b { color: #fbf5e8; font-weight: 700; }
.mrc-progress .progress-track { height: 8px; background: rgba(244, 238, 223, 0.14); margin-top: 8px; }
.mrc-ring { flex: none; padding-top: 6px; }
.ring-num { font-family: var(--font-display); font-size: 28px; font-weight: 600; color: #fbf5e8; line-height: 1; }
.ring-num small { font-size: 13px; opacity: 0.65; }
.ring-label { margin-top: 4px; font-size: 10.5px; color: rgba(244, 238, 223, 0.55); letter-spacing: 0.06em; }

.sub-tracks { position: relative; z-index: 1; display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-top: 24px; }
.sub-track-card { text-align: left; padding: 16px; border-radius: 17px; background: rgba(249, 245, 236, 0.97); color: var(--ink); border: 1px solid rgba(255, 255, 255, 0.25); transition: transform 0.3s var(--ease), box-shadow 0.3s var(--ease); display: flex; flex-direction: column; gap: 9px; }
.sub-track-card:hover { transform: translateY(-4px); box-shadow: 0 20px 40px -22px rgba(0, 0, 0, 0.55); }
.stc-top { display: flex; align-items: center; justify-content: space-between; }
.stc-title-wrap { display: flex; align-items: center; gap: 8px; }
.stc-dot { width: 9px; height: 9px; border-radius: 3px; }
.stc-name { font-family: var(--font-serif); font-size: 16px; font-weight: 700; color: var(--ink); }
.stc-arrow { width: 28px; height: 28px; border-radius: 50%; background: var(--surface-2); display: grid; place-items: center; color: var(--ink-3); transition: all 0.25s; }
.sub-track-card:hover .stc-arrow { background: var(--ink); color: #fbf5e8; transform: rotate(45deg); }
.stc-desc { font-size: 11.5px; line-height: 1.65; color: var(--ink-3); min-height: 38px; }
.stc-progress .row-between { color: var(--ink-3); font-size: 11.5px; }
.stc-progress b { color: var(--ink); font-weight: 800; }
.stc-progress .progress-track { height: 5px; }
.stc-foot { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; padding-top: 8px; border-top: 1px dashed var(--line); font-size: 10.5px; color: var(--ink-3); }
.stc-foot span { display: inline-flex; align-items: center; gap: 3px; white-space: nowrap; }
.stc-go { margin-left: auto; color: var(--primary-dark); font-weight: 700; }

.other-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin-top: 20px; }
.subject-route-card { padding: 22px; display: flex; flex-direction: column; position: relative; overflow: hidden; }
.subject-route-card::before { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 4px; background: var(--c); }
.src-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.src-code { font-family: var(--font-latin); font-size: 11px; font-weight: 800; letter-spacing: 0.05em; color: var(--c-deep); background: var(--c-soft); padding: 4px 8px; border-radius: 7px; }
.src-ring-num { font-family: var(--font-latin); font-size: 12px; font-weight: 800; color: var(--c-deep); }
.src-name { margin-top: 14px; font-family: var(--font-serif); font-size: 22px; font-weight: 800; color: var(--ink); }
.src-name span { font-size: 14px; font-weight: 600; color: var(--ink-3); margin-left: 4px; }
.src-desc { margin-top: 8px; font-size: 12.5px; line-height: 1.75; color: var(--ink-3); display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; min-height: 66px; }
.src-progress { margin-top: 14px; }
.src-progress .row-between { font-size: 11.5px; color: var(--ink-3); }
.src-progress b { color: var(--ink); }
.src-progress .progress-track { height: 6px; }
.src-stages { margin-top: 14px; display: flex; flex-direction: column; gap: 2px; flex: 1; }
.src-stage { display: flex; align-items: center; gap: 9px; padding: 7px 2px; border-bottom: 1px dashed var(--line); font-size: 12px; }
.src-stage:last-child { border-bottom: none; }
.ss-num { font-family: var(--font-display); font-size: 13px; font-weight: 600; color: var(--c); width: 22px; flex: none; }
.ss-name { font-weight: 600; color: var(--ink); }
.ss-period { margin-left: auto; font-size: 11px; color: var(--muted); white-space: nowrap; }
.src-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--line); flex-wrap: wrap; }
.src-teachers { display: flex; gap: 5px; flex-wrap: wrap; }
.src-teachers .tag { font-size: 10.5px; padding: 2px 7px; }
.src-foot .btn { background: var(--c); box-shadow: 0 10px 20px -12px var(--c); }
.src-foot .btn:hover { filter: brightness(0.92); background: var(--c); }

.route-tip { display: flex; align-items: flex-start; gap: 10px; margin-top: 20px; padding: 15px 18px; border-radius: 16px; background: var(--surface); border: 1px dashed var(--line-strong); font-size: 12.5px; line-height: 1.75; color: var(--ink-3); }
.route-tip svg { color: var(--primary); flex: none; margin-top: 3px; }
.route-tip b { color: var(--ink); }

@media (max-width: 1180px) {
  .sub-tracks { grid-template-columns: repeat(2, 1fr); }
  .other-grid { grid-template-columns: 1fr; }
}
@media (max-width: 960px) {
  .route-stats { display: none; }
}
@media (max-width: 720px) {
  .main-route-card { padding: 20px 18px; }
  .mrc-head { flex-direction: column; }
  .mrc-ring { display: none; }
  .sub-tracks { grid-template-columns: 1fr; }
}
</style>
