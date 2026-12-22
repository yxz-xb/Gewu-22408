<script setup>
import { ref, computed, watch, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { Search, Building2, Route, PlayCircle, FileText, NotebookPen, CornerUpRight, Loader2 } from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
const router = useRouter()
const inputRef = ref(null)
const query = ref('')
const loading = ref(false)
const results = ref(null)
let timer = null
let seq = 0

const quickLinks = [
  { type: 'quick', title: '2026 年 408 真题精编', subtitle: '开始一套限时模考', url: '/papers', icon: FileText },
  { type: 'quick', title: '操作系统 · 学习路线', subtitle: '查看阶段任务与配套视频', url: '/routes/os', icon: Route },
  { type: 'quick', title: '华中科技大学 · 院校详情', subtitle: '历年复试线与趋势', url: '/schools', icon: Building2 },
  { type: 'quick', title: 'AI 助教 · 学情诊断', subtitle: '分析薄弱点并生成计划', url: '/ai', icon: NotebookPen },
]

const groups = computed(() => {
  if (!results.value) return []
  const r = results.value
  const defs = [
    { key: 'schools', label: '院校', icon: Building2, items: r.schools || [] },
    { key: 'tracks', label: '学习路线', icon: Route, items: r.tracks || [] },
    { key: 'videos', label: '视频精讲', icon: PlayCircle, items: r.videos || [] },
    { key: 'papers', label: '真题试卷', icon: FileText, items: r.papers || [] },
    { key: 'notes', label: '我的笔记', icon: NotebookPen, items: r.notes || [] },
  ]
  return defs.filter((g) => g.items.length > 0)
})
const flat = computed(() => groups.value.flatMap((g) => g.items.map((it) => ({ ...it, _group: g.label, _icon: g.icon }))))
const activeIndex = ref(0)
const hasQuery = computed(() => query.value.trim().length > 0)

function close() {
  ui.closeSearch()
}

function go(item) {
  if (!item?.url) return
  close()
  router.push(item.url)
}

function onInput() {
  activeIndex.value = 0
  const q = query.value.trim()
  clearTimeout(timer)
  if (!q) {
    results.value = null
    loading.value = false
    return
  }
  loading.value = true
  timer = setTimeout(async () => {
    const mySeq = ++seq
    try {
      const data = await api.get('/search', { q })
      if (mySeq === seq) results.value = data
    } catch {
      if (mySeq === seq) results.value = { schools: [], tracks: [], videos: [], papers: [], notes: [] }
    } finally {
      if (mySeq === seq) loading.value = false
    }
  }, 260)
}

function onKeydown(e) {
  if (e.key === 'Escape') {
    close()
    return
  }
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    if (flat.value.length) activeIndex.value = (activeIndex.value + 1) % flat.value.length
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    if (flat.value.length) activeIndex.value = (activeIndex.value - 1 + flat.value.length) % flat.value.length
  } else if (e.key === 'Enter') {
    e.preventDefault()
    const item = flat.value[activeIndex.value]
    if (item) go(item)
  }
}

watch(() => ui.searchOpen, async (open) => {
  if (open) {
    document.body.style.overflow = 'hidden'
    await nextTick()
    inputRef.value?.focus()
  } else {
    document.body.style.overflow = ''
    query.value = ''
    results.value = null
    loading.value = false
    activeIndex.value = 0
  }
})
</script>

<template>
  <teleport to="body">
    <transition name="search">
      <div v-if="ui.searchOpen" class="gs-backdrop" @click.self="close">
        <div class="gs-panel" role="dialog" aria-label="全局搜索">
          <div class="gs-head">
            <Search :size="19" class="gs-search-icon" />
            <input
              ref="inputRef" v-model="query" class="gs-input" placeholder="搜索院校、学习路线、视频、真题、笔记…"
              autocomplete="off" spellcheck="false" @input="onInput" @keydown="onKeydown"
            />
            <Loader2 v-if="loading" :size="17" class="spin muted" />
            <button class="gs-esc" @click="close">ESC</button>
          </div>

          <div class="gs-body">
            <template v-if="!hasQuery">
              <div class="gs-label">快速前往</div>
              <button v-for="(q, i) in quickLinks" :key="q.title" class="gs-item" @click="go(q)">
                <span class="gs-item-icon"><component :is="q.icon" :size="17" /></span>
                <span class="gs-item-text">
                  <span class="gs-item-title">{{ q.title }}</span>
                  <span class="gs-item-sub">{{ q.subtitle }}</span>
                </span>
                <CornerUpRight :size="15" class="gs-go" />
              </button>
              <div class="gs-tip">支持搜索院校名称、城市、考点（如「Cache」「PV 操作」）、试卷年份与笔记关键词</div>
            </template>

            <template v-else-if="results && flat.length === 0 && !loading">
              <div class="gs-empty">
                <div class="gs-empty-title">没有找到与「{{ query.trim() }}」相关的内容</div>
                <p>试试更短的关键词，例如「华中科技大学」「Cache」「2026」「阅读」。</p>
              </div>
            </template>

            <template v-else-if="results">
              <template v-for="g in groups" :key="g.key">
                <div class="gs-label">{{ g.label }} <span>{{ g.items.length }}</span></div>
                <button
                  v-for="item in g.items" :key="g.key + item.id"
                  class="gs-item" :class="{ active: flat[activeIndex] && flat[activeIndex].id === item.id && flat[activeIndex]._group === g.label }"
                  @click="go(item)"
                >
                  <span class="gs-item-icon"><component :is="g.icon" :size="17" /></span>
                  <span class="gs-item-text">
                    <span class="gs-item-title">{{ item.title }}</span>
                    <span class="gs-item-sub">{{ item.subtitle }}</span>
                  </span>
                  <CornerUpRight :size="15" class="gs-go" />
                </button>
              </template>
            </template>
            <div v-else class="gs-loading"><Loader2 :size="18" class="spin" /> 正在搜索…</div>
          </div>
          <div class="gs-foot">
            <span><kbd>↑</kbd><kbd>↓</kbd> 选择</span>
            <span><kbd>Enter</kbd> 打开</span>
            <span><kbd>Esc</kbd> 关闭</span>
          </div>
        </div>
      </div>
    </transition>
  </teleport>
