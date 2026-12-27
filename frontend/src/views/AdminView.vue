<script setup>
import { ref, onMounted } from 'vue'
import { RefreshCw } from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import AdminOverview from '@/components/admin/AdminOverview.vue'
import AdminCatalogSync from '@/components/admin/AdminCatalogSync.vue'

const ui = useUiStore()
const overview = ref(null)
const loading = ref(true)
const busy = ref(false)

async function loadOverview(silent = false) {
  if (!silent) loading.value = true
  try {
    overview.value = await api.get('/admin/overview')
  } catch (e) {
    ui.toast(e.message || '管理数据加载失败', 'error')
  } finally {
    loading.value = false
  }
}

async function rebuildRag() {
  if (busy.value) return
  busy.value = true
  try {
    const res = await api.post('/admin/rag/rebuild', {}, { timeout: 60000 })
    ui.toast(`RAG 索引已重建：${res.stats.docs} 篇文档`)
    await loadOverview(true)
  } catch (e) {
    ui.toast(e.message || '索引重建失败', 'error')
  } finally {
    busy.value = false
  }
}

async function flushSync() {
  if (busy.value) return
  busy.value = true
  try {
    await api.post('/admin/sync/flush')
    ui.toast('补偿同步完成', 'info')
    await loadOverview(true)
  } catch (e) {
    ui.toast(e.message || '同步失败', 'error')
  } finally {
    busy.value = false
  }
}

async function evalRag() {
  if (busy.value) return
  busy.value = true
  try {
    const res = await api.post('/admin/rag/eval', {}, { timeout: 60000 })
    const rate = Math.round((res.hitRate || 0) * 100)
    ui.toast(`RAG 评测：Hit@${res.k} ${rate}% · MRR ${res.mrr} · ${res.avgLatencyMs}ms`, res.passed ? 'info' : 'error')
    await loadOverview(true)
  } catch (e) {
    ui.toast(e.message || 'RAG 评测失败', 'error')
  } finally {
    busy.value = false
  }
}

onMounted(() => loadOverview())
</script>

<template>
  <div class="admin-page">
    <div class="admin-head">
      <div>
        <div class="admin-kicker">OVERVIEW · 运营概览</div>
        <h1 class="admin-title">运营概览</h1>
        <p class="admin-desc">查看平台整体运行状态、用户数据分布、RAG 索引与补偿同步情况，并执行索引重建与补偿同步。</p>
      </div>
    </div>

    <div v-if="loading" class="admin-state"><RefreshCw :size="18" class="spin" /> 正在加载管理数据…</div>

    <AdminOverview
      v-else
      :overview="overview"
      :busy="busy"
      @refresh="loadOverview(true)"
      @rebuild-rag="rebuildRag"
      @eval-rag="evalRag"
      @flush-sync="flushSync"
    />
    <AdminCatalogSync v-if="!loading" @changed="loadOverview(true)" />
  </div>
</template>
