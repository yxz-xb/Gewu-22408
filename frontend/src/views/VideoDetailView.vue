<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft, Star, Clock3, PlayCircle, Users, NotebookPen, ExternalLink, CheckCircle2, XCircle,
  Lightbulb, ListChecks, Sparkles, ChevronRight, Loader2, AlertCircle, RotateCcw, BookOpen, FileText,
} from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { subjectMeta, typeLabel } from '@/utils/subjects'
import { formatDate, formatTimer, relativeTime } from '@/utils/format'
import LecturePlayer from '@/components/LecturePlayer.vue'
import SubjectBadge from '@/components/SubjectBadge.vue'
import EmptyState from '@/components/EmptyState.vue'
import MarkdownView from '@/components/MarkdownView.vue'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()

const loading = ref(true)
const error = ref('')
const video = ref(null)
const related = ref([])
const linkedNotes = ref([])
const answers = reactive({})
const quizResult = ref(null)
const submitting = ref(false)
const ended = ref(false)
const quizRef = ref(null)
const playerRef = ref(null)
const currentChapter = ref(0)
const prevVideo = ref(null)
const nextVideo = ref(null)

const meta = computed(() => subjectMeta(video.value?.subject || '408'))
const quiz = computed(() => video.value?.quiz || [])
const catalog = computed(() => video.value?.biliCourse?.pages || [])
const courseName = computed(() => video.value?.biliCourse?.title || '')
const courseOwner = computed(() => video.value?.biliCourse?.owner || '')
const courseEdition = computed(() => video.value?.biliCourse?.edition || '')
const coursePopularity = computed(() => video.value?.biliCourse?.popularityLabel || '')
const courseQualityTag = computed(() => video.value?.biliCourse?.qualityTag || '精品课程')
const currentCatalogPage = computed(() => catalog.value[currentChapter.value] || null)
const catalogRef = ref(null)
const catalogGroups = computed(() => {
  const groups = []
  const seen = new Map()
  catalog.value.forEach((p, i) => {
    const ch = p.chapter || '课程目录'
    if (!seen.has(ch)) {
      const g = { name: ch, items: [] }
      seen.set(ch, g)
      groups.push(g)
    }
    seen.get(ch).items.push({ ...p, index: i, isLesson: i === (video.value?.biliStart || 0) })
  })
  return groups
})
const questionCount = computed(() => quiz.value.length)
const answeredCount = computed(() => quiz.value.filter((q) => answers[q.id]).length)
const allAnswered = computed(() => quiz.value.length > 0 && answeredCount.value === quiz.value.length)
const totalDuration = computed(() => (video.value?.scenes || []).reduce((s, sc) => s + (sc.duration || 0), 0))

function sceneStart(i) {
  return (video.value?.scenes || []).slice(0, i).reduce((s, sc) => s + (sc.duration || 0), 0)
}

function resultFor(qid) {
  return quizResult.value?.results?.find((r) => r.id === qid) || null
}

function optionClass(q, key) {
  const res = resultFor(q.id)
  const selected = answers[q.id] === key
  if (!res) return { selected }
  const isCorrectOption = key === res.correctAnswer
  return {
    selected,
    correct: isCorrectOption,
    wrong: selected && !isCorrectOption,
    dim: !selected && !isCorrectOption,
  }
}

async function load() {
  loading.value = true
  error.value = ''
  ended.value = false
  quizResult.value = null
  Object.keys(answers).forEach((k) => delete answers[k])
  try {
    const v = await api.get(`/videos/${route.params.id}`)
    video.value = v
    currentChapter.value = v.biliStart || 0
    document.title = `${v.title} · 格物 22408`
    const [rel, notes] = await Promise.all([
      api.get('/videos').catch(() => ({ items: [] })),
      api.get('/notes').catch(() => ({ items: [] })),
    ])
    const all = rel.items || []
    const sameCourse = all.filter((x) => x.biliCourseId === v.biliCourseId && x.id !== v.id)
    related.value = (sameCourse.length ? sameCourse : all.filter((x) => x.subject === v.subject && x.id !== v.id)).slice(0, 3)
    const idx = all.findIndex((x) => x.id === v.id)
    prevVideo.value = idx > 0 ? all[idx - 1] : null
    nextVideo.value = idx >= 0 && idx < all.length - 1 ? all[idx + 1] : null
    linkedNotes.value = (notes.items || []).filter((n) => n.source?.type === 'video' && n.source?.id === v.id)
    await nextTick()
    syncCatalogScroll()
    if (route.hash === '#quiz') {
      setTimeout(() => quizRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 200)
    }
  } catch (e) {
    error.value = e.message || '课程加载失败'
  } finally {
    loading.value = false
  }
}

function choose(q, key) {
  if (quizResult.value) return
  answers[q.id] = key
}

async function submitQuiz() {
  if (!allAnswered.value) {
    ui.toast(`还有 ${quiz.value.length - answeredCount.value} 题未作答`, 'error')
    return
  }
  submitting.value = true
  try {
    const res = await api.post(`/videos/${video.value.id}/quiz`, { answers: { ...answers } })
    quizResult.value = res
    video.value.progress = res.progress
    ui.toast(res.message, res.correctCount === res.totalCount ? 'success' : 'info')
    await nextTick()
    quizRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  } catch (e) {
    ui.toast(e.message || '提交失败，请稍后重试', 'error')
  } finally {
    submitting.value = false
  }
}

