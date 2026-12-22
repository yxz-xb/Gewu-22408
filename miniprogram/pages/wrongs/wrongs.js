// pages/wrongs/wrongs.js
const { request } = require('../../utils/request')

const SUBJECT_FILTERS = [
  { id: 'all', label: '全部' },
  { id: '408', label: '408' },
  { id: 'math', label: '数学二' },
  { id: 'english', label: '英语二' },
  { id: 'politics', label: '政治' },
]
const SUBJECT_LABEL = { '408': '408', math: '数学二', english: '英语二', politics: '政治' }
const TYPE_LABEL = { single: '单选', multi: '多选', fill: '填空', essay: '主观' }
const DIFF_CLASS = { '基础': 'green', '中等': 'blue', '较难': 'gold', '困难': 'danger' }

Page({
  data: {
    loading: true,
    items: [],
    stats: {},
    subjects: SUBJECT_FILTERS,
    subject: 'all',
    expandedId: '',
    busyId: '',
  },

  onShow() {
    this.loadWrongs()
  },

  onPullDownRefresh() {
    this.loadWrongs().finally(() => wx.stopPullDownRefresh())
  },

  async loadWrongs() {
    try {
      const subject = this.data.subject === 'all' ? '' : this.data.subject
      const data = await request('/wrongs', { data: subject ? { subject } : {} })
      const items = (data.items || []).map((it) => ({
        ...it,
        subjectLabel: SUBJECT_LABEL[it.subject] || it.subject || '综合',
        typeLabel: TYPE_LABEL[it.type] || it.type || '题目',
        diffClass: DIFF_CLASS[it.difficulty] || '',
        firstKp: (it.knowledgePoints || [])[0] || '',
        approach: (it.explanation && it.explanation.approach) || '',
        pitfalls: (it.explanation && it.explanation.pitfalls) || '',
      }))
      this.setData({ items, stats: data.stats || {}, loading: false })
    } catch (e) {
      this.setData({ loading: false })
      wx.showModal({ title: '加载失败', content: e.message || '错题加载失败', showCancel: false })
    }
  },

  pickSubject(e) {
    this.setData({ subject: e.currentTarget.dataset.id, expandedId: '' })
    this.loadWrongs()
  },

  toggleExpand(e) {
    const id = e.currentTarget.dataset.id
    this.setData({ expandedId: this.data.expandedId === id ? '' : id })
  },

  async toggleMastered(e) {
    const id = e.currentTarget.dataset.id
    const item = this.data.items.find((x) => x.questionId === id)
    if (!item || this.data.busyId) return
    const next = !item.mastered
    this.setData({ busyId: id })
    try {
      const res = await request(`/wrongs/${id}`, { method: 'PATCH', data: { mastered: next } })
      const mastered = res.item && typeof res.item.mastered === 'boolean' ? res.item.mastered : next
      const items = this.data.items.map((x) =>
        x.questionId === id ? { ...x, mastered } : x
      )
      this.setData({ items })
      wx.showToast({ title: mastered ? '已标记为掌握' : '已恢复待复习', icon: 'success' })
    } catch (err) {
      wx.showToast({ title: err.message || '操作失败', icon: 'none' })
    } finally {
      this.setData({ busyId: '' })
    }
  },
})
