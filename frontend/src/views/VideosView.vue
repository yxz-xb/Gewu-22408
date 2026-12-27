<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  Search, PlayCircle, BookOpen, ChevronRight, Layers3, Sparkles, X, ArrowRight,
  ListTree, Star, ExternalLink, GraduationCap, Clock3,
} from 'lucide-vue-next'
import api from '@/api'
import { SUBJECT_ORDER, subjectMeta } from '@/utils/subjects'
import SubjectBadge from '@/components/SubjectBadge.vue'
import EmptyState from '@/components/EmptyState.vue'

const router = useRouter()
const loading = ref(true)
const error = ref('')
const data = ref({ items: [], courses: [], total: 0, stats: { total: 0, bySubject: {} } })
const activeSubject = ref('')
const keyword = ref('')

const subjects = computed(() => {
  const all = data.value.courses || []
  return SUBJECT_ORDER.map((id) => ({
    id,
    label: subjectMeta(id).short,
    full: subjectMeta(id).name,
    color: subjectMeta(id).color,
    count: all.filter((c) => c.subject === id).length,
    chapters: all.filter((c) => c.subject === id).reduce((s, c) => s + (c.chapters?.length || 0), 0),
  }))
})

// 每门课程中，按分P页码找到对应的精选精讲（若有）
const curatedByPage = computed(() => {
  const map = {}
  for (const v of data.value.items || []) {
    const cid = v.biliCourseId
    if (!cid) continue
    if (!map[cid]) map[cid] = {}
    map[cid][v.biliPage] = v
    const course = (data.value.courses || []).find((c) => c.id === cid)
    const p = course?.pages?.[v.biliStart || 0]
    if (p?.page) map[cid][p.page] = v
  }
  return map
})

function chapterCurated(course, ch) {
  const map = curatedByPage.value[course.id] || {}
  return (ch.pages || []).map((p) => map[p.page]).filter(Boolean)
}

function prettyPart(part) {
  return String(part || '')
    .replace(/^\d+(?:[._]\d+)*[._]\s*/, '')
    .replace(/_/g, ' · ')
    .trim() || String(part || '')
}

const courseGroups = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  const out = []
  for (const sid of SUBJECT_ORDER) {
    if (activeSubject.value && activeSubject.value !== sid) continue
    let courses = (data.value.courses || []).filter((c) => c.subject === sid)
    if (kw) {
      courses = courses
        .map((c) => {
          const courseHit = [c.title, c.owner, c.subSubject, subjectMeta(sid).name].join(' ').toLowerCase().includes(kw)
          let chapters = c.chapters || []
          if (!courseHit) {
            chapters = chapters.filter((ch) => [ch.title, ch.firstPart, ...(ch.pages || []).map((p) => p.part)].join(' ').toLowerCase().includes(kw))
          }
          return { ...c, chapters, _matched: courseHit || chapters.length > 0 }
        })
        .filter((c) => c._matched)
    }
    if (!courses.length) continue
    out.push({ subject: sid, meta: subjectMeta(sid), courses })
  }
  return out
})

const totalChapters = computed(() => (data.value.courses || []).reduce((s, c) => s + (c.chapters?.length || 0), 0))

async function load() {
  loading.value = true
  error.value = ''
  try {
    data.value = await api.get('/videos')
  } catch (e) {
    error.value = e.message || '视频库加载失败'
  } finally {
    loading.value = false
  }
}

function chooseSubject(id) {
  activeSubject.value = id
  const el = document.getElementById('course-list')
  if (el) window.scrollTo({ top: Math.max(0, el.getBoundingClientRect().top + window.scrollY - 128), behavior: 'smooth' })
}

function openChapter(course, ch) {
  const v = (curatedByPage.value[course.id] || {})[ch.firstPage]
  if (v) router.push(`/videos/${v.id}`)
  else router.push(`/videos/course-${course.id}-p${ch.firstPage}`)
}

onMounted(load)
</script>

