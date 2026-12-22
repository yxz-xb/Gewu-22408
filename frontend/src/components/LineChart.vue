<script setup>
import { computed } from 'vue'

const props = defineProps({
  data: { type: Array, default: () => [] }, // [{label, value}]
  color: { type: String, default: '#C9502C' },
  height: { type: Number, default: 210 },
  unit: { type: String, default: '分' },
  showArea: { type: Boolean, default: true },
})
const W = 560
const gid = 'lc' + Math.random().toString(36).slice(2, 8)
const pad = { top: 26, right: 26, bottom: 34, left: 40 }

const geom = computed(() => {
  const items = props.data || []
  if (!items.length) return null
  const vals = items.map((d) => Number(d.value) || 0)
  let min = Math.min(...vals)
  let max = Math.max(...vals)
  if (min === max) { min -= 10; max += 10 }
  const margin = Math.max(4, (max - min) * 0.18)
  min = Math.floor((min - margin) / 5) * 5
  max = Math.ceil((max + margin) / 5) * 5
  const h = props.height
  const iw = W - pad.left - pad.right
  const ih = h - pad.top - pad.bottom
  const pts = items.map((d, i) => {
    const x = pad.left + (items.length === 1 ? iw / 2 : (i / (items.length - 1)) * iw)
    const y = pad.top + (1 - ((Number(d.value) || 0) - min) / (max - min)) * ih
    return { x, y, ...d }
  })
  const line = pts.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ')
  const area = `M${pts[0].x},${h - pad.bottom} L${line.replace(/ /g, ' L')} L${pts[pts.length - 1].x},${h - pad.bottom} Z`
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => ({
    y: pad.top + t * ih,
    value: Math.round(max - t * (max - min)),
  }))
  return { pts, line, area, ticks, h }
})
</script>

<template>
  <div v-if="geom" class="lc">
    <svg :viewBox="`0 0 ${W} ${height}`" preserveAspectRatio="xMidYMid meet" class="lc-svg">
      <defs>
        <linearGradient :id="gid" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" :stop-color="color" stop-opacity=".24" />
          <stop offset="100%" :stop-color="color" stop-opacity="0" />
        </linearGradient>
      </defs>
      <g v-for="t in geom.ticks" :key="t.y">
        <line :x1="pad.left" :x2="W - pad.right" :y1="t.y" :y2="t.y" stroke="rgba(27,41,38,.08)" stroke-dasharray="3 5" />
        <text :x="pad.left - 10" :y="t.y + 4" text-anchor="end" class="lc-tick">{{ t.value }}</text>
      </g>
      <path v-if="showArea" :d="geom.area" :fill="`url(#${gid})`" />
      <polyline :points="geom.line" fill="none" :stroke="color" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" />
      <g v-for="p in geom.pts" :key="p.label">
        <line :x1="p.x" :x2="p.x" :y1="p.y + 6" :y2="height - pad.bottom" stroke="rgba(27,41,38,.07)" stroke-dasharray="2 4" />
        <circle :cx="p.x" :cy="p.y" r="4.6" :fill="color" stroke="#fffdf8" stroke-width="2.2" />
        <text :x="p.x" :y="p.y - 12" text-anchor="middle" class="lc-val">{{ p.value }}</text>
        <text :x="p.x" :y="height - 10" text-anchor="middle" class="lc-label">{{ p.label }}</text>
      </g>
    </svg>
  </div>
</template>

<style scoped>
.lc { width: 100%; }
.lc-svg { width: 100%; height: auto; overflow: visible; }
.lc-tick { font-family: var(--font-latin); font-size: 11px; fill: #8c958c; }
.lc-val { font-family: var(--font-latin); font-size: 12px; font-weight: 800; fill: #1b2926; }
.lc-label { font-family: var(--font-latin); font-size: 11.5px; fill: #69756e; }
</style>
