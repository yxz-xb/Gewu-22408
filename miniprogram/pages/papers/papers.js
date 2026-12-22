// pages/papers/papers.js
const { request } = require('../../utils/request')

const SUBJECT_FILTERS = [
  { id: 'all', label: '全部' },
  { id: '408', label: '408' },
  { id: 'math', label: '数学二' },
  { id: 'english', label: '英语二' },
  { id: 'politics', label: '政治' },
]
const SUBJECT_SHORT = { '408': '408', math: '数学二', english: '英语二', politics: '政治' }

Page({
  data: {
    loading: true,
    all: [],
    filtered: [],
    subjects: SUBJECT_FILTERS,
    subject: 'all',
    keyword: '',
    total: 0,
  },

  onShow() {
    this.loadPapers()
  },

  onPullDownRefresh() {
    this.loadPapers().finally(() => wx.stopPullDownRefresh())
  },

  async loadPapers() {
    try {
      const data = await request('/papers')
      const all = (data.items || []).map((p) => ({
        ...p,
        subjectShort: SUBJECT_SHORT[p.subject] || p.subjectName || '综合',
        attempted: (p.attemptsCount || 0) > 0,
        bestText: p.bestScore != null ? `最佳 ${p.bestScore} 分` : '',
      }))
      this.setData({ all, total: all.length, loading: false })
      this.applyFilter()
    } catch (e) {
      this.setData({ loading: false })
      wx.showModal({ title: '加载失败', content: e.message || '试卷加载失败', showCancel: false })
    }
  },

  applyFilter() {
    const { all, subject, keyword } = this.data
    const kw = keyword.trim().toLowerCase()
    const filtered = all.filter((p) => {
      if (subject !== 'all' && p.subject !== subject) return false
      if (!kw) return true
      return [p.title, p.subjectName, p.year, p.id].some((v) =>
        String(v || '')
          .toLowerCase()
          .includes(kw)
      )
    })
    this.setData({ filtered })
  },

  onSearch(e) {
    this.setData({ keyword: e.detail.value })
    this.applyFilter()
  },

  pickSubject(e) {
    this.setData({ subject: e.currentTarget.dataset.id })
    this.applyFilter()
  },

  startPractice(e) {
    const id = e.currentTarget.dataset.id
    if (id) wx.navigateTo({ url: `/pages/practice/practice?paperId=${id}` })
  },
})