function retakeQuiz() {
  quizResult.value = null
  Object.keys(answers).forEach((k) => delete answers[k])
  nextTick(() => quizRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' }))
}

function openNote() {
  const v = video.value
  ui.openNoteEditor({
    subject: v.subject,
    title: `《${v.title}》课堂笔记`,
    tags: [v.subSubjectName, v.instructor].filter(Boolean),
    content: `## 课程要点\n\n- ${(v.scenes || []).map((s) => s.title).join('\n- ')}\n\n## 易错点\n\n- \n\n## 我的疑问\n\n- `,
    source: { type: 'video', id: v.id, title: v.title },
  })
}

function onEnded() {
  ended.value = true
  ui.toast('精讲已播放完毕，趁热完成课后题吧', 'info', 2600)
}

function goQuiz() {
  quizRef.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

function syncCatalogScroll(behavior = 'auto') {
  nextTick(() => {
    const wrap = catalogRef.value
    if (!wrap) return
    const el = wrap.querySelector('.catalog-item.active')
    if (!el) return
    const top = el.offsetTop - wrap.offsetTop - Math.max(0, wrap.clientHeight / 2 - el.clientHeight)
    wrap.scrollTo({ top: Math.max(0, top), behavior })
  })
}

function onChapter(i) {
  currentChapter.value = i
  syncCatalogScroll('smooth')
}

function jumpChapter(i) {
  currentChapter.value = i
  playerRef.value?.seekPage(i)
  syncCatalogScroll('smooth')
}

function onNotesChanged() {
  if (!video.value) return
  api.get('/notes').then((res) => {
    linkedNotes.value = (res.items || []).filter((n) => n.source?.type === 'video' && n.source?.id === video.value.id)
  }).catch(() => {})
}

onMounted(() => {
  load()
  window.addEventListener('yantu:notes-changed', onNotesChanged)
})
onBeforeUnmount(() => window.removeEventListener('yantu:notes-changed', onNotesChanged))
</script>

<template>
  <div class="page video-detail">
    <button class="back-link" @click="router.push('/videos')"><ArrowLeft :size="15" /> 返回视频精讲</button>

    <div v-if="loading" class="detail-skeleton">
      <div class="skeleton" style="height: 54px; width: 60%" />
      <div class="detail-grid">
        <div class="skeleton" style="height: 520px; border-radius: 22px" />
        <div class="skeleton" style="height: 420px; border-radius: 22px" />
      </div>
    </div>

    <div v-else-if="error" class="card card-pad">
      <EmptyState :icon="AlertCircle" title="课程暂时无法加载" :text="error">
        <button class="btn btn-primary" @click="load">重新加载</button>
      </EmptyState>
    </div>

    <template v-else-if="video">
      <!-- Title -->
      <header class="vd-head">
        <div class="row gap-8 wrap">
          <SubjectBadge :subject="video.subject" />
          <span class="tag">{{ video.subSubjectName }}</span>
          <span class="tag solid-primary">{{ video.isCourseLecture ? `原课第 ${video.biliPage} 讲` : '本节精讲' }}</span>
          <span class="tag">{{ video.difficulty }}</span>
          <span class="tag solid-gold">独立图文精讲</span>
          <span v-if="video.progress?.completed" class="tag solid-green"><CheckCircle2 :size="12" /> 已完成 · {{ video.progress.quizScore }} 分</span>
        </div>
        <h1>{{ video.title }}</h1>
        <div class="vd-submeta">
          <span class="instructor-chip"><span class="ins-avatar">{{ video.instructor.slice(0, 1) }}</span>{{ video.instructor }} · {{ video.instructorTag }}</span>
          <span><Star :size="14" fill="currentColor" /> {{ video.rating }} 评分</span>
          <span><Users :size="14" /> {{ (video.learners / 10000).toFixed(1) }} 万人在学</span>
          <span><Clock3 :size="14" /> {{ video.durationLabel }}</span>
        </div>
      </header>

      <div class="detail-grid">
        <!-- Main -->
        <div class="vd-main">
          <div class="player-shell">
            <div class="player-body">
              <LecturePlayer
                ref="playerRef"
                :scenes="video.scenes" :subject="video.subject"
                :bvid="video.biliCourse?.bvid || ''" :pages="video.biliCourse?.pages || []" :start="video.biliStart || 0"
                :poster="{ kicker: `${video.subSubjectName} · ${video.instructor}`, title: video.title, tags: video.tags, meta: `${video.lessonRangeLabel || ''} · 课后 ${questionCount} 题`, minutes: video.durationMin }"
                start-label="播放精讲" @ended="onEnded" @chapter="onChapter"
              />
            </div>
          </div>

          <div class="action-bar card">
            <div class="action-left">
              <span class="act-instructor"><span class="ins-avatar" :style="{ background: meta.soft, color: meta.deep }">{{ video.instructor.slice(0, 1) }}</span><div><b>{{ video.instructor }}</b><small>{{ video.instructorTag }}</small></div></span>
            </div>
            <div class="action-right">
              <button class="btn btn-soft btn-sm" @click="openNote"><NotebookPen :size="15" /> 记笔记</button>
              <a class="btn btn-soft btn-sm" :href="video.bilibiliUrl" target="_blank" rel="noopener noreferrer"><ExternalLink :size="15" /> B 站看本节</a>
              <button v-if="quiz.length" class="btn btn-primary btn-sm" @click="goQuiz"><ListChecks :size="15" /> 去做课后题</button>
            </div>
          </div>

          <!-- Fallback outline -->
          <section v-if="!catalog.length" class="card card-pad outline-card">
            <div class="row-between">
              <div>
                <div class="kicker no-line">LESSON OUTLINE</div>
                <h3 class="sec-title">本课大纲</h3>
              </div>
              <span class="small muted">{{ video.lessonCount }} 个章节 · 约 {{ Math.round(totalDuration / 60) }} 分钟</span>
            </div>
            <div class="outline-list">
              <button v-for="(sc, i) in video.scenes" :key="i" class="outline-item" @click="goQuiz">
                <span class="ol-num display">{{ String(i + 1).padStart(2, '0') }}</span>
                <div class="ol-main">
                  <div class="ol-kicker">{{ sc.kicker }}</div>
                  <div class="ol-title">{{ sc.title }}</div>
                  <div class="ol-bullets">{{ (sc.bullets || []).slice(0, 2).join(' · ') }}</div>
                </div>
                <span class="ol-time latin">{{ formatTimer(sceneStart(i)) }}</span>
              </button>
            </div>
          </section>

          <!-- Quiz -->
          <section v-if="quiz.length" id="quiz" ref="quizRef" class="card card-pad quiz-card" :class="{ ended }">
            <div class="row-between quiz-head">
              <div>
                <div class="kicker no-line">QUIZ · 学完即练</div>
                <h3 class="sec-title">课后练习 <span class="quiz-count-badge">{{ quiz.length }} 题</span></h3>
                <p class="quiz-sub">看完精讲后趁热完成，提交即判分并给出解析。答错的题建议回看对应章节。</p>
              </div>
              <div v-if="video.progress?.quizScore !== undefined && !quizResult" class="last-score">
                <span>上次得分</span>
                <b class="display">{{ video.progress.quizScore }}</b>
              </div>
            </div>

            <div v-if="ended && !quizResult" class="ended-tip"><Sparkles :size="15" /> 精讲已播放完毕，现在完成课后题效果最好。</div>

            <div v-if="quizResult" class="quiz-result-banner" :class="{ perfect: quizResult.correctCount === quizResult.totalCount }">
              <div class="qr-score">
                <span class="qr-num display">{{ quizResult.score }}</span>
                <span class="qr-unit">分</span>
              </div>
              <div class="qr-main">
                <b>{{ quizResult.correctCount === quizResult.totalCount ? '全部答对，掌握得很扎实！' : '已完成课后练习' }}</b>
                <p>答对 {{ quizResult.correctCount }} / {{ quizResult.totalCount }} 题。{{ quizResult.correctCount === quizResult.totalCount ? '可以继续下一节精讲，或把要点整理成笔记。' : '请对照下方解析订正错题，再回看对应章节。' }}</p>
              </div>
              <button class="btn btn-soft btn-sm" @click="retakeQuiz"><RotateCcw :size="14" /> 再做一次</button>
            </div>

            <div class="quiz-list">
              <div v-for="(q, qi) in quiz" :key="q.id" class="quiz-item" :class="{ graded: Boolean(resultFor(q.id)) }">
                <div class="quiz-q-head">
                  <span class="q-index latin">Q{{ qi + 1 }}</span>
                  <span class="tag">{{ typeLabel(q.type) }}</span>
                  <span class="q-stem">{{ q.stem }}</span>
                </div>
                <div class="quiz-options">
                  <button
                    v-for="opt in q.options" :key="opt.key" class="quiz-option" :class="optionClass(q, opt.key)"
                    :disabled="Boolean(quizResult)" @click="choose(q, opt.key)"
                  >
                    <span class="opt-key latin">{{ opt.key }}</span>
                    <span class="opt-text">{{ opt.text }}</span>
                    <CheckCircle2 v-if="resultFor(q.id) && opt.key === resultFor(q.id).correctAnswer" :size="17" class="opt-ico ok" />
                    <XCircle v-else-if="resultFor(q.id) && answers[q.id] === opt.key" :size="17" class="opt-ico bad" />
                  </button>
                </div>

                <transition name="slide-up">
                  <div v-if="resultFor(q.id)" class="quiz-explain">
                    <div class="qe-head">
                      <span class="badge" :class="resultFor(q.id).isCorrect ? 'badge-green' : 'badge-danger'">
                        <component :is="resultFor(q.id).isCorrect ? CheckCircle2 : XCircle" :size="12" />
                        {{ resultFor(q.id).isCorrect ? '回答正确' : '回答错误' }}
                      </span>
                      <span class="small muted">正确答案 <b class="primary-text">{{ resultFor(q.id).correctAnswer }}</b> · 你的答案 {{ resultFor(q.id).userAnswer || '未作答' }}</span>
                    </div>
                    <div class="qe-grid">
                      <div class="qe-block">
                        <div class="qe-label">解题思路</div>
                        <p>{{ resultFor(q.id).explanation.approach }}</p>
                      </div>
                      <div class="qe-block">
                        <div class="qe-label">解题过程</div>
                        <p class="pre-line">{{ resultFor(q.id).explanation.process }}</p>
                      </div>
                      <div class="qe-block wide">
                        <div class="qe-label">易错提醒</div>
                        <p><Lightbulb :size="14" class="inline-ico" /> {{ resultFor(q.id).explanation.pitfalls }}</p>
                      </div>
                    </div>
                  </div>
                </transition>
              </div>
            </div>

            <div class="quiz-foot">
              <div class="quiz-progress">
                <span>已作答 <b class="latin">{{ answeredCount }}</b> / {{ quiz.length }} 题</span>
                <div class="progress-track"><span class="progress-fill" :style="{ width: (answeredCount / Math.max(1, quiz.length)) * 100 + '%', background: 'var(--green)' }" /></div>
              </div>
              <button v-if="!quizResult" class="btn btn-primary btn-lg" :disabled="submitting || !allAnswered" @click="submitQuiz">
                <Loader2 v-if="submitting" :size="17" class="spin" />
                <ListChecks v-else :size="17" />
                {{ submitting ? '判分中…' : allAnswered ? '提交答案并查看解析' : `还有 ${quiz.length - answeredCount} 题未作答` }}
              </button>
              <button v-else class="btn btn-soft btn-lg" @click="retakeQuiz"><RotateCcw :size="16" /> 重新作答</button>
            </div>
          </section>

          <!-- 按学习顺序的上一讲 / 下一讲 -->
          <div class="lesson-nav">
            <button v-if="prevVideo" class="ln-card" @click="router.push(`/videos/${prevVideo.id}`)">
              <span class="ln-dir"><ArrowLeft :size="13" /> 上一讲 · {{ prevVideo.subSubjectName }} {{ prevVideo.lessonRangeLabel }}</span>
              <span class="ln-title ellipsis">{{ prevVideo.title }}</span>
            </button>
            <span v-else class="ln-card ln-empty" />
            <button v-if="nextVideo" class="ln-card ln-next" @click="router.push(`/videos/${nextVideo.id}`)">
              <span class="ln-dir">下一讲 · {{ nextVideo.subSubjectName }} {{ nextVideo.lessonRangeLabel }} <ChevronRight :size="13" /></span>
              <span class="ln-title ellipsis">{{ nextVideo.title }}</span>
            </button>
            <span v-else class="ln-card ln-empty" />
          </div>
        </div>

        <!-- Sidebar -->
        <aside class="vd-side">
          <section v-if="catalog.length" class="card card-pad side-card catalog-card">
            <div class="row-between">
              <div>
                <div class="kicker no-line">COURSE CATALOG</div>
                <h3 class="sec-title side-catalog-title">课程目录</h3>
              </div>
              <span class="tag solid-primary">{{ video.isCourseLecture ? '原课分P' : '本节精讲' }}</span>
            </div>

            <div class="cat-course">
              <div class="cat-course-top">
                <b>{{ courseName }}</b>
                <span class="tag solid-gold">精品</span>
              </div>
              <div class="cat-course-meta">
                <span>UP 主：{{ courseOwner }}</span>
                <span>{{ courseEdition }}</span>
              </div>
              <div class="cat-course-meta">
                <span>{{ coursePopularity }}</span>
                <span>共 {{ catalog.length }} 讲</span>
                <span>{{ courseQualityTag }}</span>
              </div>
            </div>

            <p class="cat-sub">
              当前精讲对应原课第 <b>{{ currentCatalogPage?.page }}</b> 讲
              <template v-if="currentCatalogPage?.part"> · {{ currentCatalogPage.part }}</template>
            </p>
            <div ref="catalogRef" class="catalog-list">
              <template v-for="grp in catalogGroups" :key="grp.name">
                <div class="cat-chapter">{{ grp.name }}</div>
                <button
                  v-for="p in grp.items" :key="p.index" class="catalog-item"
                  :class="{ active: p.index === currentChapter }" @click="jumpChapter(p.index)"
                >
                  <span class="ci-num">第 {{ p.page }} 讲</span>
                  <span class="ci-title ellipsis">{{ p.part }}</span>
                  <span v-if="p.isLesson" class="ci-tag">本节精讲</span>
                  <span v-if="p.duration" class="ci-time latin">{{ formatTimer(p.duration) }}</span>
                  <ChevronRight v-if="p.index === currentChapter" :size="14" class="ci-now" />
                </button>
              </template>
            </div>
            <a class="btn btn-soft btn-block btn-sm mt-12" :href="video.bilibiliUrl" target="_blank" rel="noopener noreferrer"><ExternalLink :size="14" /> 在 B 站打开本节对应分 P</a>
          </section>

          <section class="card card-pad side-card">
            <div class="side-title">课程信息</div>
            <p class="side-desc">{{ video.description }}</p>
            <div class="side-tags">
              <span v-for="t in video.tags" :key="t" class="tag">{{ t }}</span>
            </div>
            <div class="side-facts">
              <div><span>所属科目</span><b>{{ meta.name }}</b></div>
              <div><span>知识模块</span><b>{{ video.subSubjectName }} · {{ video.lessonRangeLabel }}</b></div>
              <div><span>配套课程</span><b>{{ courseOwner }}</b></div>
              <div><span>课程版本</span><b>{{ courseEdition }}</b></div>
              <div><span>原课目录</span><b>共 {{ catalog.length }} 讲 · 第 {{ video.biliPage }} 讲</b></div>
              <div><span>难度</span><b>{{ video.difficulty }}</b></div>
              <div><span>精讲环节 / 时长</span><b>{{ video.lessonCount }} 节 · {{ video.durationLabel }}</b></div>
              <div><span>课后练习</span><b>{{ questionCount }} 题 · 本节专属</b></div>
            </div>
            <div class="side-note">
              <BookOpen :size="15" />
              <span>右侧目录按 B 站原课程逐讲核对并分章展示；点击任意一讲即可切换原课对应分 P，与精讲内容同步对照。</span>
            </div>
          </section>

          <section class="card card-pad side-card">
            <div class="row-between">
              <div class="side-title">学习记录</div>
              <span v-if="video.progress?.completed" class="badge badge-green"><CheckCircle2 :size="12" /> 已学完</span>
              <span v-else class="badge badge-neutral">未完成</span>
            </div>
            <div class="record-grid">
              <div><b class="display">{{ video.progress?.quizScore ?? '—' }}</b><span>课后题得分</span></div>
              <div><b class="display">{{ linkedNotes.length }}</b><span>关联笔记</span></div>
            </div>
            <div v-if="video.progress?.completedAt" class="record-time">完成于 {{ formatDate(video.progress.completedAt, true) }}</div>
            <div v-if="linkedNotes.length" class="linked-notes">
              <router-link v-for="n in linkedNotes" :key="n.id" :to="`/notes?open=${n.id}`" class="linked-note">
                <FileText :size="14" /><span class="ellipsis">{{ n.title }}</span><ChevronRight :size="13" />
              </router-link>
            </div>
            <button class="btn btn-soft btn-block btn-sm mt-12" @click="openNote"><NotebookPen :size="15" /> {{ linkedNotes.length ? '再记一条笔记' : '记录本课笔记' }}</button>
          </section>

          <section v-if="related.length" class="card card-pad side-card">
            <div class="side-title">同科目精讲</div>
            <div class="related-list">
              <router-link v-for="r in related" :key="r.id" :to="`/videos/${r.id}`" class="related-item">
                <span class="rel-cover" :style="{ background: `linear-gradient(135deg, ${meta.color}, ${meta.deep})` }">{{ String(r.lectureNo || r.order).padStart(2, '0') }}</span>
                <span class="rel-main">
                  <span class="rel-title clamp-2">{{ r.title }}</span>
                  <span class="rel-sub">{{ r.subSubjectName }} · {{ r.lessonRangeLabel }} · {{ r.durationLabel }}</span>
                </span>
              </router-link>
            </div>
          </section>
        </aside>
      </div>
    </template>
  </div>
</template>

<style scoped>
.back-link { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; font-weight: 600; color: var(--ink-3); margin-bottom: 16px; padding: 5px 10px 5px 6px; border-radius: 9px; transition: all 0.2s; }
.back-link:hover { color: var(--ink); background: rgba(27, 41, 38, 0.06); }
.detail-skeleton { display: flex; flex-direction: column; gap: 20px; }
.detail-grid { display: grid; grid-template-columns: minmax(0, 1.65fr) minmax(0, 1fr); gap: 22px; align-items: start; }

.vd-head { margin-bottom: 20px; }
.vd-head h1 { margin-top: 12px; font-family: var(--font-serif); font-size: clamp(24px, 3vw, 34px); font-weight: 800; line-height: 1.3; letter-spacing: -0.02em; color: var(--ink); max-width: 920px; }
.vd-submeta { display: flex; align-items: center; flex-wrap: wrap; gap: 8px 20px; margin-top: 12px; font-size: 12.5px; color: var(--ink-3); }
.vd-submeta > span { display: inline-flex; align-items: center; gap: 6px; }
.vd-submeta svg { color: var(--primary); }
.instructor-chip { color: var(--ink-2); font-weight: 600; }
.ins-avatar { width: 26px; height: 26px; border-radius: 8px; display: inline-grid; place-items: center; font-family: var(--font-serif); font-weight: 700; font-size: 12px; background: var(--surface-3); color: var(--ink); flex: none; }

.vd-main { display: flex; flex-direction: column; gap: 18px; min-width: 0; }
.player-shell { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; align-items: stretch; }
.player-body { min-width: 0; }
.action-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 16px; flex-wrap: wrap; }
.act-instructor { display: flex; align-items: center; gap: 9px; }
.act-instructor .ins-avatar { width: 34px; height: 34px; border-radius: 10px; font-size: 14px; }
.act-instructor b { display: block; font-size: 13px; line-height: 1.3; }
.act-instructor small { display: block; font-size: 11px; color: var(--ink-3); }
.action-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }

