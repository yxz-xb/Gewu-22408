// utils/request.js — 统一封装后端请求，自动带 token 与 401 跳转登录

function getBaseUrl() {
  const app = getApp()
  return ((app && app.globalData && app.globalData.baseUrl) || 'http://127.0.0.1:8000').replace(/\/$/, '')
}

function request(path, { method = 'GET', data = {}, auth = true } = {}) {
  return new Promise((resolve, reject) => {
    const app = getApp()
    const header = { 'Content-Type': 'application/json' }
    if (auth && app && app.globalData.token) {
      header.Authorization = `Bearer ${app.globalData.token}`
    }
    // 后端接口统一以 /api 开头；调用方写 '/auth/login' 或 '/api/auth/login' 都兼容
    const apiPath = path.indexOf('/api/') === 0 ? path : '/api' + (path.charAt(0) === '/' ? path : '/' + path)
    wx.request({
      url: getBaseUrl() + apiPath,
      method,
      data,
      header,
      timeout: 15000,
      success(res) {
        if (res.statusCode === 401) {
          if (app) {
            app.globalData.token = ''
            app.globalData.user = null
          }
          wx.removeStorageSync('token')
          wx.removeStorageSync('user')
          wx.reLaunch({ url: '/pages/login/login' })
          reject(new Error('登录已失效，请重新登录'))
          return
        }
        if (res.statusCode >= 400) {
          const detail = res.data && res.data.detail
          const msg = typeof detail === 'string' ? detail : `请求失败（${res.statusCode}）`
          reject(new Error(msg))
          return
        }
        resolve(res.data)
      },
      fail(err) {
        const raw = (err && err.errMsg) || ''
        let msg = '无法连接服务器，请确认后端已启动'
        if (raw.indexOf('not in domain list') >= 0 || raw.indexOf('不在以下') >= 0) {
          msg = '请求域名未放行：请在开发者工具「详情 → 本地设置」勾选「不校验合法域名」，然后重新编译'
        } else if (raw.indexOf('timeout') >= 0) {
          msg = '请求超时，请检查后端服务是否正常运行'
        }
        reject(new Error(msg))
      },
    })
  })
}

module.exports = { request }
