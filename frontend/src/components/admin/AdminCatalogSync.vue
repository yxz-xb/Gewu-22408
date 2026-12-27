<script setup>
import { ref, onMounted } from 'vue'
import { RefreshCw } from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'

const emit = defineEmits(['changed'])
const ui = useUiStore()
const loading = ref(true)
const syncing = ref(false)
const status = ref(null)
const KIND_ORDER = ['schools', 'papers', 'videos', 'routes']

async function load() {
  try {
    status.value = await api.get('/admin/catalog/sync/status')
  } catch (e) {
    // 状态加载失败不阻塞概览
  } finally {
    loading.value = false
  }
}

async function syncAll() {
  if (syncing.value) return
  syncing.value = true
  try {
    const res = await api.post('/admin/catalog/sync', undefined, { timeout: 60000 })
    status.value = res
    const updated = res.updatedKinds || []
    if (updated.length) {
      const labels = updated.map((k) => res.kinds?.[k]?.label || k).join('、')
      ui.toast(`已自动切换到最新版本：${labels}`)
      emit('changed')
    } else {
      const failed = Object.values(res.results || {}).filter((r) => r.result === 'failed').length
      ui.toast(
        failed ? `检查完成，${failed} 项拉取失败，已保留当前版本` : '所有内容库均为最新版本',
        failed ? 'error' : 'info'
      )
    }
  } catch (e) {
    ui.toast(e.message || '检查更新失败', 'error')
  } finally {
    syncing.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="card catalog-sync-panel">
    <div class="csp-head">
      <div>
        <div class="kicker no-line">CONTENT AUTO UPDATE</div>
        <h3>内容库年度自动更新</h3>
        <p>院校分数线、真题试卷、视频精讲、学习路线会定时检查远端最新清单，新一年版本自动切换；也可手动立即检查。</p>
      </div>
      <button class="btn btn-soft btn-sm" :disabled="syncing" @click="syncAll">
        <RefreshCw :size="14" :class="{ spin: syncing }" /> {{ syncing ? '检查中…' : '检查全部更新' }}
      </button>
    </div>
    <div v-if="!loading && status" class="csp-grid">
      <div v-for="k in KIND_ORDER" :key="k" class="csp-item">
        <div class="csp-item-top">
          <b>{{ status.kinds?.[k]?.label || k }}</b>
          <span class="csp-year">{{ status.kinds?.[k]?.currentYear || '—' }} 版</span>
        </div>
        <div class="csp-meta">
          {{ status.kinds?.[k]?.source === 'remote' ? '已同步远端最新版' : '内置版本' }} ·
          {{ status.kinds?.[k]?.items ?? 0 }} 条
        </div>
        <div class="csp-check" :class="{ failed: status.kinds?.[k]?.lastResult === 'failed' }">
          <template v-if="status.kinds?.[k]?.lastResult === 'failed'">上次检查失败，保留当前版本</template>
          <template v-else-if="status.kinds?.[k]?.lastCheckAt">最近检查 {{ status.kinds?.[k].lastCheckAt }}</template>
          <template v-else>尚未检查</template>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped>
.catalog-sync-panel {
  margin-top: 18px;
  padding: 18px 20px;
}
.csp-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}
.csp-head h3 {
  margin-top: 4px;
  font-family: var(--font-serif);
  font-size: 17px;
  color: var(--ink);
}
.csp-head p {
  margin-top: 4px;
  max-width: 720px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--ink-3);
}
.csp-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-top: 14px;
}
.csp-item {
  padding: 12px 14px;
  border-radius: 14px;
  background: var(--surface-2);
  border: 1px solid var(--line);
}
.csp-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.csp-item-top b {
  font-size: 12.5px;
  color: var(--ink);
}
.csp-year {
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--primary-soft);
  color: var(--primary-dark);
  font-size: 11px;
  font-weight: 800;
  white-space: nowrap;
}
.csp-meta {
  margin-top: 7px;
  font-size: 11.5px;
  color: var(--ink-2);
}
.csp-check {
  margin-top: 4px;
  font-size: 11px;
  color: var(--ink-3);
}
.csp-check.failed {
  color: var(--danger, #b83a2e);
}
@media (max-width: 960px) {
  .csp-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}
@media (max-width: 560px) {
  .csp-grid {
    grid-template-columns: 1fr;
  }
}
</style>