</template>

<style scoped>
.gs-backdrop {
  position: fixed;
  inset: 0;
  z-index: 8500;
  background: rgba(14, 25, 22, 0.52);
  backdrop-filter: blur(6px);
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding: 11vh 20px 24px;
}
.gs-panel {
  width: 100%;
  max-width: 680px;
  background: var(--surface);
  border-radius: 22px;
  border: 1px solid rgba(255, 255, 255, 0.45);
  box-shadow: var(--shadow-lg);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  max-height: 76vh;
}
.gs-head {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 18px;
  border-bottom: 1px solid var(--line);
}
.gs-search-icon { color: var(--primary); flex: none; }
.gs-input {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  font-size: 16px;
  font-weight: 500;
  color: var(--ink);
  min-width: 0;
}
.gs-input::placeholder { color: #a3aba3; font-weight: 400; }
.gs-esc {
  font-family: var(--font-latin);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--ink-3);
  border: 1px solid var(--line);
  background: var(--surface-2);
  border-radius: 7px;
  padding: 4px 8px;
}
.gs-body { padding: 10px 10px 14px; overflow-y: auto; flex: 1; }
.gs-label {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 12px 10px 6px;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.1em;
  color: var(--ink-3);
  text-transform: uppercase;
}
.gs-label span { font-family: var(--font-latin); color: var(--muted); }
.gs-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 12px;
  text-align: left;
  transition: background 0.15s;
}
.gs-item:hover, .gs-item.active { background: var(--surface-2); }
.gs-item-icon {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  display: grid;
  place-items: center;
  background: var(--surface-3);
  color: var(--ink-2);
  flex: none;
}
.gs-item.active .gs-item-icon, .gs-item:hover .gs-item-icon { background: var(--primary-soft); color: var(--primary-dark); }
.gs-item-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.gs-item-title { font-size: 13.5px; font-weight: 600; color: var(--ink); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.gs-item-sub { font-size: 12px; color: var(--ink-3); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.gs-go { color: var(--muted); opacity: 0; transition: opacity 0.15s; flex: none; }
.gs-item:hover .gs-go, .gs-item.active .gs-go { opacity: 1; }
.gs-tip { padding: 16px 12px 4px; font-size: 12px; color: var(--muted); line-height: 1.7; }
.gs-empty { padding: 42px 16px; text-align: center; }
.gs-empty-title { font-family: var(--font-serif); font-size: 17px; font-weight: 700; color: var(--ink); }
.gs-empty p { margin-top: 8px; color: var(--ink-3); font-size: 13px; }
.gs-loading { display: flex; align-items: center; justify-content: center; gap: 8px; padding: 40px; color: var(--ink-3); font-size: 13px; }
.gs-foot {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 10px 18px;
  border-top: 1px solid var(--line);
  background: var(--surface-2);
  font-size: 11.5px;
  color: var(--ink-3);
}
.gs-foot span { display: inline-flex; align-items: center; gap: 5px; }
.gs-foot kbd {
  font-family: var(--font-latin);
  font-size: 10px;
  padding: 2px 5px;
  border-radius: 5px;
  border: 1px solid var(--line);
  background: var(--surface);
}
.search-enter-active, .search-leave-active { transition: opacity 0.22s ease; }
.search-enter-active .gs-panel, .search-leave-active .gs-panel { transition: transform 0.26s var(--ease), opacity 0.22s; }
.search-enter-from, .search-leave-to { opacity: 0; }
.search-enter-from .gs-panel, .search-leave-to .gs-panel { transform: translateY(-10px) scale(0.98); opacity: 0; }
</style>
