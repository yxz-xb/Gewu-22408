<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight, ArrowUpRight, CalendarDays, Check, Clock3, Flame, Sparkles, Target, PlayCircle,
  FileText, ChevronRight, BrainCircuit, BookOpen, AlertCircle, RefreshCw, Loader2, Route as RouteIcon,
} from 'lucide-vue-next'
import api from '@/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { SUBJECTS, subjectMeta } from '@/utils/subjects'
import { formatDate, formatMinutes, greetingByHour, greetingEn, weekdayCn, percent } from '@/utils/format'
import ProgressRing from '@/components/ProgressRing.vue'
import SubjectBadge from '@/components/SubjectBadge.vue'
import EmptyState from '@/components/EmptyState.vue'
import Hero3D from '@/components/Hero3D.vue'

const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const loading = ref(true)
const error = ref('')
const data = ref(null)
const togglingId = ref('')
const aiPrompt = ref('')

const user = computed(() => data.value?.user || auth.user || {})
const stats = computed(() => data.value?.stats || {})
const today = computed(() => data.value?.today || {})
const plan = computed(() => data.value?.plan || [])
const subjects = computed(() => data.value?.subjects || [])
const weekly = computed(() => data.value?.weekly || [])
const maxMinutes = computed(() => Math.max(1, ...weekly.value.map((d) => d.minutes || 0)))

const overallProgress = computed(() => {
  if (!subjects.value.length) return 0
  return Math.round(subjects.value.reduce((s, x) => s + (x.progress || 0), 0) / subjects.value.length)
})

const todayLabel = computed(() => {
  const raw = today.value.date || new Date().toISOString().slice(0, 10)
  const d = new Date(raw + 'T00:00:00')
  return `${d.getMonth() + 1} 月 ${d.getDate()} 日 · ${weekdayCn(d)}`
})

const targetLine = computed(() => {
  const parts = []
  if (user.value.targetSchoolName) parts.push(user.value.targetSchoolName)
  else parts.push('尚未设置目标院校')
  if (user.value.targetMajor) parts.push(user.value.targetMajor.replace(/（.*?）/g, ''))
  if (user.value.examDate) parts.push(`初试 ${user.value.examDate}`)
  return parts.join(' · ')
})

const planDone = computed(() => plan.value.filter((t) => t.done).length)
const nextTask = computed(() => plan.value.find((t) => !t.done) || plan.value[0] || null)

function subjectRoute(id) {
  return { '408': '/routes/ds', math: '/routes/math', english: '/routes/english', politics: '/routes/politics' }[id] || '/routes'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await api.get('/dashboard')
    if (data.value.user) auth.setUser({ ...auth.user, ...data.value.user })
  } catch (e) {
    error.value = e.message || '学习总览加载失败'
  } finally {
    loading.value = false
  }
}

async function togglePlan(task) {
  if (togglingId.value) return
  togglingId.value = task.id
  const prev = task.done
  task.done = !prev
  try {
    const res = await api.post('/dashboard/plan/toggle', { taskId: task.id })
    data.value.plan = res.plan
    if (!prev) ui.toast('计划已完成一项，继续保持', 'success', 1800)
  } catch (e) {
    task.done = prev
    ui.toast(e.message || '操作失败', 'error')
  } finally {
    togglingId.value = ''
  }
}

function goTask(task) {
  if (!task) return router.push('/papers')
  if (task.kind === 'route') return router.push(`/routes/${task.routeId || 'ds'}`)
  if (task.kind === 'video') return router.push(`/videos/${task.refId}`)
  return router.push('/papers')
}

function askAi(text) {
  const q = (text ?? aiPrompt.value).trim()
  router.push({ path: '/ai', query: q ? { q } : {} })
}

onMounted(load)
</script>

