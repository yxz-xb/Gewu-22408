import { defineStore } from 'pinia'
import api, { getToken, setToken } from '@/api'
import type { AuthPayload, User } from '@/types'

interface AuthState {
  token: string
  user: User | null
  ready: boolean
  loading: boolean
}

export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    token: getToken(),
    user: null,
    ready: false,
    loading: false,
  }),
  getters: {
    isLoggedIn: (state): boolean => Boolean(state.token && state.user),
    isAdmin: (state): boolean => state.user?.role === 'admin',
    initial: (state): string => (state.user?.name || '同').slice(0, 1),
    displayName: (state): string => state.user?.name || '同学',
  },
  actions: {
    setSession(payload: AuthPayload) {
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
          this.user = await api.get<User>('/auth/me')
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
    async login(studentId: string, password: string) {
      const payload = await api.post<AuthPayload>('/auth/login', { studentId, password })
      this.setSession(payload)
      return payload.user
    },
    async register(payload: { name: string; school: string; studentId: string; password: string }) {
      const data = await api.post<AuthPayload>('/auth/register', payload)
      this.setSession(data)
      return data.user
    },
    async demo() {
      const payload = await api.post<AuthPayload>('/auth/demo')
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
        this.user = await api.get<User>('/auth/me')
      } catch {
        /* keep previous user */
      }
      return this.user
    },
    setUser(user: User) {
      this.user = user
    },
  },
})
