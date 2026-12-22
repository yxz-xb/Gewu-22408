// pages/ai/ai.js — AI 问答（复用 Web 端 /api/ai/chat 与会话历史）
const app = getApp()
const { request } = require('../../utils/request')

const SUGGESTIONS = [
  '分析我最近的薄弱点',
  '帮我复盘最近的错题',
  '制定今天的学习计划',
  '讲解 Cache 地址划分',
]

Page({
  data: {
    messages: [],
    input: '',
    loading: false,
    suggestions: SUGGESTIONS,
    scrollInto: '',
    historyLoaded: false,
  },

  sessionId: '',

  onShow() {
    if (!this.data.historyLoaded) this.loadHistory()
    const pending = app.globalData.aiPending
    if (pending) {
      app.globalData.aiPending = ''
      this.setData({ input: pending })
      this.send()
    }
  },

  async loadHistory() {
    this.setData({ historyLoaded: true })
    try {
      const list = await request('/ai/sessions')
      const first = (list.items || [])[0]
      if (!first) return
      const detail = await request(`/ai/sessions/${first.id}`)
      const messages = (detail.messages || []).map((m, i) => ({
        role: m.role,
        content: m.content,
        idx: i,
      }))
      this.sessionId = first.id
      this.setData({ messages }, () => this.scrollToBottom())
    } catch (e) {
      // 无历史会话时忽略
    }
  },

  onInput(e) {
    this.setData({ input: e.detail.value })
  },

  useSuggestion(e) {
    this.setData({ input: e.currentTarget.dataset.text })
    this.send()
  },

  scrollToBottom() {
    const n = this.data.messages.length
    if (n) this.setData({ scrollInto: `msg-${n - 1}` })
  },

  async send() {
    const text = this.data.input.trim()
    if (!text || this.data.loading) return
    const userMsg = { role: 'user', content: text, idx: this.data.messages.length }
    const messages = [...this.data.messages, userMsg]
    this.setData({ messages, input: '', loading: true }, () => this.scrollToBottom())
    try {
      const res = await request('/ai/chat', {
        method: 'POST',
        data: { message: text, sessionId: this.sessionId || undefined },
      })
      if (res.sessionId) this.sessionId = res.sessionId
      const next = [
        ...messages,
        { role: 'assistant', content: res.reply || '（暂无回复）', idx: messages.length },
      ]
      this.setData({ messages: next }, () => this.scrollToBottom())
    } catch (e) {
      const next = [
        ...messages,
        { role: 'assistant', content: e.message || '暂时无法回答，请稍后重试', idx: messages.length },
      ]
      this.setData({ messages: next }, () => this.scrollToBottom())
    } finally {
      this.setData({ loading: false })
    }
  },
})
