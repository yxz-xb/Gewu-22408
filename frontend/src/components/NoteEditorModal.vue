<script setup>
import { ref, computed, watch } from 'vue'
import { Save, Eye, PenLine, Link2, Loader2 } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import MarkdownView from '@/components/MarkdownView.vue'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { SUBJECT_ORDER, subjectMeta } from '@/utils/subjects'

const ui = useUiStore()
const title = ref('')
const subject = ref('408')
const tagsText = ref('')
const content = ref('')
const source = ref(null)
const editingId = ref('')
const preview = ref(false)
const saving = ref(false)

const open = computed(() => ui.noteEditor.open)
const modalTitle = computed(() => (editingId.value ? '编辑笔记' : '新建笔记'))
const modalSub = computed(() => {
  const s = source.value
  if (!s) return '支持 Markdown 语法，保存后可在「个人笔记」中检索'
  return `关联来源：${s.title || '学习内容'}`
})

watch(() => ui.noteEditor.open, (isOpen) => {
  if (!isOpen) return
  const { note, prefill } = ui.noteEditor
  const data = note || prefill || {}
  editingId.value = note?.id || ''
  title.value = data.title || ''
  subject.value = data.subject || '408'
  tagsText.value = Array.isArray(data.tags) ? data.tags.join('，') : ''
  content.value = data.content || ''
  source.value = data.source || null
  preview.value = false
})

async function save() {
  if (!title.value.trim()) {
    ui.toast('请先填写笔记标题', 'error')
    return
  }
  saving.value = true
  const payload = {
    title: title.value.trim(),
    subject: subject.value,
    content: content.value,
    tags: tagsText.value.split(/[，,、\s]+/).map((t) => t.trim()).filter(Boolean),
    source: source.value,
  }
  try {
    if (editingId.value) {
      await api.put(`/notes/${editingId.value}`, payload)
      ui.toast('笔记已更新')
    } else {
      await api.post('/notes', payload)
      ui.toast('已保存到个人笔记')
    }
    window.dispatchEvent(new CustomEvent('yantu:notes-changed'))
    ui.closeNoteEditor()
  } catch (e) {
    ui.toast(e.message || '保存失败', 'error')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Modal :open="open" :title="modalTitle" :subtitle="modalSub" width="760px" @close="ui.closeNoteEditor()">
    <div class="note-form">
      <div class="source-bar" v-if="source">
        <Link2 :size="15" />
        <span class="ellipsis">来自「{{ source.title }}」</span>
        <span class="tag" v-if="source.type === 'video'">视频</span>
        <span class="tag" v-else-if="source.type === 'paper' || source.type === 'question'">真题</span>
        <span class="tag" v-else>记录</span>
      </div>
      <div class="grid-2">
        <div class="field">
          <label>标题</label>
          <input v-model="title" class="input" maxlength="80" placeholder="例如：Cache 地址划分易错点" />
        </div>
        <div class="field">
          <label>所属科目</label>
          <select v-model="subject" class="select">
            <option v-for="s in SUBJECT_ORDER" :key="s" :value="s">{{ subjectMeta(s).name }}</option>
          </select>
        </div>
      </div>
      <div class="field">
        <label>标签（用逗号或空格分隔）</label>
        <input v-model="tagsText" class="input" placeholder="例如：Cache，地址划分，易错点" />
      </div>
      <div class="field">
        <div class="row-between">
          <label>正文（支持 Markdown）</label>
          <div class="mode-switch">
            <button :class="{ active: !preview }" type="button" @click="preview = false"><PenLine :size="13" /> 编辑</button>
            <button :class="{ active: preview }" type="button" @click="preview = true"><Eye :size="13" /> 预览</button>
          </div>
        </div>
        <textarea
          v-if="!preview" v-model="content" class="textarea note-textarea"
          placeholder="记录解题思路、易错点、公式或课堂要点…&#10;&#10;支持 # 标题、**加粗**、- 列表、```代码块```、表格等 Markdown 语法。"
        />
        <div v-else class="note-preview">
          <MarkdownView v-if="content.trim()" :content="content" />
          <p v-else class="muted small">还没有内容可预览。</p>
        </div>
      </div>
    </div>
    <template #footer>
      <button class="btn btn-ghost" @click="ui.closeNoteEditor()">取消</button>
      <button class="btn btn-primary" :disabled="saving" @click="save">
        <Loader2 v-if="saving" :size="15" class="spin" />
        <Save v-else :size="15" />
        {{ saving ? '保存中…' : '保存笔记' }}
      </button>
    </template>
  </Modal>
</template>

<style scoped>
.note-form { display: flex; flex-direction: column; gap: 16px; }
.grid-2 { display: grid; grid-template-columns: 1.4fr 1fr; gap: 14px; }
.source-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 12px;
  border-radius: 11px;
  background: var(--surface-2);
  border: 1px dashed var(--line-strong);
  font-size: 12.5px;
  color: var(--ink-2);
}
.source-bar svg { color: var(--primary); flex: none; }
.source-bar .ellipsis { flex: 1; }
.mode-switch {
  display: inline-flex;
  padding: 3px;
  border-radius: 9px;
  background: var(--surface-3);
  gap: 2px;
}
.mode-switch button {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 7px;
  font-size: 12px;
  color: var(--ink-3);
}
.mode-switch button.active { background: var(--surface); color: var(--ink); box-shadow: var(--shadow-xs); font-weight: 600; }
.note-textarea { min-height: 280px; font-family: var(--font-mono); font-size: 13px; line-height: 1.8; }
.note-preview {
  min-height: 280px;
  max-height: 420px;
  overflow-y: auto;
  padding: 16px 18px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface-2);
}
@media (max-width: 640px) {
  .grid-2 { grid-template-columns: 1fr; }
}
</style>
