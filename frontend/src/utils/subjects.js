export const SUBJECT_ORDER = ['politics', 'english', 'math', '408']

export const SUBJECTS = {
  politics: {
    id: 'politics', name: '思想政治理论', short: '政治', code: '101',
    color: '#B8523B', deep: '#7E2F1E', soft: '#F6E2DB', tint: '#FBEFE9',
    desc: '选择题定下限，分析题定上限', icon: 'Landmark',
  },
  english: {
    id: 'english', name: '英语二', short: '英语二', code: '204',
    color: '#3D5A80', deep: '#263B56', soft: '#E1E7F0', tint: '#EEF2F8',
    desc: '词汇是底盘，阅读是主战场', icon: 'Languages',
  },
  math: {
    id: 'math', name: '数学二', short: '数学二', code: '302',
    color: '#2E6B57', deep: '#1C4739', soft: '#DCE9E1', tint: '#ECF4EF',
    desc: '高数 78% + 线代 22%，计算定胜负', icon: 'Sigma',
  },
  '408': {
    id: '408', name: '408 计算机学科专业基础', short: '408', code: '408',
    color: '#B8832C', deep: '#7C571B', soft: '#F4E8D1', tint: '#FAF3E4',
    desc: '数据结构 · 计组 · 操作系统 · 计网', icon: 'Cpu',
  },
}

export const SUB_SUBJECTS = {
  ds: { name: '数据结构', short: '数据结构', color: '#C9502C', trackId: 'ds', score: 45 },
  co: { name: '计算机组成原理', short: '计组', color: '#3D5A80', trackId: 'co', score: 45 },
  os: { name: '操作系统', short: '操作系统', color: '#2E6B57', trackId: 'os', score: 35 },
  cn: { name: '计算机网络', short: '计网', color: '#8A5A9E', trackId: 'cn', score: 25 },
  calculus: { name: '高等数学', short: '高数', color: '#2E6B57' },
  linear: { name: '线性代数', short: '线代', color: '#3D5A80' },
  reading: { name: '阅读理解', short: '阅读', color: '#3D5A80' },
  grammar: { name: '语法与长难句', short: '语法', color: '#3D5A80' },
  translation: { name: '翻译', short: '翻译', color: '#3D5A80' },
  writing: { name: '写作', short: '写作', color: '#3D5A80' },
}

export const LEVEL_BADGE = {
  '985': { label: '985', cls: 'badge-primary' },
  '211': { label: '211', cls: 'badge-gold' },
  '双非': { label: '双非', cls: 'badge-neutral' },
}

export function subjectMeta(id) {
  return SUBJECTS[id] || {
    id, name: id, short: id, code: '', color: '#69756e', deep: '#3d4b46', soft: '#ece8de', tint: '#f6f3eb', desc: '',
  }
}

export function subjectColor(id) {
  return subjectMeta(id).color
}

export function subjectSoft(id) {
  return subjectMeta(id).soft
}

export function subjectTint(id) {
  return subjectMeta(id).tint
}

export function subjectShort(id) {
  return subjectMeta(id).short
}

export function typeLabel(type) {
  return { single: '单选', multi: '多选', fill: '填空', essay: '主观' }[type] || '题目'
}

export function tierClass(tier) {
  return tier === '冲刺' ? 'badge-primary' : tier === '稳妥' ? 'badge-gold' : 'badge-green'
}
