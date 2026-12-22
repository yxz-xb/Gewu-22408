// app.js — 格物 22408 小程序端入口
App({
  globalData: {
    // 后端地址：开发时指向本地 FastAPI；生产环境换成你的域名
    baseUrl: 'http://127.0.0.1:8000',
    token: '',
    user: null,
    // 从首页跳转到 AI 页时携带的待发送问题
    aiPending: '',
  },
  onLaunch() {
    const token = wx.getStorageSync('token') || ''
    const user = wx.getStorageSync('user') || null
    this.globalData.token = token
    this.globalData.user = user
  },
})
