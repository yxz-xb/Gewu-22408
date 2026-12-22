<script setup>
import { computed } from 'vue'
import { subjectMeta } from '@/utils/subjects'

const props = defineProps({
  subject: { type: String, default: '408' },
  label: { type: String, default: '' },
  variant: { type: String, default: 'soft' }, // soft | solid | ghost | dot
  size: { type: String, default: 'md' },
})
const meta = computed(() => subjectMeta(props.subject))
</script>

<template>
  <span class="sb" :class="[`sb-${variant}`, `sb-${size}`]" :style="{
    '--c': meta.color, '--c-soft': meta.soft, '--c-deep': meta.deep,
  }">
    <i v-if="variant === 'dot'" class="sb-dot" />
    {{ label || meta.short }}
  </span>
</template>

<style scoped>
.sb {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  border-radius: 7px;
  font-weight: 700;
  line-height: 1;
  white-space: nowrap;
  letter-spacing: 0.02em;
}
.sb-md { height: 25px; padding: 0 9px; font-size: 12px; }
.sb-sm { height: 21px; padding: 0 7px; font-size: 11px; border-radius: 6px; }
.sb-soft { background: var(--c-soft); color: var(--c-deep); }
.sb-solid { background: var(--c); color: #fffaf3; }
.sb-ghost { border: 1px solid var(--c); color: var(--c-deep); background: transparent; }
.sb-dot { background: transparent; color: var(--ink-2); padding-left: 0; font-weight: 600; }
.sb-dot .sb-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--c); }
</style>
