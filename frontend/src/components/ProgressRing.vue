<script setup>
import { computed } from 'vue'

const props = defineProps({
  value: { type: Number, default: 0 },
  size: { type: Number, default: 72 },
  stroke: { type: Number, default: 6 },
  color: { type: String, default: '#C9502C' },
  track: { type: String, default: 'rgba(27,41,38,.09)' },
})
const r = computed(() => (props.size - props.stroke) / 2)
const c = computed(() => 2 * Math.PI * r.value)
const dash = computed(() => {
  const v = Math.max(0, Math.min(100, Number(props.value) || 0))
  return `${(c.value * v) / 100} ${c.value}`
})
</script>

<template>
  <div class="ring" :style="{ width: size + 'px', height: size + 'px' }">
    <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`">
      <circle :cx="size / 2" :cy="size / 2" :r="r" fill="none" :stroke="track" :stroke-width="stroke" />
      <circle
        :cx="size / 2" :cy="size / 2" :r="r" fill="none" :stroke="color" :stroke-width="stroke"
        stroke-linecap="round" :stroke-dasharray="dash" :transform="`rotate(-90 ${size / 2} ${size / 2})`"
        class="ring-fill"
      />
    </svg>
    <div class="ring-center"><slot /></div>
  </div>
</template>

<style scoped>
.ring { position: relative; flex: none; }
.ring svg { display: block; }
.ring-fill { transition: stroke-dasharray 0.9s var(--ease); }
.ring-center {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  line-height: 1.1;
}
</style>
