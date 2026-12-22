<script setup>
import { computed } from 'vue'

const props = defineProps({
  values: { type: Array, default: () => [] },
  color: { type: String, default: '#C9502C' },
  width: { type: Number, default: 112 },
  height: { type: Number, default: 34 },
})
const gid = 'sp' + Math.random().toString(36).slice(2, 8)
const geom = computed(() => {
  const vals = props.values.map((v) => Number(v) || 0)
  if (vals.length < 2) return null
  const min = Math.min(...vals)
  const max = Math.max(...vals)
  const span = max - min || 1
  const pad = 4
  const w = props.width
  const h = props.height
  const pts = vals.map((v, i) => {
    const x = pad + (i / (vals.length - 1)) * (w - pad * 2)
    const y = h - pad - ((v - min) / span) * (h - pad * 2)
    return [x, y]
  })
  const line = pts.map((p) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`).join(' ')
  const area = `M${pts[0][0]},${h} L${line.replace(/ /g, ' L')} L${pts[pts.length - 1][0]},${h} Z`
  return { pts, line, area, last: pts[pts.length - 1] }
})
</script>

<template>
  <svg v-if="geom" :width="width" :height="height" :viewBox="`0 0 ${width} ${height}`" class="spark">
    <defs>
      <linearGradient :id="gid" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" :stop-color="color" stop-opacity=".22" />
        <stop offset="100%" :stop-color="color" stop-opacity="0" />
      </linearGradient>
    </defs>
    <path :d="geom.area" :fill="`url(#${gid})`" />
    <polyline :points="geom.line" fill="none" :stroke="color" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
    <circle :cx="geom.last[0]" :cy="geom.last[1]" r="3.2" :fill="color" stroke="#fffdf8" stroke-width="1.6" />
  </svg>
</template>

<style scoped>
.spark { overflow: visible; }
</style>
