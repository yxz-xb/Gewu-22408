<script setup lang="ts">
import { Link2, FileText, PlayCircle, BookOpen, NotebookPen, AlertCircle } from 'lucide-vue-next'
import type { RagSource } from '@/types'

defineProps<{ sources: RagSource[] }>()

const ICONS: Record<string, any> = {
  question: FileText,
  video: PlayCircle,
  knowledge: BookOpen,
  note: NotebookPen,
  wrong: AlertCircle,
}
const LABELS: Record<string, string> = {
  question: '真题',
  video: '视频',
  knowledge: '知识点',
  note: '笔记',
  wrong: '错题',
}
function iconFor(type: string) {
  return ICONS[type] || Link2
}
function labelFor(source: RagSource) {
  return source.typeLabel || LABELS[source.type] || '资料'
}
</script>

<template>
  <div v-if="sources && sources.length" class="src-box">
    <div class="src-head">
      <Link2 :size="13" />
      <span>引用来源</span>
      <em>{{ sources.length }}</em>
      <small>点击可跳转到对应题目 / 视频 / 笔记</small>
    </div>
    <div class="src-list">
      <router-link
        v-for="(s, i) in sources"
        :key="s.id || i"
        :to="s.url"
        class="src-chip"
        :class="s.type"
        :title="s.snippet"
      >
        <span class="src-type"><component :is="iconFor(s.type)" :size="12" />{{ labelFor(s) }}</span>
        <span class="src-title">{{ s.title }}</span>
        <span v-if="s.score" class="src-score">{{ Math.round(s.score * 100) }}%</span>
      </router-link>
    </div>
  </div>
</template>

<style scoped>
.src-box {
  margin-top: 8px;
  padding: 9px 11px;
  border: 1px dashed var(--line-strong);
  border-radius: 12px;
  background: color-mix(in srgb, var(--surface) 70%, transparent);
}
.src-head {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  font-weight: 700;
  color: var(--ink-3);
  margin-bottom: 7px;
}
.src-head em {
  font-style: normal;
  font-family: var(--font-latin);
  padding: 0 5px;
  border-radius: 99px;
  background: var(--primary-soft);
  color: var(--primary-dark);
  font-size: 10px;
}
.src-head small {
  margin-left: auto;
  font-weight: 500;
  font-size: 10px;
  color: var(--muted);
}
.src-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.src-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 100%;
  padding: 4px 9px 4px 5px;
  border-radius: 9px;
  border: 1px solid var(--line);
  background: var(--surface);
  font-size: 11px;
  color: var(--ink-2);
  transition: all 0.18s;
}
.src-chip:hover {
  border-color: var(--primary);
  color: var(--primary-dark);
  background: var(--primary-soft);
}
.src-type {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 2px 6px;
  border-radius: 6px;
  font-size: 10px;
  font-weight: 700;
  flex: none;
  background: var(--surface-3);
  color: var(--ink-3);
}
.src-chip.question .src-type {
  background: var(--gold-soft);
  color: #8a611d;
}
.src-chip.video .src-type {
  background: var(--blue-soft);
  color: var(--blue);
}
.src-chip.knowledge .src-type {
  background: var(--green-soft);
  color: var(--green);
}
.src-chip.note .src-type {
  background: var(--primary-soft);
  color: var(--primary-dark);
}
.src-chip.wrong .src-type {
  background: var(--danger-soft);
  color: var(--danger);
}
.src-title {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 260px;
}
.src-score {
  font-family: var(--font-latin);
  font-size: 10px;
  color: var(--muted);
  flex: none;
}
@media (max-width: 720px) {
  .src-title {
    max-width: 170px;
  }
  .src-head small {
    display: none;
  }
}
</style>