<template>
  <div class="page videos-page">
    <div class="page-head">
      <div>
        <div class="kicker">
          LECTURE LIBRARY · 视频精讲
          <span v-if="data.meta?.year" class="edition-chip">{{ data.meta.year }} 版</span>
        </div>
        <h1>视频精讲</h1>
        <p class="lead">每门课程完整列出从第一章到最后一章的章节目录；点击任意章节，直接进入该章第一讲的课堂。每节精讲都配有独立的图文精讲，系统讲解本节主要内容。</p>
      </div>
      <div class="head-stats">
        <div class="hstat"><b class="display">{{ data.courses?.length || 0 }}</b><span>门课程</span></div>
        <div class="hstat"><b class="display">{{ totalChapters }}</b><span>个章节</span></div>
        <div class="hstat"><b class="display">{{ data.stats?.total || 0 }}</b><span>节精选精讲</span></div>
      </div>
    </div>

    <!-- 科目切换 + 搜索 -->
    <div class="subject-dock card">
      <button class="sd-tab" :class="{ active: !activeSubject }" @click="chooseSubject('')">
        <Layers3 :size="15" /> 全部科目 <span class="sd-count latin">{{ data.courses?.length || 0 }}</span>
      </button>
      <button
        v-for="s in subjects" :key="s.id" class="sd-tab" :class="{ active: activeSubject === s.id }"
        :style="{ '--sc': s.color }" @click="chooseSubject(s.id)"
      >
        <span class="sd-dot" /> {{ s.label }}
        <span class="sd-count latin">{{ s.count }} 课 · {{ s.chapters }} 章</span>
      </button>
      <div class="sd-tools">
        <div class="input-icon sd-search">
          <Search :size="14" />
          <input v-model="keyword" class="input" placeholder="搜索课程、章节或讲次…" />
        </div>
        <button v-if="activeSubject || keyword" class="btn btn-ghost btn-sm" @click="activeSubject = ''; keyword = ''"><X :size="13" /> 清空</button>
      </div>
    </div>

    <div v-if="loading" class="course-list">
      <div v-for="i in 3" :key="i" class="skeleton" style="height: 300px; border-radius: 24px" />
    </div>

    <div v-else-if="error" class="card">
      <EmptyState :icon="Sparkles" title="视频库暂时无法加载" :text="error">
        <button class="btn btn-primary" @click="load">重新加载</button>
      </EmptyState>
    </div>

    <div v-else-if="!courseGroups.length" class="card">
      <EmptyState :icon="Search" title="没有找到匹配的章节" text="换一个关键词，或清空筛选查看全部课程章节。">
        <button class="btn btn-soft" @click="activeSubject = ''; keyword = ''">清空筛选</button>
      </EmptyState>
    </div>

    <div v-else id="course-list" class="course-list">
      <section v-for="g in courseGroups" :key="g.subject" class="subject-section">
        <header class="subject-head">
          <div class="sh-left">
            <SubjectBadge :subject="g.subject" />
            <div>
              <h2>{{ g.meta.name }}</h2>
              <p>{{ g.meta.desc }} · {{ g.courses.length }} 门课程</p>
            </div>
          </div>
          <span class="sh-count">{{ g.courses.reduce((s, c) => s + (c.chapters?.length || 0), 0) }} 个章节</span>
        </header>

        <article v-for="c in g.courses" :key="c.id" class="course-card card" :style="{ '--c': g.meta.color, '--c-soft': g.meta.soft }">
          <header class="course-head">
            <div class="course-cover" :style="{ background: `linear-gradient(145deg, ${g.meta.color}, color-mix(in srgb, ${g.meta.color} 45%, #101c18))` }">
              <span class="cc-mark display">{{ (c.subSubject || g.subject).slice(0, 2).toUpperCase() }}</span>
            </div>
            <div class="course-main">
              <div class="course-tags">
                <span class="tag solid-primary">{{ c.qualityTag || '精品课程' }}</span>
                <span class="tag"><BookOpen :size="11" /> {{ c.chapters?.length || 0 }} 章</span>
                <span class="tag">{{ c.pageCount || c.pages?.length }} 讲原课</span>
                <span v-if="c.popularityLabel" class="tag"><Star :size="11" /> {{ c.popularityLabel }}</span>
              </div>
              <h3 class="course-title">{{ c.title }}</h3>
              <p class="course-owner">{{ c.owner }} · {{ c.edition }}</p>
            </div>
            <a v-if="c.url" class="btn btn-soft btn-sm course-link" :href="c.url" target="_blank" rel="noopener noreferrer" @click.stop><ExternalLink :size="13" /> B 站原课</a>
          </header>

          <div class="chapter-grid">
            <button
              v-for="(ch, ci) in c.chapters" :key="ch.title + ci" class="chapter-item"
              :title="`打开 ${ch.title} 的第一讲`" @click="openChapter(c, ch)"
            >
              <span class="ch-idx display">{{ String(ci + 1).padStart(2, '0') }}</span>
              <span class="ch-main">
                <span class="ch-title">{{ ch.title }}</span>
                <span class="ch-meta">课程第 {{ ch.pageFrom }} 讲 — 第 {{ ch.pageTo }} 讲 · 共 {{ ch.lectureCount }} 讲</span>
                <span class="ch-first"><PlayCircle :size="12" /> 本章第一讲：{{ prettyPart(ch.firstPart) }}</span>
                <span v-if="chapterCurated(c, ch).length" class="ch-curated-list">
                  <span v-for="v in chapterCurated(c, ch)" :key="v.id" class="ch-curated" @click.stop="router.push(`/videos/${v.id}`)">
                    <Sparkles :size="11" /> 精选精讲：{{ v.title }}
                  </span>
                </span>
              </span>
              <span class="ch-go"><ArrowRight :size="15" /></span>
            </button>
          </div>
        </article>
      </section>
    </div>

    <p class="video-foot-note"><ListTree :size="13" /> 章节从第一章排列到最后一章；点击章节进入「本章第一讲」，点击章节内的「精选精讲」可直接查看带完整图文精讲与课后题的精选课时。</p>
  </div>
