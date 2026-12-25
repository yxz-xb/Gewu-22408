<script setup>
import { computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  LayoutDashboard, Building2, Route as RouteIcon, PlayCircle, FileText, NotebookPen, Sparkles,
  UserRound, LogOut, Search, Menu, X, ChevronRight, CalendarDays, ClipboardList, ShieldCheck,
} from 'lucide-vue-next'
import BrandMark from '@/components/BrandMark.vue'
import GlobalSearch from '@/components/GlobalSearch.vue'
import NoteEditorModal from '@/components/NoteEditorModal.vue'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const navGroups = [
  {
    label: '学习',
    items: [
      { title: '学习总览', to: '/', icon: LayoutDashboard },
      { title: '院校库', to: '/schools', icon: Building2 },
      { title: '学习路线', to: '/routes', icon: RouteIcon },
      { title: '视频精讲', to: '/videos', icon: PlayCircle },
      { title: '真题模考', to: '/papers', icon: FileText },
    ],
  },
  {
    label: '沉淀',
    items: [
      { title: '个人笔记', to: '/notes', icon: NotebookPen },
      { title: '我的错题', to: '/wrongs', icon: ClipboardList },
      { title: 'AI 问答', to: '/ai', icon: Sparkles },
    ],
  },
]

const visibleNavGroups = computed(() => {
  if (!auth.isAdmin) return navGroups
  return [
    ...navGroups,
    { label: '管理', items: [{ title: '管理后台', to: '/admin', icon: ShieldCheck }] },
  ]
})

const pageTitle = computed(() => route.meta.title || '学习总览')
const kicker = computed(() => route.meta.kicker || 'Overview')
const parent = computed(() => route.meta.parent || null)

function isActive(to) {
  if (to === '/') return route.path === '/'
  if (route.meta.parent?.to === to) return true
  return route.path === to || route.path.startsWith(to + '/')
}

const daysToExam = computed(() => {
  const target = auth.user?.examDate
  if (!target) return null
  const diff = Math.ceil((new Date(target + 'T00:00:00').getTime() - Date.now()) / 86400000)
  return Math.max(0, diff)
})

function onKeydown(e) {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    ui.openSearch()
  }
}

function logout() {
  auth.logout()
  router.replace('/login')
}

