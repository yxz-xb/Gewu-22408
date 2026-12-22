import { defineStore } from 'pinia'

export interface Toast {
  id: number
  message: string
  type: 'success' | 'info' | 'error' | string
}

interface UiState {
  toasts: Toast[]
  searchOpen: boolean
  mobileNavOpen: boolean
  noteEditor: { open: boolean; note: any; prefill: any }
}

let toastSeq = 0

export const useUiStore = defineStore('ui', {
  state: (): UiState => ({
    toasts: [],
    searchOpen: false,
    mobileNavOpen: false,
    noteEditor: { open: false, note: null, prefill: null },
  }),
  actions: {
    toast(message: string, type: Toast['type'] = 'success', duration = 3200) {
      const id = ++toastSeq
      this.toasts.push({ id, message, type })
      setTimeout(() => this.dismissToast(id), duration)
      return id
    },
    dismissToast(id: number) {
      this.toasts = this.toasts.filter((t) => t.id !== id)
    },
    openSearch() {
      this.searchOpen = true
    },
    closeSearch() {
      this.searchOpen = false
    },
    toggleMobileNav(force?: boolean) {
      this.mobileNavOpen = typeof force === 'boolean' ? force : !this.mobileNavOpen
    },
    openNoteEditor(prefill: Record<string, any> = {}) {
      this.noteEditor = { open: true, note: prefill.note || null, prefill: prefill.note ? null : prefill }
    },
    closeNoteEditor() {
      this.noteEditor = { open: false, note: null, prefill: null }
    },
  },
})
