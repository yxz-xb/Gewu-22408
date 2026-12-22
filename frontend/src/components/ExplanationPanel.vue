<script setup>
import { ref, computed, watch } from 'vue'
import {
  CheckCircle2, XCircle, AlertCircle, Lightbulb, Sparkles, Video, NotebookPen, ArrowRight,
  ListChecks, Target, BookOpen, Loader2, PlayCircle, TrendingUp, TrendingDown, CircleDot,
} from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { subjectMeta, typeLabel } from '@/utils/subjects'
import LecturePlayer from '@/components/LecturePlayer.vue'
import MathText from '@/components/MathText.vue'

const props = defineProps({
  item: { type: Object, required: true },
  paperId: { type: String, required: true },
  paperTitle: { type: String, default: '' },
  subject: { type: String, default: '408' },
  microLesson: { type: Object, default: null },
  fetchLesson: { type: Boolean, default: false },
})
const ui = useUiStore()

const lesson = ref(props.microLesson || null)
const lessonLoading = ref(false)
const lessonError = ref('')

watch(() => props.microLesson, (v) => { if (v) lesson.value = v })
watch(() => props.item?.questionId, () => {
  lesson.value = props.microLesson || null
  lessonError.value = ''
})

const analysis = computed(() => props.item.aiAnalysis || {})
const explanation = computed(() => props.item.explanation || {})
const correctText = computed(() => {
  const ans = String(props.item.correctAnswer || '')
  const opts = props.item.options || []
  if (['single', 'multi'].includes(props.item.type)) {
    const parts = ans.split('').map((k) => {
      const o = opts.find((x) => x.key === k)
      return o ? `${k}. ${o.text}` : k
    })
    return parts.join('；')
  }
  return ans
})
const verdict = computed(() => {
  if (props.item.isCorrect) return { cls: 'ok', label: '回答正确', icon: CheckCircle2 }
  if (analysis.value.errorType === '未作答' || !String(props.item.userAnswer || '').trim()) return { cls: 'miss', label: '未作答', icon: AlertCircle }
  return { cls: 'bad', label: '回答错误', icon: XCircle }
})
const delta = computed(() => Number(analysis.value.masteryDelta ?? (props.item.isCorrect ? 5 : -5)))

async function generateLesson() {
  if (lesson.value || lessonLoading.value) return
  lessonLoading.value = true
  lessonError.value = ''
  try {
    lesson.value = await api.post('/ai/micro-lesson', { paperId: props.paperId, questionId: props.item.questionId })
  } catch (e) {
    lessonError.value = e.message || '生成讲解视频失败，请稍后重试'
  } finally {
    lessonLoading.value = false
  }
}

function addNote() {
  const it = props.item
  const kp = (it.knowledgePoints || []).join('、') || it.module || '题目'
  const a = analysis.value
  const lines = [
    `## 题目`, '', `> ${String(it.stem || '').replace(/\n/g, '\n> ')}`, '',
    `## 答案与解析`, '',
    `- **正确答案**：${correctText.value}`,
    `- **我的答案**：${it.userAnswer || '未作答'}`,
    `- **解题思路**：${explanation.value.approach || ''}`,
    '', `### 解题过程`, '', explanation.value.process || '', '',
    `### 易错点`, '', explanation.value.pitfalls || '', '',
    `## AI 错因分析`, '',
    `- **错因类型**：${a.errorType || it.errorType || '—'}`,
    ...(a.errorPoints || []).map((p) => `- ${p}`),
    `- **薄弱知识点**：${(a.weakPoints || it.knowledgePoints || []).join('、')}`,
    `- **改进建议**：${a.suggestion || ''}`,
  ]
  ui.openNoteEditor({
    subject: props.subject,
    title: `${props.paperTitle || '真题'} · 第 ${it.number} 题错题笔记`,
    tags: [...(it.knowledgePoints || []).slice(0, 3), a.errorType].filter(Boolean),
    content: lines.join('\n'),
    source: { type: 'question', id: it.questionId, title: `${props.paperTitle || '真题'} · 第 ${it.number} 题` },
  })
}
</script>

