<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import {
  Trophy, Target, Clock3, CheckCircle2, AlertCircle, ArrowRight, Sparkles, TrendingDown, CalendarDays,
  PlayCircle, Lightbulb, ChevronRight, ShieldCheck, BrainCircuit,
} from 'lucide-vue-next'
import { subjectMeta } from '@/utils/subjects'
import { formatDuration, formatTimer, scoreTone } from '@/utils/format'
import ProgressRing from '@/components/ProgressRing.vue'

const props = defineProps({
  report: { type: Object, required: true },
  result: { type: Object, required: true },
  paper: { type: Object, required: true },
  attempt: { type: Object, default: () => ({}) },
})
const router = useRouter()

const meta = computed(() => subjectMeta(props.paper.subject || '408'))
const ratePct = computed(() => Math.round((props.report.scoreRate || 0) * 100))
const ringColor = computed(() => {
  const tone = scoreTone(props.report.scoreRate || 0)
  return { green: '#2E6B57', gold: '#B8832C', primary: '#C9502C', danger: '#B23A2E' }[tone]
})

function scrollToQuestion(qid) {
  const el = document.getElementById(`review-${qid}`)
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    el.classList.add('flash')
    setTimeout(() => el.classList.remove('flash'), 1600)
  }
}

function levelClass(level) {
  return level === '薄弱' ? 'badge-danger' : level === '待加强' ? 'badge-gold' : 'badge-green'
}
</script>

