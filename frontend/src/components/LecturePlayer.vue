<script setup>
import { ref, computed, watch, onBeforeUnmount, nextTick } from 'vue'
import { Play, Pause, RotateCcw, Lightbulb, Maximize2, Minimize2, Captions, ChevronLeft, ChevronRight, FileText, ExternalLink } from 'lucide-vue-next'
import { subjectMeta } from '@/utils/subjects'
import { formatTimer, pad2 } from '@/utils/format'

const props = defineProps({
  scenes: { type: Array, default: () => [] },
  title: { type: String, default: '' },
  subject: { type: String, default: '408' },
  poster: { type: Object, default: null },
  compact: { type: Boolean, default: false },
  accent: { type: String, default: '' },
  autoPlay: { type: Boolean, default: false },
  startLabel: { type: String, default: '播放精讲' },
  // B 站官方嵌入播放（pages: [{bvid, page, part, duration}]）
  bvid: { type: String, default: '' },
  pages: { type: Array, default: () => [] },
  start: { type: Number, default: 0 },
})
const emit = defineEmits(['started', 'ended', 'chapter'])

const rootRef = ref(null)
const started = ref(!props.poster)

const canEmbed = computed(() => Boolean(props.bvid && props.pages.length))
const mode = ref(canEmbed.value ? 'video' : 'slides')
const pageIdx = ref(canEmbed.value ? Math.max(0, Math.min(props.pages.length - 1, props.start || 0)) : 0)
const embedSrc = computed(() => {
  const p = props.pages[pageIdx.value]
  if (!p) return ''
  const bv = p.bvid || props.bvid
  return `https://player.bilibili.com/player.html?bvid=${encodeURIComponent(bv)}&page=${p.page || 1}&autoplay=0&danmaku=0&high_quality=1`
})
const embedPageUrl = computed(() => {
  const p = props.pages[pageIdx.value]
  if (!p) return props.bvid ? `https://www.bilibili.com/video/${props.bvid}` : ''
  return `https://www.bilibili.com/video/${p.bvid || props.bvid}?p=${p.page || 1}`
})
const playing = ref(false)
const ended = ref(false)
const time = ref(0)
const speed = ref(1)
const fullscreen = ref(false)
const SPEEDS = [1, 1.25, 1.5, 2]

let raf = null
let lastTs = 0

const accentColor = computed(() => props.accent || subjectMeta(props.subject).color || '#C9502C')
const total = computed(() => {
  const sum = (props.scenes || []).reduce((s, sc) => s + Math.max(3, Number(sc.duration) || 10), 0)
  return sum || 1
})
const cumulative = computed(() => {
  const arr = []
  let acc = 0
  for (const sc of props.scenes || []) {
    arr.push(acc)
    acc += Math.max(3, Number(sc.duration) || 10)
  }
  return arr
})
const currentIndex = computed(() => {
  const scenes = props.scenes || []
  if (!scenes.length) return 0
  const t = time.value
  for (let i = scenes.length - 1; i >= 0; i--) {
    if (t >= cumulative.value[i]) return i
  }
  return 0
})
const currentScene = computed(() => (props.scenes || [])[currentIndex.value] || { kicker: '', title: '', bullets: [], narration: '' })
const progressPct = computed(() => Math.min(100, (time.value / total.value) * 100))
const totalLabel = computed(() => formatTimer(total.value))

function tick(ts) {
  if (!playing.value) return
  if (!lastTs) lastTs = ts
  const dt = Math.min(0.25, (ts - lastTs) / 1000)
  lastTs = ts
  const next = time.value + dt * speed.value
  if (next >= total.value) {
    time.value = total.value
    playing.value = false
    ended.value = true
    lastTs = 0
    emit('ended')
    return
  }
  time.value = next
  raf = requestAnimationFrame(tick)
}

function play() {
  if (!props.scenes.length) return
  if (ended.value) {
    time.value = 0
    ended.value = false
  }
  if (!started.value) {
    started.value = true
    emit('started')
  }
  playing.value = true
  lastTs = 0
  cancelAnimationFrame(raf)
  raf = requestAnimationFrame(tick)
}

