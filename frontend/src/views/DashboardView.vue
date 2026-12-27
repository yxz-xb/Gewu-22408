<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight, ArrowUpRight, CalendarDays, Check, Clock3, Flame, Sparkles, Target, PlayCircle,
  FileText, ChevronRight, BrainCircuit, BookOpen, AlertCircle, RefreshCw, Loader2, Route as RouteIcon,
  RotateCcw, BookMarked,
} from 'lucide-vue-next'
import api from '@/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { SUBJECTS, subjectMeta } from '@/utils/subjects'
import { formatDate, formatMinutes, greetingByHour, greetingEn, weekdayCn, percent } from '@/utils/format'
import ProgressRing from '@/components/ProgressRing.vue'
import SubjectBadge from '@/components/SubjectBadge.vue'
import EmptyState from '@/components/EmptyState.vue'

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
const isNewUser = computed(() =>
  !stats.value.questionsDone && !stats.value.completedPapers && !stats.value.routeDone
  && !stats.value.completedVideos && !stats.value.studyDays,
)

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
                <PlayCircle :size="17" /> {{ isNewUser ? '开始今日学习' : '继续学习' }}
              </button>
              <button class="btn hero-ghost" @click="router.push('/papers')">
                <FileText :size="16" /> 开始一套真题
              </button>
            </div>
          </div>

          <div class="hero-side">
            <div class="hero-side-panel">
              <ProgressRing :value="overallProgress" :size="126" :stroke="7" color="#E9A36C" track="rgba(244,239,226,.12)">
                <span class="hero-ring-num display">{{ overallProgress }}<small>%</small></span>
                <span class="hero-ring-label">全科进度</span>
              </ProgressRing>
              <div class="hero-side-stats">
                <div><b class="latin">{{ stats.streak }}</b><span>连续学习天数</span></div>
                <div><b class="latin">{{ Math.round(stats.totalMinutes / 60) }}<small>h</small></b><span>累计投入</span></div>
              </div>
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

      <!-- 今日待复习（间隔复习调度） -->
      <section v-if="stats.dueReviews" class="review-strip card">
        <div class="review-main">
          <span class="review-ico"><RotateCcw :size="18" /></span>
          <div>
            <b>今日待复习 {{ stats.dueReviews }} 项</b>
            <span>按 1—2—4—7—15—30 天间隔安排：错题 {{ stats.wrongDue || 0 }} 道 · 生词 {{ stats.vocabDue || 0 }} 个</span>
          </div>
        </div>
        <div class="review-actions">
          <button v-if="stats.wrongDue" class="btn btn-soft btn-sm" @click="router.push('/wrongs')">
            <RotateCcw :size="14" /> 复习错题
          </button>
          <button v-if="stats.vocabDue" class="btn btn-soft btn-sm" @click="router.push({ path: '/notes', query: { tab: 'vocab' } })">
            <BookMarked :size="14" /> 复习生词
          </button>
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
          <div v-if="!stats.weekMinutes" class="weekly-empty-tip">
            <Sparkles :size="14" /> 还没有学习记录，完成任意任务后这里会出现你的 7 日节奏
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

/* ==========================================================================
   v4 视觉与布局重构：更克制的编辑式学习工作台
   ========================================================================== */
.dash-skeleton { display: flex; flex-direction: column; gap: 18px; }
.dash-head { margin-bottom: 22px; align-items: flex-end; }
.dash-head h1 { color: var(--ink); }
.head-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.head-actions .chip { height: 36px; background: var(--surface); }

