<script setup>
import { ref, computed, onMounted } from 'vue'
import { Search, Save, RotateCcw, Loader2, Pencil, X, PlayCircle, PenLine, Sparkles, RefreshCw } from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'

const emit = defineEmits(['changed'])
const ui = useUiStore()

const videos = ref([])
const loading = ref(true)
const refreshing = ref(false)
const keyword = ref('')
const onlyEdited = ref(false)
const editing = ref(null)
const saving = ref(false)
const syncStatus = ref(null)
const syncing = ref(false)

const editedCount = computed(() => videos.value.filter((v) => v.hasOverride).length)

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return videos.value.filter((v) => {
    if (onlyEdited.value && !v.hasOverride) return false
    if (!kw) return true
    return [v.title, v.instructor, v.subjectName, v.subject, v.id].some((x) =>
      String(x || '')
        .toLowerCase()
        .includes(kw)
    )
  })
})

function diffClass(d) {
  if (d === '基础') return 'green'
  if (d === '中等') return 'blue'
  if (d === '较难') return 'gold'
  if (d === '困难') return 'danger'
  return ''
}

async function load(silent = false) {
  if (silent) refreshing.value = true
  else loading.value = true
  try {
    const res = await api.get('/videos')
    videos.value = res.items || []
  } catch (e) {
    ui.toast(e.message || '视频加载失败', 'error')
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

function edit(v) {
  editing.value = {
    id: v.id,
    title: v.title || '',
    instructor: v.instructor || '',
    difficulty: v.difficulty || '中等',
    summary: v.summary || '',
    tags: (v.tags || []).join('，'),
  }
}

async function save() {
  if (!editing.value || saving.value) return
  const e = editing.value
  const orig = videos.value.find((x) => x.id === e.id) || {}
  const patch = {}
  if (e.title !== (orig.title || '')) patch.title = e.title
  if (e.instructor !== (orig.instructor || '')) patch.instructor = e.instructor
  if (e.difficulty !== (orig.difficulty || '')) patch.difficulty = e.difficulty
  if (e.summary !== (orig.summary || '')) patch.summary = e.summary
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
    const res = await api.patch(`/admin/videos/${e.id}`, { patch })
    const idx = videos.value.findIndex((x) => x.id === e.id)
    if (idx >= 0) videos.value.splice(idx, 1, res.video)
    ui.toast('视频信息已更新')
    editing.value = null
    emit('changed')
  } catch (err) {
    ui.toast(err.message || '保存失败', 'error')
  } finally {
    saving.value = false
  }
}

async function resetOverride(v) {
  if (!window.confirm(`确定恢复「${v.title}」为原始内容吗？`)) return
  try {
    await api.del(`/admin/videos/${v.id}/override`)
    await load(true)
    ui.toast('已恢复原始内容', 'info')
    emit('changed')
  } catch (e) {
    ui.toast(e.message || '重置失败', 'error')
  }
}

async function loadSyncStatus() {
  try {
    syncStatus.value = await api.get('/admin/videos/sync/status')
  } catch (e) {
    // 状态加载失败不影响视频列表
  }
}

async function checkUpdate() {
  if (syncing.value) return
  syncing.value = true
  try {
    const res = await api.post('/admin/videos/sync', undefined, { timeout: 20000 })
    syncStatus.value = res
    if (res.updated) {
      ui.toast(res.message || `已切换到 ${res.currentYear} 版视频库`)
      await load(true)
      emit('changed')
    } else if (res.result === 'failed') {
      ui.toast(res.message || '检查更新失败', 'error')
    } else {
      ui.toast(res.message || '当前已是最新版本', 'info')
    }
  } catch (e) {
    ui.toast(e.message || '检查更新失败', 'error')
  } finally {
    syncing.value = false
  }
}

onMounted(() => {
  load()
  loadSyncStatus()
})
</script>

<template>
  <div>
    <div class="admin-stats">
      <div class="admin-stat">
        <span class="admin-stat-ico primary"><PlayCircle :size="18" /></span>
        <div>
          <small>视频总数</small>
          <b>{{ videos.length }}</b>
          <em>章节精讲与配套内容</em>
        </div>
      </div>
      <div class="admin-stat">
        <span class="admin-stat-ico gold"><PenLine :size="18" /></span>
        <div>
          <small>已修改</small>
          <b>{{ editedCount }}</b>
          <em>以补丁覆盖原始内容</em>
        </div>
      </div>
      <div class="admin-stat">
        <span class="admin-stat-ico green"><Sparkles :size="18" /></span>
        <div>
          <small>当前显示</small>
          <b>{{ filtered.length }}</b>
          <em>筛选后的视频数量</em>
        </div>
      </div>
    </div>

    <div class="admin-card video-sync-card">
      <div class="vs-main">
        <span class="vs-badge">{{ syncStatus?.currentYear || '—' }} 版</span>
        <div>
          <b>视频库年度自动更新</b>
          <span v-if="syncStatus">
            {{ syncStatus.source === 'remote' ? '已切换到远端最新视频库' : '当前使用内置视频库' }}
            · {{ syncStatus.videos }} 节精讲 / {{ syncStatus.courses }} 门课程 ·
            {{ syncStatus.lastCheckAt ? `最近检查 ${syncStatus.lastCheckAt}` : '尚未检查' }}
            <template v-if="syncStatus.lastResult === 'failed' && syncStatus.lastError">
              · 上次失败：{{ syncStatus.lastError }}
            </template>
          </span>
          <span v-else>正在读取视频库版本…</span>
        </div>
      </div>
      <button class="admin-btn sm" :disabled="syncing" @click="checkUpdate">
        <RefreshCw :size="12" :class="{ spin: syncing }" /> {{ syncing ? '检查中…' : '检查视频更新' }}
      </button>
    </div>

    <div class="admin-card">
      <div class="admin-toolbar">
        <div class="admin-search">
          <Search :size="14" />
          <input v-model="keyword" placeholder="搜索视频 / 讲师 / 科目" />
        </div>
        <button class="admin-chip" :class="{ active: onlyEdited }" @click="onlyEdited = !onlyEdited">
          仅看已修改（{{ editedCount }}）
        </button>
        <button class="admin-btn sm" :disabled="refreshing" @click="load(true)">
          <RefreshCw :size="12" :class="{ spin: refreshing }" /> 刷新
        </button>
        <span class="admin-toolbar-tip">点击「编辑」修改标题、讲师、难度、简介与标签</span>
      </div>

      <div v-if="loading" class="admin-state"><Loader2 :size="18" class="spin" /> 正在加载视频…</div>
      <div v-else-if="!filtered.length" class="admin-state">
        <b>没有匹配的视频</b>
        换个关键词，或取消「仅看已修改」筛选
      </div>
      <div v-else class="admin-table-wrap">
        <table class="admin-table">
          <thead>
            <tr>
              <th>视频</th>
              <th>科目</th>
              <th>讲师</th>
              <th>难度</th>
              <th>简介</th>
              <th>状态</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="v in filtered" :key="v.id" class="clickable" :class="{ edited: v.hasOverride }" @click="edit(v)">
              <td>
                <b class="cell-title">{{ v.title }}</b>
                <small class="cell-sub">{{ v.id }}</small>
              </td>
              <td>
                <span class="admin-badge">{{ v.subjectName || v.subject || '—' }}</span>
              </td>
              <td>{{ v.instructor || '—' }}</td>
              <td>
                <span class="admin-badge" :class="diffClass(v.difficulty)">{{ v.difficulty || '—' }}</span>
              </td>
              <td>
                <span class="cell-ellipsis">{{ v.summary || '—' }}</span>
              </td>
              <td>
                <span v-if="v.hasOverride" class="admin-badge gold">已修改</span>
                <span v-else class="admin-badge">原始</span>
              </td>
              <td class="cell-ops" @click.stop>
                <button class="admin-btn sm" @click="edit(v)"><Pencil :size="12" /> 编辑</button>
                <button v-if="v.hasOverride" class="admin-btn sm danger" @click="resetOverride(v)">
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
          <h3>编辑视频 · {{ editing.id }}</h3>
          <button class="admin-icon-btn" @click="editing = null"><X :size="16" /></button>
        </header>
        <div class="admin-form-grid">
          <label class="full">标题<input v-model="editing.title" /></label>
          <label>讲师<input v-model="editing.instructor" /></label>
          <label>
            难度
            <select v-model="editing.difficulty">
              <option value="基础">基础</option>
              <option value="中等">中等</option>
              <option value="较难">较难</option>
              <option value="困难">困难</option>
            </select>
          </label>
          <label class="full">标签（逗号分隔）<input v-model="editing.tags" /></label>
          <label class="full">简介<textarea v-model="editing.summary" rows="3" /></label>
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
.cell-ops .admin-btn + .admin-btn {
  margin-left: 6px;
}
.video-sync-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  padding: 14px 16px;
  margin-bottom: 14px;
}
.vs-main {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}
.vs-badge {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--primary-soft, #f7e7dc);
  color: var(--primary-dark, #a8421f);
  font-size: 12px;
  font-weight: 800;
  white-space: nowrap;
}
.vs-main b {
  display: block;
  font-size: 13px;
  color: var(--ink, #1f2a26);
}
.vs-main span:not(.vs-badge) {
  display: block;
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--ink-3, #6b7772);
}
</style>
