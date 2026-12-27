<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import {
  AlertCircle, CheckCircle2, Check, Trash2, Search, ChevronDown, Lightbulb, BookOpen,
  Loader2, Sparkles, RotateCcw, Target, ClipboardList, X, Filter, Clock3,
} from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { SUBJECT_ORDER, subjectMeta, typeLabel } from '@/utils/subjects'
import { relativeTime, formatDate } from '@/utils/format'
import SubjectBadge from '@/components/SubjectBadge.vue'

const router = useRouter()
const ui = useUiStore()

const loading = ref(true)
const error = ref('')
const items = ref([])
const stats = ref({ total: 0, mastered: 0, unmastered: 0, totalWrongTimes: 0, bySubject: {}, byType: {}, byDifficulty: {} })
const source = ref('')
const subject = ref('')
const qtype = ref('')
const difficulty = ref('')
const mastered = ref('')
const sort = ref('default')
const keyword = ref('')
const expanded = ref(new Set())
const busyId = ref('')
let timer = null
let seq = 0

const DIFF_ORDER = ['基础', '简单', '容易', '中等', '适中', '较难', '困难', '难']
const DIFF_CLASS = { 基础: 'diff-easy', 简单: 'diff-easy', 容易: 'diff-easy', 中等: 'diff-mid', 适中: 'diff-mid', 较难: 'diff-hard', 困难: 'diff-hard', 难: 'diff-hard' }

const typeOptions = [
  { value: 'single', label: '单选题' }, { value: 'multi', label: '多选题' },
  { value: 'fill', label: '填空题' }, { value: 'essay', label: '主观题' },
]
const subjectTabs = computed(() => [
  { id: '', label: '全部错题', count: stats.value.total },
  ...SUBJECT_ORDER.map((id) => ({ id, label: subjectMeta(id).short, count: stats.value.bySubject?.[id] || 0, color: subjectMeta(id).color })),
])
const groups = computed(() => {
  const by = {}
  for (const it of items.value) {
    const s = it.subject || '其他'
    if (!by[s]) by[s] = []
    by[s].push(it)
  }
  return SUBJECT_ORDER.filter((s) => by[s]?.length).map((s) => ({ subject: s, meta: subjectMeta(s), items: by[s] }))
    .concat(Object.keys(by).filter((s) => !SUBJECT_ORDER.includes(s)).map((s) => ({ subject: s, meta: subjectMeta(s), items: by[s] })))
})
const hasFilter = computed(() => Boolean(qtype.value || difficulty.value || mastered.value || keyword.value.trim()))

function diffClass(d) { return DIFF_CLASS[d] || 'diff-mid' }
function typeName(t) { return typeLabel(t) || '题目' }

async function load(silent = false) {
  if (!silent) loading.value = true
  error.value = ''
  const my = ++seq
  try {
    const res = await api.get('/wrongs', {
      subject: subject.value, type: qtype.value, difficulty: difficulty.value,
      mastered: mastered.value, q: keyword.value.trim(), sort: sort.value,
    })
    if (my !== seq) return
    items.value = res.items || []
    stats.value = res.stats || {}
    source.value = res.source || ''
  } catch (e) {
    if (my === seq) error.value = e.message || '错题本加载失败'
  } finally {
    if (my === seq && !silent) loading.value = false
  }
}

function setSubject(id) { subject.value = id; load() }
function onSearchInput() { clearTimeout(timer); timer = setTimeout(() => load(), 260) }
function clearFilters() { qtype.value = ''; difficulty.value = ''; mastered.value = ''; keyword.value = ''; sort.value = 'default'; load() }

function toggleExpand(id) {
  const next = new Set(expanded.value)
  if (next.has(id)) next.delete(id); else next.add(id)
  expanded.value = next
}

async function toggleMastered(item) {
  if (busyId.value) return
  busyId.value = item.questionId
  try {
    const res = await api.patch(`/wrongs/${encodeURIComponent(item.questionId)}`, { mastered: !item.mastered })
    Object.assign(item, res.item)
    await load(true)
    ui.toast(item.mastered ? '已标记为掌握，继续保持' : '已重新加入待攻克', item.mastered ? 'success' : 'info')
  } catch (e) {
    ui.toast(e.message || '操作失败', 'error')
  } finally {
    busyId.value = ''
  }
}

