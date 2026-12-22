<script setup>
import { ref, computed, onMounted } from 'vue'
import { Search, Save, RotateCcw, Loader2, Pencil, X, ArrowLeft, FileText, RefreshCw } from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { typeLabel } from '@/utils/subjects'

const emit = defineEmits(['changed'])
const ui = useUiStore()

const papers = ref([])
const loadingPapers = ref(true)
const keyword = ref('')
const selectedId = ref('')
const detail = ref(null)
const loadingDetail = ref(false)
const editing = ref(null)
const saving = ref(false)

const filteredPapers = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return papers.value
  return papers.value.filter((p) =>
    [p.title, p.id, p.subjectName, p.subject, p.year].some((v) =>
      String(v || '')
        .toLowerCase()
        .includes(kw)
    )
  )
})

function subjectName(p) {
  return p?.subjectName || p?.subject || '综合'
}

function diffClass(d) {
  if (d === '基础') return 'green'
  if (d === '中等') return 'blue'
  if (d === '较难') return 'gold'
  if (d === '困难') return 'danger'
  return ''
}

async function loadPapers() {
  loadingPapers.value = true
  try {
    const res = await api.get('/papers')
    papers.value = res.items || []
  } catch (e) {
    ui.toast(e.message || '试卷加载失败', 'error')
  } finally {
    loadingPapers.value = false
  }
}

async function openPaper(id) {
  selectedId.value = id
  loadingDetail.value = true
  try {
    detail.value = await api.get(`/admin/papers/${id}`)
  } catch (e) {
    ui.toast(e.message || '试卷详情加载失败', 'error')
  } finally {
    loadingDetail.value = false
  }
}

function backToList() {
  selectedId.value = ''
  detail.value = null
}

function editQuestion(q) {
  editing.value = {
    id: q.id,
    number: q.number,
    stem: q.stem || '',
    answer: q.answer ?? '',
    difficulty: q.difficulty || '中等',
    module: q.module || '',
    knowledgePoints: (q.knowledgePoints || []).join('，'),
    approach: q.explanation?.approach || '',
    pitfalls: q.explanation?.pitfalls || '',
  }
}

async function saveQuestion() {
  if (!editing.value || saving.value) return
  const e = editing.value
  const orig = (detail.value?.questions || []).find((q) => q.id === e.id) || {}
  const patch = {}
  if (e.stem !== (orig.stem || '')) patch.stem = e.stem
  if (String(e.answer) !== String(orig.answer ?? '')) patch.answer = e.answer
  if (e.difficulty !== (orig.difficulty || '')) patch.difficulty = e.difficulty
  if (e.module !== (orig.module || '')) patch.module = e.module
  const kps = e.knowledgePoints
    .split(/[，,]/)
    .map((x) => x.trim())
    .filter(Boolean)
  if (JSON.stringify(kps) !== JSON.stringify(orig.knowledgePoints || [])) patch.knowledgePoints = kps
  if (e.approach !== (orig.explanation?.approach || '') || e.pitfalls !== (orig.explanation?.pitfalls || '')) {
    patch.explanation = { ...(orig.explanation || {}), approach: e.approach, pitfalls: e.pitfalls }
  }
  if (!Object.keys(patch).length) {
    ui.toast('没有修改需要保存', 'info')
    editing.value = null
    return
  }
  saving.value = true
  try {
    await api.patch(`/admin/papers/${selectedId.value}/questions/${e.id}`, { patch })
    ui.toast('题目修改已生效')
    editing.value = null
    await openPaper(selectedId.value)
    emit('changed')
  } catch (err) {
    ui.toast(err.message || '保存失败', 'error')
  } finally {
    saving.value = false
  }
}

async function resetQuestion(q) {
  if (!window.confirm(`确定恢复第 ${q.number || ''} 题为原始内容吗？`)) return
  try {
    await api.del(`/admin/papers/${selectedId.value}/questions/${q.id}/override`)
    await openPaper(selectedId.value)
    ui.toast('已恢复原始题目', 'info')
    emit('changed')
  } catch (e) {
    ui.toast(e.message || '重置失败', 'error')
  }
}

onMounted(loadPapers)
</script>

