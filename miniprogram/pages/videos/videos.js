// pages/videos/videos.js
const { request } = require('../../utils/request')

const SUBJECT_FILTERS = [
  { id: 'all', label: '全部' },
  { id: '408', label: '408' },
  { id: 'math', label: '数学二' },
  { id: 'english', label: '英语二' },
  { id: 'politics', label: '政治' },
]
const SUBJECT_SHORT = { '408': '408', math: '数学二', english: '英语二', politics: '政治' }
const SUBJECT_CLASS = { '408': 'primary', math: 'blue', english: 'green', politics: 'gold' }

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

  onLoad() {
    this.load()
  },

  onPullDownRefresh() {
    this.load().finally(() => wx.stopPullDownRefresh())
  },

  async load() {
    try {
      const data = await request('/videos')
      const all = (data.items || []).map((v) => {
        const summary = v.summary || v.description || ''
        return {
          ...v,
          subjectShort: SUBJECT_SHORT[v.subject] || v.subjectName || '综合',
          subjectClass: SUBJECT_CLASS[v.subject] || '',
          coverText: SUBJECT_SHORT[v.subject] || '课',
          summaryShort: summary.length > 60 ? summary.slice(0, 60) + '…' : summary,
          tagsShort: (v.tags || []).slice(0, 3),
        }
      })
      this.setData({ all, total: all.length, loading: false })
      this.applyFilter()
    } catch (e) {
      this.setData({ loading: false })
      wx.showModal({ title: '加载失败', content: e.message || '视频加载失败', showCancel: false })
    }
  },

  applyFilter() {
    const { all, subject, keyword } = this.data
    const kw = keyword.trim().toLowerCase()
    const filtered = all.filter((v) => {
      if (subject !== 'all' && v.subject !== subject) return false
      if (!kw) return true
      return [v.title, v.instructor, v.subjectName, (v.tags || []).join(' ')].some((x) =>
        String(x || '')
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

  openVideo(e) {
    const id = e.currentTarget.dataset.id
    if (id) wx.navigateTo({ url: `/pages/video/video?id=${id}` })
  },
})