async function removeWrong(item) {
  if (!window.confirm('确定从错题本移除这道题吗？')) return
  busyId.value = item.questionId
  try {
    await api.del(`/wrongs/${encodeURIComponent(item.questionId)}`)
    items.value = items.value.filter((x) => x.questionId !== item.questionId)
    await load(true)
    ui.toast('已移出错题本', 'info')
  } catch (e) {
    ui.toast(e.message || '删除失败', 'error')
  } finally {
    busyId.value = ''
  }
}

function goPractice(item) {
  router.push(`/wrongs/${encodeURIComponent(item.questionId)}/redo`)
}

function askAi(item) {
  const kp = (item.knowledgePoints || []).slice(0, 3).join('、')
  router.push({ path: '/ai', query: { q: `请讲解这道错题涉及的考点${kp ? '：' + kp : ''}，并告诉我解题思路和如何避免再错。题目：${String(item.stem || '').slice(0, 120)}` } })
}

onMounted(() => load())
onBeforeUnmount(() => clearTimeout(timer))
</script>

<template>
  <div class="wb">
    <!-- 概览 -->
    <section class="wb-stats">
      <div class="wb-stat-card main">
        <div class="wb-sc-ico"><ClipboardList :size="20" /></div>
        <div><b class="display">{{ stats.total || 0 }}</b><span>累计收录错题</span></div>
        <div class="wb-sc-sub">今日待复习 {{ stats.dueCount ?? 0 }} 题 · 按科目分组</div>
      </div>
      <div class="wb-stat-card">
        <div class="wb-sc-ico amber"><Target :size="19" /></div>
        <div><b class="display">{{ stats.unmastered ?? 0 }}</b><span>待攻克</span></div>
      </div>
      <div class="wb-stat-card">
        <div class="wb-sc-ico green"><CheckCircle2 :size="19" /></div>
        <div><b class="display">{{ stats.mastered ?? 0 }}</b><span>已掌握</span></div>
      </div>
      <div class="wb-stat-card">
        <div class="wb-sc-ico blue"><RotateCcw :size="19" /></div>
        <div><b class="display">{{ stats.totalWrongTimes ?? 0 }}</b><span>累计出错次数</span></div>
      </div>
    </section>

    <!-- 科目 tabs + 筛选 -->
    <section class="wb-toolbar card">
      <div class="wb-subject-row">
        <button
          v-for="t in subjectTabs" :key="t.id" class="wb-sub-tab" :class="{ active: subject === t.id }"
          @click="setSubject(t.id)"
        >
          <span v-if="t.color" class="wb-dot" :style="{ background: t.color }" />
          {{ t.label }} <span class="wb-tab-count latin">{{ t.count }}</span>
        </button>
      </div>
      <div class="wb-filter-row">
        <div class="input-icon wb-search">
          <Search :size="15" />
          <input v-model="keyword" class="input" placeholder="搜索题干、知识点、试卷名…" @input="onSearchInput" />
        </div>
        <select v-model="qtype" class="select wb-select" @change="load()">
          <option value="">全部题型</option>
          <option v-for="t in typeOptions" :key="t.value" :value="t.value">{{ t.label }}</option>
        </select>
        <select v-model="difficulty" class="select wb-select" @change="load()">
          <option value="">全部难度</option>
          <option v-for="d in DIFF_ORDER" :key="d" :value="d">{{ d }}</option>
        </select>
        <select v-model="mastered" class="select wb-select" @change="load()">
          <option value="">掌握状态</option>
          <option value="false">待攻克</option>
          <option value="true">已掌握</option>
        </select>
        <select v-model="sort" class="select wb-select" @change="load()">
          <option value="default">默认：科目 → 易到难</option>
          <option value="wrong">出错次数最多</option>
          <option value="practice">练习次数最多</option>
          <option value="due">待复习优先</option>
          <option value="recent">最近出错优先</option>
        </select>
        <button v-if="hasFilter" class="btn btn-ghost btn-sm" @click="clearFilters"><X :size="13" /> 清空</button>
      </div>
    </section>

    <div v-if="loading" class="wb-loading">
      <div v-for="i in 4" :key="i" class="skeleton" style="height: 132px; border-radius: 18px" />
    </div>

    <div v-else-if="error" class="card card-pad">
      <div class="wb-empty">
        <AlertCircle :size="26" />
        <b>错题本暂时无法加载</b>
        <p>{{ error }}</p>
        <button class="btn btn-primary btn-sm" @click="load()">重新加载</button>
      </div>
    </div>

    <div v-else-if="!groups.length" class="card card-pad">
      <div class="wb-empty">
        <div class="wb-empty-ico"><Sparkles :size="24" /></div>
        <b>{{ hasFilter ? '没有符合筛选条件的错题' : '还没有错题记录' }}</b>
        <p>{{ hasFilter ? '换一个筛选条件或清空筛选试试。' : '做完真题或课后练习后，答错的题目会自动收录到这里，并按科目、题型、难度与考察知识点整理好。' }}</p>
        <div class="wb-empty-actions">
          <button v-if="hasFilter" class="btn btn-soft btn-sm" @click="clearFilters"><Filter :size="14" /> 清空筛选</button>
          <button v-else class="btn btn-primary btn-sm" @click="router.push('/papers')"><BookOpen :size="14" /> 去真题模考</button>
        </div>
      </div>
    </div>

    <template v-else>
      <section v-for="g in groups" :key="g.subject" class="wb-group card">
        <header class="wb-group-head" :style="{ '--c': g.meta.color, '--c-soft': g.meta.soft, '--c-deep': g.meta.deep }">
          <SubjectBadge :subject="g.subject" />
          <div class="wb-group-title">
            <b>{{ g.meta.name }} · 错题</b>
            <span>按难度从易到难排列 · 共 {{ g.items.length }} 题</span>
          </div>
          <span class="wb-group-pill">{{ g.items.filter((x) => x.mastered).length }} / {{ g.items.length }} 已掌握</span>
        </header>

        <div class="wb-list">
          <article
            v-for="item in g.items" :key="item.questionId" class="wb-item"
            :class="{ open: expanded.has(item.questionId), mastered: item.mastered }"
          >
            <div class="wb-item-top">
              <div class="wb-badges">
                <span class="wb-badge" :class="diffClass(item.difficulty)">{{ item.difficulty || '难度未标注' }}</span>
                <span class="wb-badge type">{{ typeName(item.type) }}</span>
                <span v-if="item.subSubjectName" class="wb-badge soft">{{ item.subSubjectName }}</span>
                <span v-if="item.mastered" class="wb-badge done"><Check :size="11" /> 已掌握</span>
                <span v-else class="wb-badge todo"><RotateCcw :size="11" /> 待攻克</span>
                <span v-if="item.due && !item.mastered" class="wb-badge due">今日待复习</span>
              </div>
              <div class="wb-item-actions">
                <button class="wb-icon-btn" :title="item.mastered ? '标记为待攻克' : '标记为已掌握'" :disabled="busyId === item.questionId" @click="toggleMastered(item)">
                  <Loader2 v-if="busyId === item.questionId" :size="14" class="spin" />
                  <component :is="item.mastered ? RotateCcw : CheckCircle2" v-else :size="14" />
                </button>
                <button class="wb-icon-btn danger" title="移出错题本" :disabled="busyId === item.questionId" @click="removeWrong(item)"><Trash2 :size="14" /></button>
              </div>
            </div>

            <div class="wb-stem">{{ item.stem }}</div>

            <div class="wb-meta">
              <span v-if="item.paperTitle" class="wb-meta-item"><BookOpen :size="12" /> {{ item.paperTitle }}<template v-if="item.number"> · 第 {{ item.number }} 题</template></span>
              <span class="wb-meta-item strong"><AlertCircle :size="12" /> 做错 <b class="latin">{{ item.occurrenceCount }}</b> 次</span>
              <span class="wb-meta-item"><RotateCcw :size="12" /> 累计练习 <b class="latin">{{ item.practiceCount }}</b> 次</span>
              <span v-if="item.correctStreak" class="wb-meta-item ok"><CheckCircle2 :size="12" /> 连续答对 {{ item.correctStreak }} 次</span>
              <span v-if="item.lastWrongAt" class="wb-meta-item"><Clock3 :size="12" /> 最近出错 {{ relativeTime(item.lastWrongAt) }}</span>
            </div>

            <div v-if="(item.knowledgePoints || []).length" class="wb-kps">
              <span v-for="kp in item.knowledgePoints" :key="kp" class="wb-kp"><Lightbulb :size="11" /> {{ kp }}</span>
              <span v-if="item.errorType" class="wb-kp err">错因：{{ item.errorType }}</span>
            </div>

            <div class="wb-item-foot">
              <button class="wb-expand" @click="toggleExpand(item.questionId)">
                {{ expanded.has(item.questionId) ? '收起解析' : '查看答案与难点解析' }}
                <ChevronDown :size="15" :class="{ rot: expanded.has(item.questionId) }" />
              </button>
              <div class="wb-quick">
                <button class="btn btn-ghost btn-sm" @click="askAi(item)"><Sparkles :size="13" /> 问 AI</button>
                <button class="btn btn-primary btn-sm redo-btn" @click="goPractice(item)"><RotateCcw :size="13" /> 重新做题（计时）</button>
              </div>
            </div>

            <transition name="slide-up">
              <div v-if="expanded.has(item.questionId)" class="wb-detail">
                <div class="wb-answers">
                  <div class="wb-ans wrong"><span>你的答案</span><b>{{ item.userAnswer || '未作答' }}</b></div>
                  <div class="wb-ans right"><span>正确答案</span><b>{{ item.correctAnswer || '—' }}</b></div>
                </div>
                <div v-if="(item.options || []).length" class="wb-options">
                  <div v-for="opt in item.options" :key="opt.key" class="wb-option" :class="{ correct: String(opt.key) === String(item.correctAnswer) }">
                    <span class="latin">{{ opt.key }}</span><p>{{ opt.text }}</p>
                  </div>
                </div>
                <div class="wb-explain">
                  <div v-if="item.explanation?.approach" class="wb-ex-block">
                    <div class="wb-ex-label">解题思路</div>
                    <p>{{ item.explanation.approach }}</p>
                  </div>
                  <div v-if="item.explanation?.process" class="wb-ex-block">
                    <div class="wb-ex-label">解题过程</div>
                    <p class="pre-line">{{ item.explanation.process }}</p>
                  </div>
                  <div v-if="item.explanation?.pitfalls" class="wb-ex-block wide">
                    <div class="wb-ex-label">难点与易错点</div>
                    <p><Lightbulb :size="13" class="inline-ico" /> {{ item.explanation.pitfalls }}</p>
                  </div>
                </div>
                <div class="wb-detail-foot">
                  <span>首次出错：{{ formatDate(item.firstWrongAt, true) || '—' }}</span>
                  <span>最近练习：{{ formatDate(item.lastPracticedAt, true) || '—' }}</span>
                </div>
              </div>
            </transition>
          </article>
        </div>
      </section>
      <p class="wb-source">错题数据存储：{{ source === 'mysql' ? 'MySQL 数据库（users / wrong_questions）' : 'Redis 学习库' }} · 连续答对 2 次自动标记为已掌握。</p>
    </template>
  </div>
