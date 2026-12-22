<script setup>
import { ref, reactive, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { Languages, BookMarked, Check, Loader2, X, Volume2, Sparkles } from 'lucide-vue-next'
import api from '@/api'

const props = defineProps({
  passage: { type: Object, required: true },
  paperId: { type: String, default: '' },
  defaultShowAll: { type: Boolean, default: false },
})
const emit = defineEmits(['word-added'])

const showAll = ref(props.defaultShowAll)
const openParas = ref(new Set())
const activeKey = ref('')
const popover = ref(null)
let reqSeq = 0

const vocabMap = computed(() => {
  const map = {}
  Object.entries(props.passage?.vocab || {}).forEach(([k, v]) => { map[k.toLowerCase()] = { ...v, key: k } })
  return map
})

const paragraphs = computed(() => (props.passage?.paragraphs || []).map((para, pi) => {
  const tokens = []
  const regex = /([A-Za-z][A-Za-z'’\-]*)/g
  let last = 0
  let m
  let wi = 0
  while ((m = regex.exec(para.en)) !== null) {
    if (m.index > last) tokens.push({ type: 'text', text: para.en.slice(last, m.index), id: `t-${pi}-${tokens.length}` })
    const clean = m[1].replace(/^['’\-]+|['’\-]+$/g, '')
    tokens.push({
      type: 'word', text: m[1], clean, id: `w-${pi}-${wi}`, key: `w-${pi}-${wi}`,
      hasDef: Boolean(vocabMap.value[clean.toLowerCase()]),
    })
    wi++
    last = m.index + m[0].length
  }
  if (last < para.en.length) tokens.push({ type: 'text', text: para.en.slice(last), id: `t-${pi}-${tokens.length}` })
  return { ...para, index: pi, tokens }
}))

function toggleAll() {
  showAll.value = !showAll.value
}
function togglePara(i) {
  const next = new Set(openParas.value)
  if (next.has(i)) next.delete(i)
  else next.add(i)
  openParas.value = next
}
function isParaOpen(i) {
  return showAll.value || openParas.value.has(i)
}

async function onWordClick(token, event) {
  event.stopPropagation()
  activeKey.value = token.key
  const rect = event.currentTarget.getBoundingClientRect()
  const width = Math.min(372, window.innerWidth - 24)
  const left = Math.max(12, Math.min(window.innerWidth - width - 12, rect.left + rect.width / 2 - width / 2))
  const spaceBelow = window.innerHeight - rect.bottom
  const above = spaceBelow < 250
  popover.value = {
    key: token.key, word: token.clean, displayWord: token.text, loading: true, data: null, error: '',
    left, width, top: above ? rect.top - 10 : rect.bottom + 10, above,
  }
  const seq = ++reqSeq
  try {
    const data = await api.post('/ai/word', {
      word: token.clean, paperId: props.paperId, passageId: props.passage.id, record: false,
    })
    if (seq !== reqSeq) return
    popover.value.data = data
    popover.value.loading = false
  } catch (e) {
    if (seq !== reqSeq) return
    popover.value.loading = false
    popover.value.error = e.message || '查词失败，请稍后重试'
  }
}

async function collectWord() {
  const p = popover.value
  if (!p || p.collecting) return
  p.collecting = true
  try {
    const data = await api.post('/ai/word', {
      word: p.word, paperId: props.paperId, passageId: props.passage.id, record: true,
    })
    p.data = data
    p.collecting = false
    emit('word-added', data)
  } catch (e) {
    p.collecting = false
    p.error = e.message || '收藏失败，请稍后重试'
  }
}

function closePopover() {
  popover.value = null
  activeKey.value = ''
}

function onDocClick() {
  if (popover.value) closePopover()
}
function onKey(e) {
  if (e.key === 'Escape') closePopover()
}
function onScroll() {
  if (popover.value) closePopover()
}

watch(() => props.passage?.id, () => {
  showAll.value = props.defaultShowAll
  openParas.value = new Set()
  closePopover()
})

onMounted(() => {
  document.addEventListener('click', onDocClick)
  document.addEventListener('keydown', onKey)
  window.addEventListener('scroll', onScroll, true)
})
onBeforeUnmount(() => {
  document.removeEventListener('click', onDocClick)
  document.removeEventListener('keydown', onKey)
  window.removeEventListener('scroll', onScroll, true)
})
</script>

<template>
  <div class="reading">
    <div class="reading-head">
      <div class="rh-left">
        <span class="rh-badge">AI 精读</span>
        <div>
          <div class="rh-title">{{ passage.title }} <span class="rh-topic">{{ passage.topic }}</span></div>
          <div class="rh-sub">{{ passage.source || '英语二阅读真题' }} · {{ paragraphs.length }} 段 · 点击任意单词可查常用意思与文中意思</div>
        </div>
      </div>
      <button class="btn btn-soft btn-sm" @click="toggleAll">
        <Languages :size="15" /> {{ showAll ? '收起全文翻译' : '显示全文翻译' }}
      </button>
    </div>

    <div class="para-list">
      <div v-for="(para, i) in paragraphs" :key="i" class="para-block">
        <div class="para-tools">
          <span class="para-no latin">¶ {{ String(i + 1).padStart(2, '0') }}</span>
          <button class="para-trans-btn" :class="{ active: isParaOpen(i) }" @click="togglePara(i)">
            <Languages :size="13" /> {{ isParaOpen(i) ? '收起本段翻译' : '显示本段翻译' }}
          </button>
        </div>
        <p class="para-en">
          <template v-for="tk in para.tokens" :key="tk.id">
            <button
              v-if="tk.type === 'word'" class="word" :class="{ 'has-def': tk.hasDef, active: activeKey === tk.key }"
              type="button" @click="onWordClick(tk, $event)"
            >{{ tk.text }}</button>
            <span v-else>{{ tk.text }}</span>
          </template>
        </p>
        <transition name="fade">
          <div v-if="isParaOpen(i)" class="para-zh">
            <span class="zh-label"><Sparkles :size="12" /> 参考译文</span>
            <p>{{ para.zh }}</p>
          </div>
        </transition>
      </div>
    </div>

    <div class="reading-foot">
      <span><BookMarked :size="14" /> 点击任意英文单词查看常用意思与文中意思；重点释义用虚线下划线标注，点「收藏到生词本」后才收录</span>
    </div>

    <!-- Word popover -->
    <teleport to="body">
      <transition name="pop">
        <div
          v-if="popover" class="word-pop" :class="{ above: popover.above }"
          :style="{ left: popover.left + 'px', top: popover.top + 'px', width: popover.width + 'px' }"
          @click.stop
        >
          <div class="wp-head">
            <div class="wp-word-wrap">
              <span class="wp-word">{{ popover.data?.displayWord || popover.displayWord }}</span>
              <span v-if="popover.data?.phonetic" class="wp-phonetic">{{ popover.data.phonetic }}</span>
            </div>
            <button class="wp-close" aria-label="关闭" @click="closePopover"><X :size="14" /></button>
          </div>

          <div v-if="popover.loading" class="wp-loading"><Loader2 :size="16" class="spin" /> 正在查询释义…</div>
          <div v-else-if="popover.error" class="wp-error">{{ popover.error }}</div>
          <template v-else-if="popover.data">
            <div v-if="popover.data.commonMeanings?.length" class="wp-section">
              <div class="wp-sec-title">常用意思</div>
              <div class="wp-senses">
                <span
                  v-for="(s, i) in popover.data.commonMeanings.slice(0, 6)" :key="i"
                  class="wp-sense" :class="{ key: i < 2 }"
                >
                  <em v-if="s.pos">{{ s.pos }}</em>{{ s.text }}
                </span>
              </div>
            </div>
            <div v-else-if="popover.data.meaning" class="wp-meaning-row">
              <span v-if="popover.data.pos" class="wp-pos">{{ popover.data.pos }}</span>
              <span class="wp-meaning">{{ popover.data.meaning }}</span>
            </div>
            <div v-if="popover.data.contextMeaning" class="wp-context">
              <span class="wp-ctx-label">文中意思</span>
              <p>{{ popover.data.contextMeaning }}</p>
            </div>
            <div v-if="popover.data.example" class="wp-example">“{{ popover.data.example }}”</div>
            <div class="wp-foot">
              <span v-if="popover.data.inVocab" class="wp-status added"><Check :size="12" /> 已在生词本中</span>
              <button v-else class="wp-collect" :disabled="popover.collecting" @click="collectWord">
                <Loader2 v-if="popover.collecting" :size="12" class="spin" />
                <BookMarked v-else :size="12" /> {{ popover.collecting ? '收藏中…' : '收藏到生词本' }}
              </button>
              <router-link to="/notes?tab=vocab" class="wp-link" @click="closePopover">去生词本 →</router-link>
            </div>
          </template>
        </div>
      </transition>
    </teleport>
  </div>
</template>

<style scoped>
.reading { border: 1px solid var(--line); border-radius: 20px; background: var(--surface); overflow: hidden; box-shadow: var(--shadow-xs); }
.reading-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 15px 18px; border-bottom: 1px solid var(--line); background: linear-gradient(180deg, var(--surface-2), var(--surface)); flex-wrap: wrap; }
.rh-left { display: flex; align-items: center; gap: 11px; min-width: 0; }
.rh-badge { font-family: var(--font-latin); font-size: 10px; font-weight: 800; letter-spacing: 0.08em; color: #fff8ef; background: var(--blue); padding: 5px 8px; border-radius: 7px; flex: none; }
.rh-title { font-family: var(--font-serif); font-size: 15px; font-weight: 700; color: var(--ink); }
.rh-topic { font-family: var(--font-sans); font-size: 11.5px; font-weight: 500; color: var(--ink-3); margin-left: 6px; }
.rh-sub { margin-top: 2px; font-size: 11.5px; color: var(--ink-3); }

.para-list { padding: 6px 20px 4px; }
.para-block { padding: 15px 0; }
.para-block + .para-block { border-top: 1px dashed var(--line); }
.para-tools { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 7px; }
.para-no { font-family: var(--font-display); font-size: 13px; font-weight: 600; font-style: italic; color: var(--muted); letter-spacing: 0.02em; }
.para-trans-btn { display: inline-flex; align-items: center; gap: 4px; height: 26px; padding: 0 9px; border-radius: 8px; border: 1px solid var(--line); background: var(--surface-2); font-size: 11px; font-weight: 600; color: var(--ink-3); transition: all 0.2s; }
.para-trans-btn:hover { border-color: var(--blue); color: var(--blue); }
.para-trans-btn.active { background: var(--blue-soft); border-color: transparent; color: var(--blue); }
.para-en { font-family: Georgia, "Times New Roman", "Noto Serif SC", serif; font-size: 15.5px; line-height: 1.95; color: #23312e; letter-spacing: 0.005em; word-break: break-word; }
.word { display: inline; padding: 0 1px; margin: 0; font: inherit; color: inherit; border-radius: 3px; cursor: pointer; background: transparent; transition: background 0.15s, color 0.15s; line-height: inherit; }
.word:hover { background: rgba(201, 80, 44, 0.13); color: var(--primary-dark); }
.word.has-def { text-decoration: underline; text-decoration-style: dotted; text-decoration-color: var(--primary); text-underline-offset: 4px; text-decoration-thickness: 1.5px; }
.word.active { background: var(--primary); color: #fff8ef; text-decoration: none; }
.para-zh { margin-top: 10px; padding: 11px 14px; border-radius: 12px; background: #f3f6fa; border: 1px solid #dfe6ef; }
.zh-label { display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; font-weight: 700; letter-spacing: 0.06em; color: var(--blue); margin-bottom: 4px; }
.para-zh p { font-size: 13px; line-height: 1.85; color: #3b4a58; }
.reading-foot { display: flex; align-items: center; gap: 7px; padding: 11px 20px; border-top: 1px solid var(--line); background: var(--surface-2); font-size: 11.5px; color: var(--ink-3); }
.reading-foot svg { color: var(--primary); flex: none; }

.word-pop { position: fixed; z-index: 9000; background: #1b2b27; color: #f4eedf; border-radius: 16px; padding: 14px 15px 12px; box-shadow: 0 24px 50px -18px rgba(8, 16, 13, 0.75); border: 1px solid rgba(255, 255, 255, 0.09); }
.word-pop.above { transform: translateY(-100%); }
.wp-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
.wp-word-wrap { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; min-width: 0; }
.wp-word { font-family: var(--font-serif); font-size: 21px; font-weight: 700; color: #fbf5e8; line-height: 1.2; word-break: break-word; }
.wp-phonetic { font-family: var(--font-latin); font-size: 12px; color: rgba(244, 238, 223, 0.58); }
.wp-close { width: 24px; height: 24px; border-radius: 8px; display: grid; place-items: center; color: rgba(244, 238, 223, 0.55); flex: none; }
.wp-close:hover { background: rgba(255, 255, 255, 0.1); color: #fff; }
.wp-loading { display: flex; align-items: center; gap: 7px; padding: 12px 0 4px; font-size: 12.5px; color: rgba(244, 238, 223, 0.7); }
.wp-error { padding: 10px 0 2px; font-size: 12.5px; color: #ffb4a4; }
.wp-meaning-row { display: flex; align-items: flex-start; gap: 7px; margin-top: 9px; }
.wp-pos { flex: none; font-family: var(--font-latin); font-size: 10.5px; font-weight: 700; color: #1b2b27; background: #e9b07c; padding: 2px 6px; border-radius: 5px; margin-top: 2px; }
.wp-meaning { font-size: 13.5px; line-height: 1.65; color: #fbf5e8; font-weight: 500; }
.wp-example { margin-top: 8px; padding: 8px 10px; border-radius: 9px; background: rgba(244, 238, 223, 0.07); font-size: 12px; line-height: 1.65; color: rgba(244, 238, 223, 0.72); font-style: italic; }
.wp-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-top: 11px; padding-top: 9px; border-top: 1px solid rgba(244, 238, 223, 0.1); font-size: 11px; }
.wp-status { display: inline-flex; align-items: center; gap: 4px; color: rgba(244, 238, 223, 0.55); }
.wp-status.added { color: #93d6b7; font-weight: 600; }
.wp-status.in { color: #e9c07a; }
.wp-link { color: #e9b07c; font-weight: 600; }
.wp-link:hover { text-decoration: underline; }
.pop-enter-active, .pop-leave-active { transition: opacity 0.16s ease, transform 0.18s var(--ease); }
.pop-enter-from, .pop-leave-to { opacity: 0; }
@media (max-width: 640px) {
  .para-list { padding: 4px 14px 2px; }
  .para-en { font-size: 15px; }
  .reading-head { padding: 13px 14px; }
  .reading-foot { padding: 10px 14px; }
}

.wp-collect { display: inline-flex; align-items: center; gap: 4px; padding: 5px 10px; border-radius: 9px; background: var(--blue); color: #fff8ef; font-size: 11px; font-weight: 700; transition: all 0.2s; }
.wp-collect:hover:not(:disabled) { filter: brightness(1.08); transform: translateY(-1px); }
.wp-collect:disabled { opacity: 0.65; cursor: wait; }

.wp-section { margin-top: 10px; }
.wp-sec-title { font-size: 10px; font-weight: 700; letter-spacing: 0.08em; color: rgba(244, 238, 223, 0.55); margin-bottom: 6px; }
.wp-senses { display: flex; flex-direction: column; gap: 5px; }
.wp-sense { display: inline-block; width: fit-content; font-size: 13px; line-height: 1.65; color: #fbf5e8; font-weight: 500; }
.wp-sense em { font-style: normal; font-family: var(--font-latin); font-size: 10.5px; font-weight: 700; color: #e9b07c; margin-right: 5px; }
.wp-sense.key { font-weight: 700; border-bottom: 1.5px dashed rgba(233, 176, 124, 0.85); padding-bottom: 1px; }
.wp-context { margin-top: 10px; padding: 8px 11px; border: 1.5px solid rgba(233, 176, 124, 0.72); border-radius: 10px; background: rgba(233, 176, 124, 0.08); }
.wp-ctx-label { display: block; font-size: 10px; font-weight: 700; letter-spacing: 0.08em; color: #e9b07c; margin-bottom: 3px; }
.wp-context p { font-size: 13px; line-height: 1.65; color: #fbf5e8; font-weight: 600; }
</style>