function pause() {
  playing.value = false
  lastTs = 0
  cancelAnimationFrame(raf)
}

function toggle() {
  if (playing.value) pause()
  else play()
}

function replay() {
  time.value = 0
  ended.value = false
  play()
}

function cycleSpeed() {
  const idx = SPEEDS.indexOf(speed.value)
  speed.value = SPEEDS[(idx + 1) % SPEEDS.length]
}

function seekByEvent(e) {
  const el = e.currentTarget
  const rect = el.getBoundingClientRect()
  const x = Math.max(0, Math.min(rect.width, (e.clientX ?? e.touches?.[0]?.clientX ?? 0) - rect.left))
  const ratio = rect.width ? x / rect.width : 0
  time.value = Math.max(0, Math.min(total.value, ratio * total.value))
  ended.value = false
  if (!started.value) started.value = true
  if (playing.value) {
    lastTs = 0
    cancelAnimationFrame(raf)
    raf = requestAnimationFrame(tick)
  }
}

function seekToScene(i) {
  time.value = cumulative.value[i] || 0
  ended.value = false
  if (!started.value) started.value = true
  if (!playing.value) play()
}

function toggleFullscreen() {
  if (!document.fullscreenElement) {
    rootRef.value?.requestFullscreen?.().catch(() => {})
  } else {
    document.exitFullscreen?.().catch(() => {})
  }
}

function onFullscreenChange() {
  fullscreen.value = document.fullscreenElement === rootRef.value
}

watch(() => props.scenes, () => {
  pause()
  time.value = 0
  ended.value = false
  started.value = !props.poster
  if (props.autoPlay) nextTick(() => play())
}, { deep: false })

document.addEventListener('fullscreenchange', onFullscreenChange)
onBeforeUnmount(() => {
  cancelAnimationFrame(raf)
  document.removeEventListener('fullscreenchange', onFullscreenChange)
})

function setPageIdx(i) {
  if (!canEmbed.value || !props.pages.length) return
  const next = Math.max(0, Math.min(props.pages.length - 1, i))
  if (next !== pageIdx.value) {
    pageIdx.value = next
    emit('chapter', next)
  }
}
defineExpose({ seekPage: setPageIdx })

watch(() => props.start, (s) => {
  if (!canEmbed.value) return
  pageIdx.value = Math.max(0, Math.min(props.pages.length - 1, s || 0))
})

if (props.autoPlay) nextTick(() => play())
</script>

