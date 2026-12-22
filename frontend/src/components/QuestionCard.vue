<script setup>
import { computed } from 'vue'
import { CheckCircle2, XCircle, PenLine, Sigma, CircleDot } from 'lucide-vue-next'
import { typeLabel } from '@/utils/subjects'
import { wordCount } from '@/utils/format'
import MathText from '@/components/MathText.vue'

const props = defineProps({
  question: { type: Object, required: true },
  modelValue: { type: [String, Array], default: '' },
  readonly: { type: Boolean, default: false },
  result: { type: Object, default: null },
  hideMeta: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue'])

const q = computed(() => props.question)
const isMulti = computed(() => q.value.type === 'multi')
const letters = computed(() => {
  if (Array.isArray(props.modelValue)) return new Set(props.modelValue.map((x) => String(x).toUpperCase()))
  return new Set(String(props.modelValue || '').toUpperCase().replace(/[^A-Z]/g, '').split(''))
})
const correctSet = computed(() => new Set(String(props.result?.correctAnswer || '').toUpperCase().replace(/[^A-Z]/g, '').split('')))

function optionClass(opt) {
  const selected = letters.value.has(opt.key)
  if (!props.readonly || !props.result) return { selected }
  const isCorrect = isMulti.value ? correctSet.value.has(opt.key) : opt.key === props.result.correctAnswer
  return {
    selected,
    correct: isCorrect,
    wrong: selected && !isCorrect,
    dim: !selected && !isCorrect,
  }
}

function choose(opt) {
  if (props.readonly) return
  if (isMulti.value) {
    const next = new Set(letters.value)
    if (next.has(opt.key)) next.delete(opt.key)
    else next.add(opt.key)
    emit('update:modelValue', [...next].sort().join(''))
  } else {
    emit('update:modelValue', opt.key)
  }
}

function onFill(e) {
  emit('update:modelValue', e.target.value)
}

const countText = computed(() => {
  const s = String(props.modelValue || '')
  if (q.value.subject === 'english' && (q.value.module === '写作' || q.value.subSubject === 'writing')) {
    return `${wordCount(s)} 词`
  }
  return `${s.length} 字`
})
</script>

<template>
  <div class="qcard" :class="{ compact: hideMeta }">
    <div v-if="!hideMeta" class="q-head">
      <span class="q-no display">{{ q.number }}</span>
      <div class="q-head-main">
        <div class="row gap-8 wrap">
          <span class="badge badge-neutral">{{ typeLabel(q.type) }}</span>
          <span class="q-score latin">{{ q.score }} 分</span>
          <span v-if="q.difficulty" class="tag">{{ q.difficulty }}</span>
          <span v-for="kp in (q.knowledgePoints || []).slice(0, 3)" :key="kp" class="tag">{{ kp }}</span>
        </div>
      </div>
    </div>
    <div v-else class="q-mini-meta">
      <span class="badge badge-neutral">{{ typeLabel(q.type) }}</span>
      <span class="q-score latin">{{ q.score }} 分</span>
    </div>

    <MathText class="q-stem" :text="q.stem" />

    <!-- Single / Multi -->
    <div v-if="q.type === 'single' || q.type === 'multi'" class="q-options">
      <button
        v-for="opt in q.options || []" :key="opt.key" class="q-opt" :class="optionClass(opt)"
        :disabled="readonly" type="button" @click="choose(opt)"
      >
        <span class="q-opt-key latin">{{ opt.key }}</span>
        <MathText class="q-opt-text" :text="opt.text" />
        <CheckCircle2 v-if="readonly && result && (isMulti ? correctSet.has(opt.key) : opt.key === result.correctAnswer)" :size="18" class="q-opt-ico ok" />
        <XCircle v-else-if="readonly && result && letters.has(opt.key)" :size="18" class="q-opt-ico bad" />
      </button>
      <div v-if="isMulti && !readonly" class="q-hint"><CircleDot :size="13" /> 多项选择题：漏选、多选、错选均不得分</div>
    </div>

    <!-- Fill -->
    <div v-else-if="q.type === 'fill'" class="q-fill">
      <label class="q-fill-label"><Sigma :size="14" /> 填写答案</label>
      <input
        class="input q-fill-input" :value="modelValue" :disabled="readonly" placeholder="例如：x^2+1、-1、3/20"
        autocomplete="off" @input="onFill"
      />
      <div v-if="!readonly" class="q-hint">数学表达式请使用常见写法，如 x^2+1、-1、3/20；系统会自动忽略空格与全半角差异。</div>
    </div>

    <!-- Essay -->
    <div v-else class="q-essay">
      <div class="q-essay-head">
        <label class="q-fill-label"><PenLine :size="14" /> 作答区</label>
        <span class="q-count latin">{{ countText }}</span>
      </div>
      <textarea
        class="textarea q-essay-input" :value="modelValue" :disabled="readonly"
        :placeholder="q.subject === 'english' ? '在此写下你的作文 / 翻译答案…' : '写出关键步骤、公式或要点。AI 会按要点覆盖情况估分，并指出遗漏的知识点。'"
        @input="onFill"
      />
      <div v-if="!readonly" class="q-hint">主观题按要点覆盖估分，建议分点、分步骤书写，覆盖关键公式、结论与理由。</div>
    </div>
  </div>
</template>

<style scoped>
.qcard { min-width: 0; }
.q-head { display: flex; align-items: flex-start; gap: 13px; margin-bottom: 14px; }
.q-no { font-family: var(--font-display); font-size: 30px; font-weight: 600; color: var(--primary); line-height: 1; flex: none; margin-top: 2px; letter-spacing: -0.02em; }
.q-head-main { padding-top: 3px; }
.q-mini-meta { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.q-score { font-family: var(--font-latin); font-size: 11.5px; font-weight: 700; color: var(--ink-3); }
.q-stem { font-size: 16px; font-weight: 500; line-height: 1.9; color: var(--ink); white-space: pre-line; word-break: break-word; }
.compact .q-stem { font-size: 15px; line-height: 1.85; }

.q-options { display: flex; flex-direction: column; gap: 9px; margin-top: 18px; }
.q-opt { display: flex; align-items: flex-start; gap: 12px; width: 100%; padding: 13px 15px; border-radius: 14px; border: 1.5px solid var(--line); background: var(--surface); text-align: left; transition: all 0.2s var(--ease); }
.q-opt:not(:disabled):hover { border-color: var(--line-strong); background: var(--surface-2); transform: translateX(2px); }
.q-opt-key { width: 28px; height: 28px; border-radius: 9px; background: var(--surface-2); border: 1px solid var(--line); display: grid; place-items: center; font-family: var(--font-latin); font-size: 12.5px; font-weight: 800; color: var(--ink-2); flex: none; transition: all 0.2s; }
.q-opt-text { flex: 1; font-size: 14px; line-height: 1.7; color: var(--ink-2); padding-top: 2px; word-break: break-word; }
.q-opt.selected { border-color: var(--ink); background: var(--surface-2); }
.q-opt.selected .q-opt-key { background: var(--ink); border-color: var(--ink); color: #fff8ef; }
.q-opt.correct { border-color: var(--green); background: #f0f8f3; }
.q-opt.correct .q-opt-key { background: var(--green); border-color: var(--green); color: #fff; }
.q-opt.correct .q-opt-text { color: var(--ink); font-weight: 500; }
.q-opt.wrong { border-color: var(--danger); background: #fdf1ee; }
.q-opt.wrong .q-opt-key { background: var(--danger); border-color: var(--danger); color: #fff; }
.q-opt.dim { opacity: 0.55; }
.q-opt:disabled { cursor: default; }
.q-opt-ico { flex: none; margin-top: 5px; }
.q-opt-ico.ok { color: var(--green); }
.q-opt-ico.bad { color: var(--danger); }
.q-hint { display: flex; align-items: flex-start; gap: 5px; margin-top: 8px; font-size: 11.5px; line-height: 1.6; color: var(--ink-3); }
.q-hint svg { flex: none; margin-top: 2px; }

.q-fill { margin-top: 18px; }
.q-fill-label { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 700; color: var(--ink-2); margin-bottom: 7px; }
.q-fill-label svg { color: var(--primary); }
.q-fill-input { height: 48px; font-family: var(--font-mono); font-size: 15px; border-radius: 13px; }
.q-fill-input:disabled { background: var(--surface-2); color: var(--ink-2); }

.q-essay { margin-top: 18px; }
.q-essay-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.q-count { font-size: 11.5px; color: var(--ink-3); font-weight: 600; }
.q-essay-input { min-height: 190px; font-size: 14px; line-height: 1.85; border-radius: 14px; }
.q-essay-input:disabled { background: var(--surface-2); color: var(--ink-2); }

@media (max-width: 640px) {
  .q-stem { font-size: 15px; }
  .q-opt { padding: 11px 12px; }
  .q-opt-text { font-size: 13.5px; }
}
</style>
