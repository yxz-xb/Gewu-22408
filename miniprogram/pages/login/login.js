// pages/login/login.js
const app = getApp()
const { request } = require('../../utils/request')

// 开发环境稳定设备标识：微信登录在本地未配置 AppSecret 时，后端以 dev_<devId> 作为稳定 openid，
// 避免每次 wx.login 得到不同 code 而重复创建用户。
function ensureDevId() {
  let devId = wx.getStorageSync('devId')
  if (!devId) {
    devId = 'wxdev_' + Date.now().toString(36) + Math.random().toString(36).slice(2, 8)
    wx.setStorageSync('devId', devId)
  }
  return devId
}

Page({
  data: { loading: false },

  onShow() {
    if (app.globalData.token) {
      wx.switchTab({ url: '/pages/dashboard/dashboard' })
    }
  },

  // 选择微信头像后触发：把头像保存到本地持久路径，再完成微信登录
  onChooseAvatar(e) {
    const tempPath = e.detail && e.detail.avatarUrl
    if (!tempPath) return
    const fs = wx.getFileSystemManager()
    fs.saveFile({
      tempFilePath: tempPath,
      success: (res) => this._doLogin(res.savedFilePath),
      fail: () => this._doLogin(tempPath),
    })
  },

  // 跳过选择头像，直接微信登录
  wxLogin() {
    this._doLogin('')
  },

  _doLogin(avatarUrl) {
    if (this.data.loading) return
    this.setData({ loading: true })
    wx.login({
      success: async (res) => {
        try {
          const payload = await request('/auth/wechat', {
            method: 'POST',
            data: {
              code: res.code,
              devId: ensureDevId(),
              avatarUrl: avatarUrl || undefined,
            },
            auth: false,
          })
          this._saveSession(payload)
          wx.showToast({ title: '登录成功', icon: 'success' })
          wx.switchTab({ url: '/pages/dashboard/dashboard' })
        } catch (err) {
          wx.showModal({
            title: '登录失败',
            content: err.message || '网络异常，请确认后端已启动',
            showCancel: false,
          })
        } finally {
          this.setData({ loading: false })
        }
      },
      fail: () => {
        this.setData({ loading: false })
        wx.showToast({ title: '微信授权失败，请重试', icon: 'none' })
      },
    })
  },

  _saveSession(payload) {
    app.globalData.token = payload.token
    app.globalData.user = payload.user
    wx.setStorageSync('token', payload.token)
    wx.setStorageSync('user', payload.user)
  },
})
