const fs = require('fs')
const path = require('path')
const vm = require('vm')

const dir = path.join(__dirname, '_tmp/cs408/cs408-main/src/data/questions')
const files = fs.readdirSync(dir).filter((f) => /^y\d{4}-/.test(f) && f.endsWith('.ts'))
const all = []
for (const f of files) {
  let src = fs.readFileSync(path.join(dir, f), 'utf8')
  src = src.replace(/^import[^\n]*\n/gm, '').replace(/export const (\w+)\s*:\s*Question\[\]\s*=\s*/g, (_, name) => `globalThis.__vals["${name}"] = `)
  const ctx = { __vals: {} }
  try {
    vm.runInNewContext(src, ctx, { filename: f })
  } catch (e) {
    console.log('EVAL ERR', f, e.message)
    continue
  }
  for (const v of Object.values(ctx.__vals)) if (Array.isArray(v)) all.push(...v)
}
console.log('total', all.length, 'years', [...new Set(all.map((q) => q.year))].sort().join(','))
const counts = {}
for (const q of all) counts[q.year] = (counts[q.year] || 0) + 1
console.log(JSON.stringify(counts))
const keys = {}
for (const q of all) for (const k of Object.keys(q)) keys[k] = (keys[k] || 0) + 1
console.log('keys', JSON.stringify(keys))
fs.writeFileSync(path.join(__dirname, '_tmp/cs408_extracted.json'), JSON.stringify(all))
