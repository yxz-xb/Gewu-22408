<script setup>
import { computed } from 'vue'
import katex from 'katex'
import 'katex/dist/katex.min.css'

const props = defineProps({
  text: { type: [String, Number], default: '' },
})

function escapeHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function renderInline(raw) {
  const src = String(raw ?? '')
  if (!src) return ''
  const re = /\$\$([\s\S]+?)\$\$|\$([^$\n]+?)\$|\\\(([\s\S]+?)\\\)|\\\[([\s\S]+?)\\\]/g
  let out = ''
  let last = 0
  let m
  while ((m = re.exec(src))) {
    if (m.index > last) out += escapeHtml(src.slice(last, m.index)).replace(/\n/g, '<br>')
    const display = Boolean(m[1] || m[4])
    const tex = m[1] || m[2] || m[3] || m[4] || ''
    try {
      out += katex.renderToString(tex, { displayMode: display, throwOnError: false, strict: false, trust: false })
    } catch {
      out += escapeHtml(m[0])
    }
    last = re.lastIndex
  }
  if (last < src.length) out += escapeHtml(src.slice(last)).replace(/\n/g, '<br>')
  return out
}

const html = computed(() => renderInline(props.text))
</script>

<template>
  <span class="math-text" v-html="html" />
</template>

<style>
.math-text { word-break: break-word; line-height: 1.85; }
.math-text .katex { font-size: 1.04em; }
.math-text .katex-display { margin: 0.45em 0; padding: 2px 0; overflow-x: auto; overflow-y: hidden; text-align: left; }
</style>