<template>
  <div ref="rootRef" class="player" :class="{ compact, 'is-playing': playing, 'is-started': started }" :style="{ '--accent': accentColor }">
    <div v-if="canEmbed" class="mode-tabs">
      <button :class="{ active: mode === 'video' }" @click="mode = 'video'"><Play :size="13" /> B 站视频</button>
      <button :class="{ active: mode === 'slides' }" @click="mode = 'slides'"><FileText :size="13" /> 图文精讲</button>
      <span class="mt-spacer" />
      <a class="mt-link" :href="embedPageUrl" target="_blank" rel="noopener noreferrer"><ExternalLink :size="12" /> 在 B 站打开本节</a>
    </div>
    <div class="stage">
      <!-- B 站官方嵌入播放器 -->
      <template v-if="mode === 'video'">
        <iframe
          :key="pageIdx" class="bili-frame" :src="embedSrc" title="B 站课程视频"
          scrolling="no" frameborder="0" referrerpolicy="origin-when-cross-origin"
          allowfullscreen="true"
        />
      </template>
      <!-- Poster -->
      <template v-else-if="!started && poster">
        <div class="stage-bg">
          <div class="bg-glow glow-a" />
          <div class="bg-glow glow-b" />
          <div class="bg-grid" />
        </div>
        <div class="poster">
          <div class="poster-top">
            <span class="poster-kicker"><i class="dot" /> {{ poster.kicker || '精讲课堂' }}</span>
            <span class="poster-tag">AI 互动微课</span>
          </div>
          <div class="poster-mid">
            <h2 class="poster-title">{{ poster.title || title }}</h2>
            <div class="poster-tags">
              <span v-for="t in poster.tags || []" :key="t" class="poster-tag-item">{{ t }}</span>
            </div>
          </div>
          <div class="poster-bottom">
            <button class="poster-play" :aria-label="startLabel" @click="play">
              <span class="play-ring" /><span class="play-ring delay" />
              <span class="play-core"><Play :size="28" fill="currentColor" /></span>
            </button>
            <div class="poster-meta">
              <b>{{ startLabel }}</b>
              <span>{{ poster.meta || `${scenes.length} 个章节 · 约 ${poster.minutes || Math.round(total / 60)} 分钟` }}</span>
            </div>
          </div>
        </div>
      </template>

      <!-- Slides -->
      <template v-else>
        <div class="stage-bg">
          <div class="bg-glow glow-a" />
          <div class="bg-glow glow-b" />
          <div class="bg-grid" />
        </div>
        <transition name="slide-fade" mode="out-in">
          <div :key="currentIndex" class="slide">
            <div class="slide-top">
              <span class="slide-kicker">{{ currentScene.kicker || `CHAPTER ${pad2(currentIndex + 1)}` }}</span>
              <span class="slide-index display">{{ pad2(currentIndex + 1) }} <i>/ {{ pad2(scenes.length) }}</i></span>
            </div>
            <h3 class="slide-title">{{ currentScene.title }}</h3>
            <div class="slide-body">
              <ul class="slide-bullets">
                <li v-for="(b, i) in currentScene.bullets || []" :key="i" :style="{ animationDelay: `${0.08 + i * 0.09}s` }">
                  <span class="bullet-mark" />
                  <span>{{ b }}</span>
                </li>
              </ul>
              <div v-if="currentScene.formula" class="slide-formula">
                <span class="formula-label">关键式</span>
                <code>{{ currentScene.formula }}</code>
              </div>
            </div>
            <div class="slide-foot">
              <div v-if="currentScene.tip" class="slide-tip"><Lightbulb :size="13" /> <span>{{ currentScene.tip }}</span></div>
              <div v-if="currentScene.narration" class="slide-subtitle">
                <span class="sub-label"><Captions :size="12" /> 字幕</span>
                <span class="sub-text">{{ currentScene.narration }}</span>
              </div>
            </div>
            <div class="slide-watermark display">{{ pad2(currentIndex + 1) }}</div>
          </div>
        </transition>

        <transition name="fade">
          <button v-if="!playing" class="overlay-play" :aria-label="ended ? '重新播放' : '播放'" @click="ended ? replay() : toggle()">
            <RotateCcw v-if="ended" :size="26" />
            <Play v-else :size="28" fill="currentColor" />
          </button>
        </transition>
        <div v-if="ended" class="ended-badge">本节精讲已播放完毕</div>
      </template>
    </div>

    <!-- Controls -->
    <div v-if="mode === 'slides' && (started || !poster)" class="controls">
      <div class="progress" @click="seekByEvent">
        <div class="progress-track">
          <div class="progress-fill" :style="{ width: progressPct + '%' }" />
          <span
            v-for="(sc, i) in scenes" :key="i" class="chapter-mark"
            :style="{ left: ((cumulative[i] || 0) / total * 100) + '%' }" :title="sc.title"
          />
          <span class="progress-thumb" :style="{ left: progressPct + '%' }" />
        </div>
      </div>
      <div class="control-row">
        <button class="ctrl-btn ctrl-main" :aria-label="playing ? '暂停' : '播放'" @click="toggle">
          <Pause v-if="playing" :size="17" fill="currentColor" />
          <Play v-else :size="17" fill="currentColor" />
        </button>
        <button v-if="ended || time > 0" class="ctrl-btn" aria-label="重新播放" title="重新播放" @click="replay"><RotateCcw :size="15" /></button>
        <span class="ctrl-time latin">{{ formatTimer(time) }} <i>/ {{ totalLabel }}</i></span>
        <div class="ctrl-spacer" />
        <span v-if="!compact" class="ctrl-chapter ellipsis">{{ pad2(currentIndex + 1) }} · {{ currentScene.title }}</span>
        <button class="ctrl-btn ctrl-speed latin" title="播放速度" @click="cycleSpeed">{{ speed }}×</button>
        <button class="ctrl-btn" :aria-label="fullscreen ? '退出全屏' : '全屏'" :title="fullscreen ? '退出全屏' : '全屏'" @click="toggleFullscreen">
          <Minimize2 v-if="fullscreen" :size="15" />
          <Maximize2 v-else :size="15" />
        </button>
      </div>
    </div>

    <!-- 视频模式：分P导航条 -->
    <div v-if="mode === 'video' && pages.length" class="video-bar">
      <button class="ctrl-btn" :disabled="pageIdx <= 0" aria-label="上一节" title="上一节" @click="setPageIdx(pageIdx - 1)"><ChevronLeft :size="15" /></button>
      <div class="vb-main">
        <b class="vb-title ellipsis">{{ pages[pageIdx]?.part || '' }}</b>
        <span class="vb-sub latin">第 {{ pageIdx + 1 }} / {{ pages.length }} 节 · B 站官方播放器</span>
      </div>
      <span v-if="pages[pageIdx]?.duration" class="vb-time latin">{{ formatTimer(pages[pageIdx].duration) }}</span>
      <button class="ctrl-btn" :disabled="pageIdx >= pages.length - 1" aria-label="下一节" title="下一节" @click="setPageIdx(pageIdx + 1)"><ChevronRight :size="15" /></button>
    </div>

    <!-- Chapter strip -->
    <div v-if="mode === 'slides' && !compact && scenes.length" class="chapter-strip">
      <button
        v-for="(sc, i) in scenes" :key="i" class="chapter-pill" :class="{ active: started && i === currentIndex }"
        @click="seekToScene(i)"
      >
        <span class="cp-num latin">{{ pad2(i + 1) }}</span>
        <span class="cp-text">
          <span class="cp-title ellipsis">{{ sc.title }}</span>
          <span class="cp-time latin">{{ formatTimer(cumulative[i]) }}</span>
        </span>
      </button>
    </div>
  </div>