</template>

<style scoped>
.head-stats { display: flex; gap: 26px; }
.hstat { text-align: right; }
.hstat b { display: block; font-family: var(--font-display); font-size: 32px; font-weight: 600; line-height: 1; color: var(--ink); }
.hstat span { display: block; margin-top: 4px; font-size: 11.5px; color: var(--ink-3); }

.subject-dock { position: sticky; top: calc(var(--topbar-h) + 8px); z-index: 30; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding: 11px 14px; margin-bottom: 20px; background: color-mix(in srgb, var(--surface) 92%, transparent); backdrop-filter: blur(14px); border: 1px solid var(--line); box-shadow: var(--shadow-sm); }
.sd-tab { display: inline-flex; align-items: center; gap: 6px; height: 36px; padding: 0 13px; border-radius: 11px; font-size: 12.5px; font-weight: 600; color: var(--ink-3); background: var(--surface-2); border: 1px solid transparent; transition: all 0.22s var(--ease); white-space: nowrap; }
.sd-tab:hover { color: var(--ink); border-color: var(--line-strong); transform: translateY(-1px); }
.sd-tab.active { background: var(--ink); color: #fbf4e6; box-shadow: 0 12px 22px -14px rgba(27, 41, 38, 0.7); }
.sd-tab.active .sd-count { color: #f0b07c; }
.sd-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--sc); box-shadow: 0 0 0 3px color-mix(in srgb, var(--sc) 18%, transparent); }
.sd-count { font-size: 10.5px; font-weight: 800; opacity: 0.72; }
.sd-tools { display: flex; align-items: center; gap: 6px; margin-left: auto; }
.sd-search { width: 220px; }
.sd-search .input { height: 34px; border-radius: 10px; background: var(--surface-2); font-size: 12px; }

.course-list { display: flex; flex-direction: column; gap: 26px; }
.subject-section { display: flex; flex-direction: column; gap: 14px; }
.subject-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 2px 4px; }
.sh-left { display: flex; align-items: center; gap: 10px; }
.subject-head h2 { font-family: var(--font-serif); font-size: 20px; font-weight: 800; color: var(--ink); line-height: 1.25; }
.subject-head p { margin-top: 2px; font-size: 11.5px; color: var(--ink-3); }
.sh-count { font-size: 11.5px; font-weight: 700; color: var(--primary-dark); background: var(--primary-soft); padding: 4px 10px; border-radius: 99px; white-space: nowrap; }