.sec-title { font-family: var(--font-serif); font-size: 19px; font-weight: 700; margin-top: 3px; }
.outline-list { margin-top: 14px; display: flex; flex-direction: column; }
.outline-item { display: flex; align-items: flex-start; gap: 14px; padding: 13px 8px; border-radius: 12px; text-align: left; transition: background 0.2s; }
.outline-item:hover { background: var(--surface-2); }
.outline-item + .outline-item { border-top: 1px dashed var(--line); border-radius: 0 0 12px 12px; }
.ol-num { font-family: var(--font-display); font-size: 20px; font-weight: 600; color: var(--primary); flex: none; width: 28px; line-height: 1.3; }
.ol-main { flex: 1; min-width: 0; }
.ol-kicker { font-family: var(--font-latin); font-size: 10px; font-weight: 700; letter-spacing: 0.1em; color: var(--muted); text-transform: uppercase; }
.ol-title { margin-top: 2px; font-size: 14px; font-weight: 600; color: var(--ink); }
.ol-bullets { margin-top: 3px; font-size: 12px; color: var(--ink-3); line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 1; -webkit-box-orient: vertical; overflow: hidden; }
.ol-time { font-size: 11.5px; color: var(--muted); flex: none; padding-top: 3px; }

/* Full illustrated notes */
.notes-head { align-items: flex-start; }
.notes-list { margin-top: 16px; display: flex; flex-direction: column; }
.note-item { display: flex; gap: 14px; padding: 14px 2px; }
.note-item + .note-item { border-top: 1px dashed var(--line); }
.note-rail { flex: none; width: 34px; display: flex; flex-direction: column; align-items: center; }
.note-num { font-family: var(--font-display); font-size: 21px; font-weight: 600; line-height: 1.2; color: var(--primary); }
.note-rail-line { flex: 1; width: 1px; margin-top: 6px; background: linear-gradient(var(--line), transparent); }
.note-main { flex: 1; min-width: 0; }
.note-kicker { font-family: var(--font-latin); font-size: 10px; font-weight: 700; letter-spacing: 0.09em; color: var(--muted); text-transform: uppercase; }
.note-title { margin-top: 3px; display: flex; align-items: baseline; justify-content: space-between; gap: 10px; font-family: var(--font-serif); font-size: 15.5px; font-weight: 700; line-height: 1.5; color: var(--ink); }
.note-time { flex: none; font-family: var(--font-latin); font-size: 10.5px; font-weight: 500; color: var(--muted); white-space: nowrap; }
.note-narration { margin-top: 7px; font-size: 12.5px; line-height: 1.8; color: var(--ink-2); }
.note-bullets { margin: 9px 0 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 6px; }
.note-bullets li { position: relative; padding-left: 15px; font-size: 12.5px; line-height: 1.75; color: var(--ink-2); }
.note-bullets li::before { content: ''; position: absolute; left: 2px; top: 9px; width: 5px; height: 5px; border-radius: 50%; background: var(--primary); opacity: 0.7; }
.note-formula { margin-top: 9px; display: flex; align-items: flex-start; gap: 8px; padding: 9px 11px; border-radius: 10px; background: var(--surface-2); border: 1px solid var(--line); font-size: 12px; overflow-x: auto; }
.note-formula span { flex: none; font-size: 10.5px; font-weight: 700; letter-spacing: 0.06em; color: var(--primary-dark); padding-top: 1px; }
.note-formula code { font-family: var(--font-latin); font-size: 12px; line-height: 1.65; color: var(--ink); white-space: pre-wrap; word-break: break-word; }
.note-tip { margin-top: 9px; display: flex; align-items: flex-start; gap: 7px; padding: 9px 11px; border-radius: 10px; background: color-mix(in srgb, var(--gold) 10%, var(--surface)); border: 1px solid color-mix(in srgb, var(--gold) 30%, var(--line)); font-size: 12px; line-height: 1.7; color: var(--ink-2); }
.note-tip svg { flex: none; margin-top: 3px; color: var(--gold); }
.note-tip b { color: var(--ink); }