watch(() => route.fullPath, () => ui.toggleMobileNav(false))
onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div class="shell">
    <transition name="fade">
      <div v-if="ui.mobileNavOpen" class="nav-overlay" @click="ui.toggleMobileNav(false)" />
    </transition>

    <aside class="sidebar" :class="{ open: ui.mobileNavOpen }">
      <div class="side-brand">
        <router-link to="/" class="brand-link"><BrandMark dark :size="38" /></router-link>
        <button class="side-close" aria-label="关闭导航" @click="ui.toggleMobileNav(false)"><X :size="18" /></button>
      </div>

      <div class="side-exam">
        <div class="side-exam-top">
          <span class="side-exam-label">备考组合</span>
          <span class="side-exam-code">22408</span>
        </div>
        <div class="side-exam-subjects">
          <span>政治</span><i>·</i><span>英语二</span><i>·</i><span>数学二</span><i>·</i><span>408</span>
        </div>
      </div>

      <nav class="side-nav">
        <div v-for="group in visibleNavGroups" :key="group.label" class="nav-group">
          <div class="nav-label">{{ group.label }}</div>
          <router-link
            v-for="item in group.items" :key="item.to" :to="item.to"
            class="nav-item" :class="{ active: isActive(item.to) }"
          >
            <component :is="item.icon" :size="17" />
            <span>{{ item.title }}</span>
            <i v-if="isActive(item.to)" class="nav-dot" />
          </router-link>
        </div>
      </nav>

      <div class="side-bottom">
        <router-link to="/profile" class="nav-item" :class="{ active: isActive('/profile') }">
          <UserRound :size="17" />
          <span>个人信息</span>
          <i v-if="isActive('/profile')" class="nav-dot" />
        </router-link>

        <div class="side-user">
          <router-link to="/profile" class="side-user-main">
            <span class="avatar" :style="{ background: auth.user?.avatarColor || '#C9502C' }">{{ auth.initial }}</span>
            <span class="side-user-text">
              <span class="side-user-name ellipsis">{{ auth.displayName }}</span>
              <span class="side-user-sub ellipsis">{{ auth.user?.targetSchoolName || '尚未设置目标院校' }}</span>
            </span>
          </router-link>
          <button class="side-logout" title="退出登录" aria-label="退出登录" @click="logout"><LogOut :size="15" /></button>
        </div>
      </div>
    </aside>

    <div class="main-wrap">
      <header class="topbar">
        <div class="topbar-left">
          <button class="menu-btn" aria-label="打开导航" @click="ui.toggleMobileNav()"><Menu :size="20" /></button>
          <div class="crumbs">
            <span class="crumb-kicker">{{ kicker }}</span>
            <div class="crumb-row">
              <template v-if="parent">
                <router-link :to="parent.to" class="crumb-parent">{{ parent.title }}</router-link>
                <ChevronRight :size="13" class="crumb-sep" />
              </template>
              <span class="crumb-current">{{ pageTitle }}</span>
            </div>
          </div>
        </div>
        <div class="topbar-right">
          <button class="search-pill" @click="ui.openSearch()">
            <Search :size="16" />
            <span>搜索院校、真题、笔记…</span>
            <span class="kbd">Ctrl K</span>
          </button>
          <div v-if="daysToExam !== null" class="countdown-pill" title="距离目标初试日">
            <CalendarDays :size="15" />
            <span>距目标 <b class="latin">{{ daysToExam }}</b> 天</span>
          </div>
          <router-link to="/profile" class="top-avatar" :style="{ background: auth.user?.avatarColor || '#C9502C' }" title="个人信息">
            {{ auth.initial }}
          </router-link>
        </div>
      </header>

      <main class="main-content">
        <router-view v-slot="{ Component, route: r }">
          <transition name="fade" mode="out-in">
            <component :is="Component" :key="r.fullPath" />
          </transition>
        </router-view>
      </main>
    </div>

    <GlobalSearch />
    <NoteEditorModal />
  </div>
</template>

<style scoped>
.shell { min-height: 100vh; }