/* Hero */
.hero-grid > *,
.mid-grid > *,
.bottom-grid > * { min-width: 0; }
.hero-grid { display: grid; grid-template-columns: 1.55fr 1fr; gap: 18px; align-items: stretch; }
.hero-card {
  position: relative;
  overflow: hidden;
  border-radius: 20px;
  padding: 28px 30px;
  color: #f6f1e5;
  background:
    radial-gradient(520px 300px at 95% 0%, rgba(201, 79, 45, 0.26), transparent 65%),
    radial-gradient(420px 280px at 0% 100%, rgba(60, 124, 101, 0.22), transparent 65%),
    linear-gradient(140deg, #1b302a 0%, #111d19 100%);
  border: 1px solid rgba(244, 239, 226, 0.06);
  box-shadow: 0 26px 60px -34px rgba(15, 28, 24, 0.7);
  display: flex;
  justify-content: space-between;
  gap: 24px;
  min-height: 300px;
}
.hero-grid-bg {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(244, 239, 226, 0.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(244, 239, 226, 0.04) 1px, transparent 1px);
  background-size: 44px 44px;
  mask-image: radial-gradient(ellipse at 40% 40%, black 12%, transparent 78%);
}
.hero-glow {
  position: absolute;
  width: 300px;
  height: 300px;
  right: -90px;
  bottom: -140px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(233, 163, 108, 0.16), transparent 68%);
}
.hero-main { position: relative; z-index: 2; flex: 1; min-width: 0; display: flex; flex-direction: column; }
.hero-kicker { display: inline-flex; align-items: center; gap: 8px; font-size: 11.5px; font-weight: 600; letter-spacing: 0.08em; color: rgba(246, 241, 229, 0.68); }
.hero-count { display: flex; align-items: baseline; gap: 10px; margin-top: 12px; }
.hero-days { font-size: 86px; font-weight: 600; line-height: 0.92; letter-spacing: -0.04em; color: #fbf6ea; font-variation-settings: "SOFT" 0, "WONK" 1; }
.hero-unit { font-family: var(--font-serif); font-size: 19px; font-weight: 600; color: #e9a56c; }
.hero-target { display: flex; align-items: center; gap: 7px; margin-top: 8px; font-size: 12.5px; color: rgba(246, 241, 229, 0.78); }
.hero-target svg { color: #e59a65; flex: none; }
.hero-progress { margin-top: auto; padding-top: 20px; max-width: 440px; }
.hero-progress .row-between { font-size: 12px; color: rgba(246, 241, 229, 0.66); }
.hero-progress b { color: #fbf6ea; font-size: 13px; }
.hero-bar { height: 6px; border-radius: 99px; background: rgba(244, 239, 226, 0.13); margin-top: 8px; overflow: hidden; }
.hero-bar span { display: block; height: 100%; border-radius: 99px; background: linear-gradient(90deg, #d35e37, #eeb07e); transition: width 0.9s var(--ease); }
.hero-progress-sub { margin-top: 7px; font-size: 11px; color: rgba(246, 241, 229, 0.46); }
.hero-actions { display: flex; align-items: center; gap: 9px; margin-top: 18px; flex-wrap: wrap; }
.hero-ghost { background: rgba(244, 239, 226, 0.07); color: #f6f1e5; border-color: rgba(244, 239, 226, 0.16); }
.hero-ghost:hover { background: rgba(244, 239, 226, 0.13); }
.hero-side { position: relative; z-index: 2; display: flex; align-items: center; justify-content: center; flex: none; }
.hero-side-panel {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  padding: 18px 20px;
  border-radius: 16px;
  background: rgba(244, 239, 226, 0.055);
  border: 1px solid rgba(244, 239, 226, 0.11);
}
.hero-ring-num { font-family: var(--font-display); font-size: 28px; font-weight: 600; color: #fbf6ea; line-height: 1; }
.hero-ring-num small { font-size: 13px; opacity: 0.7; }
.hero-ring-label { margin-top: 4px; font-size: 10px; color: rgba(246, 241, 229, 0.52); letter-spacing: 0.08em; }
.hero-side-stats { display: flex; gap: 20px; text-align: center; padding-top: 12px; border-top: 1px solid rgba(244, 239, 226, 0.1); width: 100%; justify-content: center; }
.hero-side-stats b { display: block; font-family: var(--font-display); font-size: 19px; font-weight: 600; color: #fbf6ea; line-height: 1.1; }
.hero-side-stats b small { font-size: 10.5px; opacity: 0.65; margin-left: 1px; }
.hero-side-stats span { font-size: 10px; color: rgba(246, 241, 229, 0.48); white-space: nowrap; }

/* Today plan */
.today-card { padding: 22px 22px 16px; display: flex; flex-direction: column; border-radius: 18px; }
.today-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.today-title { font-family: var(--font-serif); font-size: 21px; font-weight: 700; margin-top: 4px; }
.today-date { font-size: 11.5px; color: var(--ink-3); margin-top: 2px; }
.today-meta { display: flex; gap: 12px; flex-wrap: wrap; margin-top: 12px; font-size: 11.5px; color: var(--ink-3); }
.today-meta span { display: inline-flex; align-items: center; gap: 5px; }
.today-meta b { color: var(--ink); font-weight: 800; }
.plan-list { margin-top: 10px; flex: 1; display: flex; flex-direction: column; gap: 4px; }
.plan-item { display: flex; align-items: center; gap: 9px; padding: 8px 8px 8px 9px; border-radius: 10px; border: 1px solid transparent; transition: background 0.2s, border-color 0.2s; }
.plan-item:hover { background: var(--surface-2); border-color: var(--line); }
.plan-item.done .plan-title { text-decoration: line-through; color: var(--muted); }
.plan-item.done .plan-sub { opacity: 0.65; }
.plan-check { width: 20px; height: 20px; border-radius: 6px; border: 1.5px solid var(--line-strong); display: grid; place-items: center; flex: none; color: #fff; transition: all 0.2s; background: var(--surface); }
.plan-item.done .plan-check { background: var(--green); border-color: var(--green); }
.plan-check:hover { border-color: var(--green); }
.plan-body { flex: 1; min-width: 0; text-align: left; display: flex; flex-direction: column; gap: 1px; }
.plan-title { font-size: 12.5px; font-weight: 600; color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.plan-sub { font-size: 10.5px; color: var(--ink-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.plan-min { font-size: 11px; color: var(--muted); flex: none; }
.plan-go { color: var(--muted); display: grid; place-items: center; width: 24px; height: 24px; border-radius: 7px; flex: none; }
.plan-go:hover { background: var(--surface-3); color: var(--ink); }
.today-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 8px; padding-top: 11px; border-top: 1px dashed var(--line); font-size: 11px; color: var(--ink-3); }
.today-foot b { color: var(--ink); }
.link-more { display: inline-flex; align-items: center; gap: 3px; font-size: 12px; font-weight: 600; color: var(--primary-dark); white-space: nowrap; }
.link-more:hover { color: var(--primary); }

/* Subjects */
.subjects-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-top: 18px; }
.subject-card { position: relative; text-align: left; padding: 17px 17px 15px; overflow: hidden; display: flex; flex-direction: column; gap: 9px; border-radius: 16px; }
.subject-card::before { content: ""; position: absolute; left: 0; top: 16px; bottom: 16px; width: 3px; border-radius: 0 3px 3px 0; background: var(--c); opacity: 0.85; }
.sub-top { display: flex; align-items: center; justify-content: space-between; }
.sub-title-wrap { display: flex; align-items: center; gap: 7px; }
.sub-code { font-size: 10px; font-weight: 700; letter-spacing: 0.06em; color: var(--c-deep); background: var(--c-soft); padding: 2px 6px; border-radius: 5px; }
.sub-name { font-family: var(--font-serif); font-weight: 700; font-size: 14.5px; color: var(--ink); }
.sub-arrow { width: 26px; height: 26px; border-radius: 8px; display: grid; place-items: center; background: var(--surface-2); color: var(--ink-3); transition: all 0.22s; }
.subject-card:hover .sub-arrow { background: var(--c); color: #fff; }
.sub-progress-row { display: flex; align-items: baseline; gap: 8px; }
.sub-pct { font-family: var(--font-display); font-size: 29px; font-weight: 600; color: var(--ink); line-height: 1; letter-spacing: -0.02em; }
.sub-pct small { font-size: 13px; opacity: 0.6; margin-left: 1px; }
.sub-desc { font-size: 10.5px; color: var(--ink-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sub-track { height: 5px; }
.sub-meta { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 11px; color: var(--ink-3); }
.sub-meta b { color: var(--ink); }
.sub-weak { color: var(--primary-dark); background: var(--primary-soft); padding: 1px 6px; border-radius: 5px; font-size: 10px; max-width: 58%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.sub-weak.good { color: var(--green); background: var(--green-soft); }

/* Mid grid */
.mid-grid { display: grid; grid-template-columns: 1.15fr 1fr; gap: 18px; margin-top: 18px; }
.sec-title { font-family: var(--font-serif); font-size: 18px; font-weight: 700; margin-top: 3px; }
.weekly-card, .recent-card, .weak-card, .videos-card { border-radius: 18px; }
.weekly-total { text-align: right; }
.weekly-total b { font-family: var(--font-display); font-size: 28px; font-weight: 600; color: var(--ink); line-height: 1; }
.weekly-total span { display: block; font-size: 10.5px; color: var(--ink-3); margin-top: 3px; }
.bar-chart { display: flex; align-items: stretch; gap: 9px; height: 170px; margin-top: 16px; padding: 0 2px; }
.bar-col { flex: 1; display: flex; flex-direction: column; align-items: center; min-width: 0; }
.bar-val { height: 17px; font-size: 10.5px; font-weight: 700; color: var(--ink-3); }
.bar-slot { flex: 1; width: 100%; display: flex; align-items: flex-end; justify-content: center; border-bottom: 1px solid var(--line); padding: 0 4px; }
.bar-fill { width: 100%; max-width: 30px; border-radius: 7px 7px 3px 3px; background: linear-gradient(180deg, rgba(35, 92, 74, 0.6), rgba(35, 92, 74, 0.24)); transition: height 0.8s var(--ease); min-height: 4px; }
.bar-col.today .bar-fill { background: linear-gradient(180deg, #c94f2d, #e9a177); }
.bar-col.today .bar-val { color: var(--primary-dark); }
.bar-label { margin-top: 7px; font-size: 11px; color: var(--ink-3); }
.bar-col.today .bar-label { color: var(--ink); font-weight: 700; }
.bar-date { font-size: 9.5px; color: var(--muted); }
.weekly-foot { display: flex; align-items: flex-end; justify-content: space-between; gap: 20px; margin-top: 14px; padding-top: 13px; border-top: 1px dashed var(--line); }
.weekly-goal { flex: 1; max-width: 340px; color: var(--ink-2); }
.weekly-goal b { color: var(--ink); }
.weekly-note { display: inline-flex; align-items: center; gap: 6px; font-size: 11.5px; color: var(--ink-3); white-space: nowrap; }
.weekly-note svg { color: var(--primary); }
.weekly-note b { color: var(--ink); }

.recent-list { margin-top: 12px; display: flex; flex-direction: column; }
.recent-item { display: flex; align-items: center; gap: 11px; padding: 10px 8px; border-radius: 10px; transition: background 0.2s; }
.recent-item:hover { background: var(--surface-2); }
.recent-item + .recent-item { border-top: 1px dashed var(--line); border-radius: 0 0 10px 10px; }
.recent-ico { width: 36px; height: 36px; border-radius: 10px; display: grid; place-items: center; flex: none; }
.recent-main { flex: 1; min-width: 0; }
.recent-title { font-size: 13px; font-weight: 600; color: var(--ink); }
.recent-sub { margin-top: 2px; font-size: 11px; color: var(--ink-3); }
.recent-score { text-align: right; flex: none; display: flex; flex-direction: column; align-items: flex-end; gap: 1px; }
.score-num { font-family: var(--font-display); font-size: 21px; font-weight: 600; color: var(--ink); line-height: 1; }
.score-num small { font-size: 10.5px; color: var(--muted); font-weight: 500; margin-left: 1px; }
.score-pct { font-size: 10px; font-weight: 700; color: var(--green); }

/* Bottom */
.bottom-grid { display: grid; grid-template-columns: 1.15fr 1fr; gap: 18px; margin-top: 18px; align-items: start; }
.weak-list { margin-top: 12px; display: flex; flex-direction: column; gap: 3px; }
.weak-item { display: flex; align-items: center; gap: 11px; padding: 9px 6px; border-radius: 10px; transition: background 0.2s; }
.weak-item:hover { background: var(--surface-2); }
.weak-rank { font-family: var(--font-display); font-size: 14px; font-weight: 600; color: var(--muted); width: 21px; flex: none; }
.weak-main { flex: 1; min-width: 0; }
.weak-name { font-size: 13px; font-weight: 600; color: var(--ink); }
.weak-meta { font-size: 11px; color: var(--ink-3); white-space: nowrap; }
.weak-meta b { color: var(--primary-dark); }
.weak-track { height: 5px; margin-top: 7px; }
.weak-go { width: 29px; height: 29px; border-radius: 9px; display: grid; place-items: center; color: var(--primary-dark); background: var(--primary-soft); flex: none; transition: transform 0.2s, background 0.2s; }
.weak-go:hover { background: var(--primary); color: #fff; transform: scale(1.05); }
.weak-empty { display: flex; align-items: center; gap: 13px; padding: 16px 4px 10px; color: var(--ink-3); font-size: 12.5px; }
.weak-empty b { display: block; color: var(--ink); font-size: 13px; margin-bottom: 3px; }
.empty-dot { width: 42px; height: 42px; border-radius: 12px; background: var(--surface-2); border: 1px solid var(--line); display: grid; place-items: center; color: var(--primary); flex: none; }
.ai-tip { margin-top: 13px; padding: 15px; border-radius: 13px; background: linear-gradient(135deg, var(--surface-2), #f8f1e6); border: 1px solid var(--line); }
.ai-tip-head { display: flex; align-items: center; gap: 8px; font-size: 12.5px; }
.ai-avatar { width: 25px; height: 25px; border-radius: 8px; background: var(--green-deep); color: #e9a56c; display: grid; place-items: center; flex: none; }
.ai-tip-head .tag { margin-left: auto; font-size: 10px; padding: 2px 6px; }
.ai-tip p { margin-top: 8px; font-size: 12.5px; line-height: 1.75; color: var(--ink-2); }
.ai-ask { display: flex; align-items: center; gap: 6px; margin-top: 10px; background: var(--surface); border: 1px solid var(--line); border-radius: 10px; padding: 3px 4px 3px 12px; }
.ai-ask input { flex: 1; min-width: 0; border: none; outline: none; background: transparent; font-size: 12px; height: 30px; }
.ai-ask button { width: 30px; height: 30px; border-radius: 8px; background: var(--primary); color: #fff; display: grid; place-items: center; flex: none; transition: background 0.2s; }
.ai-ask button:hover { background: var(--primary-dark); }

.rec-list { margin-top: 12px; display: flex; flex-direction: column; gap: 8px; }
.rec-item { display: flex; align-items: center; gap: 11px; padding: 9px; border-radius: 12px; border: 1px solid transparent; transition: all 0.22s var(--ease); }
.rec-item:hover { background: var(--surface-2); border-color: var(--line); }
.rec-cover { position: relative; width: 72px; height: 58px; border-radius: 10px; flex: none; overflow: hidden; display: grid; place-items: center; color: #fff; }
.rec-index { position: absolute; left: 6px; top: 1px; font-family: var(--font-display); font-size: 22px; font-weight: 600; font-style: italic; opacity: 0.32; }
.rec-play { position: relative; z-index: 1; opacity: 0.92; }
.rec-main { flex: 1; min-width: 0; }
.rec-tags { display: flex; align-items: center; gap: 5px; margin-bottom: 4px; }
.rec-tags .tag { padding: 1px 6px; font-size: 10px; }
.rec-title { font-size: 12.5px; font-weight: 600; line-height: 1.45; color: var(--ink); }
.rec-sub { margin-top: 3px; font-size: 10.5px; color: var(--ink-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rec-arrow { color: var(--muted); flex: none; }
.rec-foot { display: flex; align-items: center; gap: 8px; margin-top: 10px; padding-top: 11px; border-top: 1px dashed var(--line); font-size: 11px; color: var(--ink-3); }
.rec-foot svg { color: var(--primary); flex: none; }
.rec-foot span { flex: 1; }

@media (max-width: 1240px) {
  .subjects-grid { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 1120px) {
  .hero-grid, .mid-grid, .bottom-grid { grid-template-columns: 1fr; }
  .hero-card { min-height: 0; }
  .hero-progress { margin-top: 20px; }
}
@media (max-width: 720px) {
  .hero-card { flex-direction: column; padding: 22px 20px; }
  .hero-days { font-size: 68px; }
  .hero-side { justify-content: flex-start; }
  .hero-side-panel { flex-direction: row; width: 100%; justify-content: flex-start; }
  .hero-side-stats { border-top: none; border-left: 1px solid rgba(244, 239, 226, 0.1); padding: 0 0 0 18px; width: auto; }
  .subjects-grid { grid-template-columns: 1fr; }
  .weekly-foot { flex-direction: column; align-items: stretch; gap: 12px; }
  .bar-chart { gap: 6px; height: 155px; }
  .head-actions { width: 100%; }
}

/* ==========================================================================
   v5 立体化视觉 & 对称布局
   ========================================================================== */
.hero-card::after {
  content: "22408";
  position: absolute;
  right: -8px;
  bottom: -34px;
  font-family: var(--font-display);
  font-style: italic;
  font-size: 150px;
  font-weight: 600;
  line-height: 1;
  letter-spacing: -0.04em;
  color: rgba(244, 239, 226, 0.045);
  pointer-events: none;
  user-select: none;
  z-index: 1;
}
.weekly-empty-tip {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-top: 8px;
  padding: 8px 10px;
  border-radius: 9px;
  background: var(--surface-2);
  border: 1px dashed var(--line);
  font-size: 11.5px;
  color: var(--ink-3);
}
.weekly-empty-tip svg { color: var(--primary); }

/* 3D 场景与对称网格 */
.hero-grid-bg {
  inset: auto -12% -36% -12%;
  height: 78%;
  background-size: 34px 34px;
  transform: perspective(520px) rotateX(64deg);
  transform-origin: bottom center;
  mask-image: linear-gradient(to top, black 0%, transparent 88%);
  opacity: 0.85;
}
.hero-grid,
.subjects-grid,
.mid-grid,
.bottom-grid { perspective: 1500px; }
.hero-grid > *,
.mid-grid > *,
.bottom-grid > * { min-width: 0; }
.hero-grid { grid-template-columns: 1.58fr 1fr; gap: 20px; align-items: stretch; }
.mid-grid,
.bottom-grid { grid-template-columns: 1fr 1fr; gap: 20px; align-items: stretch; }

/* Hero 3D 层次 */
.hero-card {
  transform-style: preserve-3d;
  transition: transform 0.45s var(--ease), box-shadow 0.45s var(--ease);
  box-shadow:
    0 38px 72px -36px rgba(10, 20, 17, 0.78),
    0 18px 32px -24px rgba(10, 20, 17, 0.55),
    inset 0 1px 0 rgba(255, 250, 240, 0.1);
}
.hero-card:hover {
  transform: translateY(-2px);
  box-shadow:
    0 44px 80px -36px rgba(10, 20, 17, 0.82),
    0 22px 38px -24px rgba(10, 20, 17, 0.58),
    inset 0 1px 0 rgba(255, 250, 240, 0.12);
}
.hero-main { transform: translateZ(16px); }
.hero-side {
  perspective: 900px;
  transform-style: preserve-3d;
}
.hero-side::before {
  content: "";
  position: absolute;
  left: 50%;
  top: 50%;
  width: 230px;
  height: 230px;
  margin: -115px 0 0 -115px;
  border-radius: 50%;
  border: 1px solid rgba(233, 163, 108, 0.28);
  transform: rotateX(66deg) rotateZ(-22deg);
  box-shadow:
    0 0 0 22px rgba(233, 163, 108, 0.05),
    0 0 0 44px rgba(233, 163, 108, 0.028);
  pointer-events: none;
}
.hero-side::after {
  content: "";
  position: absolute;
  right: -6px;
  top: 4px;
  width: 88px;
  height: 88px;
  border-radius: 50%;
  background: radial-gradient(circle at 32% 28%, rgba(255, 224, 190, 0.78), rgba(201, 79, 45, 0.4) 48%, transparent 72%);
  filter: blur(2px);
  opacity: 0.65;
  pointer-events: none;
}
.hero-side-panel {
  position: relative;
  z-index: 2;
  transform: translateZ(34px) rotateY(-5deg);
  background: linear-gradient(145deg, rgba(244, 239, 226, 0.14), rgba(244, 239, 226, 0.045));
  border: 1px solid rgba(244, 239, 226, 0.18);
  box-shadow:
    0 22px 38px -22px rgba(0, 0, 0, 0.65),
    inset 0 1px 0 rgba(255, 255, 255, 0.18),
    inset 0 -1px 0 rgba(0, 0, 0, 0.18);
  backdrop-filter: blur(8px);
}

/* 卡片立体质感 */
.today-card,
.subject-card,
.weekly-card,
.recent-card,
.weak-card,
.videos-card {
  background: linear-gradient(160deg, #fffefa 0%, #fbf7ef 100%);
  border: 1px solid color-mix(in srgb, var(--line) 86%, #fff);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.92),
    0 1px 2px rgba(23, 33, 30, 0.04),
    0 18px 34px -26px rgba(23, 33, 30, 0.34);
  transform-style: preserve-3d;
  transition: transform 0.38s var(--ease), box-shadow 0.38s var(--ease), border-color 0.25s;
}
.today-card:hover,
.weekly-card:hover,
.recent-card:hover,
.weak-card:hover,
.videos-card:hover {
  transform: translateY(-3px) rotateX(1.2deg) rotateY(-1.2deg);
  border-color: var(--line-strong);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.95),
    0 2px 4px rgba(23, 33, 30, 0.04),
    0 28px 46px -28px rgba(23, 33, 30, 0.42);
}
.today-card { padding: 22px 22px 16px; }
.plan-item { transition: background 0.2s, border-color 0.2s, transform 0.2s; }
.plan-item:hover { transform: translateX(2px); }
.plan-check { box-shadow: inset 0 1px 2px rgba(23, 33, 30, 0.08); }

/* 科目卡：更强的 3D 倾斜与彩色辉光 */
.subject-card {
  overflow: hidden;
  border-radius: 18px;
  padding: 18px 18px 16px;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.95),
    0 1px 2px rgba(23, 33, 30, 0.04),
    0 18px 32px -24px color-mix(in srgb, var(--c) 32%, rgba(23, 33, 30, 0.35));
}
.subject-card::after {
  content: "";
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.55), transparent 42%, rgba(255, 255, 255, 0.08));
  opacity: 0;
  transition: opacity 0.35s ease;
  pointer-events: none;
  z-index: 0;
}
.subject-card:hover {
  transform: translateY(-6px) rotateX(4deg) rotateY(-3deg) scale(1.02);
  border-color: color-mix(in srgb, var(--c) 32%, var(--line));
  box-shadow:
    0 30px 48px -26px color-mix(in srgb, var(--c) 45%, rgba(15, 28, 24, 0.35)),
    0 12px 22px -16px rgba(15, 28, 24, 0.28),
    inset 0 1px 0 rgba(255, 255, 255, 0.95);
}
.subject-card:hover::after { opacity: 0.6; }
.subject-card > * { position: relative; z-index: 1; }
.sub-track { box-shadow: inset 0 1px 2px rgba(23, 33, 30, 0.08); }
.sub-pct { text-shadow: 0 6px 14px color-mix(in srgb, var(--c) 22%, transparent); }
.sub-arrow { box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8), 0 4px 8px -6px rgba(23, 33, 30, 0.25); }

/* 中部与底部：等高对称、内容自然撑满 */
.weekly-card,
.recent-card,
.weak-card,
.videos-card { display: flex; flex-direction: column; height: 100%; min-width: 0; }
.weekly-card .bar-chart { flex: 1; height: auto; min-height: 170px; }
.weekly-foot { margin-top: auto; }
.recent-list { flex: 1; display: flex; flex-direction: column; justify-content: space-evenly; }
.recent-item { flex: 0 0 auto; }
.recent-card .empty-state { flex: 1; }
.weak-list { flex: 1; display: flex; flex-direction: column; justify-content: space-evenly; }
.weak-card .weak-empty { flex: 1; }
.weak-card .ai-tip { margin-top: auto; }
.videos-card .rec-list { flex: 1; display: flex; flex-direction: column; justify-content: space-evenly; gap: 8px; }
.rec-item { flex: 0 0 auto; }
.rec-foot { margin-top: auto; }
.rec-cover { box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.25), 0 8px 16px -10px rgba(15, 28, 24, 0.45); }
.recent-ico,
.weak-go,
.empty-dot { box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.65), 0 6px 12px -9px rgba(23, 33, 30, 0.35); }
.ai-tip {
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85), 0 12px 24px -22px rgba(23, 33, 30, 0.35);
}

.review-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  padding: 14px 18px;
  border-radius: 18px;
  background: linear-gradient(135deg, var(--primary-soft), var(--surface) 62%);
  border: 1px solid color-mix(in srgb, var(--primary) 18%, var(--line));
}
.review-main { display: flex; align-items: center; gap: 12px; min-width: 0; }
.review-ico { width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center; background: var(--surface); color: var(--primary-dark); flex: none; box-shadow: var(--shadow-xs); }
.review-main b { display: block; font-family: var(--font-serif); font-size: 14px; color: var(--ink); }
.review-main span { display: block; margin-top: 2px; font-size: 11.5px; color: var(--ink-3); }
.review-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }

@media (max-width: 1120px) {
  .hero-grid,
  .mid-grid,
  .bottom-grid { grid-template-columns: 1fr; }
}
@media (max-width: 640px) {
  .hero-card::after { font-size: 110px; bottom: -22px; }
  .hero-card:hover,
  .today-card:hover,
  .subject-card:hover,
  .weekly-card:hover,
  .recent-card:hover,
  .weak-card:hover,
  .videos-card:hover { transform: none; }
}
</style>