/* Catalog */
.cat-sub { margin-top: 8px; font-size: 12px; line-height: 1.7; color: var(--ink-3); }
.cat-sub b { color: var(--primary-dark); }
.catalog-card .sec-title.side-catalog-title { font-size: 16px; margin-top: 2px; }
.cat-course { margin-top: 12px; padding: 11px 12px; border-radius: 12px; background: var(--surface-2); border: 1px solid var(--line); display: flex; flex-direction: column; gap: 6px; }
.cat-course-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
.cat-course-top b { font-size: 12.5px; line-height: 1.5; color: var(--ink); }
.cat-course-meta { display: flex; flex-wrap: wrap; gap: 4px 10px; font-size: 10.5px; line-height: 1.55; color: var(--ink-3); }
.catalog-card .catalog-list { max-height: 460px; margin-top: 10px; }
.catalog-list { margin-top: 14px; display: flex; flex-direction: column; gap: 2px; max-height: 460px; overflow-y: auto; padding-right: 4px; scrollbar-width: thin; }
.cat-chapter { position: sticky; top: 0; z-index: 1; margin-top: 8px; padding: 6px 8px; border-radius: 8px; background: var(--surface); color: var(--primary-dark); font-family: var(--font-serif); font-size: 11.5px; font-weight: 700; letter-spacing: 0.01em; box-shadow: 0 1px 0 var(--line); }
.cat-chapter:first-child { margin-top: 0; }
.catalog-item { display: flex; align-items: flex-start; gap: 8px; padding: 8px 8px; border-radius: 10px; text-align: left; transition: background 0.15s; }
.catalog-item:hover { background: var(--surface-2); }
.catalog-item.active { background: color-mix(in srgb, var(--primary) 9%, transparent); box-shadow: inset 2.5px 0 0 var(--primary); }
.ci-num { flex: none; min-width: 48px; padding-top: 1px; text-align: right; font-size: 10.5px; font-weight: 700; line-height: 1.55; color: var(--ink-3); white-space: nowrap; }
.catalog-item.active .ci-num { color: var(--primary); }
.ci-title { flex: 1; min-width: 0; font-size: 12px; line-height: 1.55; color: var(--ink-2); white-space: normal; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
.catalog-item.active .ci-title { color: var(--ink); font-weight: 600; }
.ci-tag { flex: none; padding: 2px 6px; border-radius: 6px; background: var(--primary); color: #fff8ef; font-size: 9.5px; font-weight: 700; line-height: 1.4; white-space: nowrap; }
.ci-time { flex: none; font-size: 10px; color: var(--muted); white-space: nowrap; padding-top: 2px; }
.ci-now { flex: none; color: var(--primary); margin-top: 3px; }

/* Lesson nav */
.lesson-nav { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.ln-card { display: flex; flex-direction: column; gap: 7px; padding: 16px 18px; border-radius: 16px; background: var(--surface); border: 1px solid var(--line); text-align: left; transition: border-color 0.2s, box-shadow 0.2s, transform 0.2s; }
.ln-card:hover { border-color: color-mix(in srgb, var(--primary) 40%, var(--line)); box-shadow: var(--shadow-sm); transform: translateY(-1px); }
.ln-dir { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; font-weight: 700; letter-spacing: 0.08em; color: var(--ink-3); }
.ln-dir svg { color: var(--primary); }
.ln-title { font-size: 13px; font-weight: 600; color: var(--ink); line-height: 1.5; }
.ln-next { text-align: right; align-items: flex-end; }
.ln-empty { visibility: hidden; }

/* Quiz */
.quiz-card { scroll-margin-top: 90px; transition: box-shadow 0.4s, border-color 0.4s; }
.quiz-card.ended { border-color: rgba(201, 80, 44, 0.45); box-shadow: 0 0 0 4px rgba(201, 80, 44, 0.07), var(--shadow-sm); }
.quiz-count-badge { font-family: var(--font-latin); font-size: 12px; font-weight: 700; color: var(--primary-dark); background: var(--primary-soft); border-radius: 8px; padding: 3px 8px; margin-left: 6px; vertical-align: middle; }
.quiz-sub { margin-top: 6px; font-size: 12.5px; color: var(--ink-3); }
.last-score { text-align: center; flex: none; background: var(--surface-2); border: 1px solid var(--line); border-radius: 14px; padding: 8px 16px; }
.last-score span { display: block; font-size: 10.5px; color: var(--ink-3); }
.last-score b { font-family: var(--font-display); font-size: 26px; font-weight: 600; color: var(--primary-dark); line-height: 1.1; }
.ended-tip { display: flex; align-items: center; gap: 7px; margin-top: 14px; padding: 10px 13px; border-radius: 11px; background: var(--primary-soft); color: var(--primary-dark); font-size: 12.5px; font-weight: 500; }
.quiz-result-banner { display: flex; align-items: center; gap: 16px; margin-top: 16px; padding: 16px 18px; border-radius: 16px; background: var(--surface-2); border: 1px solid var(--line); flex-wrap: wrap; }
.quiz-result-banner.perfect { background: linear-gradient(135deg, #eaf4ee, #f8f5ea); border-color: rgba(46, 107, 87, 0.25); }
.qr-score { display: flex; align-items: baseline; gap: 2px; flex: none; }
.qr-num { font-family: var(--font-display); font-size: 46px; font-weight: 600; line-height: 1; color: var(--green); }
.quiz-result-banner:not(.perfect) .qr-num { color: var(--primary); }
.qr-unit { font-size: 13px; color: var(--ink-3); }
.qr-main { flex: 1; min-width: 200px; }
.qr-main b { font-size: 14.5px; color: var(--ink); }
.qr-main p { margin-top: 3px; font-size: 12.5px; color: var(--ink-3); line-height: 1.65; }

.quiz-list { margin-top: 8px; display: flex; flex-direction: column; gap: 8px; }
.quiz-item { padding: 18px 4px; }
.quiz-item + .quiz-item { border-top: 1px dashed var(--line); }
.quiz-q-head { display: flex; align-items: flex-start; gap: 9px; flex-wrap: wrap; }
.q-index { font-family: var(--font-display); font-size: 16px; font-weight: 600; color: var(--primary); flex: none; line-height: 1.6; }
.q-stem { flex: 1; min-width: 220px; font-size: 14.5px; font-weight: 600; line-height: 1.7; color: var(--ink); }
.quiz-options { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; margin-top: 12px; }
.quiz-option { display: flex; align-items: flex-start; gap: 10px; padding: 11px 13px; border-radius: 12px; border: 1.5px solid var(--line); background: var(--surface); text-align: left; transition: all 0.2s var(--ease); position: relative; }
.quiz-option:not(:disabled):hover { border-color: var(--line-strong); background: var(--surface-2); }
.quiz-option .opt-key { width: 24px; height: 24px; border-radius: 8px; background: var(--surface-2); border: 1px solid var(--line); display: grid; place-items: center; font-family: var(--font-latin); font-size: 11.5px; font-weight: 800; color: var(--ink-2); flex: none; }
.quiz-option .opt-text { flex: 1; font-size: 13px; line-height: 1.6; color: var(--ink-2); padding-top: 1px; }
.quiz-option.selected { border-color: var(--ink); background: var(--surface-2); }
.quiz-option.selected .opt-key { background: var(--ink); color: #fff; border-color: var(--ink); }
.quiz-option.correct { border-color: var(--green); background: #f1f8f4; }
.quiz-option.correct .opt-key { background: var(--green); color: #fff; border-color: var(--green); }
.quiz-option.wrong { border-color: var(--danger); background: #fdf1ee; }
.quiz-option.wrong .opt-key { background: var(--danger); color: #fff; border-color: var(--danger); }
.quiz-option.dim { opacity: 0.55; }
.opt-ico { flex: none; margin-top: 2px; }
.opt-ico.ok { color: var(--green); }
.opt-ico.bad { color: var(--danger); }
.quiz-explain { margin-top: 12px; padding: 14px 16px; border-radius: 14px; background: var(--surface-2); border: 1px solid var(--line); }
.qe-head { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }
.qe-head b { font-family: var(--font-latin); }
.qe-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.qe-block.wide { grid-column: 1 / -1; background: var(--surface); border: 1px solid var(--line); border-radius: 11px; padding: 10px 12px; }
.qe-label { font-size: 11px; font-weight: 700; letter-spacing: 0.08em; color: var(--primary-dark); margin-bottom: 4px; }
.qe-block p { font-size: 12.5px; line-height: 1.75; color: var(--ink-2); }
.pre-line { white-space: pre-line; }
.inline-ico { display: inline; vertical-align: -2px; color: var(--primary); margin-right: 3px; }
.quiz-foot { display: flex; align-items: center; justify-content: space-between; gap: 16px; margin-top: 10px; padding-top: 16px; border-top: 1px solid var(--line); flex-wrap: wrap; }
.quiz-progress { flex: 1; min-width: 180px; max-width: 280px; font-size: 12px; color: var(--ink-3); }
.quiz-progress b { color: var(--ink); }
.quiz-progress .progress-track { margin-top: 6px; }

/* Sidebar */
.vd-side { display: flex; flex-direction: column; gap: 16px; position: sticky; top: calc(var(--topbar-h) + 16px); }
.side-card { padding: 20px; }
.side-title { font-family: var(--font-serif); font-size: 16px; font-weight: 700; color: var(--ink); }
.side-desc { margin-top: 9px; font-size: 12.5px; line-height: 1.8; color: var(--ink-3); }
.side-tags { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
.side-facts { margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--line); display: flex; flex-direction: column; gap: 9px; }
.side-facts > div { display: flex; align-items: center; justify-content: space-between; gap: 12px; font-size: 12.5px; }
.side-facts span { color: var(--ink-3); flex: none; }
.side-facts b { font-weight: 600; color: var(--ink); text-align: right; }
.side-note { display: flex; align-items: flex-start; gap: 7px; margin-top: 14px; padding: 10px 11px; border-radius: 11px; background: var(--surface-2); font-size: 11.5px; line-height: 1.65; color: var(--ink-3); }
.side-note svg { color: var(--primary); flex: none; margin-top: 2px; }
.record-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 12px; }
.record-grid > div { background: var(--surface-2); border: 1px solid var(--line); border-radius: 13px; padding: 11px 12px; text-align: center; }
.record-grid b { display: block; font-family: var(--font-display); font-size: 28px; font-weight: 600; line-height: 1.1; color: var(--ink); }
.record-grid span { display: block; margin-top: 3px; font-size: 11px; color: var(--ink-3); }
.record-time { margin-top: 10px; font-size: 11px; color: var(--muted); text-align: center; }
.linked-notes { margin-top: 12px; display: flex; flex-direction: column; gap: 5px; }
.linked-note { display: flex; align-items: center; gap: 7px; padding: 8px 10px; border-radius: 10px; background: var(--surface-2); border: 1px solid var(--line); font-size: 12px; color: var(--ink-2); transition: all 0.2s; }
.linked-note:hover { border-color: var(--primary); color: var(--primary-dark); }
.linked-note svg:first-child { color: var(--primary); flex: none; }
.linked-note span { flex: 1; }
.related-list { margin-top: 10px; display: flex; flex-direction: column; gap: 8px; }
.related-item { display: flex; align-items: center; gap: 10px; padding: 6px; border-radius: 12px; transition: background 0.2s; }
.related-item:hover { background: var(--surface-2); }
.rel-cover { width: 54px; height: 46px; border-radius: 10px; display: grid; place-items: center; font-family: var(--font-display); font-style: italic; font-size: 18px; font-weight: 600; color: #fff8ef; flex: none; }
.rel-main { flex: 1; min-width: 0; }
.rel-title { font-size: 12.5px; font-weight: 600; line-height: 1.45; color: var(--ink); }
.rel-sub { display: block; margin-top: 2px; font-size: 11px; color: var(--ink-3); }

@media (max-width: 1100px) {
  .detail-grid { grid-template-columns: 1fr; }
  .vd-side { position: static; display: grid; grid-template-columns: 1fr 1fr; align-items: start; }
  .vd-side > :last-child:nth-child(odd) { grid-column: 1 / -1; }
}
@media (max-width: 720px) {
  .note-title { flex-direction: column; gap: 2px; }
  .note-rail { width: 26px; }
  .catalog-card .catalog-list { max-height: 380px; }
  .quiz-options { grid-template-columns: 1fr; }
  .qe-grid { grid-template-columns: 1fr; }
  .vd-side { display: flex; }
  .quiz-foot { flex-direction: column; align-items: stretch; }
  .quiz-progress { max-width: none; }
}
</style>