<template>
  <div class="page dash">
    <!-- Loading -->
    <template v-if="loading">
      <div class="dash-skeleton">
        <div class="skeleton" style="height: 86px; width: 46%" />
        <div class="hero-grid">
          <div class="skeleton" style="height: 288px; border-radius: 28px" />
          <div class="skeleton" style="height: 288px; border-radius: 24px" />
        </div>
        <div class="subjects-grid">
          <div v-for="i in 4" :key="i" class="skeleton" style="height: 162px; border-radius: 20px" />
        </div>
        <div class="mid-grid">
          <div class="skeleton" style="height: 280px; border-radius: 24px" />
          <div class="skeleton" style="height: 280px; border-radius: 24px" />
        </div>
      </div>
    </template>

    <!-- Error -->
    <div v-else-if="error" class="card card-pad">
      <EmptyState :icon="AlertCircle" title="学习总览暂时无法加载" :text="error">
        <button class="btn btn-primary" @click="load"><RefreshCw :size="15" /> 重新加载</button>
      </EmptyState>
    </div>

    <template v-else-if="data">
      <!-- Greeting -->
      <div class="page-head dash-head">
        <div>
          <div class="kicker">{{ greetingEn() }} · {{ todayLabel }}</div>
          <h1>{{ greetingByHour() }}，{{ user.name || auth.displayName }}</h1>
          <p class="lead">
            今天也把进度往前推一点。距离目标初试还有
            <b class="primary-text">{{ data.daysToExam }}</b> 天，今日已学习
            <b>{{ formatMinutes(today.minutes) }}</b>。
          </p>
        </div>
        <div class="head-actions">
          <button class="chip" @click="router.push('/schools')"><Target :size="14" /> {{ user.targetSchoolName || '选择目标院校' }}</button>
          <button class="btn btn-soft" @click="askAi('分析我最近的薄弱点')"><Sparkles :size="15" /> AI 学情诊断</button>
        </div>
      </div>

      <!-- Hero + Today plan -->
      <section class="hero-grid">
        <div class="hero-card">
          <div class="hero-grid-bg" />
          <div class="hero-glow" />
          <div class="hero-watermark display">22408</div>
          <Hero3D />
          <div class="hero-main">
            <div class="hero-kicker"><span class="dot" style="background:#e58c5f" /> 目标初试 · 冲刺倒计时</div>
            <div class="hero-count">
              <span class="hero-days display">{{ data.daysToExam }}</span>
              <span class="hero-unit">天</span>
            </div>
            <div class="hero-target"><Target :size="15" /> {{ targetLine }}</div>

            <div class="hero-progress">
              <div class="row-between">
                <span>全程路线完成度</span>
                <b class="latin">{{ overallProgress }}%</b>
              </div>
              <div class="hero-bar"><span :style="{ width: overallProgress + '%' }" /></div>
              <div class="hero-progress-sub">已点亮 {{ stats.routeDone }} 个学习节点 · 完成 {{ stats.completedPapers }} 套真题</div>
            </div>

            <div class="hero-actions">
              <button class="btn btn-primary" @click="goTask(nextTask)">
                <PlayCircle :size="17" /> 继续学习
              </button>
              <button class="btn hero-ghost" @click="router.push('/papers')">
                <FileText :size="16" /> 开始一套真题
              </button>
            </div>
          </div>

          <div class="hero-side">
            <ProgressRing :value="overallProgress" :size="132" :stroke="8" color="#E58C5F" track="rgba(243,236,221,.14)">
              <span class="hero-ring-num display">{{ overallProgress }}<small>%</small></span>
              <span class="hero-ring-label">全科进度</span>
            </ProgressRing>
            <div class="hero-side-stats">
              <div><b class="latin">{{ stats.streak }}</b><span>连续学习天数</span></div>
              <div><b class="latin">{{ Math.round(stats.totalMinutes / 60) }}<small>h</small></b><span>累计投入</span></div>
            </div>
          </div>
        </div>

        <div class="today-card card">
          <div class="today-head">
            <div>
              <div class="kicker green no-line">TODAY'S PLAN</div>
              <h3 class="today-title">今日计划</h3>
              <div class="today-date">{{ todayLabel }}</div>
            </div>
            <ProgressRing :value="today.percent" :size="68" :stroke="6" color="#2E6B57">
              <span class="today-ring-num latin">{{ today.percent }}%</span>
            </ProgressRing>
          </div>
          <div class="today-meta">
            <span><Clock3 :size="13" /> 已学 <b class="latin">{{ today.minutes }}</b> / {{ today.goalMinutes }} 分钟</span>
            <span><Check :size="13" /> {{ planDone }}/{{ plan.length }} 项完成</span>
          </div>
          <ul class="plan-list">
            <li v-for="task in plan" :key="task.id">
              <div class="plan-item" :class="{ done: task.done, busy: togglingId === task.id }">
                <button class="plan-check" :aria-label="task.done ? '标记为未完成' : '标记为完成'" @click="togglePlan(task)">
                  <Loader2 v-if="togglingId === task.id" :size="12" class="spin" />
                  <Check v-else-if="task.done" :size="13" />
                </button>
                <button class="plan-body" @click="goTask(task)">
                  <span class="plan-title">{{ task.title }}</span>
                  <span class="plan-sub">{{ task.subtitle }}</span>
                </button>
                <span class="plan-min latin">{{ task.durationMin }}′</span>
                <button class="plan-go" aria-label="打开任务" @click="goTask(task)"><ChevronRight :size="16" /></button>
              </div>
            </li>
          </ul>
          <div class="today-foot">
            <span>今日已完成 <b class="latin">{{ today.questions }}</b> 题 · 观看 <b class="latin">{{ today.videos }}</b> 节视频</span>
            <router-link to="/routes" class="link-more">调整路线 <ArrowUpRight :size="13" /></router-link>
          </div>
        </div>
      </section>

      <!-- Subjects -->
      <section class="subjects-grid">
        <button
          v-for="sub in subjects" :key="sub.id" class="subject-card card card-hover"
          :style="{ '--c': subjectMeta(sub.id).color, '--c-soft': subjectMeta(sub.id).soft, '--c-deep': subjectMeta(sub.id).deep }"
          @click="router.push(subjectRoute(sub.id))"
        >
          <div class="sub-top">
            <div class="sub-title-wrap">
              <span class="sub-code latin">{{ subjectMeta(sub.id).code }}</span>
              <span class="sub-name">{{ subjectMeta(sub.id).short }}</span>
            </div>
            <span class="sub-arrow"><ArrowUpRight :size="16" /></span>
          </div>
          <div class="sub-progress-row">
            <span class="sub-pct display">{{ sub.progress }}<small>%</small></span>
            <span class="sub-desc">{{ subjectMeta(sub.id).desc }}</span>
          </div>
          <div class="progress-track sub-track"><span class="progress-fill" :style="{ width: sub.progress + '%', background: 'var(--c)' }" /></div>
          <div class="sub-meta">
            <span v-if="sub.hasData">正确率 <b class="latin">{{ percent(sub.accuracy) }}</b></span>
            <span v-else class="faint">还没有做题记录</span>
            <span v-if="sub.weakPoint" class="sub-weak">薄弱：{{ sub.weakPoint }}</span>
            <span v-else-if="sub.hasData" class="sub-weak good">暂无明显漏洞</span>
          </div>
        </button>
      </section>

      <!-- Weekly + Recent -->
      <section class="mid-grid">
        <div class="card card-pad weekly-card">
          <div class="row-between">
            <div>
              <div class="kicker no-line">WEEKLY RHYTHM</div>
              <h3 class="sec-title">近 7 日学习节奏</h3>
            </div>
            <div class="weekly-total"><b class="display">{{ (stats.weekMinutes / 60).toFixed(1) }}</b><span>小时 / 本周</span></div>
          </div>
          <div class="bar-chart">
            <div v-for="(d, i) in weekly" :key="d.date" class="bar-col" :class="{ today: i === weekly.length - 1 }">
              <div class="bar-val latin">{{ d.minutes || '' }}</div>
              <div class="bar-slot">
                <div class="bar-fill" :style="{ height: Math.max(4, Math.round((d.minutes / maxMinutes) * 100)) + '%' }" :title="`${d.date} · ${d.minutes} 分钟 · ${d.questions} 题`" />
              </div>
              <div class="bar-label">{{ d.label }}</div>
              <div class="bar-date latin">{{ d.shortDate }}</div>
            </div>
          </div>
          <div class="weekly-foot">
            <div class="weekly-goal">
              <div class="row-between small">
                <span>本周做题 <b class="latin">{{ stats.weekQuestions }}</b> / {{ stats.weeklyGoalQuestions }} 题</span>
                <span class="latin">{{ Math.min(100, Math.round(stats.weekQuestions / Math.max(1, stats.weeklyGoalQuestions) * 100)) }}%</span>
              </div>
              <div class="progress-track mt-8"><span class="progress-fill" :style="{ width: Math.min(100, stats.weekQuestions / Math.max(1, stats.weeklyGoalQuestions) * 100) + '%', background: 'var(--green)' }" /></div>
            </div>
            <div class="weekly-note"><Flame :size="15" /> 已连续学习 <b class="latin">{{ stats.streak }}</b> 天</div>
          </div>
        </div>

        <div class="card card-pad recent-card">
          <div class="row-between">
            <div>
              <div class="kicker no-line">RECENT MOCKS</div>
              <h3 class="sec-title">最近模考</h3>
            </div>
            <router-link to="/papers" class="link-more">全部真题 <ArrowRight :size="13" /></router-link>
          </div>
          <div v-if="data.recentAttempts.length" class="recent-list">
            <router-link v-for="a in data.recentAttempts" :key="a.id" :to="`/attempts/${a.id}`" class="recent-item">
              <div class="recent-ico" :style="{ background: subjectMeta(a.subject).soft, color: subjectMeta(a.subject).deep }">
                <component :is="a.subject === '408' ? BrainCircuit : a.subject === 'english' ? BookOpen : a.subject === 'math' ? Target : FileText" :size="17" />
              </div>
              <div class="recent-main">
                <div class="recent-title ellipsis">{{ a.paperTitle }}</div>
                <div class="recent-sub">{{ formatDate(a.submittedAt) }} · {{ a.correctCount }}/{{ a.totalCount }} 题正确 · {{ Math.round((a.elapsedSec || 0) / 60) }} 分钟</div>
              </div>
              <div class="recent-score">
                <span class="score-num display">{{ a.score }}<small>/{{ a.totalScore }}</small></span>
                <span class="score-pct latin">{{ Math.round((a.scoreRate || 0) * 100) }}%</span>
              </div>
            </router-link>
          </div>
          <EmptyState v-else :icon="FileText" title="还没有模考记录" text="从一套真题精编开始，提交后会生成完整的 AI 成绩报告。">
            <button class="btn btn-primary btn-sm" @click="router.push('/papers')">去选一套真题</button>
          </EmptyState>
        </div>
      </section>

      <!-- Weak points + Recommended -->
      <section class="bottom-grid">
        <div class="card card-pad weak-card">
          <div class="row-between">
            <div>
              <div class="kicker no-line">KNOWLEDGE GAPS</div>
              <h3 class="sec-title">需要补强的知识点</h3>
            </div>
            <span class="tag" v-if="data.weakPoints.length">来自最近做题记录</span>
          </div>

          <div v-if="data.weakPoints.length" class="weak-list">
            <div v-for="(w, i) in data.weakPoints" :key="w.name" class="weak-item">
              <span class="weak-rank latin">{{ String(i + 1).padStart(2, '0') }}</span>
              <div class="weak-main">
                <div class="row-between">
                  <span class="weak-name">{{ w.name }}</span>
                  <span class="weak-meta"><b class="latin">{{ Math.round(w.accuracy * 100) }}%</b> · 错 {{ w.wrongCount }}/{{ w.total }}</span>
                </div>
                <div class="progress-track weak-track"><span class="progress-fill" :style="{ width: Math.max(5, w.accuracy * 100) + '%', background: w.accuracy < 0.5 ? 'var(--primary)' : 'var(--gold)' }" /></div>
              </div>
              <button class="weak-go" title="问 AI 怎么补" @click="askAi(`我最近「${w.name}」总是出错，应该怎么补？`)"><Sparkles :size="15" /></button>
            </div>
          </div>
          <div v-else class="weak-empty">
            <div class="empty-dot"><Sparkles :size="20" /></div>
            <div>
              <b>还没有薄弱点数据</b>
              <p>完成一套真题后，系统会按知识点统计正确率，自动找出需要补强的方向。</p>
            </div>
          </div>

          <div class="ai-tip">
            <div class="ai-tip-head"><span class="ai-avatar"><Sparkles :size="15" /></span><b>AI 学习建议</b><span class="tag solid-primary">实时</span></div>
            <p>{{ data.aiTip }}</p>
            <div class="ai-ask">
              <input v-model="aiPrompt" placeholder="问问 AI：帮我安排今晚的 2 小时…" @keyup.enter="askAi()" />
              <button @click="askAi()"><ArrowRight :size="16" /></button>
            </div>
          </div>
        </div>

        <div class="card card-pad videos-card">
          <div class="row-between">
            <div>
              <div class="kicker no-line">PICK UP WHERE YOU LEFT</div>
              <h3 class="sec-title">为你推荐的精讲</h3>
            </div>
            <router-link to="/videos" class="link-more">全部视频 <ArrowRight :size="13" /></router-link>
          </div>
          <div class="rec-list">
            <router-link v-for="(v, i) in data.recommendedVideos" :key="v.id" :to="`/videos/${v.id}`" class="rec-item">
              <div class="rec-cover" :style="{ background: `linear-gradient(135deg, ${subjectMeta(v.subject).color}, ${subjectMeta(v.subject).deep})` }">
                <span class="rec-index display">{{ String(i + 1).padStart(2, '0') }}</span>
                <PlayCircle :size="22" class="rec-play" />
              </div>
              <div class="rec-main">
                <div class="rec-tags"><SubjectBadge :subject="v.subject" size="sm" /> <span class="tag">{{ v.difficulty }}</span></div>
                <div class="rec-title clamp-2">{{ v.title }}</div>
                <div class="rec-sub">{{ v.instructor }} · {{ v.durationLabel }} · 课后 {{ v.questionCount }} 题</div>
              </div>
              <ArrowUpRight :size="16" class="rec-arrow" />
            </router-link>
          </div>
          <div class="rec-foot">
            <RouteIcon :size="15" />
            <span>视频看完后完成 2—3 道课后题，才算真正掌握。</span>
            <router-link to="/routes" class="link-more">看路线 <ArrowRight :size="13" /></router-link>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.dash-skeleton { display: flex; flex-direction: column; gap: 22px; }
