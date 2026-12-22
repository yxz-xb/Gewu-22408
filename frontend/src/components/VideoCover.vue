<script setup>
import { computed } from 'vue'
import { Play } from 'lucide-vue-next'
import { subjectMeta } from '@/utils/subjects'

const props = defineProps({
  video: { type: Object, required: true },
  large: { type: Boolean, default: false },
  showPlay: { type: Boolean, default: true },
})
const meta = computed(() => subjectMeta(props.video.subject))
const num = computed(() => String(props.video.order || 1).padStart(2, '0'))
</script>

<template>
  <div class="vcover" :class="{ large }" :style="{ '--c': meta.color, '--deep': meta.deep }">
    <div class="vc-noise" />
    <div class="vc-ring r1" />
    <div class="vc-ring r2" />
    <div class="vc-top">
      <span class="vc-sub">{{ video.subSubjectName || meta.short }} · 精讲微课</span>
      <span class="vc-lesson">{{ video.lessonCount || 4 }} 章</span>
    </div>
    <div class="vc-num display">{{ num }}</div>
    <div class="vc-bottom">
      <span class="vc-instructor">{{ video.instructor }}</span>
      <span class="vc-duration">{{ video.durationLabel }}</span>
    </div>
    <div v-if="showPlay" class="vc-play"><Play :size="large ? 26 : 20" fill="currentColor" /></div>
    <div class="vc-watermark">{{ meta.short }}</div>
  </div>
</template>

<style scoped>
.vcover {
  position: relative;
  aspect-ratio: 16 / 10;
  border-radius: 16px;
  overflow: hidden;
  color: #fbf5e8;
  background:
    radial-gradient(120% 100% at 100% 0%, color-mix(in srgb, var(--c) 82%, #fff 8%), transparent 62%),
    linear-gradient(140deg, color-mix(in srgb, var(--c) 72%, #101c18) 0%, color-mix(in srgb, var(--deep) 82%, #0c1613) 100%);
  isolation: isolate;
}
.vcover.large { aspect-ratio: auto; height: 100%; min-height: 300px; border-radius: 22px; }
.vc-noise {
  position: absolute; inset: 0;
  background-image: radial-gradient(rgba(255, 250, 240, 0.14) 0.7px, transparent 0.7px);
  background-size: 14px 14px;
  opacity: 0.5;
}
.vc-ring { position: absolute; border-radius: 50%; border: 1.5px solid rgba(251, 245, 232, 0.14); }
.vc-ring.r1 { width: 70%; aspect-ratio: 1; right: -22%; bottom: -32%; }
.vc-ring.r2 { width: 46%; aspect-ratio: 1; right: -10%; bottom: -16%; background: rgba(251, 245, 232, 0.05); }
.vc-top { position: absolute; top: 13px; left: 15px; right: 15px; display: flex; align-items: center; justify-content: space-between; gap: 8px; z-index: 2; }
.vc-sub { font-size: 10.5px; font-weight: 600; letter-spacing: 0.06em; padding: 3px 8px; border-radius: 6px; background: rgba(12, 22, 19, 0.34); backdrop-filter: blur(4px); color: rgba(251, 245, 232, 0.9); }
.vc-lesson { font-family: var(--font-latin); font-size: 10px; letter-spacing: 0.05em; color: rgba(251, 245, 232, 0.68); }
.vc-num { position: absolute; left: 15px; top: 50%; transform: translateY(-54%); font-family: var(--font-display); font-style: italic; font-weight: 600; font-size: 62px; line-height: 1; letter-spacing: -0.04em; color: rgba(251, 245, 232, 0.95); text-shadow: 0 8px 24px rgba(0, 0, 0, 0.25); z-index: 2; }
.vcover.large .vc-num { font-size: 118px; left: 30px; top: 52%; }
.vc-bottom { position: absolute; left: 15px; right: 15px; bottom: 12px; display: flex; align-items: center; justify-content: space-between; gap: 8px; z-index: 2; font-size: 11px; }
.vc-instructor { font-weight: 600; color: rgba(251, 245, 232, 0.88); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.vc-duration { font-family: var(--font-latin); color: rgba(251, 245, 232, 0.72); flex: none; }
.vc-play { position: absolute; right: 14px; top: 50%; transform: translateY(-50%); width: 40px; height: 40px; border-radius: 50%; background: rgba(251, 245, 232, 0.94); color: var(--deep); display: grid; place-items: center; box-shadow: 0 10px 22px -8px rgba(0, 0, 0, 0.45); z-index: 2; transition: transform 0.25s var(--ease); }
.vcover.large .vc-play { width: 64px; height: 64px; right: 28px; }
.vcover:hover .vc-play { transform: translateY(-50%) scale(1.08); }
.vc-watermark { position: absolute; right: -8px; top: 26px; font-family: var(--font-serif); font-weight: 800; font-size: 64px; line-height: 1; color: rgba(251, 245, 232, 0.08); pointer-events: none; user-select: none; white-space: nowrap; z-index: 1; }
.vcover.large .vc-watermark { font-size: 150px; right: 0; top: 34%; }
</style>