<template>
  <div class="report">
    <!-- Score hero -->
    <section class="score-hero" :style="{ '--c': meta.color, '--c-deep': meta.deep }">
      <div class="sh-bg" />
      <div class="sh-main">
        <div class="sh-kicker"><Sparkles :size="14" /> AI 成绩报告 · {{ report.scoreLevel }}</div>
        <div class="sh-score-row">
          <span class="sh-score display">{{ result.score }}</span>
          <span class="sh-total">/ {{ result.totalScore }} 分</span>
          <span class="sh-level">{{ report.scoreLevel }}</span>
        </div>
        <p class="sh-summary">{{ report.summary }}</p>
        <div class="sh-meta">
          <span><CheckCircle2 :size="14" /> 答对 {{ result.correctCount }} / {{ result.totalCount }} 题</span>
          <span><Target :size="14" /> 正确率 {{ Math.round((result.accuracy || 0) * 100) }}%</span>
          <span><Clock3 :size="14" /> 用时 {{ formatDuration(result.durationSec) }}</span>
          <span v-if="attempt.submittedAt"><CalendarDays :size="14" /> {{ attempt.submittedAt.slice(0, 10) }}</span>
        </div>
      </div>
      <div class="sh-ring">
        <ProgressRing :value="ratePct" :size="126" :stroke="9" :color="ringColor" track="rgba(244,238,223,.14)">
          <span class="sh-ring-num display">{{ ratePct }}<small>%</small></span>
          <span class="sh-ring-label">得分率</span>
        </ProgressRing>
      </div>
    </section>

    <div class="report-grid">
      <!-- Error points + weak directions -->
      <div class="rep-col">
        <section class="card card-pad rep-card">
          <div class="rc-head">
            <div>
              <div class="kicker no-line">ERROR POINTS</div>
              <h3 class="rc-title">出错点分析</h3>
            </div>
            <span class="badge" :class="report.errorPoints.length ? 'badge-primary' : 'badge-green'">{{ report.errorPoints.length }} 处</span>
          </div>

          <div v-if="!report.errorPoints.length" class="perfect-box">
            <span class="pb-ico"><ShieldCheck :size="24" /></span>
            <div><b>本套全部答对，没有发现出错点</b><p>建议对照解析检查步骤是否完整，并尝试压缩选择题用时。</p></div>
          </div>
          <div v-else class="error-list">
            <div v-for="ep in report.errorPoints" :key="ep.questionId" class="error-item">
              <span class="ei-num display">{{ ep.number }}</span>
              <div class="ei-main">
                <div class="row gap-8 wrap">
                  <b class="ei-kp">{{ ep.knowledgePoint }}</b>
                  <span class="badge badge-primary">{{ ep.errorType }}</span>
                  <span class="ei-ans">你的答案 {{ ep.userAnswer || '未作答' }} → 正确 {{ String(ep.correctAnswer).slice(0, 36) }}{{ String(ep.correctAnswer).length > 36 ? '…' : '' }}</span>
                </div>
                <p class="ei-detail clamp-2">{{ ep.detail }}</p>
              </div>
              <button class="btn btn-soft btn-sm ei-btn" @click="scrollToQuestion(ep.questionId)">看解析 <ChevronRight :size="13" /></button>
            </div>
          </div>
        </section>

        <section class="card card-pad rep-card">
          <div class="rc-head">
            <div>
              <div class="kicker no-line">WEAK DIRECTIONS</div>
              <h3 class="rc-title">薄弱方向</h3>
            </div>
            <span class="small muted">按模块正确率排序</span>
          </div>
          <div class="dir-list">
            <div v-for="d in report.weakDirections" :key="d.name" class="dir-item">
              <div class="dir-top">
                <span class="dir-name">{{ d.name }}</span>
                <span class="row gap-8">
                  <span class="small muted">{{ d.correct }}/{{ d.total }} 题</span>
                  <b class="dir-pct latin" :style="{ color: d.accuracy >= 0.8 ? '#2E6B57' : d.accuracy >= 0.6 ? '#B8832C' : '#C9502C' }">{{ Math.round(d.accuracy * 100) }}%</b>
                  <span class="badge" :class="levelClass(d.level)">{{ d.level }}</span>
                </span>
              </div>
              <div class="progress-track dir-track">
                <span class="progress-fill" :style="{ width: Math.max(4, d.accuracy * 100) + '%', background: d.accuracy >= 0.8 ? '#2E6B57' : d.accuracy >= 0.6 ? '#B8832C' : '#C9502C' }" />
              </div>
              <div v-if="d.wrongNumbers?.length" class="dir-wrong">错题：第 {{ d.wrongNumbers.join('、') }} 题</div>
            </div>
          </div>
        </section>
      </div>

      <!-- Weak points + videos -->
      <div class="rep-col">
        <section class="card card-pad rep-card">
          <div class="rc-head">
            <div>
              <div class="kicker no-line">KNOWLEDGE GAPS</div>
              <h3 class="rc-title">知识漏洞</h3>
            </div>
            <span class="small muted">按掌握度从低到高</span>
          </div>
          <div v-if="report.weakPoints.length" class="wp-list">
            <div v-for="(w, i) in report.weakPoints" :key="w.name" class="wp-item">
              <span class="wp-rank latin">{{ String(i + 1).padStart(2, '0') }}</span>
              <div class="wp-main">
                <div class="row-between">
                  <b class="wp-name">{{ w.name }}</b>
                  <span class="wp-stat"><b class="latin">{{ Math.round(w.accuracy * 100) }}%</b> · 错 {{ w.wrongCount }}/{{ w.total }}</span>
                </div>
                <div class="progress-track wp-track"><span class="progress-fill" :style="{ width: Math.max(5, w.accuracy * 100) + '%', background: w.accuracy < 0.5 ? '#C9502C' : '#B8832C' }" /></div>
                <div class="wp-nums">涉及第 {{ w.numbers.join('、') }} 题</div>
              </div>
            </div>
          </div>
          <div v-else class="perfect-box small-box">
            <span class="pb-ico"><CheckCircle2 :size="20" /></span>
            <div><b>暂无明显知识漏洞</b><p>继续保持，并在下一套题中验证稳定性。</p></div>
          </div>
        </section>

        <section class="card card-pad rep-card">
          <div class="rc-head">
            <div>
              <div class="kicker no-line">RECOMMENDED</div>
              <h3 class="rc-title">推荐回看的精讲</h3>
            </div>
          </div>
          <div v-if="report.recommendedVideos.length" class="rv-list">
            <button v-for="v in report.recommendedVideos" :key="v.videoId" class="rv-item" @click="router.push(`/videos/${v.videoId}`)">
              <span class="rv-ico" :style="{ background: meta.soft, color: meta.deep }"><PlayCircle :size="19" /></span>
              <span class="rv-main">
                <b class="rv-title clamp-2">{{ v.title }}</b>
                <span class="rv-reason">{{ v.reason }}</span>
              </span>
              <ArrowRight :size="15" class="rv-arrow" />
            </button>
          </div>
          <div v-else class="perfect-box small-box">
            <span class="pb-ico"><PlayCircle :size="20" /></span>
            <div><b>本套暂无必须回看的视频</b><p>可以前往视频精讲，选择下一阶段的课程继续学习。</p></div>
          </div>
          <button class="btn btn-soft btn-sm btn-block mt-12" @click="router.push('/videos')">浏览全部视频精讲 <ArrowRight :size="14" /></button>
        </section>
      </div>
    </div>

    <!-- Suggestions + study plan -->
    <div class="report-bottom">
      <section class="card card-pad rep-card">
        <div class="rc-head">
          <div>
            <div class="kicker no-line">AI ADVICE</div>
            <h3 class="rc-title">提分建议</h3>
          </div>
          <span class="ai-chip"><Sparkles :size="13" /> 基于本次作答生成</span>
        </div>
        <ol class="sug-list">
          <li v-for="(s, i) in report.suggestions" :key="i">
            <span class="sug-num latin">{{ String(i + 1).padStart(2, '0') }}</span>
            <p>{{ s }}</p>
          </li>
        </ol>
      </section>

      <section class="card card-pad rep-card">
        <div class="rc-head">
          <div>
            <div class="kicker no-line">3-DAY PLAN</div>
            <h3 class="rc-title">三天补强计划</h3>
          </div>
          <span class="small muted">可直接执行</span>
        </div>
        <div class="plan-list">
          <div v-for="(p, i) in report.studyPlan" :key="i" class="plan-item">
            <span class="pi-day">{{ p.day }}</span>
            <div class="pi-main">
              <b class="pi-focus">{{ p.focus }}</b>
              <p class="pi-task">{{ p.task }}</p>
            </div>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.report { display: flex; flex-direction: column; gap: 18px; }
