<script setup lang="ts">
import { computed } from 'vue'
import { Sparkles, Copy, Check, RotateCcw } from 'lucide-vue-next'
import MarkdownView from '@/components/MarkdownView.vue'
import SourceList from '@/components/ai/SourceList.vue'
import { useAuthStore } from '@/stores/auth'
import type { ChatMessage } from '@/types'

const props = defineProps<{
  message: ChatMessage
  copied: boolean
  canRetry: boolean
  sending: boolean
}>()
const emit = defineEmits<{ (e: 'copy', message: ChatMessage): void; (e: 'regenerate'): void }>()

const auth = useAuthStore()
const isUser = computed(() => props.message.role === 'user')
const waiting = computed(() => props.message.role === 'assistant' && props.message.streaming && !props.message.content)
const providerTag = computed(() => {
  const mode = props.message.mode
  if (mode === 'llm' || mode === 'custom-llm') return '大模型'
  if (mode === 'free-llm') return '免费大模型'
  return '教研知识引擎'
})
const providerTagClass = computed(() =>
  props.message.mode === 'local' || !props.message.mode ? 'solid-green' : 'solid-purple'
)
const providerName = computed(() => props.message.provider || providerTag.value)

function formatMsgTime(iso?: string) {
  if (!iso) return ''
  const d = new Date(iso)
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}
</script>

<template>
  <div class="msg-row" :class="message.role">
    <template v-if="isUser">
      <div class="msg-user">
        <div class="msg-bubble user-bubble">{{ message.content }}</div>
        <div class="msg-time">{{ formatMsgTime(message.createdAt) }}</div>
      </div>
      <span class="msg-avatar user-avatar" :style="{ background: auth.user?.avatarColor || '#C9502C' }">{{
        auth.initial
      }}</span>
    </template>
    <template v-else>
      <span class="msg-avatar ai-avatar"><Sparkles :size="16" /></span>
      <div class="msg-ai">
        <div class="msg-ai-head">
          <b>格物 AI 助教</b>
          <span class="tag" :class="providerTagClass">{{ providerName }}</span>
          <span v-if="message.rag" class="tag rag-tag">RAG</span>
          <span class="msg-time">{{ formatMsgTime(message.createdAt) }}</span>
          <button
            v-if="!message.streaming && message.content"
            class="copy-btn"
            :title="copied ? '已复制' : '复制回答'"
            @click="emit('copy', message)"
          >
            <component :is="copied ? Check : Copy" :size="13" /> {{ copied ? '已复制' : '复制' }}
          </button>
          <button
            v-if="canRetry"
            class="copy-btn retry-msg-btn"
            :disabled="sending"
            title="重新生成回答"
            @click="emit('regenerate')"
          >
            <RotateCcw :size="13" /> 重新回答
          </button>
        </div>
        <div class="msg-bubble ai-bubble" :class="{ 'error-bubble': message.error }">
          <div v-if="waiting" class="typing-bubble">
            <span class="typing-dots"><i /><i /><i /></span>
            正在检索资料并结合你的学习数据组织回答…
          </div>
          <template v-else>
            <MarkdownView :content="message.content" />
            <span v-if="message.streaming" class="stream-cursor" aria-hidden="true" />
          </template>
        </div>
        <SourceList v-if="message.sources && message.sources.length" :sources="message.sources" />
      </div>
    </template>
  </div>
</template>

<style scoped>
.msg-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 18px;
}
.msg-row.user {
  justify-content: flex-end;
}
.msg-avatar {
  width: 34px;
  height: 34px;
  border-radius: 11px;
  display: grid;
  place-items: center;
  flex: none;
  margin-top: 2px;
}
.ai-avatar {
  background: var(--ink);
  color: #f0b07c;
}
.user-avatar {
  color: #fff8ef;
  font-family: var(--font-serif);
  font-weight: 700;
  font-size: 14px;
}
.msg-user {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  max-width: 78%;
}
.msg-bubble {
  border-radius: 17px;
  font-size: 14px;
  line-height: 1.8;
  word-break: break-word;
}
.user-bubble {
  background: var(--ink);
  color: #f6efe1;
  padding: 11px 15px;
  border-top-right-radius: 6px;
  white-space: pre-wrap;
}
.ai-bubble {
  background: var(--surface-2);
  border: 1px solid var(--line);
  padding: 13px 16px;
  border-top-left-radius: 6px;
  max-width: 100%;
}
.error-bubble {
  background: var(--danger-soft);
  border-color: rgba(178, 58, 46, 0.25);
  color: #7c2a20;
}
.msg-ai {
  flex: 1;
  min-width: 0;
  max-width: 88%;
}
.msg-ai-head {
  display: flex;
  align-items: center;
  gap: 7px;
  margin-bottom: 5px;
  flex-wrap: wrap;
}
.msg-ai-head b {
  font-size: 12.5px;
  color: var(--ink);
}
.msg-ai-head .tag {
  padding: 1px 7px;
  font-size: 10px;
}
.msg-ai-head .rag-tag {
  background: var(--green-soft);
  color: var(--green);
  font-family: var(--font-latin);
  letter-spacing: 0.04em;
}
.msg-time {
  font-family: var(--font-latin);
  font-size: 10.5px;
  color: var(--muted);
}
.msg-user .msg-time {
  margin-top: 4px;
  padding-right: 3px;
}
.copy-btn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-left: auto;
  font-size: 11px;
  color: var(--ink-3);
  padding: 2px 7px;
  border-radius: 7px;
  transition: all 0.18s;
}
.copy-btn:hover {
  background: var(--surface-3);
  color: var(--ink);
}
.retry-msg-btn {
  color: var(--primary-dark);
  margin-left: 0;
}
.retry-msg-btn:hover {
  background: var(--primary-soft);
  color: var(--primary-dark);
}
.retry-msg-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.msg-ai .ai-bubble :deep(.prose) {
  font-size: 13.5px;
  line-height: 1.85;
}
.msg-ai .ai-bubble :deep(.prose h3) {
  font-size: 16.5px;
  margin-top: 0.2em;
}
.msg-ai .ai-bubble :deep(.prose h4) {
  font-size: 13.5px;
  margin-top: 1em;
}
.msg-ai .ai-bubble :deep(.prose table) {
  font-size: 12px;
  background: var(--surface);
}
.typing-bubble {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--ink-3);
  font-size: 12.5px;
}
.typing-dots {
  display: inline-flex;
  gap: 3px;
}
.typing-dots i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--primary);
  animation: typing 1.2s ease-in-out infinite;
}
.typing-dots i:nth-child(2) {
  animation-delay: 0.15s;
}
.typing-dots i:nth-child(3) {
  animation-delay: 0.3s;
}
@keyframes typing {
  0%,
  60%,
  100% {
    opacity: 0.25;
    transform: translateY(0);
  }
  30% {
    opacity: 1;
    transform: translateY(-3px);
  }
}
.stream-cursor {
  display: inline-block;
  width: 7px;
  height: 14px;
  margin-left: 3px;
  vertical-align: -2px;
  border-radius: 1px;
  background: var(--primary);
  animation: blink 0.9s steps(2, start) infinite;
}
@keyframes blink {
  to {
    visibility: hidden;
  }
}
@media (max-width: 720px) {
  .msg-ai {
    max-width: 100%;
  }
  .msg-user {
    max-width: 88%;
  }
  .copy-btn {
    margin-left: 0;
  }
}
</style>