</template>

<style scoped>
.wb { display: flex; flex-direction: column; gap: 16px; }
.wb-stats { display: grid; grid-template-columns: 1.4fr repeat(3, 1fr); gap: 12px; }
.wb-stat-card { display: flex; align-items: center; gap: 12px; padding: 15px 16px; border-radius: 18px; background: var(--surface); border: 1px solid var(--line); box-shadow: var(--shadow-xs); flex-wrap: wrap; }
.wb-stat-card.main { background: linear-gradient(135deg, #1b2f29, #14231f); color: #f6efe1; border-color: transparent; }
.wb-sc-ico { width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center; background: var(--primary-soft); color: var(--primary-dark); flex: none; }
.wb-stat-card.main .wb-sc-ico { background: rgba(243, 236, 221, 0.1); color: #f0b07c; }
.wb-sc-ico.amber { background: var(--gold-soft); color: #8a611d; }
.wb-sc-ico.green { background: var(--green-soft); color: var(--green); }
.wb-sc-ico.blue { background: var(--blue-soft); color: var(--blue); }
.wb-stat-card b { display: block; font-family: var(--font-display); font-size: 26px; font-weight: 600; line-height: 1; }
.wb-stat-card span { display: block; margin-top: 3px; font-size: 11px; color: var(--ink-3); }
.wb-stat-card.main span { color: rgba(246, 239, 225, 0.62); }
.wb-sc-sub { margin-left: auto; font-size: 10.5px; color: rgba(246, 239, 225, 0.5); white-space: nowrap; }

.wb-toolbar { padding: 14px 16px; display: flex; flex-direction: column; gap: 11px; }
.wb-subject-row { display: flex; flex-wrap: wrap; gap: 6px; }
.wb-sub-tab { display: inline-flex; align-items: center; gap: 6px; height: 34px; padding: 0 13px; border-radius: 10px; font-size: 12.5px; font-weight: 600; color: var(--ink-3); background: var(--surface-2); border: 1px solid transparent; transition: all 0.2s; }
.wb-sub-tab:hover { color: var(--ink); }
.wb-sub-tab.active { background: var(--ink); color: #fbf4e6; }
.wb-sub-tab.active .wb-tab-count { color: #f0b07c; }
.wb-dot { width: 7px; height: 7px; border-radius: 50%; }
.wb-tab-count { font-size: 11px; font-weight: 800; opacity: 0.7; }
.wb-filter-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.wb-search { flex: 1; min-width: 210px; max-width: 340px; }
.wb-search .input { height: 36px; background: var(--surface-2); border-radius: 10px; }
.wb-select { height: 36px; width: auto; min-width: 120px; background-color: var(--surface-2); font-size: 12px; border-radius: 10px; }

.wb-loading { display: flex; flex-direction: column; gap: 10px; }
.wb-empty { display: flex; flex-direction: column; align-items: center; gap: 8px; padding: 34px 16px; text-align: center; color: var(--ink-3); font-size: 12.5px; line-height: 1.75; }
.wb-empty b { font-family: var(--font-serif); font-size: 17px; color: var(--ink); }
.wb-empty p { max-width: 520px; }
.wb-empty-ico { width: 54px; height: 54px; border-radius: 17px; background: var(--primary-soft); color: var(--primary-dark); display: grid; place-items: center; margin-bottom: 4px; }
.wb-empty-actions { display: flex; gap: 8px; margin-top: 6px; }

.wb-group { overflow: hidden; }
.wb-group-head { display: flex; align-items: center; gap: 10px; padding: 14px 18px; background: linear-gradient(135deg, var(--c-soft), var(--surface) 70%); border-bottom: 1px solid var(--line); flex-wrap: wrap; }
.wb-group-title { flex: 1; min-width: 160px; }
.wb-group-title b { display: block; font-family: var(--font-serif); font-size: 15px; font-weight: 700; color: var(--ink); }
.wb-group-title span { display: block; font-size: 11px; color: var(--ink-3); margin-top: 1px; }
.wb-group-pill { font-size: 11px; font-weight: 700; color: var(--c-deep); background: color-mix(in srgb, var(--c) 12%, var(--surface)); padding: 4px 10px; border-radius: 99px; }
.wb-list { padding: 6px 16px 12px; display: flex; flex-direction: column; }
.wb-item { padding: 16px 4px; border-radius: 14px; }
.wb-item + .wb-item { border-top: 1px dashed var(--line); }
.wb-item.open { background: var(--surface-2); padding: 16px 14px; margin: 4px 0; border: 1px solid var(--line); }
.wb-item.open + .wb-item { border-top: none; }
.wb-item.mastered:not(.open) .wb-stem { color: var(--ink-3); }
.wb-item-top { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.wb-badges { display: flex; align-items: center; gap: 5px; flex-wrap: wrap; }
.wb-badge { display: inline-flex; align-items: center; gap: 3px; padding: 2px 8px; border-radius: 7px; font-size: 10.5px; font-weight: 700; background: var(--surface-3); color: var(--ink-2); }
.wb-badge.type { background: var(--blue-soft); color: var(--blue); }
.wb-badge.soft { background: transparent; border: 1px solid var(--line); color: var(--ink-3); font-weight: 600; }
.wb-badge.diff-easy { background: var(--green-soft); color: #23614d; }
.wb-badge.diff-mid { background: var(--gold-soft); color: #7c571b; }
.wb-badge.diff-hard { background: var(--primary-soft); color: var(--primary-dark); }
.wb-badge.done { background: var(--green-soft); color: #23614d; }
.wb-badge.todo { background: var(--primary-soft); color: var(--primary-dark); }
.wb-badge.due { background: var(--gold-soft); color: #7c571b; }
.wb-item-actions { display: flex; gap: 4px; flex: none; }
.wb-icon-btn { width: 28px; height: 28px; border-radius: 8px; display: grid; place-items: center; color: var(--ink-3); background: var(--surface-2); border: 1px solid var(--line); transition: all 0.18s; }
.wb-icon-btn:hover { color: var(--green); border-color: var(--green); }
.wb-icon-btn.danger:hover { color: var(--danger); border-color: var(--danger); background: var(--danger-soft); }
.wb-icon-btn:disabled { opacity: 0.5; cursor: wait; }
.wb-stem { margin-top: 9px; font-size: 13.5px; font-weight: 600; line-height: 1.75; color: var(--ink); }
.wb-meta { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 9px; font-size: 11px; color: var(--ink-3); }
.wb-meta-item { display: inline-flex; align-items: center; gap: 4px; }
.wb-meta-item svg { color: var(--muted); }
.wb-meta-item.strong { color: var(--primary-dark); font-weight: 600; }
.wb-meta-item.strong svg { color: var(--primary); }
.wb-meta-item.strong b { font-weight: 800; }
.wb-meta-item.ok { color: var(--green); }
.wb-meta-item.ok svg { color: var(--green); }
.wb-kps { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 9px; }
.wb-kp { display: inline-flex; align-items: center; gap: 3px; padding: 2px 8px; border-radius: 7px; font-size: 10.5px; color: var(--ink-2); background: var(--surface-2); border: 1px solid var(--line); }
.wb-kp svg { color: var(--gold); }
.wb-kp.err { color: var(--primary-dark); border-color: color-mix(in srgb, var(--primary) 26%, var(--line)); background: var(--primary-soft); }
.wb-item-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-top: 11px; flex-wrap: wrap; }
.wb-expand { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 600; color: var(--primary-dark); }
.wb-expand svg { transition: transform 0.2s; }
.wb-expand svg.rot { transform: rotate(180deg); }
.wb-quick { display: flex; align-items: center; gap: 6px; margin-left: auto; }
.wb-detail { margin-top: 13px; padding-top: 13px; border-top: 1px dashed var(--line); }
.wb-answers { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.wb-ans { padding: 9px 12px; border-radius: 11px; border: 1px solid var(--line); background: var(--surface); }
.wb-ans span { display: block; font-size: 10px; font-weight: 700; letter-spacing: 0.06em; color: var(--ink-3); }
.wb-ans b { display: block; margin-top: 2px; font-size: 13px; color: var(--ink); word-break: break-word; }
.wb-ans.wrong { border-color: color-mix(in srgb, var(--danger) 28%, var(--line)); background: color-mix(in srgb, var(--danger-soft) 50%, var(--surface)); }
.wb-ans.right { border-color: color-mix(in srgb, var(--green) 30%, var(--line)); background: color-mix(in srgb, var(--green-soft) 45%, var(--surface)); }
.wb-options { margin-top: 10px; display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
.wb-option { display: flex; align-items: flex-start; gap: 7px; padding: 7px 10px; border-radius: 10px; background: var(--surface); border: 1px solid var(--line); font-size: 12px; line-height: 1.6; color: var(--ink-2); }
.wb-option span { font-weight: 800; color: var(--ink-3); flex: none; }
.wb-option.correct { border-color: var(--green); background: #f1f8f4; }
.wb-option.correct span { color: var(--green); }
.wb-explain { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; margin-top: 10px; }
.wb-ex-block { padding: 10px 12px; border-radius: 11px; background: var(--surface); border: 1px solid var(--line); }
.wb-ex-block.wide { grid-column: 1 / -1; }
.wb-ex-label { font-size: 10.5px; font-weight: 700; letter-spacing: 0.06em; color: var(--primary-dark); margin-bottom: 4px; }
.wb-ex-block p { font-size: 12px; line-height: 1.75; color: var(--ink-2); }
.pre-line { white-space: pre-line; }
.inline-ico { display: inline; vertical-align: -2px; color: var(--gold); margin-right: 3px; }
.wb-detail-foot { display: flex; gap: 16px; flex-wrap: wrap; margin-top: 10px; font-size: 10.5px; color: var(--muted); }
.wb-source { font-size: 11px; color: var(--muted); text-align: center; padding: 2px 0 6px; }

@media (max-width: 1080px) {
  .wb-stats { grid-template-columns: repeat(2, 1fr); }
  .wb-stat-card.main { grid-column: 1 / -1; }
}
@media (max-width: 720px) {
  .wb-stats { grid-template-columns: 1fr 1fr; }
  .wb-filter-row { flex-direction: column; align-items: stretch; }
  .wb-search { max-width: none; }
  .wb-select { width: 100%; }
  .wb-answers, .wb-explain, .wb-options { grid-template-columns: 1fr; }
  .wb-quick { margin-left: 0; }
}
</style>