.score-hero { position: relative; overflow: hidden; display: flex; align-items: center; justify-content: space-between; gap: 24px; padding: 28px 30px; border-radius: var(--radius-lg); color: #f6efe1; background: radial-gradient(520px 300px at 95% 0%, color-mix(in srgb, var(--c) 40%, transparent), transparent 68%), linear-gradient(140deg, #1b2f29, #12201c); box-shadow: 0 26px 56px -32px rgba(15, 28, 24, 0.65); }
.sh-bg { position: absolute; inset: 0; background-image: radial-gradient(rgba(244, 238, 223, 0.07) 0.7px, transparent 0.7px); background-size: 18px 18px; opacity: 0.5; pointer-events: none; }
.sh-main { position: relative; z-index: 1; flex: 1; min-width: 0; }
.sh-kicker { display: inline-flex; align-items: center; gap: 6px; font-size: 11.5px; font-weight: 600; letter-spacing: 0.08em; color: #e9b07c; }
.sh-score-row { display: flex; align-items: baseline; gap: 8px; margin-top: 8px; flex-wrap: wrap; }
.sh-score { font-family: var(--font-display); font-size: 66px; font-weight: 600; line-height: 0.95; color: #fbf5e8; letter-spacing: -0.03em; }
.sh-total { font-size: 15px; color: rgba(246, 239, 225, 0.65); }
.sh-level { margin-left: 8px; font-size: 11.5px; font-weight: 700; padding: 4px 11px; border-radius: 99px; background: rgba(246, 239, 225, 0.12); border: 1px solid rgba(246, 239, 225, 0.16); color: #fbf5e8; }
.sh-summary { margin-top: 12px; max-width: 720px; font-size: 13px; line-height: 1.85; color: rgba(246, 239, 225, 0.78); }
.sh-meta { display: flex; flex-wrap: wrap; gap: 7px 18px; margin-top: 14px; font-size: 12px; color: rgba(246, 239, 225, 0.68); }
.sh-meta span { display: inline-flex; align-items: center; gap: 5px; }
.sh-meta svg { color: #e9b07c; }
.sh-ring { position: relative; z-index: 1; flex: none; }
.sh-ring-num { font-family: var(--font-display); font-size: 30px; font-weight: 600; color: #fbf5e8; line-height: 1; }
.sh-ring-num small { font-size: 13px; opacity: 0.65; }
.sh-ring-label { margin-top: 4px; font-size: 10px; color: rgba(246, 239, 225, 0.55); letter-spacing: 0.06em; }

.report-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; align-items: start; }
.rep-col { display: flex; flex-direction: column; gap: 18px; min-width: 0; }
.rep-card { padding: 20px 22px; }
.rc-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; margin-bottom: 14px; }
.rc-title { font-family: var(--font-serif); font-size: 18px; font-weight: 800; color: var(--ink); margin-top: 2px; }
.ai-chip { display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; font-weight: 600; color: var(--primary-dark); background: var(--primary-soft); padding: 4px 8px; border-radius: 7px; white-space: nowrap; }

.perfect-box { display: flex; align-items: center; gap: 12px; padding: 16px; border-radius: 14px; background: linear-gradient(135deg, #eaf4ee, #f8f5ea); border: 1px solid rgba(46, 107, 87, 0.2); }
.pb-ico { width: 44px; height: 44px; border-radius: 13px; background: var(--green); color: #fff; display: grid; place-items: center; flex: none; }
.perfect-box b { display: block; font-size: 13.5px; color: var(--ink); }
.perfect-box p { margin-top: 2px; font-size: 12px; line-height: 1.65; color: var(--ink-3); }
.small-box { padding: 13px; }
.small-box .pb-ico { width: 38px; height: 38px; border-radius: 11px; }

.error-list { display: flex; flex-direction: column; }
.error-item { display: flex; align-items: flex-start; gap: 11px; padding: 12px 4px; }
.error-item + .error-item { border-top: 1px dashed var(--line); }
.ei-num { font-family: var(--font-display); font-size: 22px; font-weight: 600; color: var(--primary); line-height: 1.2; width: 28px; flex: none; }
.ei-main { flex: 1; min-width: 0; }
.ei-kp { font-size: 13.5px; font-weight: 700; color: var(--ink); }
.ei-ans { font-size: 11px; color: var(--ink-3); }
.ei-detail { margin-top: 4px; font-size: 12px; line-height: 1.65; color: var(--ink-3); }
.ei-btn { flex: none; margin-top: 2px; }

.dir-list { display: flex; flex-direction: column; gap: 14px; }
.dir-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
.dir-name { font-size: 13.5px; font-weight: 700; color: var(--ink); }
.dir-pct { font-size: 13px; font-weight: 800; }
.dir-track { height: 6px; margin-top: 7px; }
.dir-wrong { margin-top: 5px; font-size: 11px; color: var(--ink-3); }

.wp-list { display: flex; flex-direction: column; gap: 4px; }
.wp-item { display: flex; align-items: flex-start; gap: 10px; padding: 9px 4px; }
.wp-item + .wp-item { border-top: 1px dashed var(--line); }
.wp-rank { font-family: var(--font-display); font-size: 14px; font-weight: 600; color: var(--muted); width: 22px; flex: none; padding-top: 2px; }
.wp-main { flex: 1; min-width: 0; }
.wp-name { font-size: 13px; font-weight: 600; color: var(--ink); }
.wp-stat { font-size: 11.5px; color: var(--ink-3); white-space: nowrap; }
.wp-stat b { color: var(--primary-dark); }
.wp-track { height: 5px; margin-top: 6px; }
.wp-nums { margin-top: 4px; font-size: 10.5px; color: var(--muted); }

.rv-list { display: flex; flex-direction: column; gap: 8px; }
.rv-item { display: flex; align-items: center; gap: 10px; padding: 9px 10px; border-radius: 13px; border: 1px solid var(--line); background: var(--surface-2); text-align: left; transition: all 0.2s; }
.rv-item:hover { border-color: var(--primary); background: var(--primary-soft); }
.rv-ico { width: 36px; height: 36px; border-radius: 11px; display: grid; place-items: center; flex: none; }
.rv-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.rv-title { font-size: 12.5px; font-weight: 600; line-height: 1.45; color: var(--ink); }
.rv-reason { font-size: 10.5px; color: var(--ink-3); line-height: 1.5; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.rv-arrow { color: var(--muted); flex: none; }

.report-bottom { display: grid; grid-template-columns: 1.15fr 1fr; gap: 18px; align-items: start; }
.sug-list { display: flex; flex-direction: column; gap: 11px; }
.sug-list li { display: flex; align-items: flex-start; gap: 10px; }
.sug-num { font-family: var(--font-display); font-size: 14px; font-weight: 600; color: var(--primary); flex: none; width: 24px; padding-top: 1px; }
.sug-list p { font-size: 13px; line-height: 1.8; color: var(--ink-2); }
.plan-list { display: flex; flex-direction: column; gap: 9px; }
.plan-item { display: flex; align-items: flex-start; gap: 10px; padding: 11px 12px; border-radius: 13px; background: var(--surface-2); border: 1px solid var(--line); }
.pi-day { flex: none; font-size: 10.5px; font-weight: 700; color: #fff; background: var(--ink); padding: 4px 8px; border-radius: 7px; margin-top: 1px; white-space: nowrap; }
.pi-focus { display: block; font-size: 13px; font-weight: 700; color: var(--ink); }
.pi-task { margin-top: 2px; font-size: 12px; line-height: 1.65; color: var(--ink-3); }

@media (max-width: 980px) {
  .report-grid, .report-bottom { grid-template-columns: 1fr; }
}
@media (max-width: 640px) {
  .score-hero { flex-direction: column; align-items: flex-start; padding: 22px 20px; }
  .sh-ring { display: none; }
  .sh-score { font-size: 54px; }
  .rep-card { padding: 16px; }
}
</style>