<template>
  <div class="explain" :class="`v-${verdict.cls}`">
    <!-- Verdict -->
    <div class="verdict">
      <div class="verdict-left">
        <span class="verdict-ico"><component :is="verdict.icon" :size="22" /></span>
        <div>
          <div class="verdict-title">{{ verdict.label }} <span class="verdict-type">{{ typeLabel(item.type) }} · 第 {{ item.number }} 题</span></div>
          <div class="verdict-sub">
            <template v-if="item.isCorrect">答案正确，思路清晰。对照解析检查推导是否完整，把方法沉淀为可迁移的模板。</template>
            <template v-else-if="verdict.cls === 'miss'">本题未作答。考试中遇到难题可以先标记跳过，但不要留空，选择题也要有排除依据。</template>
            <template v-else>已定位错因：<b>{{ analysis.errorType || item.errorType }}</b>。先看下方解析，再看 AI 讲解视频，最后重做一遍。</template>
          </div>
        </div>
      </div>
      <div class="verdict-score">
        <span class="vs-num display">{{ item.scoreAwarded }}</span>
        <span class="vs-max">/ {{ item.maxScore }} 分</span>
        <span v-if="item.type === 'essay'" class="vs-tag">AI 估分</span>
      </div>
    </div>

    <!-- Answer strip -->
    <div class="answer-strip">
      <div class="as-item user">
        <span class="as-label">你的答案</span>
        <MathText class="as-val" :text="item.userAnswer || '未作答'" />
      </div>
      <ArrowRight :size="15" class="as-arrow" />
      <div class="as-item correct">
        <span class="as-label">正确答案</span>
        <MathText class="as-val" :text="correctText" />
      </div>
    </div>

    <!-- Essay coverage -->
    <div v-if="item.type === 'essay' && (item.matchedPoints?.length || item.missedPoints?.length)" class="coverage">
      <div class="cov-block">
        <span class="cov-label ok"><CheckCircle2 :size="13" /> 已覆盖要点（{{ item.matchedPoints?.length || 0 }}）</span>
        <div class="cov-tags">
          <span v-for="p in item.matchedPoints" :key="p" class="cov-tag hit">{{ String(p).split('|')[0] }}</span>
          <span v-if="!item.matchedPoints?.length" class="cov-none">暂无命中要点</span>
        </div>
      </div>
      <div v-if="item.missedPoints?.length" class="cov-block">
        <span class="cov-label miss"><CircleDot :size="13" /> 遗漏要点（{{ item.missedPoints.length }}）</span>
        <div class="cov-tags">
          <span v-for="p in item.missedPoints" :key="p" class="cov-tag miss">{{ String(p).split('|')[0] }}</span>
        </div>
      </div>
    </div>

    <!-- Explanation -->
    <section class="ex-section">
      <div class="ex-head">
        <span class="ex-ico"><BookOpen :size="17" /></span>
        <div>
          <h3>答案与解析</h3>
          <p>答案 · 解题思路 · 解题过程 · 易错点</p>
        </div>
      </div>
      <div class="ex-answer">
        <span class="ea-label">参考答案</span>
        <MathText class="ea-text" :text="explanation.answer || item.correctAnswer" />
      </div>
      <div class="ex-grid">
        <div class="ex-block">
          <div class="eb-title"><Target :size="15" /> 解题思路</div>
          <MathText :text="explanation.approach" />
        </div>
        <div class="ex-block">
          <div class="eb-title"><ListChecks :size="15" /> 解题过程</div>
          <MathText :text="explanation.process" />
        </div>
        <div class="ex-block wide pitfall">
          <div class="eb-title"><Lightbulb :size="15" /> 易错点</div>
          <MathText :text="explanation.pitfalls" />
        </div>
      </div>
    </section>

    <!-- AI analysis -->
    <section class="ex-section ai-section">
      <div class="ex-head">
        <span class="ex-ico ai"><Sparkles :size="17" /></span>
        <div>
          <h3>AI 错因分析</h3>
          <p>错在哪里 · 暴露了什么漏洞 · 下一步怎么补</p>
        </div>
        <span class="ai-badge">AI 诊断</span>
      </div>
      <div class="ai-grid">
        <div class="ai-block">
          <div class="ab-title">错因类型</div>
          <div class="row gap-8 wrap">
            <span class="badge" :class="item.isCorrect ? 'badge-green' : 'badge-primary'">{{ analysis.errorType || (item.isCorrect ? '掌握良好' : '概念混淆') }}</span>
            <span class="delta" :class="delta >= 0 ? 'up' : 'down'">
              <component :is="delta >= 0 ? TrendingUp : TrendingDown" :size="13" />
              掌握度 {{ delta >= 0 ? '+' : '' }}{{ delta }}
            </span>
          </div>
          <div class="ab-title mt-12">薄弱知识点</div>
          <div class="row gap-8 wrap">
            <span v-for="kp in (analysis.weakPoints || item.knowledgePoints || [])" :key="kp" class="tag solid-gold">{{ kp }}</span>
          </div>
        </div>
        <div class="ai-block grow">
          <div class="ab-title">错因剖析</div>
          <ul class="err-points">
            <li v-for="(p, i) in (analysis.errorPoints || [])" :key="i">
              <span class="ep-mark" :class="{ ok: item.isCorrect }"><component :is="item.isCorrect ? CheckCircle2 : AlertCircle" :size="14" /></span>
              <span>{{ p }}</span>
            </li>
          </ul>
        </div>
      </div>
      <div class="suggest-box">
        <span class="sb-ico"><Lightbulb :size="16" /></span>
        <div>
          <b>下一步建议</b>
          <p>{{ analysis.suggestion || '对照解析订正，并完成 2 道同类题巩固。' }}</p>
        </div>
      </div>
    </section>

    <!-- AI micro lesson video -->
    <section class="ex-section video-section">
      <div class="ex-head">
        <span class="ex-ico video"><Video :size="17" /></span>
        <div>
          <h3>AI 讲解视频</h3>
          <p>根据本题解析自动生成的分镜微课：审题 → 思路 → 过程 → 易错</p>
        </div>
        <span class="ai-badge video-badge">AI 生成</span>
      </div>

      <template v-if="lesson">
        <LecturePlayer
          :key="lesson.questionId" :scenes="lesson.scenes" :subject="subject" accent="#E58C5F" compact
          :auto-play="false" start-label="播放 AI 讲解"
        />
        <div class="lesson-meta">
          <span><PlayCircle :size="14" /> 共 {{ lesson.scenes.length }} 个分镜 · 约 {{ lesson.totalDuration }} 秒</span>
          <span v-if="lesson.videoId">想听老师完整讲解？<router-link :to="`/videos/${lesson.videoId}`" class="inline-link">回看配套精讲 <ArrowRight :size="12" /></router-link></span>
        </div>
      </template>
      <div v-else class="lesson-empty">
        <div class="le-ico"><Video :size="26" /></div>
        <div class="le-main">
          <b>让 AI 为这道题生成一段讲解视频</b>
          <p>AI 会拆解题目考点、关键思路与易错点，自动生成约 45 秒的分镜微课，支持播放、字幕与倍速。</p>
        </div>
        <button class="btn btn-dark" :disabled="lessonLoading" @click="generateLesson">
          <Loader2 v-if="lessonLoading" :size="16" class="spin" />
          <Sparkles v-else :size="16" />
          {{ lessonLoading ? '正在生成讲解…' : '生成 AI 讲解视频' }}
        </button>
        <div v-if="lessonError" class="le-error">{{ lessonError }}</div>
      </div>

      <div class="ex-actions">
        <button class="btn btn-soft btn-sm" @click="addNote"><NotebookPen :size="15" /> 加入笔记</button>
        <router-link v-if="item.videoId" :to="`/videos/${item.videoId}`" class="btn btn-ghost btn-sm">
          <PlayCircle :size="15" /> 配套精讲：{{ item.videoTitle || '查看视频' }}
        </router-link>
      </div>
    </section>
  </div>
