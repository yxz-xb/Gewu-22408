// pages/practice/practice.js
const { request } = require('../../utils/request')

Page({
  data: {
    paper: {},
    questions: [],
    idx: 0,
    current: null,
    rows: [],
    answer: '',
    answers: {},
    submitting: false,
  },

  onLoad(query) {
    this.paperId = query.paperId
    this.loadPaper()
  },

  async loadPaper() {
    try {
      const detail = await request(`/papers/${this.paperId}`)
      const questions = (detail.questions || []).filter((q) => q.type === 'single' || q.type === 'multi')
      this.setData({ paper: detail, questions })
      this._sync(0)
    } catch (e) {
      wx.showModal({ title: '加载失败', content: e.message || '试卷加载失败', showCancel: false })
    }
  },

  _sync(idx) {
    const q = this.data.questions[idx] || null
    const answer = q ? this.data.answers[q.id] || '' : ''
    this.setData({
      idx,
      current: q,
      answer,
      rows: this._buildRows(q, answer),
    })
  },

  _buildRows(q, answer) {
    if (!q || !q.options) return []
    return q.options.map((o) => ({
      key: o.key,
      text: o.text,
      selected: answer.indexOf(o.key) >= 0,
    }))
  },

  choose(e) {
    const q = this.data.current
    if (!q) return
    const key = e.currentTarget.dataset.key
    let val = key
    if (q.type === 'multi') {
      const cur = (this.data.answers[q.id] || '').split('').filter(Boolean)
      const pos = cur.indexOf(key)
      if (pos >= 0) cur.splice(pos, 1)
      else cur.push(key)
      val = cur.sort().join('')
    }
    const answers = { ...this.data.answers, [q.id]: val }
    this.setData({ answers, answer: val, rows: this._buildRows(q, val) })
  },

  prev() {
    if (this.data.idx > 0) this._sync(this.data.idx - 1)
  },

  async next() {
    if (!this.data.questions.length) return
    if (this.data.idx < this.data.questions.length - 1) {
      this._sync(this.data.idx + 1)
    } else {
      await this.submit()
    }
  },

  async submit() {
    if (this.data.submitting) return
    const unanswered = this.data.questions.filter((q) => !this.data.answers[q.id]).length
    if (unanswered > 0) {
      const ok = await new Promise((resolve) => {
        wx.showModal({
          title: '还有未作答的题目',
          content: `还有 ${unanswered} 题未作答，确定提交判分吗？`,
          success: (r) => resolve(r.confirm),
        })
      })
      if (!ok) return
    }
    this.setData({ submitting: true })
    try {
      const start = await request('/practice/start', {
        method: 'POST',
        data: { paperId: this.paperId, mode: 'paper' },
      })
      const attemptId = start.attemptId || start.id
      const res = await request(`/practice/${attemptId}/submit`, {
        method: 'POST',
        data: { answers: this.data.answers },
      })
      const r = res.result || {}
      const parts = []
      if (r.score != null) parts.push(`得分 ${r.score}${r.totalScore ? ' / ' + r.totalScore : ''}`)
      if (r.correctCount != null) parts.push(`答对 ${r.correctCount}/${r.totalCount} 题`)
      if (r.accuracy != null) parts.push(`正确率 ${Math.round(r.accuracy * 100)}%`)
      wx.showModal({
        title: '已完成判分',
        content: (parts.join('，') || '已完成判分') + '，错题已自动归档',
        showCancel: false,
        success: () => wx.navigateBack(),
      })
    } catch (e) {
      wx.showModal({ title: '提交失败', content: e.message || '请稍后重试', showCancel: false })
    } finally {
      this.setData({ submitting: false })
    }
  },
})
