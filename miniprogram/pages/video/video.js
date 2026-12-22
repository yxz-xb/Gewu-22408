// pages/video/video.js
const { request } = require('../../utils/request')

Page({
  data: {
    loading: true,
    video: null,
    scenes: [],
    quizCount: 0,
    tags: [],
    openIndex: -1,
  },

  onLoad(query) {
    this.videoId = query.id
    this.load()
  },

  async load() {
    try {
      const d = await request(`/videos/${this.videoId}`)
      const scenes = (d.scenes || []).map((s, i) => ({
        ...s,
        idx: i,
        bullets: s.bullets || [],
      }))
      this.setData({
        loading: false,
        video: d,
        scenes,
        quizCount: (d.quiz || []).length,
        tags: (d.tags || []).slice(0, 6),
      })
    } catch (e) {
      this.setData({ loading: false, video: null })
      wx.showModal({ title: '加载失败', content: e.message || '视频详情加载失败', showCancel: false })
    }
  },

  toggleScene(e) {
    const idx = Number(e.currentTarget.dataset.idx)
    this.setData({ openIndex: this.data.openIndex === idx ? -1 : idx })
  },

  copyLink() {
    const v = this.data.video || {}
    const url = v.bilibiliUrl || ''
    if (!url) {
      wx.showToast({ title: '本节暂无外部视频链接', icon: 'none' })
      return
    }
    wx.setClipboardData({
      data: url,
      success: () => wx.showToast({ title: '视频链接已复制', icon: 'success' }),
    })
  },
})
