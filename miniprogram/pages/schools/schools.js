// pages/schools/schools.js
const { request } = require('../../utils/request')

const LEVEL_FILTERS = [
  { id: 'all', label: '全部' },
  { id: '985', label: '985' },
  { id: '211', label: '211' },
  { id: '双非', label: '双非' },
]
const TIER_CLASS = { '冲刺': 'danger', '稳妥': 'blue', '保底': 'green' }
const LEVEL_CLASS = { '985': 'primary', '211': 'blue', '双非': '' }

Page({
  data: {
    loading: true,
    all: [],
    filtered: [],
    levels: LEVEL_FILTERS,
    level: 'all',
    keyword: '',
    total: 0,
    expandedId: '',
  },

  onLoad() {
    this.load()
  },

  onPullDownRefresh() {
    this.load().finally(() => wx.stopPullDownRefresh())
  },

  async load() {
    try {
      const data = await request('/schools')
      const all = (data.items || []).map((s) => {
        const single = s.singleLines2026 || {}
        return {
          ...s,
          tierClass: TIER_CLASS[s.tier] || '',
          levelClass: LEVEL_CLASS[s.level] || '',
          score2025Text: s.score2025 != null ? s.score2025 : '—',
          score2026Text: s.score2026 != null ? s.score2026 : '—',
          enrollText: s.enrollment != null ? s.enrollment : s.enrollCount != null ? s.enrollCount : '—',
          ratioText: s.reExamRatio != null ? s.reExamRatio : '—',
          singleText: s.singleLines2026
            ? `${single.politics || '—'} / ${single.english || '—'} / ${single.math || '—'} / ${single.major || '—'}`
            : '',
          tagsShort: (s.tags || []).slice(0, 4),
          featureList: (s.features || []).slice(0, 4),
        }
      })
      this.setData({ all, total: all.length, loading: false })
      this.applyFilter()
    } catch (e) {
      this.setData({ loading: false })
      wx.showModal({ title: '加载失败', content: e.message || '院校数据加载失败', showCancel: false })
    }
  },

  applyFilter() {
    const { all, level, keyword } = this.data
    const kw = keyword.trim().toLowerCase()
    const filtered = all.filter((s) => {
      if (level !== 'all' && s.level !== level) return false
      if (!kw) return true
      return [s.name, s.province, s.city, s.tier, s.program].some((v) =>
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

  pickLevel(e) {
    this.setData({ level: e.currentTarget.dataset.id })
    this.applyFilter()
  },

  toggleExpand(e) {
    const id = e.currentTarget.dataset.id
    this.setData({ expandedId: this.data.expandedId === id ? '' : id })
  },
})
