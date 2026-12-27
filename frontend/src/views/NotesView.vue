<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Plus, Search, Trash2, Save, Eye, PenLine, NotebookPen, BookMarked, Link2, Clock3, Check, Loader2,
  ChevronRight, Sparkles, RotateCcw, ArrowRight, X, FileText, PlayCircle, Layers, Tag, AlertCircle,
  CircleCheck, RefreshCw, Volume2, Lightbulb, ArrowLeft,
} from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { SUBJECT_ORDER, subjectMeta } from '@/utils/subjects'
import { formatDate, relativeTime, wordCount } from '@/utils/format'
import MarkdownView from '@/components/MarkdownView.vue'
import SubjectBadge from '@/components/SubjectBadge.vue'
import EmptyState from '@/components/EmptyState.vue'

const route = useRoute()
const router = useRouter()
const ui = useUiStore()

const activeTab = ref(route.query.tab === 'vocab' ? 'vocab' : 'notes')
const notesLoaded = ref(false)

/* ============================== Notes ============================== */
const notesLoading = ref(true)
const notesError = ref('')
const notes = ref([])
const allTotal = ref(0)
const bySubject = ref({})
const subjectFilter = ref('')
const search = ref('')
const editing = reactive({ id: '', title: '', subject: '408', tagsText: '', content: '', source: null, updatedAt: '' })
const dirty = ref(false)
const saving = ref(false)
const deleting = ref(false)
const preview = ref(false)
let searchTimer = null
let notesSeq = 0

const folders = computed(() => [
  { id: '', label: '全部笔记', count: allTotal.value },
  ...SUBJECT_ORDER.map((s) => ({ id: s, label: subjectMeta(s).short, count: bySubject.value[s] || 0 })),
])
const hasEditing = computed(() => Boolean(editing.id || editing.title || editing.content))
const sourceLink = computed(() => {
  const s = editing.source
  if (!s) return null
  if (s.type === 'video' && s.id) return `/videos/${s.id}`
  return null
})