</template>

<style scoped>
.explain { display: flex; flex-direction: column; gap: 14px; }
.verdict { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 16px 18px; border-radius: 18px; border: 1px solid var(--line); background: var(--surface-2); flex-wrap: wrap; }
.explain.v-ok .verdict { background: linear-gradient(135deg, #eaf4ee, #f8f5ea); border-color: rgba(46, 107, 87, 0.25); }
.explain.v-bad .verdict { background: linear-gradient(135deg, #fbebe6, #faf5ec); border-color: rgba(201, 80, 44, 0.28); }
.explain.v-miss .verdict { background: linear-gradient(135deg, #f7f1e6, #faf7f0); border-color: var(--line-strong); }
.verdict-left { display: flex; align-items: flex-start; gap: 12px; flex: 1; min-width: 240px; }
.verdict-ico { width: 42px; height: 42px; border-radius: 13px; display: grid; place-items: center; flex: none; color: #fff; background: var(--green); }
.v-bad .verdict-ico { background: var(--primary); }
.v-miss .verdict-ico { background: var(--gold); }
.verdict-title { font-family: var(--font-serif); font-size: 19px; font-weight: 800; color: var(--ink); line-height: 1.35; }
.verdict-type { font-family: var(--font-sans); font-size: 11.5px; font-weight: 500; color: var(--ink-3); margin-left: 6px; }
.verdict-sub { margin-top: 3px; font-size: 12.5px; line-height: 1.65; color: var(--ink-2); }
.verdict-sub b { color: var(--primary-dark); }
.verdict-score { flex: none; text-align: right; display: flex; align-items: baseline; gap: 3px; flex-wrap: wrap; justify-content: flex-end; }
.vs-num { font-family: var(--font-display); font-size: 38px; font-weight: 600; line-height: 1; color: var(--ink); }
.vs-max { font-size: 12.5px; color: var(--ink-3); }
.vs-tag { width: 100%; font-size: 10px; color: var(--muted); letter-spacing: 0.04em; }

.answer-strip { display: flex; align-items: stretch; gap: 10px; }
.as-item { flex: 1; min-width: 0; padding: 11px 14px; border-radius: 13px; border: 1px solid var(--line); background: var(--surface); }
.as-item.user { background: var(--surface-2); }
.as-item.correct { border-color: rgba(46, 107, 87, 0.3); background: #f4faf6; }
.as-label { display: block; font-size: 10.5px; font-weight: 700; letter-spacing: 0.06em; color: var(--ink-3); margin-bottom: 3px; }
.as-item.correct .as-label { color: var(--green); }
.as-val { display: block; font-size: 13px; line-height: 1.65; color: var(--ink); font-weight: 500; word-break: break-word; white-space: pre-line; }
.as-arrow { align-self: center; color: var(--muted); flex: none; }

.coverage { display: flex; flex-direction: column; gap: 9px; padding: 13px 15px; border-radius: 14px; border: 1px dashed var(--line-strong); background: var(--surface-2); }
.cov-label { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; font-weight: 700; margin-bottom: 5px; }
.cov-label.ok { color: var(--green); }
.cov-label.miss { color: var(--primary-dark); }
.cov-tags { display: flex; flex-wrap: wrap; gap: 6px; }
.cov-tag { font-size: 11.5px; padding: 3px 9px; border-radius: 8px; line-height: 1.5; }
.cov-tag.hit { background: var(--green-soft); color: #235343; }
.cov-tag.miss { background: var(--primary-soft); color: var(--primary-dark); }
.cov-none { font-size: 11.5px; color: var(--muted); }

.ex-section { border: 1px solid var(--line); border-radius: 18px; background: var(--surface); padding: 18px 20px; }
.ex-head { display: flex; align-items: center; gap: 11px; margin-bottom: 14px; }
.ex-ico { width: 36px; height: 36px; border-radius: 11px; display: grid; place-items: center; background: var(--surface-2); color: var(--ink-2); flex: none; }
.ex-ico.ai { background: var(--ink); color: #f0b07c; }
.ex-ico.video { background: var(--primary-soft); color: var(--primary-dark); }
.ex-head h3 { font-family: var(--font-serif); font-size: 17px; font-weight: 800; color: var(--ink); line-height: 1.3; }
.ex-head p { margin-top: 1px; font-size: 11.5px; color: var(--ink-3); }
.ai-badge { margin-left: auto; font-family: var(--font-latin); font-size: 10px; font-weight: 800; letter-spacing: 0.08em; padding: 4px 8px; border-radius: 7px; background: var(--ink); color: #f0b07c; flex: none; }
.ai-badge.video-badge { background: var(--primary-soft); color: var(--primary-dark); }

.ex-answer { display: flex; align-items: flex-start; gap: 11px; padding: 12px 14px; border-radius: 13px; background: var(--green-soft); border: 1px solid rgba(46, 107, 87, 0.18); }
.ea-label { flex: none; font-size: 10.5px; font-weight: 700; color: #fff; background: var(--green); padding: 3px 8px; border-radius: 6px; margin-top: 1px; }
.ea-text { font-size: 13px; line-height: 1.75; color: #1f3f35; font-weight: 500; white-space: pre-line; word-break: break-word; }
.ex-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 11px; margin-top: 12px; }
.ex-block { padding: 13px 14px; border-radius: 13px; background: var(--surface-2); border: 1px solid var(--line); }
.ex-block.wide { grid-column: 1 / -1; }
.ex-block.pitfall { background: #fbf5ea; border-color: rgba(184, 131, 44, 0.25); }
.eb-title { display: flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 700; color: var(--ink); margin-bottom: 6px; }
.eb-title svg { color: var(--primary); flex: none; }
.pitfall .eb-title svg { color: var(--gold); }
.ex-block p { font-size: 13px; line-height: 1.8; color: var(--ink-2); white-space: pre-line; word-break: break-word; }

.ai-section { background: linear-gradient(180deg, #fbf8f0, var(--surface)); }
.ai-grid { display: flex; gap: 12px; align-items: stretch; flex-wrap: wrap; }
.ai-block { padding: 13px 14px; border-radius: 13px; background: var(--surface); border: 1px solid var(--line); min-width: 180px; }
.ai-block.grow { flex: 1; min-width: 260px; }
.ab-title { font-size: 11px; font-weight: 700; letter-spacing: 0.06em; color: var(--ink-3); margin-bottom: 7px; }
.delta { display: inline-flex; align-items: center; gap: 3px; font-family: var(--font-latin); font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 7px; }
.delta.up { background: var(--green-soft); color: var(--green); }
.delta.down { background: var(--primary-soft); color: var(--primary-dark); }
.err-points { display: flex; flex-direction: column; gap: 7px; }
.err-points li { display: flex; align-items: flex-start; gap: 7px; font-size: 12.5px; line-height: 1.7; color: var(--ink-2); }
.ep-mark { flex: none; margin-top: 2px; color: var(--primary); }
.ep-mark.ok { color: var(--green); }
.suggest-box { display: flex; align-items: flex-start; gap: 10px; margin-top: 12px; padding: 12px 14px; border-radius: 13px; background: var(--ink); color: #f4eedf; }
.sb-ico { width: 30px; height: 30px; border-radius: 9px; background: rgba(244, 238, 223, 0.1); display: grid; place-items: center; color: #f0b07c; flex: none; }
.suggest-box b { font-size: 12.5px; color: #fbf5e8; }
.suggest-box p { margin-top: 2px; font-size: 12.5px; line-height: 1.7; color: rgba(244, 238, 223, 0.8); }

.lesson-meta { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; margin-top: 10px; font-size: 11.5px; color: var(--ink-3); }
.lesson-meta span { display: inline-flex; align-items: center; gap: 4px; }
.inline-link { display: inline-flex; align-items: center; gap: 2px; color: var(--primary-dark); font-weight: 700; }
.lesson-empty { display: flex; align-items: center; gap: 14px; padding: 18px; border-radius: 16px; background: var(--surface-2); border: 1px dashed var(--line-strong); flex-wrap: wrap; }
.le-ico { width: 54px; height: 54px; border-radius: 16px; background: var(--ink); color: #f0b07c; display: grid; place-items: center; flex: none; }
.le-main { flex: 1; min-width: 220px; }
.le-main b { display: block; font-size: 14px; color: var(--ink); }
.le-main p { margin-top: 3px; font-size: 12px; line-height: 1.7; color: var(--ink-3); }
.le-error { width: 100%; font-size: 12px; color: var(--danger); }
.ex-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-top: 14px; padding-top: 13px; border-top: 1px dashed var(--line); }

@media (max-width: 680px) {
  .ex-grid { grid-template-columns: 1fr; }
  .answer-strip { flex-direction: column; }
  .as-arrow { display: none; }
  .ex-section { padding: 15px 14px; }
  .verdict { padding: 14px; }
  .ai-badge { display: none; }
}
</style>
