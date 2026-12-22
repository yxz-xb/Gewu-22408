import { defineStore } from 'pinia'

let toastSeq = 0

export const useUiStore = defineStore('ui', {
  state: () => ({
    toasts: [],
    searchOpen: false,
    mobileNavOpen: false,
    noteEditor: { open: false, note: null, prefill: null },
  }),
  actions: {
    toast(message, type = 'success', duration = 3200) {
      const id = ++toastSeq
      this.toasts.push({ id, message, type })
      setTimeout(() => this.dismissToast(id), duration)
      return id
    },
    dismissToast(id) {
      this.toasts = this.toasts.filter((t) => t.id !== id)
    },
    openSearch() {
      this.searchOpen = true
    },
    closeSearch() {
      this.searchOpen = false
    },
    toggleMobileNav(force) {
      this.mobileNavOpen = typeof force === 'boolean' ? force : !this.mobileNavOpen
    },
    openNoteEditor(prefill = {}) {
      this.noteEditor = { open: true, note: prefill.note || null, prefill: prefill.note ? null : prefill }
    },
    closeNoteEditor() {
      this.noteEditor = { open: false, note: null, prefill: null }
    },
  },
})