function stripMd(s) {
  return String(s || '')
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/[#>*`_\-|]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

async function loadNotes(selectId = null) {
  notesLoading.value = true
  notesError.value = ''
  const seq = ++notesSeq
  try {
    const res = await api.get('/notes', { subject: subjectFilter.value, q: search.value.trim() })
    if (seq !== notesSeq) return
    notes.value = res.items || []
    notesLoaded.value = true
    allTotal.value = res.allTotal || 0
    bySubject.value = res.bySubject || {}
    const targetId = selectId || editing.id || String(route.query.open || '')
    const found = notes.value.find((n) => n.id === targetId)
    if (found) {
      fillEditor(found)
    } else if (selectId) {
      // 目标笔记不在当前筛选结果中：清空筛选后重试
      if (subjectFilter.value || search.value) {
        subjectFilter.value = ''
        search.value = ''
        await loadNotes(selectId)
        return
      }
      newNote()
    } else if (!editing.id && notes.value.length) {
      fillEditor(notes.value[0])
    } else if (!notes.value.length && activeTab.value === 'notes') {
      newNote()
    }
  } catch (e) {
    if (seq === notesSeq) notesError.value = e.message || '笔记加载失败'
  } finally {
    if (seq === notesSeq) notesLoading.value = false
  }
}

function fillEditor(note) {
  editing.id = note.id
  editing.title = note.title || ''
  editing.subject = note.subject || '408'
  editing.tagsText = (note.tags || []).join('，')
  editing.content = note.content || ''
  editing.source = note.source || null
  editing.updatedAt = note.updatedAt || ''
  dirty.value = false
  preview.value = false
}

function selectNote(note) {
  if (dirty.value && editing.id !== note.id) {
    if (!window.confirm('当前笔记有未保存的修改，切换后将丢失，确定继续吗？')) return
  }
  fillEditor(note)
  router.replace({ query: { ...route.query, tab: 'notes', open: note.id } })
}

function newNote() {
  if (dirty.value && (editing.title || editing.content)) {
    if (!window.confirm('当前笔记有未保存的修改，新建后将丢失，确定继续吗？')) return
  }
  editing.id = ''
  editing.title = ''
  editing.subject = subjectFilter.value || '408'
  editing.tagsText = ''
  editing.content = ''
  editing.source = null
  editing.updatedAt = ''
  dirty.value = false
  preview.value = false
  if (activeTab.value === 'notes') {
    const q = { ...route.query, tab: 'notes' }
    delete q.open
    router.replace({ query: q })
  }
}

function markDirty() { dirty.value = true }

function onSearchInput() {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => loadNotes(), 300)
}

function setFolder(id) {
  if (dirty.value && (editing.title || editing.content)) {
    if (!window.confirm('当前笔记有未保存的修改，切换分类后将丢失，确定继续吗？')) return
  }
  subjectFilter.value = id
  loadNotes()
}

async function saveNote() {
  if (saving.value) return
  if (!editing.title.trim()) {
    ui.toast('请先填写笔记标题', 'error')
    return
  }
  saving.value = true
  const payload = {
    title: editing.title.trim(),
    subject: editing.subject,
    content: editing.content,
    tags: editing.tagsText.split(/[，,、\s]+/).map((t) => t.trim()).filter(Boolean),
    source: editing.source,
  }
  try {
    const isNew = !editing.id
    let saved
    if (!isNew) saved = await api.put(`/notes/${editing.id}`, payload)
    else saved = await api.post('/notes', payload)
    editing.id = saved.id
    editing.updatedAt = saved.updatedAt || ''
    dirty.value = false
    ui.toast(isNew ? '笔记已创建' : '笔记已保存')
    await loadNotes(saved.id)
    router.replace({ query: { ...route.query, tab: 'notes', open: saved.id } })
    window.dispatchEvent(new CustomEvent('yantu:notes-changed'))
  } catch (e) {
    ui.toast(e.message || '保存失败', 'error')
  } finally {
    saving.value = false
  }
}

async function deleteNote() {
  if (!editing.id || deleting.value) return
  if (!window.confirm(`确定删除笔记「${editing.title || '未命名'}」吗？删除后无法恢复。`)) return
  deleting.value = true
  try {
    await api.del(`/notes/${editing.id}`)
    ui.toast('笔记已删除', 'info')
    editing.id = ''
    dirty.value = false
    const q = { ...route.query, tab: 'notes' }
    delete q.open
    router.replace({ query: q })
    await loadNotes()
    window.dispatchEvent(new CustomEvent('yantu:notes-changed'))
  } catch (e) {
    ui.toast(e.message || '删除失败', 'error')
  } finally {
    deleting.value = false
  }
}

function switchTab(tab) {
  activeTab.value = tab
  router.replace({ query: { ...route.query, tab: tab === 'vocab' ? 'vocab' : undefined } })
  if (tab === 'vocab') loadVocab()
  else if (!notesLoaded.value) loadNotes()
}

/* ============================== Vocab ============================== */
const vocabLoading = ref(false)
const vocabError = ref('')
const vocabItems = ref([])
const vocabStats = ref({ total: 0, 生疏: 0, 熟悉: 0, 掌握: 0, dueCount: 0 })
const vocabLoaded = ref(false)
const statusFilter = ref('')
const vocabSearch = ref('')
const addWord = ref('')
const addMeaning = ref('')
const adding = ref(false)
const busyWord = ref('')
const queue = ref([])
const queueIndex = ref(0)
const revealed = ref(false)
const reviewStats = reactive({ known: 0, unknown: 0 })
const reviewing = ref(false)
const reviewError = ref('')
let vocabSeq = 0
let vocabSearchTimer = null

const STATUS_ORDER = ['生疏', '熟悉', '掌握']
const currentCard = computed(() => queue.value[queueIndex.value] || null)
const reviewFinished = computed(() => queue.value.length > 0 && queueIndex.value >= queue.value.length)
const reviewProgress = computed(() => (queue.value.length ? Math.round((Math.min(queueIndex.value, queue.value.length) / queue.value.length) * 100) : 0))
const vocabSort = ref('recent')
const vocabFiltered = computed(() => {
  const arr = [...vocabItems.value]
  if (vocabSort.value === 'alpha') arr.sort((a, b) => String(a.word || '').localeCompare(String(b.word || '')))
  else if (vocabSort.value === 'reviews') arr.sort((a, b) => (b.reviewCount || 0) - (a.reviewCount || 0))
  else if (vocabSort.value === 'due') {
    arr.sort((a, b) => Number(Boolean(b.due)) - Number(Boolean(a.due)) || String(a.nextReviewAt || '').localeCompare(String(b.nextReviewAt || '')))
  } else arr.sort((a, b) => String(b.addedAt || '').localeCompare(String(a.addedAt || '')))
  return arr
})

async function loadVocab() {
  vocabLoading.value = true
  vocabError.value = ''
  const seq = ++vocabSeq
  try {
    const res = await api.get('/vocab', { status: statusFilter.value, q: vocabSearch.value.trim() })
    if (seq !== vocabSeq) return
    vocabItems.value = res.items || []
    vocabStats.value = res.stats || { total: 0, 生疏: 0, 熟悉: 0, 掌握: 0, dueCount: 0 }
    vocabLoaded.value = true
  } catch (e) {
    if (seq === vocabSeq) vocabError.value = e.message || '生词本加载失败'
  } finally {
    if (seq === vocabSeq) vocabLoading.value = false
  }
}

function setVocabStatus(s) {
  statusFilter.value = statusFilter.value === s ? '' : s
  loadVocab()
}
function onVocabSearch() {
  clearTimeout(vocabSearchTimer)
  vocabSearchTimer = setTimeout(loadVocab, 300)
}

async function submitAddWord() {
  const w = addWord.value.trim()
  if (!w) {
    ui.toast('请输入要添加的单词', 'error')
    return
  }
  adding.value = true
  try {
    const res = await api.post('/vocab', { word: w, meaning: addMeaning.value.trim() || undefined, source: { type: 'manual', title: '手动添加' } })
    vocabStats.value = res.stats
    addWord.value = ''
    addMeaning.value = ''
    ui.toast(`已添加「${res.item.displayWord || w}」到生词本`)
    await loadVocab()
  } catch (e) {
    ui.toast(e.message || '添加失败', 'error')
  } finally {
    adding.value = false
  }
}

async function cycleStatus(item) {
  if (busyWord.value) return
  busyWord.value = item.word
  const idx = STATUS_ORDER.indexOf(item.status)
  const next = STATUS_ORDER[(idx + 1) % STATUS_ORDER.length]
  try {
    const res = await api.patch(`/vocab/${encodeURIComponent(item.word)}`, { status: next })
    vocabStats.value = res.stats
    const local = vocabItems.value.find((v) => v.word === item.word)
    if (local) {
      local.status = next
      if (next === '生疏') local.due = true
    }
    if (statusFilter.value && next !== statusFilter.value) await loadVocab()
  } catch (e) {
    ui.toast(e.message || '更新失败', 'error')
  } finally {
    busyWord.value = ''
  }
}

async function removeWord(item) {
  if (busyWord.value) return
  if (!window.confirm(`确定从生词本移除「${item.displayWord || item.word}」吗？`)) return
  busyWord.value = item.word
  try {
    const res = await api.del(`/vocab/${encodeURIComponent(item.word)}`)
    vocabStats.value = res.stats
    vocabItems.value = vocabItems.value.filter((v) => v.word !== item.word)
    if (statusFilter.value) await loadVocab()
    ui.toast('已从生词本移除', 'info')
  } catch (e) {
    ui.toast(e.message || '删除失败', 'error')
  } finally {
    busyWord.value = ''
  }
}

function startReview(singleItem = null) {
  const pool = singleItem ? [singleItem] : [...vocabItems.value]
  if (!pool.length) {
    ui.toast('生词本还是空的，先在阅读解析中查几个词吧', 'info')
    return
  }
  const order = { 生疏: 0, 熟悉: 1, 掌握: 2 }
  pool.sort((a, b) => (order[a.status] ?? 3) - (order[b.status] ?? 3))
  queue.value = pool
  queueIndex.value = 0
  revealed.value = false
  reviewStats.known = 0
  reviewStats.unknown = 0
  reviewError.value = ''
}

function finishReview() {
  queue.value = []
  queueIndex.value = 0
  revealed.value = false
}

async function answerReview(known) {
  if (!currentCard.value || reviewing.value) return
  reviewing.value = true
  reviewError.value = ''
  try {
    const res = await api.post('/vocab/review', { word: currentCard.value.word, known })
    vocabStats.value = res.stats
    const local = vocabItems.value.find((v) => v.word === currentCard.value.word)
    if (local) { local.status = res.item.status; local.reviewCount = res.item.reviewCount }
    queue.value[queueIndex.value] = { ...currentCard.value, status: res.item.status }
    if (known) reviewStats.known++
    else reviewStats.unknown++
    queueIndex.value++
    revealed.value = false
    if (queueIndex.value >= queue.value.length) {
      if (statusFilter.value) loadVocab()
    }
  } catch (e) {
    reviewError.value = e.message || '提交复习结果失败'
  } finally {
    reviewing.value = false
  }
}

/* ============================== lifecycle ============================== */
function onNotesChanged() {
  if (activeTab.value === 'notes') loadNotes(editing.id || null)
}

watch(() => route.query.tab, (tab) => {
  const next = tab === 'vocab' ? 'vocab' : 'notes'
  if (next !== activeTab.value) {
    activeTab.value = next
    if (next === 'vocab') loadVocab()
    else if (!notesLoaded.value) loadNotes()
  }
})
watch(() => route.query.open, (id) => {
  if (id && activeTab.value === 'notes') loadNotes(String(id))
})

onMounted(() => {
  window.addEventListener('yantu:notes-changed', onNotesChanged)
  if (activeTab.value === 'vocab') {
    loadVocab()
  } else {
    loadNotes(String(route.query.open || '') || null)
  }
})
onBeforeUnmount(() => {
  window.removeEventListener('yantu:notes-changed', onNotesChanged)
  clearTimeout(searchTimer)
  clearTimeout(vocabSearchTimer)
})
</script>

<template>
  <div class="page notes-page">
    <div class="page-head">
      <div>
        <div class="kicker">KNOWLEDGE BASE · 个人沉淀</div>
        <h1>个人笔记</h1>
        <p class="lead">把视频课堂与真题解析里的要点沉淀下来。笔记支持 Markdown、按科目归类与全文检索；生词本收录你在英语二阅读中点击收藏的单词，支持卡片复习与掌握度管理。</p>
      </div>
      <div class="head-tabs">
        <button :class="{ active: activeTab === 'notes' }" @click="switchTab('notes')"><NotebookPen :size="16" /> 我的笔记 <span class="latin">{{ allTotal }}</span></button>
        <button :class="{ active: activeTab === 'vocab' }" @click="switchTab('vocab')"><BookMarked :size="16" /> 生词本 <span class="latin">{{ vocabStats.total }}</span></button>
      </div>
    </div>

    <!-- ================= Notes tab ================= -->
    <template v-if="activeTab === 'notes'">
      <div class="notes-shell card">
        <!-- Folders -->
        <aside class="folders">
          <div class="pane-label">NOTEBOOKS</div>
          <button v-for="f in folders" :key="f.id" class="folder-item" :class="{ active: subjectFilter === f.id }" @click="setFolder(f.id)">
            <span class="folder-dot" :style="{ background: f.id ? subjectMeta(f.id).color : '#1B2926' }" />
            <span class="folder-name">{{ f.label }}</span>
            <span class="folder-count latin">{{ f.count }}</span>
          </button>
          <div class="folder-tip">
            <Lightbulb :size="14" />
            <p>在视频页点「记笔记」、在真题解析里点「加入笔记」，内容会自动关联来源并出现在这里。</p>
          </div>
        </aside>

        <!-- Note list -->
        <section class="note-list-pane">
          <div class="nl-top">
            <div class="input-icon nl-search">
              <Search :size="15" />
              <input v-model="search" class="input" placeholder="搜索笔记标题、正文、标签…" @input="onSearchInput" />
            </div>
            <button class="btn btn-primary btn-sm nl-new" @click="newNote"><Plus :size="15" /> 新建</button>
          </div>
          <div class="nl-meta">
            <span>{{ subjectFilter ? subjectMeta(subjectFilter).short : '全部笔记' }} · {{ notes.length }} 条</span>
            <span v-if="dirty" class="dirty-flag">当前笔记未保存</span>
          </div>
          <div class="nl-scroll">
            <div v-if="notesLoading" class="nl-loading">
              <div v-for="i in 4" :key="i" class="skeleton" style="height: 96px; border-radius: 14px" />
            </div>
            <div v-else-if="notesError" class="nl-empty">
              <AlertCircle :size="22" /><p>{{ notesError }}</p>
              <button class="btn btn-soft btn-sm" @click="loadNotes()">重试</button>
            </div>
            <div v-else-if="!notes.length" class="nl-empty">
              <NotebookPen :size="24" />
              <p>{{ search ? '没有找到匹配的笔记' : '这个分类下还没有笔记' }}</p>
              <button class="btn btn-soft btn-sm" @click="newNote">写第一条笔记</button>
            </div>
            <button v-for="n in notes" :key="n.id" class="note-card" :class="{ active: editing.id === n.id }" @click="selectNote(n)">
              <div class="nc-title ellipsis">{{ n.title }}</div>
              <div class="nc-excerpt clamp-2">{{ stripMd(n.content) || '（暂无正文）' }}</div>
              <div class="nc-foot">
                <SubjectBadge :subject="n.subject" size="sm" />
                <span v-if="n.source" class="nc-source"><component :is="n.source.type === 'video' ? PlayCircle : FileText" :size="12" /> {{ n.source.type === 'video' ? '视频' : '真题' }}</span>
                <span class="nc-time">{{ relativeTime(n.updatedAt) }}</span>
              </div>
            </button>
          </div>
        </section>

        <!-- Editor -->
        <section class="editor-pane">
          <template v-if="hasEditing">
            <div class="ed-top">
              <div class="ed-source">
                <template v-if="editing.source">
                  <Link2 :size="14" />
                  <component :is="sourceLink ? 'router-link' : 'span'" :to="sourceLink" class="ed-source-title ellipsis" :class="{ link: Boolean(sourceLink) }">
                    来自「{{ editing.source.title }}」
                  </component>
                  <span class="tag">{{ editing.source.type === 'video' ? '视频' : editing.source.type === 'paper' ? '试卷' : editing.source.type === 'question' ? '真题' : '记录' }}</span>
                </template>
                <template v-else>
                  <PenLine :size="14" /> <span class="muted">{{ editing.id ? '自由笔记' : '新建笔记' }}</span>
                </template>
              </div>
              <div class="ed-actions">
                <div class="mode-switch">
                  <button :class="{ active: !preview }" @click="preview = false"><PenLine :size="13" /> 编辑</button>
                  <button :class="{ active: preview }" @click="preview = true"><Eye :size="13" /> 预览</button>
                </div>
                <button v-if="editing.id" class="icon-btn danger" title="删除笔记" @click="deleteNote"><Trash2 :size="16" /></button>
                <button class="btn btn-primary btn-sm" :disabled="saving || !dirty" @click="saveNote">
                  <Loader2 v-if="saving" :size="14" class="spin" /><Save v-else :size="14" />
                  {{ saving ? '保存中…' : dirty ? '保存笔记' : '已保存' }}
                </button>
              </div>
            </div>

            <div class="ed-body">
              <input v-model="editing.title" class="ed-title" placeholder="给笔记起一个标题…" maxlength="80" @input="markDirty" />
              <div class="ed-meta">
                <div class="ed-meta-item">
                  <span class="em-label">科目</span>
                  <select v-model="editing.subject" class="select ed-select" @change="markDirty">
                    <option v-for="s in SUBJECT_ORDER" :key="s" :value="s">{{ subjectMeta(s).name }}</option>
                  </select>
                </div>
                <div class="ed-meta-item grow">
                  <span class="em-label"><Tag :size="12" /> 标签</span>
                  <input v-model="editing.tagsText" class="input ed-tags" placeholder="用逗号或空格分隔，例如：Cache，地址划分" @input="markDirty" />
                </div>
              </div>

              <template v-if="!preview">
                <textarea
                  v-model="editing.content" class="ed-textarea" placeholder="开始记录…&#10;&#10;支持 Markdown：# 标题、**加粗**、- 列表、表格、```代码块```。"
                  @input="markDirty"
                />
              </template>
              <div v-else class="ed-preview">
                <MarkdownView v-if="editing.content.trim()" :content="editing.content" />
                <div v-else class="ed-preview-empty">还没有内容可预览，切回「编辑」开始写吧。</div>
              </div>

              <div class="ed-foot">
                <span><Clock3 :size="13" /> {{ editing.id && editing.updatedAt ? `最近保存 ${formatDate(editing.updatedAt, true)}` : '尚未保存' }}</span>
                <span class="latin">{{ editing.content.length }} 字符 · {{ wordCount(editing.content) }} 词</span>
              </div>
            </div>
          </template>
          <EmptyState v-else :icon="NotebookPen" title="选择或新建一条笔记" text="从左侧选择一条笔记开始阅读与编辑，或新建一条记录今天的学习收获。">
            <button class="btn btn-primary" @click="newNote"><Plus :size="15" /> 新建笔记</button>
          </EmptyState>
        </section>
      </div>
    </template>

    <!-- ================= Vocab tab ================= -->
    <template v-else>
      <div class="vocab-banner card">
        <div class="vb-ico"><BookMarked :size="22" /></div>
        <div class="vb-text">
          <b>我的生词本</b>
          <p>在英语二阅读中点击不认识的单词查看释义，点击「收藏到生词本」后才会收录到这里；用右侧卡片按 1—2—4—7—15—30 天间隔复习，逐步从「生疏」升到「掌握」。</p>
        </div>
        <div class="vb-mini">
          <span><b class="display">{{ vocabStats.dueCount || 0 }}</b>今日待复习</span>
          <span><b class="display">{{ vocabStats['生疏'] || 0 }}</b>生疏词</span>
          <span><b class="display">{{ vocabStats['熟悉'] || 0 }}</b>巩固中</span>
          <span><b class="display">{{ vocabStats['掌握'] || 0 }}</b>已掌握</span>
        </div>
      </div>
      <div class="vocab-stats">
        <button class="vstat card" :class="{ active: statusFilter === '' }" @click="setVocabStatus('')">
          <span class="vs-label">全部生词</span><b class="display">{{ vocabStats.total }}</b><small>点击查看全部</small>
        </button>
        <button class="vstat card" :class="{ active: statusFilter === '生疏' }" style="--c:#C9502C" @click="setVocabStatus('生疏')">
          <span class="vs-label"><i class="vs-dot" /> 生疏</span><b class="display">{{ vocabStats['生疏'] }}</b><small>优先复习</small>
        </button>
        <button class="vstat card" :class="{ active: statusFilter === '熟悉' }" style="--c:#B8832C" @click="setVocabStatus('熟悉')">
          <span class="vs-label"><i class="vs-dot" /> 熟悉</span><b class="display">{{ vocabStats['熟悉'] }}</b><small>再巩固一次</small>
        </button>
        <button class="vstat card" :class="{ active: statusFilter === '掌握' }" style="--c:#2E6B57" @click="setVocabStatus('掌握')">
          <span class="vs-label"><i class="vs-dot" /> 掌握</span><b class="display">{{ vocabStats['掌握'] }}</b><small>已牢固掌握</small>
        </button>
      </div>

      <div class="vocab-layout">
        <!-- Word list -->
        <section class="card vocab-list-card">
          <div class="vl-top">
            <div class="input-icon vl-search">
              <Search :size="15" />
              <input v-model="vocabSearch" class="input" placeholder="搜索单词或释义…" @input="onVocabSearch" />
            </div>
            <div class="add-word">
              <input v-model="addWord" class="input add-input" placeholder="添加单词，如 resilient" @keyup.enter="submitAddWord" />
              <input v-model="addMeaning" class="input add-input meaning" placeholder="释义（可留空，AI 自动查词）" @keyup.enter="submitAddWord" />
              <button class="btn btn-primary btn-sm" :disabled="adding" @click="submitAddWord">
                <Loader2 v-if="adding" :size="14" class="spin" /><Plus v-else :size="14" /> 添加
              </button>
            </div>
          </div>
          <div class="vl-filter">
            <button v-for="s in ['', '生疏', '熟悉', '掌握']" :key="s" class="chip" :class="{ active: statusFilter === s }" @click="setVocabStatus(s)">
              {{ s || '全部' }} <span class="count">{{ s ? vocabStats[s] : vocabStats.total }}</span>
            </button>
            <select v-model="vocabSort" class="select vocab-sort" aria-label="排序方式">
              <option value="recent">最近收藏优先</option>
              <option value="due">待复习优先</option>
              <option value="alpha">按字母 A → Z</option>
              <option value="reviews">复习次数最多</option>
            </select>
            <span class="vl-hint">点击单词右侧状态可切换掌握度</span>
          </div>

          <div v-if="vocabLoading" class="vl-loading">
            <div v-for="i in 5" :key="i" class="skeleton" style="height: 66px; border-radius: 13px" />
          </div>
          <div v-else-if="vocabError" class="vl-empty">
            <AlertCircle :size="22" /><p>{{ vocabError }}</p>
            <button class="btn btn-soft btn-sm" @click="loadVocab">重试</button>
          </div>
          <div v-else-if="!vocabFiltered.length" class="vl-empty">
            <BookMarked :size="24" />
            <p>{{ vocabSearch ? '没有找到匹配的单词' : statusFilter ? `暂无「${statusFilter}」状态的单词` : '生词本还是空的。做一篇英语二阅读，点击不认识的单词查释义后，点「收藏到生词本」即可收录。' }}</p>
            <button v-if="!vocabSearch" class="btn btn-soft btn-sm" @click="router.push('/papers?subject=english')">去做英语二阅读</button>
          </div>
          <div v-else class="word-list">
            <div v-for="w in vocabFiltered" :key="w.word" class="word-row">
              <div class="wr-main">
                <div class="wr-word-line">
                  <span class="wr-word">{{ w.displayWord || w.word }}</span>
                  <span v-if="w.phonetic" class="wr-phonetic">{{ w.phonetic }}</span>
                  <span v-if="w.pos" class="wr-pos">{{ w.pos }}</span>
                  <span v-if="w.due" class="wr-due">今日待复习</span>
                </div>
                <div class="wr-meaning">{{ w.contextMeaning || w.meaning || '暂无释义' }}</div>
                <div v-if="w.commonMeanings?.length" class="wr-common">
                  <span v-for="(s, si) in w.commonMeanings.slice(0, 4)" :key="si" class="wr-sense" :class="{ key: si === 0 }">
                    <em v-if="s.pos">{{ s.pos }}</em>{{ s.text }}
                  </span>
                </div>
                <div class="wr-example" v-if="w.example">“{{ w.example }}”</div>
                <div class="wr-source" v-if="w.sources?.length">
                  <FileText :size="11" /> {{ w.sources[w.sources.length - 1].title || '学习记录' }}
                  <span v-if="w.reviewCount">· 已复习 {{ w.reviewCount }} 次</span>
                </div>
              </div>
              <div class="wr-actions">
                <button class="status-pill" :class="`st-${w.status}`" :disabled="busyWord === w.word" title="点击切换掌握度" @click="cycleStatus(w)">
                  <Loader2 v-if="busyWord === w.word" :size="12" class="spin" /><i v-else class="dot" /> {{ w.status }}
                </button>
                <button class="icon-btn sm" title="用这张卡片复习" @click="startReview(w)"><RotateCcw :size="15" /></button>
                <button class="icon-btn sm danger" title="移出生词本" @click="removeWord(w)"><Trash2 :size="15" /></button>
              </div>
            </div>
          </div>
        </section>

        <!-- Review card -->
        <aside class="card review-card">
          <div class="rc-head">
            <div>
              <div class="kicker no-line">FLASHCARDS</div>
              <h3 class="rc-title">卡片复习</h3>
            </div>
            <button v-if="queue.length" class="btn btn-ghost btn-sm" @click="finishReview"><X :size="14" /> 结束</button>
          </div>

          <!-- Idle -->
          <template v-if="!queue.length">
            <div class="review-idle">
              <div class="ri-art"><BookMarked :size="34" /></div>
              <b>按 1—2—4—7—15—30 天间隔复习</b>
              <p>系统会优先安排「生疏」词。看到单词先回忆词义，再翻面核对；认识就升一级，不认识就回到生疏，下次再来。</p>
              <div class="review-plan">
                <span><i class="dot" style="background:#C9502C" /> 生疏 → 认识后变熟悉</span>
                <span><i class="dot" style="background:#B8832C" /> 熟悉 → 认识后变掌握</span>
                <span><i class="dot" style="background:#2E6B57" /> 掌握 → 不认识退回熟悉</span>
              </div>
              <button class="btn btn-primary btn-lg btn-block" :disabled="!vocabItems.length" @click="startReview()">
                <Sparkles :size="17" /> {{ vocabItems.length ? `开始复习（${vocabItems.length} 词）` : '暂无单词可复习' }}
              </button>
              <p v-if="statusFilter" class="review-note">当前复习队列为筛选后的 {{ vocabItems.length }} 个单词</p>
            </div>
          </template>

          <!-- Finished -->
          <template v-else-if="reviewFinished">
            <div class="review-done">
              <div class="rd-art"><CircleCheck :size="36" /></div>
              <b>本轮复习完成</b>
              <p>共复习 {{ queue.length }} 个单词，认识 {{ reviewStats.known }} 个，不认识 {{ reviewStats.unknown }} 个。</p>
              <div class="rd-stats">
                <div><b class="display">{{ reviewStats.known }}</b><span>认识</span></div>
                <div><b class="display">{{ reviewStats.unknown }}</b><span>待加强</span></div>
              </div>
              <button class="btn btn-primary btn-block" @click="startReview()"><RotateCcw :size="15" /> 再来一轮</button>
              <button class="btn btn-soft btn-block mt-8" @click="finishReview">完成复习</button>
            </div>
          </template>

          <!-- Active card -->
          <template v-else-if="currentCard">
            <div class="rc-progress">
              <div class="row-between tiny muted"><span>第 <b class="latin">{{ queueIndex + 1 }}</b> / {{ queue.length }} 个</span><span class="latin">{{ reviewProgress }}%</span></div>
              <div class="progress-track mt-8"><span class="progress-fill" :style="{ width: reviewProgress + '%', background: 'var(--primary)' }" /></div>
            </div>
            <div class="flashcard" :class="{ revealed }" @click="revealed = true">
              <div class="fc-status"><span class="status-pill" :class="`st-${currentCard.status}`"><i class="dot" /> {{ currentCard.status }}</span></div>
              <div class="fc-word">{{ currentCard.displayWord || currentCard.word }}</div>
              <div class="fc-phonetic" v-if="currentCard.phonetic">{{ currentCard.phonetic }}</div>
              <transition name="fade" mode="out-in">
                <div v-if="!revealed" key="front" class="fc-front">
                  <span class="fc-pos" v-if="currentCard.pos">{{ currentCard.pos }}</span>
                  <p>先在心里回忆它的意思，再点击卡片查看释义</p>
                  <button class="btn btn-soft btn-sm" @click.stop="revealed = true"><Eye :size="14" /> 显示释义</button>
                </div>
                <div v-else key="back" class="fc-back">
                  <span class="fc-pos" v-if="currentCard.pos">{{ currentCard.pos }}</span>
                  <div class="fc-meaning">{{ currentCard.meaning || '暂无释义' }}</div>
                  <p v-if="currentCard.example" class="fc-example">“{{ currentCard.example }}”</p>
                </div>
              </transition>
            </div>
            <div v-if="reviewError" class="review-error">{{ reviewError }}</div>
            <div class="rc-actions">
              <button class="btn review-btn unknown" :disabled="reviewing" @click="answerReview(false)"><X :size="16" /> 不认识</button>
              <button class="btn review-btn known" :disabled="reviewing" @click="answerReview(true)"><Check :size="16" /> 认识</button>
            </div>
            <p class="rc-tip">认识 → 掌握度升一级；不认识 → 降回「生疏」，稍后再次出现</p>
          </template>
        </aside>
      </div>
    </template>

  </div>
</template>

<style scoped>
.head-tabs { display: inline-flex; padding: 4px; border-radius: 14px; background: var(--surface-3); gap: 3px; }
.head-tabs button { display: inline-flex; align-items: center; gap: 6px; height: 38px; padding: 0 15px; border-radius: 11px; font-size: 13px; font-weight: 600; color: var(--ink-3); transition: all 0.2s; white-space: nowrap; }
.head-tabs button span { font-family: var(--font-latin); font-size: 11px; font-weight: 800; opacity: 0.65; }
.head-tabs button.active { background: var(--surface); color: var(--ink); box-shadow: var(--shadow-sm); }
.head-tabs button.active span { color: var(--primary-dark); opacity: 1; }

/* Notes shell */
.notes-shell { display: grid; grid-template-columns: 178px 292px minmax(0, 1fr); height: calc(100vh - 238px); min-height: 620px; overflow: hidden; }
.folders { padding: 18px 12px 14px; border-right: 1px solid var(--line); background: var(--surface-2); display: flex; flex-direction: column; overflow-y: auto; }
.pane-label { font-family: var(--font-latin); font-size: 10px; font-weight: 700; letter-spacing: 0.16em; color: var(--muted); padding: 0 10px 10px; }
.folder-item { display: flex; align-items: center; gap: 8px; width: 100%; padding: 9px 10px; border-radius: 11px; text-align: left; font-size: 13px; color: var(--ink-2); transition: all 0.18s; }
.folder-item:hover { background: rgba(27, 41, 38, 0.05); }
.folder-item.active { background: var(--surface); color: var(--ink); font-weight: 700; box-shadow: var(--shadow-xs); }
.folder-dot { width: 8px; height: 8px; border-radius: 3px; flex: none; }
.folder-name { flex: 1; }
.folder-count { font-family: var(--font-latin); font-size: 11px; font-weight: 700; color: var(--muted); }
.folder-tip { margin-top: auto; padding: 11px 11px; border-radius: 12px; background: rgba(201, 80, 44, 0.07); border: 1px dashed rgba(201, 80, 44, 0.28); display: flex; align-items: flex-start; gap: 7px; }
.folder-tip svg { color: var(--primary); flex: none; margin-top: 2px; }
.folder-tip p { font-size: 11px; line-height: 1.65; color: var(--ink-3); }

.note-list-pane { border-right: 1px solid var(--line); display: flex; flex-direction: column; min-width: 0; background: var(--surface); }
.nl-top { display: flex; gap: 8px; padding: 14px 12px 8px; align-items: center; }
.nl-search { flex: 1; }
.nl-search .input { height: 36px; font-size: 12.5px; background: var(--surface-2); border-radius: 10px; padding-left: 34px; }
.nl-search :deep(svg) { left: 11px; width: 14px; height: 14px; }
.nl-new { height: 36px; flex: none; border-radius: 10px; padding: 0 11px; }
.nl-meta { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 0 16px 9px; font-size: 11px; color: var(--ink-3); }
.dirty-flag { color: var(--primary-dark); font-weight: 600; }
.nl-scroll { flex: 1; overflow-y: auto; padding: 2px 10px 14px; display: flex; flex-direction: column; gap: 6px; }
.nl-loading { display: flex; flex-direction: column; gap: 8px; padding: 4px; }
.nl-empty { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 40px 14px; text-align: center; color: var(--ink-3); font-size: 12.5px; }
.nl-empty svg { color: var(--muted); }
.note-card { width: 100%; text-align: left; padding: 12px 12px 10px; border-radius: 13px; border: 1px solid transparent; transition: all 0.18s; }
.note-card:hover { background: var(--surface-2); }
.note-card.active { background: var(--surface-2); border-color: var(--line-strong); box-shadow: var(--shadow-xs); }
.nc-title { font-family: var(--font-serif); font-size: 13.5px; font-weight: 700; color: var(--ink); line-height: 1.45; }
.nc-excerpt { margin-top: 4px; font-size: 11.5px; line-height: 1.65; color: var(--ink-3); min-height: 19px; }
.nc-foot { display: flex; align-items: center; gap: 7px; margin-top: 8px; flex-wrap: wrap; }
.nc-source { display: inline-flex; align-items: center; gap: 3px; font-size: 10.5px; color: var(--ink-3); }
.nc-time { margin-left: auto; font-size: 10.5px; color: var(--muted); white-space: nowrap; }

.editor-pane { display: flex; flex-direction: column; min-width: 0; background: var(--surface); overflow: hidden; }
.editor-pane > :deep(.empty-state) { margin: auto; }
.ed-top { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 12px 18px; border-bottom: 1px solid var(--line); background: var(--surface-2); flex-wrap: wrap; }
.ed-source { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ink-3); min-width: 0; }
.ed-source svg { color: var(--primary); flex: none; }
.ed-source-title { max-width: 260px; }
.ed-source-title.link { color: var(--primary-dark); font-weight: 600; }
.ed-source-title.link:hover { text-decoration: underline; }
.ed-actions { display: flex; align-items: center; gap: 8px; margin-left: auto; }
.mode-switch { display: inline-flex; padding: 3px; border-radius: 9px; background: var(--surface-3); gap: 2px; }
.mode-switch button { display: inline-flex; align-items: center; gap: 4px; padding: 4px 9px; border-radius: 7px; font-size: 11.5px; color: var(--ink-3); }
.mode-switch button.active { background: var(--surface); color: var(--ink); box-shadow: var(--shadow-xs); font-weight: 600; }
.icon-btn.sm { width: 32px; height: 32px; border-radius: 9px; }
.icon-btn.sm svg { width: 15px; height: 15px; }
.icon-btn.danger:hover { background: var(--danger-soft); color: var(--danger); }
.ed-body { flex: 1; overflow-y: auto; padding: 18px 22px 16px; display: flex; flex-direction: column; min-height: 0; }
.ed-title { width: 100%; border: none; outline: none; background: transparent; font-family: var(--font-serif); font-size: 24px; font-weight: 800; color: var(--ink); line-height: 1.35; padding: 0 0 8px; letter-spacing: -0.01em; }
.ed-title::placeholder { color: #b3b9b1; font-weight: 700; }
.ed-meta { display: flex; gap: 10px; align-items: flex-end; padding: 8px 0 12px; border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.ed-meta-item { display: flex; align-items: center; gap: 7px; }
.ed-meta-item.grow { flex: 1; min-width: 200px; }
.em-label { display: inline-flex; align-items: center; gap: 3px; font-size: 11.5px; font-weight: 600; color: var(--ink-3); white-space: nowrap; }
.ed-select { height: 34px; width: auto; min-width: 110px; font-size: 12px; border-radius: 9px; padding: 0 30px 0 10px; background-color: var(--surface-2); }
.ed-tags { height: 34px; font-size: 12px; border-radius: 9px; background: var(--surface-2); }
.ed-textarea { flex: 1; width: 100%; min-height: 260px; margin-top: 14px; border: none; outline: none; resize: none; background: transparent; font-family: var(--font-mono); font-size: 13.5px; line-height: 1.9; color: var(--ink-2); }
.ed-textarea::placeholder { color: #adb4ac; }
.ed-preview { flex: 1; margin-top: 14px; padding: 16px 18px; border-radius: 14px; background: var(--surface-2); border: 1px solid var(--line); overflow-y: auto; min-height: 260px; }
.ed-preview-empty { color: var(--muted); font-size: 13px; padding: 20px 0; text-align: center; }
.ed-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding-top: 10px; margin-top: 8px; border-top: 1px dashed var(--line); font-size: 11px; color: var(--muted); flex-wrap: wrap; }
.ed-foot span { display: inline-flex; align-items: center; gap: 4px; }

/* Vocab */
.vocab-stats { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 16px; }
.vstat { --c: var(--ink); text-align: left; padding: 15px 18px; display: flex; flex-direction: column; gap: 2px; border: 1.5px solid var(--line); transition: all 0.2s var(--ease); }
.vstat:hover { border-color: var(--line-strong); transform: translateY(-2px); }
.vstat.active { border-color: var(--c); box-shadow: 0 0 0 3px color-mix(in srgb, var(--c) 12%, transparent); }
.vs-label { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 600; color: var(--ink-3); }
.vs-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--c); }
.vstat b { font-family: var(--font-display); font-size: 32px; font-weight: 600; color: var(--ink); line-height: 1.1; margin-top: 2px; }
.vstat small { font-size: 11px; color: var(--muted); }

