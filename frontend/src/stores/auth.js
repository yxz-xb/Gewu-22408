import { defineStore } from 'pinia'
import api, { getToken, setToken } from '@/api'

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: getToken(),
    user: null,
    ready: false,
    loading: false,
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.token && state.user),
    initial: (state) => (state.user?.name || '同').slice(0, 1),
    displayName: (state) => state.user?.name || '同学',
  },
  actions: {
    setSession(payload) {
      this.token = payload.token
      this.user = payload.user
      setToken(payload.token)
      this.ready = true
    },
    async bootstrap() {
      if (this.ready) return this.user
      this.loading = true
      try {
        if (this.token) {
          this.user = await api.get('/auth/me')
        } else {
          this.user = null
        }
      } catch {
        this.user = null
        this.token = ''
        setToken('')
      } finally {
        this.loading = false
        this.ready = true
      }
      return this.user
    },
    async login(studentId, password) {
      const payload = await api.post('/auth/login', { studentId, password })
      this.setSession(payload)
      return payload.user
    },
    async register(payload) {
      const data = await api.post('/auth/register', payload)
      this.setSession(data)
      return data.user
    },
    async demo() {
      const payload = await api.post('/auth/demo')
      this.setSession(payload)
      return payload.user
    },
    logout() {
      this.token = ''
      this.user = null
      setToken('')
    },
    async refresh() {
      if (!this.token) return null
      try {
        this.user = await api.get('/auth/me')
      } catch {
        /* keep previous user */
      }
      return this.user
    },
    setUser(user) {
      this.user = user
    },
  },
})
