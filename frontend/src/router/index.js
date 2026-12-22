import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { pinia } from '@/stores'

const routes = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { public: true, title: '登录' },
  },
  {
    path: '/',
    component: () => import('@/layouts/MainLayout.vue'),
    children: [
      { path: '', name: 'dashboard', component: () => import('@/views/DashboardView.vue'), meta: { title: '学习总览', kicker: 'Overview' } },
      { path: 'schools', name: 'schools', component: () => import('@/views/SchoolsView.vue'), meta: { title: '院校库', kicker: 'Schools' } },
      { path: 'routes', name: 'routes', component: () => import('@/views/RoutesView.vue'), meta: { title: '学习路线', kicker: 'Roadmap' } },
      { path: 'routes/:trackId', name: 'route-detail', component: () => import('@/views/RouteDetailView.vue'), meta: { title: '路线详情', kicker: 'Roadmap', parent: { title: '学习路线', to: '/routes' } } },
      { path: 'videos', name: 'videos', component: () => import('@/views/VideosView.vue'), meta: { title: '视频精讲', kicker: 'Lectures' } },
      { path: 'videos/:id', name: 'video-detail', component: () => import('@/views/VideoDetailView.vue'), meta: { title: '精讲课堂', kicker: 'Lectures', parent: { title: '视频精讲', to: '/videos' } } },
      { path: 'papers', name: 'papers', component: () => import('@/views/PapersView.vue'), meta: { title: '真题模考', kicker: 'Past Papers' } },
      { path: 'papers/:paperId/practice', name: 'practice', component: () => import('@/views/PracticeView.vue'), meta: { title: '答题中', kicker: 'Practice', parent: { title: '真题模考', to: '/papers' } } },
      { path: 'attempts/:attemptId', name: 'attempt', component: () => import('@/views/AttemptView.vue'), meta: { title: '做题报告', kicker: 'Report', parent: { title: '真题模考', to: '/papers' } } },
      { path: 'notes', name: 'notes', component: () => import('@/views/NotesView.vue'), meta: { title: '个人笔记', kicker: 'Notes' } },
      { path: 'wrongs', name: 'wrongs', component: () => import('@/views/WrongsView.vue'), meta: { title: '我的错题', kicker: 'Wrong Book' } },
      { path: 'wrongs/:questionId/redo', name: 'wrong-redo', component: () => import('@/views/WrongRedoView.vue'), meta: { title: '错题重做', kicker: 'Wrong Book', parent: { title: '我的错题', to: '/wrongs' } } },
      { path: 'ai', name: 'ai', component: () => import('@/views/AiTutorView.vue'), meta: { title: 'AI 问答', kicker: 'AI Tutor' } },
      { path: 'profile', name: 'profile', component: () => import('@/views/ProfileView.vue'), meta: { title: '个人信息', kicker: 'Profile' } },
    ],
  },
  {
    path: '/admin',
    component: () => import('@/layouts/AdminLayout.vue'),
    meta: { admin: true },
    children: [
      { path: '', name: 'admin', component: () => import('@/views/AdminView.vue'), meta: { title: '运营概览', admin: true } },
      { path: 'schools', name: 'admin-schools', component: () => import('@/views/admin/SchoolsAdmin.vue'), meta: { title: '院校分数线', admin: true } },
      { path: 'papers', name: 'admin-papers', component: () => import('@/views/admin/PapersAdmin.vue'), meta: { title: '题库管理', admin: true } },
      { path: 'videos', name: 'admin-videos', component: () => import('@/views/admin/VideosAdmin.vue'), meta: { title: '视频管理', admin: true } },
      { path: 'users', name: 'admin-users', component: () => import('@/views/admin/UsersAdmin.vue'), meta: { title: '用户管理', admin: true } },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) return savedPosition
    if (to.hash) return { el: to.hash, top: 90, behavior: 'smooth' }
    return { top: 0 }
  },
})

router.beforeEach(async (to) => {
  const auth = useAuthStore(pinia)
  if (!auth.ready) await auth.bootstrap()
  if (to.meta.public) {
    if (auth.isLoggedIn && to.name === 'login') return { path: '/' }
    return true
  }
  if (!auth.isLoggedIn) {
    return { path: '/login', query: to.fullPath !== '/' ? { redirect: to.fullPath } : {} }
  }
  if (to.meta.admin && !auth.isAdmin) {
    return { path: '/' }
  }
  return true
})

router.afterEach((to) => {
  const title = to.meta.title ? `${to.meta.title} · 格物 22408` : '格物 22408 · 计算机考研全科学习平台'
  document.title = title
})

export default router