.dash-head { margin-bottom: 22px; }
.head-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.hero-card :deep(.hero3d) { right: 118px; left: auto; width: 330px; }
.hero-card :deep(.h3-stage) { transform: translateY(-50%) scale(0.82); }
@media (max-width: 1240px) {
  .hero-card :deep(.hero3d) { opacity: 0.38; right: 40px; }
}
@media (max-width: 960px) {
  .hero-card :deep(.hero3d) { display: none; }
}

/* Hero */
.hero-grid { display: grid; grid-template-columns: 1.62fr 1fr; gap: 20px; }
.hero-card {
  position: relative;
  overflow: hidden;
  border-radius: var(--radius-lg);
  padding: 30px 32px 28px;
  color: #f6efe1;
  background:
    radial-gradient(560px 320px at 92% 8%, rgba(201, 80, 44, 0.36), transparent 68%),
    radial-gradient(460px 300px at 4% 100%, rgba(72, 132, 112, 0.32), transparent 68%),
    linear-gradient(140deg, #1b2f29 0%, #13211d 100%);
  box-shadow: 0 26px 60px -32px rgba(15, 28, 24, 0.7);
  display: flex;
  justify-content: space-between;
  gap: 20px;
  min-height: 288px;
}
.hero-grid-bg {
  position: absolute; inset: 0;
  background-image: linear-gradient(rgba(243, 236, 221, 0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(243, 236, 221, 0.05) 1px, transparent 1px);
  background-size: 46px 46px;
  mask-image: radial-gradient(ellipse at 45% 45%, black 15%, transparent 80%);
}
.hero-glow { position: absolute; width: 340px; height: 340px; right: -100px; bottom: -160px; border-radius: 50%; background: radial-gradient(circle, rgba(229, 140, 95, 0.2), transparent 68%); }
.hero-watermark {
  position: absolute; right: -12px; top: -30px; font-size: 190px; font-weight: 700; font-style: italic; line-height: 1; color: rgba(243, 236, 221, 0.045); letter-spacing: -0.04em; pointer-events: none; user-select: none;
}
.hero-main { position: relative; z-index: 2; flex: 1; min-width: 0; }
.hero-kicker { display: inline-flex; align-items: center; gap: 8px; font-size: 11.5px; font-weight: 600; letter-spacing: 0.1em; color: rgba(246, 239, 225, 0.68); }
.hero-count { display: flex; align-items: baseline; gap: 10px; margin-top: 10px; }
.hero-days { font-size: 88px; font-weight: 600; line-height: 0.95; letter-spacing: -0.04em; color: #fbf4e6; font-variation-settings: "SOFT" 0, "WONK" 1; }
.hero-unit { font-family: var(--font-serif); font-size: 20px; font-weight: 600; color: #e9b07d; }
.hero-target { display: flex; align-items: center; gap: 7px; margin-top: 8px; font-size: 13px; color: rgba(246, 239, 225, 0.8); }
.hero-target svg { color: #e58c5f; flex: none; }
.hero-progress { margin-top: 20px; max-width: 420px; }
.hero-progress .row-between { font-size: 12px; color: rgba(246, 239, 225, 0.68); }
.hero-progress b { color: #fbf4e6; font-size: 13px; }
.hero-bar { height: 7px; border-radius: 99px; background: rgba(243, 236, 221, 0.14); margin-top: 8px; overflow: hidden; }
.hero-bar span { display: block; height: 100%; border-radius: 99px; background: linear-gradient(90deg, #d9623b, #f0b07c); transition: width 0.9s var(--ease); }
.hero-progress-sub { margin-top: 7px; font-size: 11.5px; color: rgba(246, 239, 225, 0.48); }
.hero-actions { display: flex; align-items: center; gap: 10px; margin-top: 22px; flex-wrap: wrap; }
.hero-ghost { background: rgba(243, 236, 221, 0.08); color: #f6efe1; border-color: rgba(243, 236, 221, 0.18); }
.hero-ghost:hover { background: rgba(243, 236, 221, 0.15); }
.hero-side { position: relative; z-index: 2; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 16px; flex: none; }
.hero-ring-num { font-family: var(--font-display); font-size: 30px; font-weight: 600; color: #fbf4e6; line-height: 1; }
.hero-ring-num small { font-size: 14px; opacity: 0.7; }
.hero-ring-label { margin-top: 5px; font-size: 10.5px; color: rgba(246, 239, 225, 0.55); letter-spacing: 0.08em; }
.hero-side-stats { display: flex; gap: 18px; text-align: center; }
.hero-side-stats b { display: block; font-family: var(--font-display); font-size: 20px; font-weight: 600; color: #fbf4e6; line-height: 1.1; }
.hero-side-stats b small { font-size: 11px; opacity: 0.65; margin-left: 1px; }
.hero-side-stats span { font-size: 10.5px; color: rgba(246, 239, 225, 0.5); }

/* Today plan */
.today-card { padding: 24px 24px 18px; display: flex; flex-direction: column; }
.today-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.today-title { font-family: var(--font-serif); font-size: 22px; font-weight: 700; margin-top: 4px; }
.today-date { font-size: 12px; color: var(--ink-3); margin-top: 2px; }
.today-ring-num { font-family: var(--font-latin); font-size: 14px; font-weight: 800; color: var(--green); }
.today-meta { display: flex; gap: 14px; flex-wrap: wrap; margin-top: 14px; font-size: 12px; color: var(--ink-3); }
.today-meta span { display: inline-flex; align-items: center; gap: 5px; }
.today-meta b { color: var(--ink); font-weight: 800; }
.plan-list { margin-top: 12px; flex: 1; display: flex; flex-direction: column; gap: 6px; }
.plan-item { display: flex; align-items: center; gap: 9px; padding: 9px 8px 9px 10px; border-radius: 13px; border: 1px solid transparent; transition: background 0.2s, border-color 0.2s; }
.plan-item:hover { background: var(--surface-2); border-color: var(--line); }
.plan-item.done .plan-title { text-decoration: line-through; color: var(--muted); }
.plan-item.done .plan-sub { opacity: 0.65; }
.plan-check { width: 21px; height: 21px; border-radius: 7px; border: 1.6px solid var(--line-strong); display: grid; place-items: center; flex: none; color: #fff; transition: all 0.2s; background: var(--surface); }
.plan-item.done .plan-check { background: var(--green); border-color: var(--green); }
.plan-check:hover { border-color: var(--green); }
.plan-body { flex: 1; min-width: 0; text-align: left; display: flex; flex-direction: column; gap: 1px; }
.plan-title { font-size: 13px; font-weight: 600; color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.plan-sub { font-size: 11px; color: var(--ink-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.plan-min { font-size: 11.5px; color: var(--muted); flex: none; }
.plan-go { color: var(--muted); display: grid; place-items: center; width: 24px; height: 24px; border-radius: 8px; flex: none; }
.plan-go:hover { background: var(--surface-3); color: var(--ink); }
.today-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 10px; padding-top: 12px; border-top: 1px dashed var(--line); font-size: 11.5px; color: var(--ink-3); }
.today-foot b { color: var(--ink); }
.link-more { display: inline-flex; align-items: center; gap: 3px; font-size: 12px; font-weight: 600; color: var(--primary-dark); white-space: nowrap; }
.link-more:hover { color: var(--primary); }

/* Subjects */
.subjects-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-top: 20px; }
.subject-card { position: relative; text-align: left; padding: 18px 18px 16px; overflow: hidden; display: flex; flex-direction: column; gap: 9px; }
.subject-card::before { content: ""; position: absolute; left: 0; top: 18px; bottom: 18px; width: 3px; border-radius: 0 3px 3px 0; background: var(--c); opacity: 0.85; }
.sub-top { display: flex; align-items: center; justify-content: space-between; }
.sub-title-wrap { display: flex; align-items: center; gap: 8px; }
.sub-code { font-size: 10.5px; font-weight: 700; letter-spacing: 0.06em; color: var(--c-deep); background: var(--c-soft); padding: 2px 7px; border-radius: 6px; }
.sub-name { font-family: var(--font-serif); font-weight: 700; font-size: 15px; color: var(--ink); }
.sub-arrow { width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center; background: var(--surface-2); color: var(--ink-3); transition: all 0.25s; }
.subject-card:hover .sub-arrow { background: var(--c); color: #fff; transform: rotate(45deg); }
.sub-progress-row { display: flex; align-items: baseline; gap: 8px; }
.sub-pct { font-family: var(--font-display); font-size: 30px; font-weight: 600; color: var(--ink); line-height: 1; letter-spacing: -0.02em; }
.sub-pct small { font-size: 14px; opacity: 0.6; margin-left: 1px; }
.sub-desc { font-size: 11px; color: var(--ink-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sub-track { height: 6px; }
.sub-meta { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 11.5px; color: var(--ink-3); }
.sub-meta b { color: var(--ink); }
.sub-weak { color: var(--primary-dark); background: var(--primary-soft); padding: 1px 7px; border-radius: 6px; font-size: 10.5px; max-width: 58%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sub-weak.good { color: var(--green); background: var(--green-soft); }

/* Mid grid */
.mid-grid { display: grid; grid-template-columns: 1.15fr 1fr; gap: 20px; margin-top: 20px; }
.sec-title { font-family: var(--font-serif); font-size: 19px; font-weight: 700; margin-top: 3px; }
.weekly-total { text-align: right; }
.weekly-total b { font-family: var(--font-display); font-size: 30px; font-weight: 600; color: var(--ink); line-height: 1; }
.weekly-total span { display: block; font-size: 11px; color: var(--ink-3); margin-top: 3px; }
.bar-chart { display: flex; align-items: stretch; gap: 10px; height: 178px; margin-top: 18px; padding: 0 2px; }
.bar-col { flex: 1; display: flex; flex-direction: column; align-items: center; min-width: 0; }
.bar-val { height: 18px; font-size: 11px; font-weight: 700; color: var(--ink-3); }
.bar-slot { flex: 1; width: 100%; display: flex; align-items: flex-end; justify-content: center; border-bottom: 1px solid var(--line); padding: 0 4px; }
.bar-fill { width: 100%; max-width: 34px; border-radius: 9px 9px 4px 4px; background: linear-gradient(180deg, rgba(46, 107, 87, 0.55), rgba(46, 107, 87, 0.25)); transition: height 0.8s var(--ease); min-height: 4px; }
.bar-col.today .bar-fill { background: linear-gradient(180deg, #d9623b, #e9a177); }
.bar-col.today .bar-val { color: var(--primary-dark); }
.bar-label { margin-top: 8px; font-size: 11.5px; color: var(--ink-3); }
.bar-col.today .bar-label { color: var(--ink); font-weight: 700; }
.bar-date { font-size: 10px; color: var(--muted); }
.weekly-foot { display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; margin-top: 16px; padding-top: 14px; border-top: 1px dashed var(--line); }
.weekly-goal { flex: 1; max-width: 340px; color: var(--ink-2); }
.weekly-goal b { color: var(--ink); }
.weekly-note { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ink-3); white-space: nowrap; }
.weekly-note svg { color: var(--primary); }
.weekly-note b { color: var(--ink); }

.recent-list { margin-top: 14px; display: flex; flex-direction: column; }
.recent-item { display: flex; align-items: center; gap: 12px; padding: 12px 8px; border-radius: 13px; transition: background 0.2s; }
.recent-item:hover { background: var(--surface-2); }
.recent-item + .recent-item { border-top: 1px dashed var(--line); border-radius: 0 0 13px 13px; }
.recent-ico { width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center; flex: none; }
.recent-main { flex: 1; min-width: 0; }
.recent-title { font-size: 13.5px; font-weight: 600; color: var(--ink); }
.recent-sub { margin-top: 2px; font-size: 11.5px; color: var(--ink-3); }
.recent-score { text-align: right; flex: none; display: flex; flex-direction: column; align-items: flex-end; gap: 1px; }
.score-num { font-family: var(--font-display); font-size: 22px; font-weight: 600; color: var(--ink); line-height: 1; }
.score-num small { font-size: 11px; color: var(--muted); font-weight: 500; margin-left: 1px; }
.score-pct { font-size: 10.5px; font-weight: 700; color: var(--green); }

/* Bottom */
.bottom-grid { display: grid; grid-template-columns: 1.15fr 1fr; gap: 20px; margin-top: 20px; align-items: start; }
.weak-list { margin-top: 14px; display: flex; flex-direction: column; gap: 4px; }
.weak-item { display: flex; align-items: center; gap: 12px; padding: 10px 6px; border-radius: 12px; transition: background 0.2s; }
.weak-item:hover { background: var(--surface-2); }
.weak-rank { font-family: var(--font-display); font-size: 15px; font-weight: 600; color: var(--muted); width: 22px; flex: none; }
.weak-main { flex: 1; min-width: 0; }
.weak-name { font-size: 13.5px; font-weight: 600; color: var(--ink); }
.weak-meta { font-size: 11.5px; color: var(--ink-3); white-space: nowrap; }
.weak-meta b { color: var(--primary-dark); }
.weak-track { height: 5px; margin-top: 7px; }
.weak-go { width: 30px; height: 30px; border-radius: 10px; display: grid; place-items: center; color: var(--primary-dark); background: var(--primary-soft); flex: none; transition: transform 0.2s, background 0.2s; }
.weak-go:hover { background: var(--primary); color: #fff; transform: scale(1.06); }
.weak-empty { display: flex; align-items: center; gap: 14px; padding: 18px 4px 10px; color: var(--ink-3); font-size: 12.5px; }
.weak-empty b { display: block; color: var(--ink); font-size: 13.5px; margin-bottom: 3px; }
.empty-dot { width: 44px; height: 44px; border-radius: 14px; background: var(--surface-2); border: 1px solid var(--line); display: grid; place-items: center; color: var(--primary); flex: none; }
.ai-tip { margin-top: 14px; padding: 16px; border-radius: 16px; background: linear-gradient(135deg, var(--surface-2), #f7efe1); border: 1px solid var(--line); }
.ai-tip-head { display: flex; align-items: center; gap: 8px; font-size: 12.5px; }
.ai-avatar { width: 26px; height: 26px; border-radius: 9px; background: var(--ink); color: #f0b07c; display: grid; place-items: center; flex: none; }
.ai-tip-head .tag { margin-left: auto; font-size: 10.5px; padding: 2px 7px; }
.ai-tip p { margin-top: 9px; font-size: 12.5px; line-height: 1.75; color: var(--ink-2); }
.ai-ask { display: flex; align-items: center; gap: 6px; margin-top: 11px; background: var(--surface); border: 1px solid var(--line); border-radius: 999px; padding: 4px 5px 4px 14px; }
.ai-ask input { flex: 1; min-width: 0; border: none; outline: none; background: transparent; font-size: 12.5px; height: 32px; }
.ai-ask button { width: 32px; height: 32px; border-radius: 50%; background: var(--primary); color: #fff; display: grid; place-items: center; flex: none; transition: background 0.2s; }
.ai-ask button:hover { background: var(--primary-dark); }

.rec-list { margin-top: 14px; display: flex; flex-direction: column; gap: 10px; }
.rec-item { display: flex; align-items: center; gap: 12px; padding: 10px; border-radius: 15px; border: 1px solid transparent; transition: all 0.25s var(--ease); }
.rec-item:hover { background: var(--surface-2); border-color: var(--line); }
.rec-cover { position: relative; width: 76px; height: 62px; border-radius: 12px; flex: none; overflow: hidden; display: grid; place-items: center; color: #fff; }
.rec-index { position: absolute; left: 6px; top: 1px; font-family: var(--font-display); font-size: 24px; font-weight: 600; font-style: italic; opacity: 0.32; }
.rec-play { position: relative; z-index: 1; opacity: 0.92; }
.rec-main { flex: 1; min-width: 0; }
.rec-tags { display: flex; align-items: center; gap: 5px; margin-bottom: 4px; }
.rec-tags .tag { padding: 1px 6px; font-size: 10px; }
.rec-title { font-size: 13px; font-weight: 600; line-height: 1.45; color: var(--ink); }
.rec-sub { margin-top: 3px; font-size: 11px; color: var(--ink-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rec-arrow { color: var(--muted); flex: none; }
.rec-foot { display: flex; align-items: center; gap: 8px; margin-top: 12px; padding-top: 12px; border-top: 1px dashed var(--line); font-size: 11.5px; color: var(--ink-3); }
.rec-foot svg { color: var(--primary); flex: none; }
.rec-foot span { flex: 1; }

@media (max-width: 1240px) {
  .subjects-grid { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 1120px) {
  .hero-grid, .mid-grid, .bottom-grid { grid-template-columns: 1fr; }
  .hero-card { min-height: 0; }
}
@media (max-width: 720px) {
  .hero-card { flex-direction: column; padding: 24px 22px; }
  .hero-days { font-size: 70px; }
  .hero-side { flex-direction: row; justify-content: flex-start; gap: 24px; }
  .hero-watermark { font-size: 120px; top: auto; bottom: -20px; right: -10px; }
  .subjects-grid { grid-template-columns: 1fr; }
  .weekly-foot { flex-direction: column; align-items: stretch; gap: 12px; }
  .bar-chart { gap: 6px; height: 160px; }
  .head-actions { width: 100%; }
}
</style>