.vocab-layout { display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr); gap: 18px; align-items: start; }
.vocab-list-card { padding: 16px 18px; min-width: 0; }
.vl-top { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.vl-search { flex: 1; min-width: 180px; }
.vl-search .input { height: 38px; background: var(--surface-2); border-radius: 10px; }
.add-word { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.add-input { height: 38px; width: 150px; font-size: 12.5px; background: var(--surface-2); border-radius: 10px; }
.add-input.meaning { width: 180px; }
.vl-filter { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; margin-top: 11px; padding-top: 11px; border-top: 1px dashed var(--line); }
.vl-filter .chip { height: 28px; font-size: 11.5px; background: var(--surface-2); }
.vl-filter .chip.active { background: var(--ink); color: #fbf6ec; }
.vl-hint { margin-left: auto; font-size: 11px; color: var(--muted); }
.vl-loading { display: flex; flex-direction: column; gap: 8px; margin-top: 14px; }
.vl-empty { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 46px 16px; text-align: center; color: var(--ink-3); font-size: 12.5px; }
.vl-empty p { max-width: 340px; line-height: 1.7; }
.word-list { margin-top: 8px; display: flex; flex-direction: column; }
.word-row { display: flex; align-items: center; gap: 12px; padding: 12px 4px; }
.word-row + .word-row { border-top: 1px dashed var(--line); }
.wr-main { flex: 1; min-width: 0; }
.wr-word-line { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.wr-word { font-family: var(--font-serif); font-size: 17px; font-weight: 700; color: var(--ink); }
.wr-phonetic { font-family: var(--font-latin); font-size: 11.5px; color: var(--ink-3); }
.wr-pos { font-family: var(--font-latin); font-size: 10px; font-weight: 700; color: var(--blue); background: var(--blue-soft); padding: 1px 6px; border-radius: 5px; }
.wr-meaning { margin-top: 2px; font-size: 12.5px; line-height: 1.6; color: var(--ink-2); }
.wr-example { margin-top: 3px; font-size: 11.5px; line-height: 1.6; color: var(--ink-3); font-style: italic; }
.wr-source { display: flex; align-items: center; gap: 4px; margin-top: 4px; font-size: 10.5px; color: var(--muted); }
.wr-actions { display: flex; align-items: center; gap: 4px; flex: none; }
.status-pill { display: inline-flex; align-items: center; gap: 4px; height: 26px; padding: 0 9px; border-radius: 8px; font-size: 11px; font-weight: 700; white-space: nowrap; transition: all 0.2s; border: 1px solid transparent; }
.status-pill.st-生疏 { background: var(--primary-soft); color: var(--primary-dark); }
.status-pill.st-熟悉 { background: var(--gold-soft); color: #8a611d; }
.status-pill.st-掌握 { background: var(--green-soft); color: var(--green); }
.status-pill:hover:not(:disabled) { filter: brightness(0.96); border-color: currentColor; }

.review-card { padding: 18px 20px 20px; position: sticky; top: calc(var(--topbar-h) + 16px); }
.rc-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.rc-title { font-family: var(--font-serif); font-size: 19px; font-weight: 800; color: var(--ink); margin-top: 2px; }
.review-idle, .review-done { display: flex; flex-direction: column; align-items: center; text-align: center; padding-top: 8px; }
.ri-art, .rd-art { width: 74px; height: 74px; border-radius: 24px; display: grid; place-items: center; background: var(--surface-2); border: 1px solid var(--line); color: var(--primary); margin-bottom: 12px; }
.rd-art { background: var(--green-soft); border-color: transparent; color: var(--green); }
.review-idle b, .review-done b { font-family: var(--font-serif); font-size: 17px; color: var(--ink); }
.review-idle p, .review-done p { margin-top: 6px; font-size: 12px; line-height: 1.75; color: var(--ink-3); max-width: 300px; }
.review-plan { width: 100%; margin: 14px 0 16px; padding: 11px 13px; border-radius: 13px; background: var(--surface-2); border: 1px solid var(--line); display: flex; flex-direction: column; gap: 6px; text-align: left; }
.review-plan span { display: flex; align-items: center; gap: 6px; font-size: 11.5px; color: var(--ink-2); }
.review-note { margin-top: 8px; font-size: 11px; color: var(--muted); }
.rd-stats { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; width: 100%; margin: 14px 0 16px; }
.rd-stats > div { background: var(--surface-2); border: 1px solid var(--line); border-radius: 13px; padding: 11px; }
.rd-stats b { display: block; font-family: var(--font-display); font-size: 28px; font-weight: 600; line-height: 1.1; color: var(--ink); }
.rd-stats span { font-size: 11px; color: var(--ink-3); }
.rc-progress { margin-top: 12px; }
.rc-progress b { color: var(--ink); }
.flashcard { margin-top: 12px; min-height: 218px; padding: 18px 18px 16px; border-radius: 18px; background: linear-gradient(145deg, #1c2f29, #14221e); color: #f4eedf; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; cursor: pointer; position: relative; overflow: hidden; }
.flashcard::after { content: ""; position: absolute; width: 200px; height: 200px; right: -80px; top: -90px; border-radius: 50%; background: radial-gradient(circle, rgba(201, 80, 44, 0.3), transparent 68%); pointer-events: none; }
.fc-status { position: absolute; top: 12px; left: 12px; }
.fc-word { position: relative; z-index: 1; font-family: var(--font-serif); font-size: 32px; font-weight: 800; color: #fbf5e8; line-height: 1.2; word-break: break-word; }
.fc-phonetic { position: relative; z-index: 1; margin-top: 4px; font-family: var(--font-latin); font-size: 12.5px; color: rgba(244, 238, 223, 0.6); }
.fc-front, .fc-back { position: relative; z-index: 1; margin-top: 14px; width: 100%; }
.fc-pos { display: inline-block; font-family: var(--font-latin); font-size: 10.5px; font-weight: 700; color: #1b2b27; background: #e9b07c; padding: 2px 7px; border-radius: 5px; margin-bottom: 6px; }
.fc-front p { font-size: 11.5px; color: rgba(244, 238, 223, 0.55); margin-bottom: 10px; }
.fc-meaning { font-size: 16px; font-weight: 600; line-height: 1.6; color: #fbf5e8; }
.fc-example { margin-top: 8px; font-size: 11.5px; line-height: 1.65; color: rgba(244, 238, 223, 0.65); font-style: italic; }
.rc-actions { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; margin-top: 12px; }
.review-btn { height: 44px; border-radius: 12px; font-size: 13.5px; font-weight: 700; }
.review-btn.unknown { background: var(--surface-2); border: 1.5px solid var(--line-strong); color: var(--ink-2); }
.review-btn.unknown:hover { border-color: var(--danger); color: var(--danger); background: var(--danger-soft); }
.review-btn.known { background: var(--green); color: #fff8ef; }
.review-btn.known:hover { filter: brightness(0.93); }
.rc-tip { margin-top: 9px; font-size: 10.5px; line-height: 1.6; color: var(--muted); text-align: center; }
.review-error { margin-top: 8px; font-size: 11.5px; color: var(--danger); text-align: center; }

@media (max-width: 1240px) {
  .notes-shell { grid-template-columns: 150px 262px minmax(0, 1fr); }
}
@media (max-width: 1080px) {
  .vocab-layout { grid-template-columns: 1fr; }
  .review-card { position: static; }
  .notes-shell { grid-template-columns: 250px minmax(0, 1fr); height: auto; min-height: 0; }
  .folders { grid-column: 1 / -1; flex-direction: row; align-items: center; gap: 6px; border-right: none; border-bottom: 1px solid var(--line); padding: 10px 14px; overflow-x: auto; }
  .pane-label, .folder-tip { display: none; }
  .folder-item { width: auto; white-space: nowrap; padding: 7px 11px; }
  .note-list-pane { height: 560px; }
  .editor-pane { min-height: 560px; }
}
@media (max-width: 760px) {
  .notes-shell { grid-template-columns: 1fr; }
  .note-list-pane { border-right: none; border-bottom: 1px solid var(--line); height: 360px; }
  .editor-pane { min-height: 520px; }
  .vocab-stats { grid-template-columns: repeat(2, 1fr); }
  .add-word { width: 100%; }
  .add-input { flex: 1; width: auto; min-width: 100px; }
  .add-input.meaning { flex: 1.3; }
  .vl-hint { display: none; }
  .ed-body { padding: 14px; }
  .ed-title { font-size: 20px; }
  .word-row { flex-direction: column; align-items: stretch; }
  .wr-actions { justify-content: flex-end; }
  .head-tabs { width: 100%; }
  .head-tabs button { flex: 1; justify-content: center; }
}

.vocab-banner { display: flex; align-items: center; gap: 14px; padding: 15px 18px; margin-bottom: 14px; background: linear-gradient(135deg, var(--blue-soft), var(--surface) 68%); flex-wrap: wrap; }
.vb-ico { width: 46px; height: 46px; border-radius: 14px; display: grid; place-items: center; background: var(--blue); color: #fff8ef; flex: none; box-shadow: 0 12px 22px -14px rgba(61, 90, 128, 0.7); }
.vb-text { flex: 1; min-width: 230px; }
.vb-text b { font-family: var(--font-serif); font-size: 16px; font-weight: 800; color: var(--ink); }
.vb-text p { margin-top: 3px; font-size: 12px; line-height: 1.7; color: var(--ink-3); max-width: 760px; }
.vb-mini { display: flex; gap: 18px; flex: none; }
.vb-mini span { text-align: center; font-size: 10.5px; color: var(--ink-3); }
.vb-mini b { display: block; font-family: var(--font-display); font-size: 23px; font-weight: 600; color: var(--ink); line-height: 1.1; }
.wr-due { display: inline-flex; align-items: center; padding: 1px 7px; border-radius: 6px; font-size: 10px; font-weight: 700; color: #7c571b; background: var(--gold-soft); }
.vocab-sort { height: 30px; width: auto; min-width: 134px; font-size: 11.5px; border-radius: 9px; background-color: var(--surface-2); margin-left: auto; }
.word-row { transition: border-color 0.2s, box-shadow 0.2s, transform 0.2s var(--ease); }
.word-row:hover { border-color: color-mix(in srgb, var(--blue) 35%, var(--line)); box-shadow: 0 12px 24px -20px rgba(27, 41, 38, 0.45); transform: translateY(-1px); }
@media (max-width: 720px) { .vb-mini { width: 100%; justify-content: space-around; } .vocab-sort { margin-left: 0; } }

.wr-common { display: flex; flex-wrap: wrap; gap: 4px 8px; margin-top: 3px; font-size: 11px; color: var(--ink-3); line-height: 1.6; }
.wr-sense { display: inline-flex; align-items: baseline; gap: 3px; }
.wr-sense em { font-style: normal; font-family: var(--font-latin); font-size: 9.5px; font-weight: 700; color: var(--primary-dark); }
.wr-sense.key { color: var(--ink-2); font-weight: 600; border-bottom: 1px dashed var(--primary); padding-bottom: 1px; }
</style>