<template>
  <div class="admin-cols">
    <!-- 左侧：试卷列表 -->
    <aside class="admin-list-card">
      <div class="admin-list-head">
        <div class="admin-search search-full">
          <Search :size="14" />
          <input v-model="keyword" placeholder="搜索试卷 / 科目 / 年份" />
        </div>
      </div>
      <div v-if="loadingPapers" class="admin-state"><Loader2 :size="16" class="spin" /> 加载试卷…</div>
      <div v-else-if="!filteredPapers.length" class="admin-state">没有匹配的试卷</div>
      <div v-else class="admin-list">
        <button
          v-for="p in filteredPapers"
          :key="p.id"
          class="admin-list-item"
          :class="{ active: p.id === selectedId }"
          @click="openPaper(p.id)"
        >
          <span class="li-title">{{ p.title }}</span>
          <span class="li-meta">{{ subjectName(p) }} · {{ p.questionCount ?? 0 }} 题 · {{ p.year || '—' }}</span>
        </button>
      </div>
    </aside>

    <!-- 右侧：题目列表 -->
    <section class="admin-card">
      <template v-if="!selectedId">
        <div class="admin-state paper-empty">
          <FileText :size="30" />
          <b>从左侧选择一套试卷</b>
          可修改题干、答案、难度、知识点与解析；<br />修改立即作用于练习判分与 AI 检索，并可随时恢复原始内容。
        </div>
      </template>

      <template v-else>
        <div class="admin-toolbar">
          <button class="admin-btn sm" @click="backToList"><ArrowLeft :size="12" /> 返回列表</button>
          <b class="paper-name">{{ detail?.title || selectedId }}</b>
          <span class="admin-badge primary">{{ detail?.questions?.length ?? 0 }} 题</span>
          <button class="admin-btn sm" :disabled="loadingDetail" @click="openPaper(selectedId)">
            <RefreshCw :size="12" :class="{ spin: loadingDetail }" /> 刷新
          </button>
          <span class="admin-toolbar-tip">点击题目行或「编辑」修改</span>
        </div>

        <div v-if="loadingDetail" class="admin-state"><Loader2 :size="18" class="spin" /> 正在加载题目…</div>
        <div v-else-if="!(detail?.questions || []).length" class="admin-state"><b>这套试卷暂无题目</b></div>
        <div v-else class="admin-table-wrap">
          <table class="admin-table">
            <thead>
              <tr>
                <th>#</th>
                <th>题干</th>
                <th>题型</th>
                <th>难度</th>
                <th>答案</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="q in detail.questions"
                :key="q.id"
                class="clickable"
                :class="{ edited: q.hasOverride }"
                @click="editQuestion(q)"
              >
                <td class="cell-num">{{ q.number ?? '—' }}</td>
                <td>
                  <b class="cell-title question-stem">{{ q.stem }}</b>
                  <small class="cell-sub"
                    >{{ q.id }} · {{ (q.knowledgePoints || []).join(' / ') || '未标注知识点' }}</small
                  >
                </td>
                <td>
                  <span class="admin-badge">{{ typeLabel(q.type) }}</span>
                </td>
                <td>
                  <span class="admin-badge" :class="diffClass(q.difficulty)">{{ q.difficulty || '—' }}</span>
                </td>
                <td>
                  <span class="cell-num">{{ q.answer ?? '—' }}</span>
                </td>
                <td>
                  <span v-if="q.hasOverride" class="admin-badge gold">已修改</span>
                  <span v-else class="admin-badge">原始</span>
                </td>
                <td class="cell-ops" @click.stop>
                  <button class="admin-btn sm" @click="editQuestion(q)"><Pencil :size="12" /> 编辑</button>
                  <button v-if="q.hasOverride" class="admin-btn sm danger" @click="resetQuestion(q)">
                    <RotateCcw :size="12" /> 重置
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </section>

    <!-- 编辑题目弹窗 -->
    <div v-if="editing" class="admin-modal-mask" @click.self="editing = null">
      <div class="admin-modal">
        <header>
          <h3>编辑题目 · 第 {{ editing.number ?? '—' }} 题</h3>
          <button class="admin-icon-btn" @click="editing = null"><X :size="16" /></button>
        </header>
        <div class="admin-form-grid">
          <label class="full">题干<textarea v-model="editing.stem" rows="3" /></label>
          <label>正确答案<input v-model="editing.answer" /></label>
          <label>
            难度
            <select v-model="editing.difficulty">
              <option value="基础">基础</option>
              <option value="中等">中等</option>
              <option value="较难">较难</option>
              <option value="困难">困难</option>
            </select>
          </label>
          <label>模块<input v-model="editing.module" /></label>
          <label>知识点（逗号分隔）<input v-model="editing.knowledgePoints" /></label>
          <label class="full">解题思路<textarea v-model="editing.approach" rows="2" /></label>
          <label class="full">易错点<textarea v-model="editing.pitfalls" rows="2" /></label>
        </div>
        <footer>
          <button class="admin-btn" @click="editing = null">取消</button>
          <button class="admin-btn primary" :disabled="saving" @click="saveQuestion">
            <Loader2 v-if="saving" :size="14" class="spin" /><Save v-else :size="14" /> 保存修改
          </button>
        </footer>
      </div>
    </div>
  </div>
</template>

<style scoped>
.search-full {
  flex: none;
  width: 100%;
}
.paper-empty {
  padding: 84px 20px;
  line-height: 1.9;
}
.paper-name {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink);
  max-width: 320px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.question-stem {
  max-width: 420px;
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.cell-ops .admin-btn + .admin-btn {
  margin-left: 6px;
}
</style>
