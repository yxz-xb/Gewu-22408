// pages/dashboard/dashboard.js
const app = getApp()
const { request } = require('../../utils/request')

const SUBJECT_SHORT = { '408': '408', math: '数学二', english: '英语二', politics: '政治' }

Page({
  data: {
    loading: true,
    user: {},
    stats: {},
    today: {},
    plan: [],
    planDone: 0,
    subjects: [],
    weekly: [],
    daysToExam: 0,
    overallProgress: 0,
    accuracyPercent: 0,
    weekMinutes: 0,
    weekQuestions: 0,
    weakPoints: [],
    aiTip: '',
    recommended: [],
    recentAttempts: [],
    avatarChar: '同',
  },

  onShow() {
    if (!app.globalData.token) {
      wx.reLaunch({ url: '/pages/login/login' })
      return
    }
    this.loadDash()
  },

  onPullDownRefresh() {
    this.loadDash().finally(() => wx.stopPullDownRefresh())
  },

  async loadDash() {
    try {
      const d = await request('/dashboard')
      const user = d.user || {}
      app.globalData.user = user
      wx.setStorageSync('user', user)
      const stats = d.stats || {}
      const plan = (d.plan || []).map((t) => ({
        ...t,
        subjectShort: SUBJECT_SHORT[t.subject] || t.subject || '',
      }))
      const weeklyRaw = d.weekly || []
      const maxMinutes = Math.max(1, ...weeklyRaw.map((x) => x.minutes || 0))
      const weekly = weeklyRaw.map((x) => ({
        ...x,
        barHeight: Math.round(((x.minutes || 0) / maxMinutes) * 100),
      }))
      const subjects = (d.subjects || []).map((s) => ({
        ...s,
        accuracyPercent: Math.round((s.accuracy || 0) * 100),
      }))
      const overallProgress = subjects.length
        ? Math.round(subjects.reduce((sum, x) => sum + (x.progress || 0), 0) / subjects.length)
        : 0
      const attempts = (d.recentAttempts || []).slice(0, 3).map((a) => ({
        ...a,
        submittedAtText: (a.submittedAt || '').replace('T', ' ').slice(5, 16),
        scoreText:
          a.score != null
            ? `${a.score} 分`
            : a.correctCount != null
              ? `${a.correctCount}/${a.totalCount}`
              : '—',
      }))
      this.setData({
        loading: false,
        user,
        stats,
        today: d.today || {},
        plan,
        planDone: plan.filter((t) => t.done).length,
        subjects,
        weekly,
        daysToExam: d.daysToExam != null ? d.daysToExam : 0,
        overallProgress,
        accuracyPercent: Math.round((stats.accuracy || 0) * 100),
        weekMinutes: stats.weekMinutes || 0,
        weekQuestions: stats.weekQuestions || 0,
        weakPoints: (d.weakPoints || []).slice(0, 4),
        aiTip: d.aiTip || '',
        recommended: (d.recommendedVideos || []).slice(0, 3),
        recentAttempts: attempts,
        avatarChar: (user.name || '同').charAt(0),
      })
    } catch (e) {
      this.setData({ loading: false })
      wx.showModal({ title: '加载失败', content: e.message || '请稍后重试', showCancel: false })
    }
  },

  async toggleTask(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    try {
      const res = await request('/dashboard/plan/toggle', { method: 'POST', data: { taskId: id } })
      const plan = res.plan || []
      this.setData({ plan, planDone: plan.filter((t) => t.done).length })
    } catch (err) {
      wx.showToast({ title: err.message || '操作失败', icon: 'none' })
    }
  },

  goPapers() {
    wx.switchTab({ url: '/pages/papers/papers' })
  },
  goWrongs() {
    wx.switchTab({ url: '/pages/wrongs/wrongs' })
  },
  askAi() {
    app.globalData.aiPending = '分析我最近的薄弱点，并给出今天的复习建议'
    wx.switchTab({ url: '/pages/ai/ai' })
  },
  goSchools() {
    wx.navigateTo({ url: '/pages/schools/schools' })
  },
  goVideos() {
    wx.navigateTo({ url: '/pages/videos/videos' })
  },
  goVideo(e) {
    const id = e.currentTarget.dataset.id
    if (id) wx.navigateTo({ url: `/pages/video/video?id=${id}` })
  },
})
