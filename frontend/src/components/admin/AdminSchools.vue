<script setup>
import { ref, computed, onMounted } from 'vue'
import { Search, Save, RotateCcw, Loader2, Pencil, X, Building2, PenLine, Sparkles, RefreshCw } from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'

const emit = defineEmits(['changed'])
const ui = useUiStore()

const items = ref([])
const loading = ref(true)
const refreshing = ref(false)
const keyword = ref('')
const onlyEdited = ref(false)
const editing = ref(null)
const saving = ref(false)
const latestYear = ref(2026)

const editedCount = computed(() => items.value.filter((s) => s.hasOverride).length)

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return items.value.filter((s) => {
    if (onlyEdited.value && !s.hasOverride) return false
    if (!kw) return true
    return [s.name, s.province, s.city, s.level, s.tier].some((v) =>
      String(v || '')
        .toLowerCase()
        .includes(kw)
    )
  })
})

async function load(silent = false) {
  if (silent) refreshing.value = true
  else loading.value = true
  try {
    const res = await api.get('/schools', { sort: 'name' })
    items.value = res.items || []
    if (res.stats?.meta?.latestYear) latestYear.value = res.stats.meta.latestYear
  } catch (e) {
    ui.toast(e.message || '院校加载失败', 'error')
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

function scoreYear(s) {
  return s.latestYear || latestYear.value
}
function scoreOf(s) {
  return s[`score${scoreYear(s)}`] ?? s.latestScore ?? '—'
}

function edit(s) {
  const year = scoreYear(s)
  editing.value = {
    id: s.id,
    name: s.name,
    tier: s.tier || '',
    year,
    scoreKey: `score${year}`,
    score: s[`score${year}`] ?? s.latestScore ?? '',
    enrollCount: s.enrollCount ?? '',
    tags: (s.tags || []).join('，'),
    description: s.description || '',
    hasOverride: Boolean(s.hasOverride),
  }
}

async function save() {
  if (!editing.value || saving.value) return
  const e = editing.value
  const orig = items.value.find((x) => x.id === e.id) || {}
  const patch = {}
  if (e.score !== '' && Number(e.score) !== Number(orig[e.scoreKey])) patch[e.scoreKey] = Number(e.score)
  if (e.enrollCount !== '' && Number(e.enrollCount) !== Number(orig.enrollCount))
    patch.enrollCount = Number(e.enrollCount)
  if (e.tier && e.tier !== (orig.tier || '')) patch.tier = e.tier
  if (e.description !== (orig.description || '')) patch.description = e.description
  const tags = e.tags
    .split(/[，,]/)
    .map((t) => t.trim())
    .filter(Boolean)
  if (JSON.stringify(tags) !== JSON.stringify(orig.tags || [])) patch.tags = tags

  if (!Object.keys(patch).length) {
    ui.toast('没有修改需要保存', 'info')
    editing.value = null
    return
  }
  saving.value = true
  try {
    const res = await api.patch(`/admin/schools/${e.id}`, { patch })
    const idx = items.value.findIndex((x) => x.id === e.id)
    if (idx >= 0) items.value.splice(idx, 1, res.school)
    ui.toast(`已更新「${e.name}」`)
    editing.value = null
    emit('changed')
  } catch (err) {
    ui.toast(err.message || '保存失败', 'error')
  } finally {
    saving.value = false
  }
}

async function resetOverride(s) {
  if (!window.confirm(`确定恢复「${s.name}」为原始数据吗？`)) return
  try {
    await api.del(`/admin/schools/${s.id}/override`)
    await load(true)
    ui.toast('已恢复为原始数据', 'info')
    emit('changed')
  } catch (e) {
    ui.toast(e.message || '重置失败', 'error')
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="admin-stats">
      <div class="admin-stat">
        <span class="admin-stat-ico primary"><Building2 :size="18" /></span>
        <div>
          <small>院校总数</small>
          <b>{{ items.length }}</b>
          <em>覆盖 985 / 211 / 双非</em>
        </div>
      </div>
      <div class="admin-stat">
        <span class="admin-stat-ico gold"><PenLine :size="18" /></span>
        <div>
          <small>已修改</small>
          <b>{{ editedCount }}</b>
          <em>以补丁覆盖原始数据</em>
        </div>
      </div>
      <div class="admin-stat">
        <span class="admin-stat-ico green"><Sparkles :size="18" /></span>
        <div>
          <small>当前显示</small>
          <b>{{ filtered.length }}</b>
          <em>筛选后的院校数量</em>
        </div>
      </div>
    </div>

    <div class="admin-card">
      <div class="admin-toolbar">
        <div class="admin-search">
          <Search :size="14" />
          <input v-model="keyword" placeholder="搜索院校 / 地区 / 层次" />
        </div>
        <button class="admin-chip" :class="{ active: onlyEdited }" @click="onlyEdited = !onlyEdited">
          仅看已修改（{{ editedCount }}）
        </button>
        <button class="admin-btn sm" :disabled="refreshing" @click="load(true)">
          <RefreshCw :size="12" :class="{ spin: refreshing }" /> 刷新
        </button>
        <span class="admin-toolbar-tip">点击「编辑」调整分数线与招生信息，可一键恢复原始数据</span>
      </div>

      <div v-if="loading" class="admin-state"><Loader2 :size="18" class="spin" /> 正在加载院校数据…</div>
      <div v-else-if="!filtered.length" class="admin-state">
        <b>没有匹配的院校</b>
        换个关键词，或取消「仅看已修改」筛选
      </div>
      <div v-else class="admin-table-wrap">
        <table class="admin-table">
          <thead>
            <tr>
              <th>院校</th>
              <th>地区</th>
              <th>层次</th>
              <th>梯度</th>
              <th>{{ latestYear }} 复试线</th>
              <th>招生</th>
              <th>状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="s in filtered" :key="s.id" :class="{ edited: s.hasOverride }">
              <td>
                <b class="cell-title">{{ s.name }}</b>
                <small class="cell-sub">{{ s.id }}</small>
              </td>
              <td>{{ s.province }} · {{ s.city }}</td>
              <td>
                <span v-if="s.level" class="admin-badge blue">{{ s.level }}</span>
                <span v-else class="muted">—</span>
              </td>
              <td>
                <span v-if="s.tier" class="admin-badge">{{ s.tier }}</span>
                <span v-else class="muted">—</span>
              </td>
              <td>
                <span class="cell-num">{{ scoreOf(s) }}</span>
              </td>
              <td>{{ s.enrollCount ?? '—' }}</td>
              <td>
                <span v-if="s.hasOverride" class="admin-badge gold">已修改</span>
                <span v-else class="admin-badge">原始</span>
              </td>
              <td class="cell-ops">
                <button class="admin-btn sm" @click="edit(s)"><Pencil :size="12" /> 编辑</button>
                <button v-if="s.hasOverride" class="admin-btn sm danger" @click="resetOverride(s)">
                  <RotateCcw :size="12" /> 重置
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div v-if="editing" class="admin-modal-mask" @click.self="editing = null">
      <div class="admin-modal">
        <header>
          <h3>编辑院校 · {{ editing.name }}</h3>
          <button class="admin-icon-btn" @click="editing = null"><X :size="16" /></button>
        </header>
        <div class="admin-form-grid">
          <label>{{ editing.year }} 复试线<input v-model="editing.score" type="number" /></label>
          <label>
            梯度
            <select v-model="editing.tier">
              <option value="冲刺">冲刺</option>
              <option value="稳妥">稳妥</option>
              <option value="保底">保底</option>
            </select>
          </label>
          <label>招生人数<input v-model="editing.enrollCount" type="number" /></label>
          <label>标签（逗号分隔）<input v-model="editing.tags" /></label>
          <label class="full">简介<textarea v-model="editing.description" rows="3" /></label>
        </div>
        <footer>
          <button class="admin-btn" @click="editing = null">取消</button>
          <button class="admin-btn primary" :disabled="saving" @click="save">
            <Loader2 v-if="saving" :size="14" class="spin" /><Save v-else :size="14" /> 保存修改
          </button>
        </footer>
      </div>
    </div>
  </div>
</template>

<style scoped>
.muted {
  color: var(--muted);
  font-size: 11px;
}
.cell-ops .admin-btn + .admin-btn {
  margin-left: 6px;
}
</style>
