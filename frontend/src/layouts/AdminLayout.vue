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
        <BrandMark :size="32" dark compact />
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
    radial-gradient(900px 420px at 100% -10%, rgba(201, 80, 44, 0.06), transparent 65%),
    radial-gradient(800px 420px at 0% 100%, rgba(46, 107, 87, 0.07), transparent 60%),
    #f5f1e8;
}

.admin-header {
  position: sticky;
  top: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  gap: 20px;
  height: 62px;
  padding: 0 28px;
  background: #1b2d28;
  color: #f3ecdd;
  box-shadow: 0 2px 14px rgba(0, 0, 0, 0.18);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
  flex: none;
}
.header-divider {
  width: 1px;
  height: 24px;
  background: rgba(243, 236, 221, 0.16);
}
.header-title {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
}
.header-brand {
  font-size: 15px;
  font-weight: 800;
}
.header-brand em {
  font-style: italic;
  color: #e39a62;
  font-weight: 600;
}
.header-sub {
  font-size: 10px;
  letter-spacing: 0.06em;
  color: rgba(243, 236, 221, 0.5);
}

.header-nav {
  display: flex;
  align-items: center;
  gap: 3px;
  padding: 4px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.05);
  overflow-x: auto;
  scrollbar-width: none;
}
.header-nav::-webkit-scrollbar {
  display: none;
}
.nav-link {
  padding: 7px 14px;
  border-radius: 9px;
  font-size: 12.5px;
  font-weight: 600;
  color: rgba(243, 236, 221, 0.66);
  text-decoration: none;
  white-space: nowrap;
  transition: color 0.2s, background 0.2s;
}
.nav-link:hover {
  color: #f3ecdd;
  background: rgba(255, 255, 255, 0.08);
}
.nav-link.active {
  color: #fff;
  background: linear-gradient(135deg, #c9502c, #d96535);
  box-shadow: 0 4px 12px -6px rgba(201, 80, 44, 0.8);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
  flex: none;
}
.header-btn {
  padding: 6px 12px;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 600;
  border: 1px solid rgba(243, 236, 221, 0.18);
  background: transparent;
  color: rgba(243, 236, 221, 0.82);
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.2s;
}
.header-btn:hover {
  background: rgba(255, 255, 255, 0.1);
  color: #fff;
}
.header-btn.danger {
  border-color: rgba(201, 80, 44, 0.45);
  color: #e39a62;
}
.header-btn.danger:hover {
  background: rgba(201, 80, 44, 0.22);
}

.header-user {
  display: flex;
  align-items: center;
  gap: 7px;
}
.user-avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: linear-gradient(135deg, #c9502c, #e39a62);
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  display: grid;
  place-items: center;
}
.user-name {
  font-size: 12px;
  color: rgba(243, 236, 221, 0.82);
  max-width: 110px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.admin-main {
  padding: 26px 28px 48px;
}

@media (max-width: 1080px) {
  .admin-header {
    height: auto;
    min-height: 56px;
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
