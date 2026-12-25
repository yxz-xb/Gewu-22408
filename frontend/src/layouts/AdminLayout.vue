<script setup>
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import BrandMark from '@/components/BrandMark.vue'
import '@/styles/admin.css'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const navItems = [
  { to: '/admin', label: '运营概览' },
  { to: '/admin/schools', label: '院校分数线' },
  { to: '/admin/papers', label: '题库管理' },
  { to: '/admin/videos', label: '视频管理' },
  { to: '/admin/users', label: '用户管理' },
]

function isActive(item) {
  if (item.to === '/admin') return route.path === '/admin' || route.path === '/admin/'
  return route.path === item.to || route.path.startsWith(item.to + '/')
}

function logout() {
  auth.logout()
  router.replace('/login')
}

function backToUser() {
  router.push('/')
}
</script>

<template>
  <div class="admin-layout">
    <header class="admin-header">
      <div class="header-left">
        <BrandMark :size="32" compact />
        <span class="header-divider" />
        <div class="header-title">
          <span class="header-brand">格物 <em>22408</em></span>
          <span class="header-sub">管理后台 · Admin Console</span>
        </div>
      </div>

      <nav class="header-nav">
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="nav-link"
          :class="{ active: isActive(item) }"
        >
          {{ item.label }}
        </router-link>
      </nav>

      <div class="header-right">
        <button class="header-btn" @click="backToUser">返回用户端</button>
        <div class="header-user">
          <span class="user-avatar">{{ auth.user?.name?.charAt(0) || 'A' }}</span>
          <span class="user-name">{{ auth.user?.name || '管理员' }}</span>
        </div>
        <button class="header-btn danger" @click="logout">退出</button>
      </div>
    </header>

    <main class="admin-main">
      <router-view />
    </main>
  </div>
</template>

<style scoped>
.admin-layout {
  min-height: 100vh;
  background:
    radial-gradient(900px 420px at 100% -10%, rgba(201, 79, 45, 0.05), transparent 65%),
    radial-gradient(800px 420px at 0% 100%, rgba(35, 92, 74, 0.06), transparent 60%),
    var(--bg);
}

.admin-header {
  position: sticky;
  top: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  gap: 20px;
  height: 64px;
  padding: 0 28px;
  background: rgba(255, 253, 249, 0.9);
  backdrop-filter: blur(18px) saturate(1.05);
  color: var(--ink);
  border-bottom: 1px solid rgba(208, 199, 182, 0.6);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 11px;
  flex: none;
}
.header-divider {
  width: 1px;
  height: 24px;
  background: var(--line);
}
.header-title {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}
.header-brand {
  font-size: 15px;
  font-weight: 800;
  color: var(--ink);
  letter-spacing: 0.01em;
}
.header-brand em {
  font-family: var(--font-display);
  font-style: italic;
  color: var(--primary);
  font-weight: 600;
}
.header-sub {
  font-size: 10px;
  letter-spacing: 0.06em;
  color: var(--muted);
}

.header-nav {
  display: flex;
  align-items: center;
  gap: 2px;
  padding: 4px;
  border-radius: 10px;
  background: var(--surface-3);
  overflow-x: auto;
  scrollbar-width: none;
}
.header-nav::-webkit-scrollbar {
  display: none;
}
.nav-link {
  padding: 6px 13px;
  border-radius: 7px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-3);
  text-decoration: none;
  white-space: nowrap;
  transition: color 0.2s, background 0.2s;
}
.nav-link:hover {
  color: var(--ink);
  background: rgba(23, 33, 30, 0.05);
}
.nav-link.active {
  color: #f6f0e3;
  background: var(--green-deep);
  box-shadow: 0 6px 14px -10px rgba(20, 35, 31, 0.7);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-left: auto;
  flex: none;
}
.header-btn {
  padding: 6px 12px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 600;
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--ink-2);
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.2s;
}
.header-btn:hover {
  background: var(--surface-2);
  border-color: var(--line-strong);
  color: var(--ink);
}
.header-btn.danger {
  border-color: rgba(178, 58, 46, 0.22);
  color: var(--danger);
  background: transparent;
}
.header-btn.danger:hover {
  background: var(--danger-soft);
}

.header-user {
  display: flex;
  align-items: center;
  gap: 7px;
}
.user-avatar {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: var(--primary);
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  display: grid;
  place-items: center;
}
.user-name {
  font-size: 12px;
  color: var(--ink-2);
  max-width: 110px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.admin-main {
  padding: 26px 32px 48px;
}

@media (max-width: 1080px) {
  .admin-header {
    height: auto;
    min-height: 58px;
    flex-wrap: wrap;
    padding: 10px 18px;
    gap: 10px;
  }
  .header-nav {
    order: 3;
    width: 100%;
  }
  .user-name {
    display: none;
  }
  .admin-main {
    padding: 20px 16px 40px;
  }
}
</style>