/* ---------------- Sidebar ---------------- */
.sidebar {
  position: fixed;
  inset: 0 auto 0 0;
  width: var(--sidebar-w);
  z-index: 60;
  display: flex;
  flex-direction: column;
  padding: 24px 16px 18px;
  color: #f4efe2;
  background:
    radial-gradient(300px 220px at 100% 0%, rgba(201, 79, 45, 0.16), transparent 70%),
    linear-gradient(180deg, #182d27 0%, #111d19 100%);
  border-right: 1px solid rgba(246, 240, 227, 0.07);
  box-shadow:
    10px 0 34px -28px rgba(10, 20, 17, 0.7),
    inset -1px 0 0 rgba(255, 255, 255, 0.03);
  overflow-y: auto;
  overflow-x: hidden;
}
.sidebar::before {
  content: "";
  position: absolute;
  inset: 0;
  pointer-events: none;
  background-image: linear-gradient(rgba(244, 239, 226, 0.03) 1px, transparent 1px);
  background-size: 100% 44px;
  mask-image: linear-gradient(180deg, black, transparent 70%);
}
.sidebar > * { position: relative; z-index: 1; }
.side-brand { display: flex; align-items: center; justify-content: space-between; padding: 2px 8px 0; }
.brand-link { display: inline-flex; }
.side-brand :deep(.brand-name) { font-size: 18px; gap: 5px; white-space: nowrap; }
.side-brand :deep(.brand-num) { font-size: 17px; }
.side-brand :deep(.brand-sub) { font-size: 9.5px; letter-spacing: 0.01em; white-space: nowrap; margin-top: 2px; }
.side-close { display: none; color: rgba(244, 239, 226, 0.7); width: 34px; height: 34px; border-radius: 9px; align-items: center; justify-content: center; }
.side-close:hover { background: rgba(255, 255, 255, 0.08); }

.side-exam {
  margin: 22px 2px 14px;
  padding: 14px 16px;
  border-radius: 14px;
  background: linear-gradient(145deg, rgba(246, 240, 227, 0.08), rgba(246, 240, 227, 0.04));
  border: 1px solid rgba(246, 240, 227, 0.1);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07), 0 10px 20px -18px rgba(0, 0, 0, 0.7);
}
.side-exam-top { display: flex; align-items: baseline; justify-content: space-between; }
.side-exam-label { font-size: 10.5px; letter-spacing: 0.12em; color: rgba(244, 239, 226, 0.5); }
.side-exam-code { font-family: var(--font-display); font-style: italic; font-size: 22px; font-weight: 600; color: #e6a36a; text-shadow: 0 4px 12px rgba(230, 163, 106, 0.25); }
.side-exam-subjects { display: flex; align-items: center; gap: 5px; margin-top: 5px; font-size: 11px; color: rgba(244, 239, 226, 0.78); letter-spacing: 0.01em; white-space: nowrap; overflow: hidden; }
.side-exam-subjects span { flex: none; white-space: nowrap; }
.side-exam-subjects i { flex: none; font-style: normal; color: rgba(244, 239, 226, 0.28); }

.side-nav { flex: 1; margin-top: 18px; }
.nav-group + .nav-group { margin-top: 24px; }
.nav-label { padding: 0 12px 10px; font-size: 10px; font-weight: 700; letter-spacing: 0.18em; color: rgba(244, 239, 226, 0.34); }
.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 11px;
  height: 44px;
  padding: 0 14px;
  margin-bottom: 6px;
  border-radius: 11px;
  font-size: 13.5px;
  font-weight: 500;
  color: rgba(244, 239, 226, 0.7);
  transition: background 0.2s, color 0.2s, transform 0.22s var(--ease), box-shadow 0.22s;
}
.nav-group .nav-item:last-child { margin-bottom: 0; }
.nav-item svg { flex: none; opacity: 0.8; }
.nav-item:hover { background: rgba(246, 240, 227, 0.075); color: #fff8ec; transform: translateX(2px); }
.nav-item.active {
  background: linear-gradient(180deg, #fcf7eb 0%, #f1ead9 100%);
  color: #17211e;
  font-weight: 700;
  box-shadow:
    0 10px 22px -14px rgba(0, 0, 0, 0.7),
    inset 0 1px 0 rgba(255, 255, 255, 0.9),
    inset 0 -2px 0 rgba(23, 33, 30, 0.08);
}
.nav-item.active svg { opacity: 1; color: var(--primary); }
.nav-dot { margin-left: auto; width: 6px; height: 6px; border-radius: 50%; background: var(--primary); box-shadow: 0 0 0 3px rgba(201, 79, 45, 0.16); }

.side-bottom { margin-top: 20px; padding-top: 16px; border-top: 1px solid rgba(246, 240, 227, 0.09); }
.side-bottom > .nav-item { color: rgba(244, 239, 226, 0.7); }
.side-bottom > .nav-item.active { color: #17211e; font-weight: 700; }
.side-user {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 12px;
  padding: 11px 10px 11px 12px;
  border-radius: 13px;
  background: linear-gradient(145deg, rgba(246, 240, 227, 0.09), rgba(246, 240, 227, 0.045));
  border: 1px solid rgba(246, 240, 227, 0.09);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07), 0 10px 20px -18px rgba(0, 0, 0, 0.65);
}
.side-user-main { display: flex; align-items: center; gap: 9px; flex: 1; min-width: 0; }
.avatar {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  color: #fff8ef;
  font-family: var(--font-serif);
  font-weight: 700;
  font-size: 14px;
  flex: none;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.25), 0 8px 14px -10px rgba(0, 0, 0, 0.65);
}
.side-user-text { display: flex; flex-direction: column; min-width: 0; gap: 1px; }
.side-user-name { font-size: 12.5px; font-weight: 600; color: #f8f2e6; }
.side-user-sub { font-size: 10.5px; color: rgba(244, 239, 226, 0.46); }
.side-logout {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  color: rgba(244, 239, 226, 0.5);
  flex: none;
  transition: background 0.2s, color 0.2s;
}
.side-logout:hover { background: rgba(246, 240, 227, 0.1); color: #ffd2c2; }

/* ---------------- Main ---------------- */
.main-wrap { margin-left: var(--sidebar-w); min-height: 100vh; display: flex; flex-direction: column; }
.topbar {
  position: sticky;
  top: 0;
  z-index: 40;
  height: var(--topbar-h);
  padding: 0 32px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  background: rgba(245, 242, 233, 0.86);
  backdrop-filter: blur(18px) saturate(1.05);
  border-bottom: 1px solid rgba(208, 199, 182, 0.55);
  box-shadow: 0 10px 26px -26px rgba(23, 33, 30, 0.45);
}
.topbar-left { display: flex; align-items: center; gap: 12px; min-width: 0; }
.menu-btn { display: none; width: 38px; height: 38px; border-radius: 10px; align-items: center; justify-content: center; color: var(--ink-2); background: var(--surface); border: 1px solid var(--line); }
.crumbs { display: flex; flex-direction: column; gap: 0; min-width: 0; }
.crumb-kicker { font-family: var(--font-latin); font-size: 9.5px; font-weight: 700; letter-spacing: 0.16em; text-transform: uppercase; color: var(--primary); }
.crumb-row { display: flex; align-items: center; gap: 5px; font-size: 14px; }
.crumb-parent { color: var(--ink-3); }
.crumb-parent:hover { color: var(--ink); }
.crumb-sep { color: var(--muted); }
.crumb-current { font-family: var(--font-serif); font-weight: 700; font-size: 16px; color: var(--ink); letter-spacing: -0.01em; }
.topbar-right { display: flex; align-items: center; gap: 10px; }
.countdown-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 38px;
  padding: 0 12px;
  border-radius: 10px;
  background: var(--surface);
  border: 1px solid var(--line);
  font-size: 12px;
  color: var(--ink-2);
  white-space: nowrap;
}
.countdown-pill svg { color: var(--primary); }
.countdown-pill b { font-weight: 800; color: var(--ink); }
.top-avatar {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  color: #fff8ef;
  font-family: var(--font-serif);
  font-weight: 700;
  font-size: 14px;
  box-shadow: 0 8px 16px -12px rgba(23, 33, 30, 0.55);
}
.main-content { flex: 1; min-width: 0; }
.nav-overlay { display: none; }

@media (max-width: 1180px) {
  .topbar { padding: 0 24px; }
}
@media (max-width: 1024px) {
  .sidebar { transform: translateX(-105%); transition: transform 0.32s var(--ease); box-shadow: 20px 0 50px rgba(0, 0, 0, 0.3); }
  .sidebar.open { transform: translateX(0); }
  .side-close { display: inline-flex; }
  .main-wrap { margin-left: 0; }
  .menu-btn { display: inline-flex; }
  .nav-overlay { display: block; position: fixed; inset: 0; z-index: 55; background: rgba(14, 25, 22, 0.45); backdrop-filter: blur(3px); }
}
@media (max-width: 720px) {
  .topbar { padding: 0 16px; height: 60px; }
  .countdown-pill { display: none; }
  .crumb-kicker { display: none; }
}
</style>