.course-card { overflow: hidden; padding: 0; border-radius: 24px; }
.course-head { display: flex; align-items: center; gap: 14px; padding: 16px 18px; background: linear-gradient(135deg, var(--c-soft), var(--surface) 70%); border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.course-cover { width: 58px; height: 58px; border-radius: 16px; display: grid; place-items: center; color: #fbf4e6; flex: none; box-shadow: 0 12px 22px -14px rgba(0, 0, 0, 0.6); }
.cc-mark { font-family: var(--font-display); font-size: 20px; font-weight: 600; letter-spacing: 0.02em; }
.course-main { flex: 1; min-width: 220px; }
.course-tags { display: flex; flex-wrap: wrap; gap: 5px; }
.course-tags .tag { display: inline-flex; align-items: center; gap: 3px; padding: 2px 8px; font-size: 10px; }
.course-title { margin-top: 6px; font-family: var(--font-serif); font-size: 17px; font-weight: 800; color: var(--ink); line-height: 1.4; }
.course-owner { margin-top: 2px; font-size: 11.5px; color: var(--ink-3); }
.course-link { flex: none; }

.chapter-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0 12px; padding: 10px 16px 16px; }
.chapter-item { display: flex; align-items: flex-start; gap: 11px; padding: 13px 10px; border-radius: 14px; text-align: left; border: 1px solid transparent; transition: all 0.24s var(--ease); position: relative; }
.chapter-item:hover { background: var(--surface-2); border-color: var(--line); transform: translateY(-2px); box-shadow: 0 14px 26px -24px rgba(15, 28, 24, 0.5); }
.chapter-item + .chapter-item { border-top: 1px dashed var(--line); border-radius: 0 0 14px 14px; }
.chapter-item:hover + .chapter-item, .chapter-item:hover { border-top-color: transparent; }
.ch-idx { font-family: var(--font-display); font-size: 20px; font-weight: 600; color: var(--c); flex: none; line-height: 1.25; width: 26px; }
.ch-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.ch-title { font-family: var(--font-serif); font-size: 14.5px; font-weight: 700; color: var(--ink); line-height: 1.45; }
.ch-meta { font-family: var(--font-latin); font-size: 11px; color: var(--ink-3); line-height: 1.5; }
.ch-first { display: flex; align-items: center; gap: 4px; font-size: 11.5px; color: var(--ink-2); line-height: 1.5; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.ch-first svg { color: var(--primary); flex: none; }
.ch-curated-list { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 3px; }
.ch-curated { display: inline-flex; align-items: center; gap: 3px; max-width: 100%; padding: 3px 8px; border-radius: 8px; background: var(--primary-soft); color: var(--primary-dark); font-size: 10.5px; font-weight: 700; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; transition: all 0.18s; }
.ch-curated:hover { background: var(--primary); color: #fff8ef; }
.ch-curated svg { flex: none; }
.ch-go { flex: none; width: 28px; height: 28px; border-radius: 9px; display: grid; place-items: center; color: var(--ink-3); background: var(--surface-2); margin-top: 2px; transition: all 0.22s; }
.chapter-item:hover .ch-go { background: var(--c); color: #fff8ef; transform: translateX(2px); }
.video-foot-note { display: flex; align-items: center; justify-content: center; gap: 6px; margin-top: 20px; font-size: 11.5px; color: var(--ink-3); text-align: center; }
.video-foot-note svg { color: var(--primary); flex: none; }
.edition-chip { display: inline-flex; align-items: center; margin-left: 8px; padding: 2px 8px; border-radius: 999px; background: var(--primary-soft); color: var(--primary-dark); font-size: 10.5px; font-weight: 700; letter-spacing: 0.02em; vertical-align: middle; }

@media (max-width: 1000px) {
  .head-stats { display: none; }
  .sd-tools { width: 100%; margin-left: 0; }
  .sd-search { flex: 1; width: auto; }
  .subject-dock { position: static; }
}
@media (max-width: 760px) {
  .chapter-grid { grid-template-columns: 1fr; padding: 8px 12px 12px; }
  .course-head { padding: 14px; }
  .course-cover { width: 46px; height: 46px; border-radius: 13px; }
  .cc-mark { font-size: 16px; }
  .course-link { display: none; }
  .chapter-item + .chapter-item { border-top: 1px dashed var(--line); }
}
</style>
