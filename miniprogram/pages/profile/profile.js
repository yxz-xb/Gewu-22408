// pages/profile/profile.js
const app = getApp()
const { request } = require('../../utils/request')

Page({
  data: {
    user: {},
    stats: {},
    studentId: '',
    avatarChar: '同',
    accuracyPercent: 0,
    editing: false,
    saving: false,
    form: { name: '', targetMajor: '', examYear: '', dailyGoalMinutes: '' },
  },

  onShow() {
    const cached = app.globalData.user || {}
    this.setData({
      user: cached,
      studentId: cached.studentId || '',
      avatarChar: (cached.name || '同').charAt(0),
    })
    this.load()
  },

  onPullDownRefresh() {
    this.load().finally(() => wx.stopPullDownRefresh())
  },

  async load() {
    try {
      const d = await request('/dashboard')
      const user = d.user || {}
      app.globalData.user = user
      wx.setStorageSync('user', user)
      const stats = d.stats || {}
      this.setData({
        user,
        stats,
        studentId: user.studentId || '',
        avatarChar: (user.name || '同').charAt(0),
        accuracyPercent: Math.round((stats.accuracy || 0) * 100),
      })
    } catch (e) {
      // 保留缓存展示
    }
  },

  goSchools() {
    wx.navigateTo({ url: '/pages/schools/schools' })
  },
  goVideos() {
    wx.navigateTo({ url: '/pages/videos/videos' })
  },

  openEdit() {
    const u = this.data.user
    this.setData({
      editing: true,
      form: {
        name: u.name || '',
        targetMajor: u.targetMajor || '',
        examYear: String(u.examYear || ''),
        dailyGoalMinutes: String(u.dailyGoalMinutes || 300),
      },
    })
  },

  cancelEdit() {
    this.setData({ editing: false })
  },

  onFormInput(e) {
    const key = e.currentTarget.dataset.key
    this.setData({ [`form.${key}`]: e.detail.value })
  },

  async saveProfile() {
    if (this.data.saving) return
    const f = this.data.form
    const name = f.name.trim()
    if (!name) {
      wx.showToast({ title: '请填写昵称', icon: 'none' })
      return
    }
    const payload = { name, targetMajor: f.targetMajor.trim() }
    const year = Number(f.examYear)
    if (year) payload.examYear = year
    const goal = Number(f.dailyGoalMinutes)
    if (goal) payload.dailyGoalMinutes = goal
    this.setData({ saving: true })
    try {
      const res = await request('/profile', { method: 'PUT', data: payload })
      const user = { ...this.data.user, ...res }
      delete user.stats
      app.globalData.user = user
      wx.setStorageSync('user', user)
      this.setData({ user, editing: false })
      wx.showToast({ title: '资料已更新', icon: 'success' })
    } catch (e) {
      wx.showModal({ title: '保存失败', content: e.message || '请稍后重试', showCancel: false })
    } finally {
      this.setData({ saving: false })
    }
  },

  logout() {
    app.globalData.token = ''
    app.globalData.user = null
    wx.removeStorageSync('token')
    wx.removeStorageSync('user')
    wx.reLaunch({ url: '/pages/login/login' })
  },
})
