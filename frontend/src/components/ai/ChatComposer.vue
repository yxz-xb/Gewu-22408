<script setup lang="ts">
import { ref } from 'vue'
import { Send, Loader2 } from 'lucide-vue-next'

export interface ModelOption {
  id: string
  label: string
  desc: string
}

const props = defineProps<{
  modelValue: string
  sending: boolean
  modelChoice: string
  modelOptions: ModelOption[]
  quickPrompts: string[]
}>()
const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'send', text?: string): void
  (e: 'set-model', id: string): void
}>()

const textareaRef = ref<HTMLTextAreaElement | null>(null)

function autoGrow() {
  const el = textareaRef.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = Math.min(132, Math.max(24, el.scrollHeight)) + 'px'
}

function onInput(e: Event) {
  emit('update:modelValue', (e.target as HTMLTextAreaElement).value)
  autoGrow()
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    emit('send')
  }
}

function focus() {
  textareaRef.value?.focus()
}

function resetHeight() {
  if (textareaRef.value) textareaRef.value.style.height = 'auto'
}

defineExpose({ focus, resetHeight })
</script>

<template>
  <footer class="composer">
    <div class="model-row">
      <span class="model-label">模型</span>
      <button
        v-for="m in props.modelOptions"
        :key="m.id"
        class="model-chip"
        :class="{ active: props.modelChoice === m.id }"
        :disabled="props.sending"
        :title="m.desc"
        @click="emit('set-model', m.id)"
      >
        {{ m.label }} <small>{{ m.desc }}</small>
      </button>
      <span class="model-tip">超时可切换豆包 / 千问</span>
    </div>
    <div class="quick-row">
      <button
        v-for="p in props.quickPrompts"
        :key="p"
        class="quick-chip"
        :disabled="props.sending"
        @click="emit('send', p)"
      >
        {{ p }}
      </button>
    </div>
    <div class="composer-box">
      <textarea
        ref="textareaRef"
        :value="props.modelValue"
        class="composer-input"
        rows="1"
        maxlength="2000"
        placeholder="问点什么… 例如：帮我分析最近的薄弱点，或「Cache 组相联怎么算」"
        @input="onInput"
        @keydown="onKeydown"
      />
      <button
        class="send-btn"
        :disabled="props.sending || !props.modelValue.trim()"
        aria-label="发送"
        @click="emit('send')"
      >
        <Loader2 v-if="props.sending" :size="18" class="spin" /><Send v-else :size="18" />
      </button>
    </div>
    <div class="composer-hint">
      Enter 发送 · Shift + Enter 换行 · 回答会检索真题/视频/知识点与你的笔记错题并标注来源
    </div>
  </footer>
</template>

<style scoped>
.composer {
  flex: none;
  padding: 10px 20px 12px;
  border-top: 1px solid var(--line);
  background: var(--surface);
}
.model-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.model-label {
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  color: var(--muted);
  margin-right: 2px;
}
.model-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border-radius: 99px;
  border: 1px solid var(--line);
  background: var(--surface-2);
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-2);
  transition: all 0.2s;
}
.model-chip small {
  font-weight: 500;
  font-size: 9.5px;
  opacity: 0.6;
}
.model-chip:hover:not(:disabled) {
  border-color: var(--primary);
  color: var(--primary-dark);
}
.model-chip.active {
  background: var(--ink);
  color: #fbf4e6;
  border-color: var(--ink);
}
.model-chip.active small {
  color: #f0b07c;
  opacity: 0.9;
}
.model-chip:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.model-tip {
  margin-left: auto;
  font-size: 10px;
  color: var(--muted);
  white-space: nowrap;
}
.quick-row {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.quick-chip {
  padding: 4px 10px;
  border-radius: 99px;
  border: 1px solid var(--line);
  background: var(--surface-2);
  font-size: 11px;
  color: var(--ink-3);
  transition: all 0.2s;
}
.quick-chip:hover:not(:disabled) {
  border-color: var(--primary);
  color: var(--primary-dark);
  background: var(--primary-soft);
}
.quick-chip:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.composer-box {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  padding: 7px 8px 7px 15px;
  border-radius: 18px;
  border: 1.5px solid var(--line);
  background: var(--surface-2);
  transition:
    border-color 0.2s,
    box-shadow 0.2s;
}
.composer-box:focus-within {
  border-color: var(--primary);
  background: var(--surface);
  box-shadow: 0 0 0 3px rgba(201, 80, 44, 0.11);
}
.composer-input {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  resize: none;
  font-size: 13.5px;
  line-height: 1.7;
  color: var(--ink);
  padding: 5px 0;
  max-height: 132px;
  min-height: 28px;
}
.composer-input::placeholder {
  color: #a3aba3;
}
.send-btn {
  width: 38px;
  height: 38px;
  border-radius: 13px;
  background: var(--primary);
  color: #fff8ef;
  display: grid;
  place-items: center;
  flex: none;
  transition: all 0.2s;
}
.send-btn:hover:not(:disabled) {
  background: var(--primary-dark);
}
.send-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}
.composer-hint {
  margin-top: 7px;
  text-align: center;
  font-size: 10.5px;
  color: var(--muted);
}
@media (max-width: 720px) {
  .composer {
    padding: 8px 12px 10px;
  }
  .quick-row {
    display: none;
  }
  .model-tip {
    display: none;
  }
}
</style>