</template>

<style scoped>
.player {
  --accent: #c9502c;
  border-radius: 22px;
  overflow: hidden;
  background: #14221e;
  color: #f4eedf;
  border: 1px solid rgba(255, 255, 255, 0.06);
  box-shadow: 0 28px 60px -32px rgba(14, 26, 22, 0.65);
}
.stage { position: relative; aspect-ratio: 16 / 9; min-height: 280px; overflow: hidden; background: #14221e; }
.compact .stage { aspect-ratio: auto; min-height: 392px; }
.stage-bg { position: absolute; inset: 0; background: linear-gradient(145deg, #1b2f29 0%, #101c18 100%); }
.bg-glow { position: absolute; border-radius: 50%; filter: blur(8px); }
.glow-a { width: 56%; aspect-ratio: 1; right: -14%; top: -28%; background: radial-gradient(circle, color-mix(in srgb, var(--accent) 46%, transparent), transparent 68%); }
.glow-b { width: 46%; aspect-ratio: 1; left: -12%; bottom: -34%; background: radial-gradient(circle, rgba(70, 132, 112, 0.35), transparent 68%); }
.bg-grid {
  position: absolute; inset: 0;
  background-image: linear-gradient(rgba(244, 238, 223, 0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(244, 238, 223, 0.05) 1px, transparent 1px);
  background-size: 44px 44px;
  mask-image: radial-gradient(ellipse at 50% 45%, black 10%, transparent 82%);
}

/* Poster */
.poster { position: relative; z-index: 2; height: 100%; padding: 30px 34px 28px; display: flex; flex-direction: column; justify-content: space-between; }
.poster-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.poster-kicker { display: inline-flex; align-items: center; gap: 8px; font-family: var(--font-latin); font-size: 11px; font-weight: 700; letter-spacing: 0.16em; text-transform: uppercase; color: color-mix(in srgb, var(--accent) 55%, #f7e8d5); }
.poster-kicker .dot { background: var(--accent); box-shadow: 0 0 0 4px color-mix(in srgb, var(--accent) 25%, transparent); }
.poster-tag { font-size: 11px; padding: 4px 10px; border-radius: 99px; border: 1px solid rgba(244, 238, 223, 0.18); color: rgba(244, 238, 223, 0.7); letter-spacing: 0.04em; }
.poster-mid { max-width: 76%; }
.poster-title { font-family: var(--font-serif); font-size: clamp(24px, 3.2vw, 38px); font-weight: 800; line-height: 1.32; letter-spacing: -0.015em; color: #fbf5e8; }
.poster-tags { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 14px; }
.poster-tag-item { font-size: 11.5px; padding: 3px 10px; border-radius: 7px; background: rgba(244, 238, 223, 0.08); border: 1px solid rgba(244, 238, 223, 0.1); color: rgba(244, 238, 223, 0.78); }
.poster-bottom { display: flex; align-items: center; gap: 18px; }
.poster-play { position: relative; width: 74px; height: 74px; flex: none; display: grid; place-items: center; }
.play-core { position: relative; z-index: 2; width: 62px; height: 62px; border-radius: 50%; background: var(--accent); color: #fff8ef; display: grid; place-items: center; box-shadow: 0 14px 30px -10px color-mix(in srgb, var(--accent) 75%, transparent); transition: transform 0.25s var(--ease); }
.poster-play:hover .play-core { transform: scale(1.07); }
.play-ring { position: absolute; inset: 6px; border-radius: 50%; border: 1.5px solid color-mix(in srgb, var(--accent) 65%, transparent); animation: ring-pulse 2.2s ease-out infinite; }
.play-ring.delay { animation-delay: 1.1s; }
@keyframes ring-pulse { 0% { transform: scale(0.92); opacity: 0.85; } 100% { transform: scale(1.45); opacity: 0; } }
.poster-meta { display: flex; flex-direction: column; gap: 2px; }
.poster-meta b { font-size: 15px; font-weight: 700; color: #fbf5e8; }
.poster-meta span { font-size: 12px; color: rgba(244, 238, 223, 0.55); }

/* Slide */
.slide { position: relative; z-index: 2; height: 100%; padding: 26px 34px 22px; display: flex; flex-direction: column; }
.compact .slide { padding: 22px 26px 18px; }
.slide-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.slide-kicker { font-family: var(--font-latin); font-size: 10.5px; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase; color: color-mix(in srgb, var(--accent) 55%, #f7e8d5); }
.slide-index { font-family: var(--font-display); font-size: 16px; font-weight: 600; color: rgba(244, 238, 223, 0.7); }
.slide-index i { font-style: normal; font-size: 11.5px; opacity: 0.5; }
.slide-title { margin-top: 8px; font-family: var(--font-serif); font-size: clamp(20px, 2.5vw, 29px); font-weight: 800; line-height: 1.32; color: #fbf5e8; letter-spacing: -0.01em; max-width: 86%; }
.compact .slide-title { font-size: clamp(19px, 2vw, 24px); }
.slide-body { flex: 1; display: flex; flex-direction: column; justify-content: center; gap: 12px; margin-top: 10px; min-height: 0; }
.slide-bullets { display: flex; flex-direction: column; gap: 9px; max-width: 88%; }
.slide-bullets li { display: flex; align-items: flex-start; gap: 10px; font-size: 14.5px; line-height: 1.65; color: rgba(248, 242, 229, 0.9); opacity: 0; animation: bullet-in 0.5s var(--ease) forwards; }
.compact .slide-bullets li { font-size: 13.5px; line-height: 1.6; gap: 8px; }
@keyframes bullet-in { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
.bullet-mark { width: 6px; height: 6px; margin-top: 9px; flex: none; background: var(--accent); border-radius: 1.5px; transform: rotate(45deg); }
.slide-formula { display: flex; align-items: center; gap: 10px; align-self: flex-start; max-width: 92%; padding: 8px 14px; border-radius: 12px; background: rgba(244, 238, 223, 0.07); border: 1px solid rgba(244, 238, 223, 0.12); }
.formula-label { font-size: 10px; font-weight: 700; letter-spacing: 0.1em; color: var(--accent); flex: none; }
.slide-formula code { font-family: var(--font-mono); font-size: 13px; color: #f6eedf; overflow-wrap: anywhere; }
.compact .slide-formula code { font-size: 12px; }
.slide-foot { margin-top: 8px; display: flex; flex-direction: column; gap: 8px; }
.slide-tip { display: inline-flex; align-items: flex-start; gap: 6px; font-size: 12px; line-height: 1.55; color: #f0c58f; max-width: 86%; }
.slide-tip svg { flex: none; margin-top: 2px; color: var(--accent); }
.slide-subtitle { display: flex; align-items: flex-start; gap: 8px; padding: 8px 12px; border-radius: 11px; background: rgba(8, 16, 13, 0.5); border: 1px solid rgba(244, 238, 223, 0.07); font-size: 12px; line-height: 1.6; color: rgba(244, 238, 223, 0.72); max-width: 94%; }
.sub-label { display: inline-flex; align-items: center; gap: 3px; flex: none; color: color-mix(in srgb, var(--accent) 60%, #f7e8d5); font-size: 10.5px; font-weight: 700; padding-top: 1px; }
.sub-text { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.slide-watermark { position: absolute; right: 22px; bottom: -20px; font-family: var(--font-display); font-size: 150px; font-weight: 700; font-style: italic; line-height: 1; color: rgba(244, 238, 223, 0.045); pointer-events: none; user-select: none; }
.compact .slide-watermark { font-size: 120px; }
.slide-fade-enter-active, .slide-fade-leave-active { transition: opacity 0.28s ease, transform 0.32s var(--ease); }
.slide-fade-enter-from { opacity: 0; transform: translateY(10px); }
.slide-fade-leave-to { opacity: 0; transform: translateY(-8px); }

.overlay-play { position: absolute; z-index: 4; left: 50%; top: 50%; transform: translate(-50%, -50%); width: 66px; height: 66px; border-radius: 50%; background: rgba(20, 34, 30, 0.72); border: 1.5px solid rgba(244, 238, 223, 0.35); color: #fbf5e8; display: grid; place-items: center; backdrop-filter: blur(6px); transition: all 0.25s var(--ease); }
.overlay-play:hover { background: var(--accent); border-color: transparent; transform: translate(-50%, -50%) scale(1.07); }
.ended-badge { position: absolute; z-index: 4; left: 50%; bottom: 14px; transform: translateX(-50%); font-size: 11px; padding: 4px 12px; border-radius: 99px; background: rgba(20, 34, 30, 0.82); border: 1px solid rgba(244, 238, 223, 0.15); color: rgba(244, 238, 223, 0.8); }

/* Controls */
.controls { padding: 12px 18px 12px; background: #0f1b17; border-top: 1px solid rgba(255, 255, 255, 0.05); }
.progress { padding: 6px 0 8px; cursor: pointer; }
.progress-track { position: relative; height: 5px; border-radius: 99px; background: rgba(244, 238, 223, 0.15); }
.progress-fill { height: 100%; border-radius: 99px; background: var(--accent); position: relative; z-index: 1; }
.chapter-mark { position: absolute; top: 50%; width: 2px; height: 9px; background: rgba(244, 238, 223, 0.4); transform: translate(-1px, -50%); border-radius: 2px; z-index: 2; }
.progress-thumb { position: absolute; top: 50%; width: 12px; height: 12px; border-radius: 50%; background: #fff8ec; transform: translate(-50%, -50%); box-shadow: 0 2px 8px rgba(0, 0, 0, 0.4); z-index: 3; transition: left 0.08s linear; }
.control-row { display: flex; align-items: center; gap: 8px; }
.ctrl-btn { width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center; color: rgba(244, 238, 223, 0.8); transition: background 0.2s, color 0.2s; flex: none; }
.ctrl-btn:hover { background: rgba(244, 238, 223, 0.1); color: #fff; }
.ctrl-main { background: var(--accent); color: #fff8ef; }
.ctrl-main:hover { background: var(--accent); filter: brightness(1.08); color: #fff; }
.ctrl-time { font-size: 12px; color: rgba(244, 238, 223, 0.82); margin-left: 4px; white-space: nowrap; }
.ctrl-time i { font-style: normal; opacity: 0.45; }
.ctrl-spacer { flex: 1; }
.ctrl-chapter { max-width: 38%; font-size: 11.5px; color: rgba(244, 238, 223, 0.5); }
.ctrl-speed { width: auto; padding: 0 9px; font-size: 11.5px; font-weight: 700; border: 1px solid rgba(244, 238, 223, 0.16); border-radius: 8px; height: 28px; }

.chapter-strip { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1px; background: rgba(255, 255, 255, 0.06); }
.chapter-pill { display: flex; align-items: center; gap: 9px; padding: 11px 14px; background: #13211d; text-align: left; transition: background 0.2s; min-width: 0; }
.chapter-pill:hover { background: #1b2e28; }
.chapter-pill.active { background: #1e332c; box-shadow: inset 0 -2px 0 var(--accent); }
.cp-num { font-family: var(--font-display); font-size: 15px; font-weight: 600; color: rgba(244, 238, 223, 0.4); flex: none; }
.chapter-pill.active .cp-num { color: var(--accent); }
.cp-text { display: flex; flex-direction: column; min-width: 0; gap: 1px; }
.cp-title { font-size: 11.5px; font-weight: 600; color: rgba(244, 238, 223, 0.82); }
.cp-time { font-size: 10px; color: rgba(244, 238, 223, 0.4); }

/* B 站嵌入模式 */
.mode-tabs { display: flex; align-items: center; gap: 7px; padding: 12px 16px 10px; background: #14221e; }
.mode-tabs button { display: inline-flex; align-items: center; gap: 5px; height: 30px; padding: 0 12px; border-radius: 9px; font-size: 12px; font-weight: 600; color: rgba(244, 238, 223, 0.62); background: rgba(244, 238, 223, 0.07); transition: background 0.2s, color 0.2s; }
.mode-tabs button:hover { color: #fff8ec; background: rgba(244, 238, 223, 0.14); }
.mode-tabs button.active { background: var(--accent); color: #fff8ef; }
.mt-spacer { flex: 1; }
.mt-link { display: inline-flex; align-items: center; gap: 4px; font-size: 11px; font-weight: 600; color: rgba(244, 238, 223, 0.55); white-space: nowrap; }
.mt-link:hover { color: #fff8ec; }
.bili-frame { position: absolute; inset: 0; width: 100%; height: 100%; border: 0; background: #000; }
.video-bar { display: flex; align-items: center; gap: 10px; padding: 10px 14px; background: #0f1b17; border-top: 1px solid rgba(255, 255, 255, 0.05); }
.vb-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.vb-title { font-size: 12.5px; font-weight: 600; color: rgba(244, 238, 223, 0.9); }
.vb-sub { font-size: 10.5px; color: rgba(244, 238, 223, 0.45); }
.vb-time { font-size: 11px; color: rgba(244, 238, 223, 0.6); flex: none; }
.ctrl-btn:disabled { opacity: 0.3; cursor: default; }
.ctrl-btn:disabled:hover { background: transparent; color: rgba(244, 238, 223, 0.8); }

.player:fullscreen { border-radius: 0; display: flex; flex-direction: column; justify-content: center; background: #0c1613; }
.player:fullscreen .stage { aspect-ratio: auto; flex: 1; min-height: 0; }
.player:fullscreen .slide { padding: 5vh 8vw; }
.player:fullscreen .slide-title { font-size: 42px; max-width: 80%; }
.player:fullscreen .slide-bullets li { font-size: 22px; }
.player:fullscreen .slide-watermark { font-size: 280px; }
@media (max-width: 720px) {
  .stage { aspect-ratio: auto; min-height: 360px; }
  .poster { padding: 20px 20px 18px; }
  .poster-mid { max-width: 100%; }
  .slide { padding: 18px 20px 16px; }
  .slide-title { max-width: 100%; font-size: 20px; }
  .slide-bullets { max-width: 100%; }
  .slide-bullets li { font-size: 13px; }
  .slide-watermark { font-size: 100px; }
  .chapter-strip { grid-template-columns: repeat(2, 1fr); }
  .ctrl-chapter { display: none; }
}
</style>
