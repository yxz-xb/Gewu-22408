<script setup>
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-vue-next'
import { useUiStore } from '@/stores/ui'

const ui = useUiStore()
const icons = { success: CheckCircle2, error: AlertCircle, info: Info }
</script>

<template>
  <teleport to="body">
    <div class="toast-host">
      <transition-group name="toast">
        <div v-for="t in ui.toasts" :key="t.id" class="toast" :class="`toast-${t.type}`">
          <component :is="icons[t.type] || Info" :size="17" />
          <span>{{ t.message }}</span>
          <button class="toast-x" aria-label="关闭提示" @click="ui.dismissToast(t.id)"><X :size="14" /></button>
        </div>
      </transition-group>
    </div>
  </teleport>
</template>

<style scoped>
.toast-host {
  position: fixed;
  right: 24px;
  bottom: 24px;
  z-index: 9999;
  display: flex;
  flex-direction: column;
  gap: 10px;
  pointer-events: none;
}
.toast {
  pointer-events: auto;
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 240px;
  max-width: 380px;
  padding: 12px 14px 12px 16px;
  border-radius: 14px;
  background: #1c2b27;
  color: #f6f0e3;
  font-size: 13px;
  box-shadow: 0 20px 44px -18px rgba(10, 20, 17, 0.65);
  border: 1px solid rgba(255, 255, 255, 0.08);
}
.toast svg { flex: none; }
.toast-success svg:first-child { color: #8fd3b4; }
.toast-error { background: #4b211b; }
.toast-error svg:first-child { color: #ffb4a4; }
.toast-info svg:first-child { color: #e9c07a; }
.toast span { flex: 1; line-height: 1.5; }
.toast-x {
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  color: rgba(246, 240, 227, 0.65);
}
.toast-x:hover { background: rgba(255, 255, 255, 0.12); color: #fff; }
.toast-enter-active, .toast-leave-active { transition: all 0.3s var(--ease); }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translateY(12px) scale(0.96); }
@media (max-width: 640px) {
  .toast-host { left: 16px; right: 16px; bottom: 16px; }
  .toast { max-width: none; }
}
</style>
