<script setup>
import { ref, computed, onMounted } from 'vue'
import {
  Search,
  Loader2,
  ShieldCheck,
  UserRound,
  RefreshCw,
  Users as UsersIcon,
  Crown,
  GraduationCap,
} from 'lucide-vue-next'
import api from '@/api'
import { useUiStore } from '@/stores/ui'
import { useAuthStore } from '@/stores/auth'

const emit = defineEmits(['changed'])
const ui = useUiStore()
const auth = useAuthStore()

const users = ref([])
const loading = ref(true)
const refreshing = ref(false)
const q = ref('')
const role = ref('')
const changingId = ref('')

const adminCount = computed(() => users.value.filter((u) => u.role === 'admin').length)
const demoCount = computed(() => users.value.filter((u) => u.isDemo).length)

const roleFilters = [
  { value: '', label: '全部角色' },
  { value: 'admin', label: '管理员' },
  { value: 'user', label: '普通用户' },
]

async function load(silent = false) {
  if (silent) refreshing.value = true
  else loading.value = true
  try {
    const res = await api.get('/admin/users', { q: q.value, role: role.value, limit: 200 })
    users.value = res.items || []
  } catch (e) {
    ui.toast(e.message || '用户加载失败', 'error')
  } finally {
    loading.value = false
    refreshing.value = false
  }
}

function fmtTime(t) {
  return (t || '').replace('T', ' ').slice(0, 16) || '—'
}

async function toggleRole(u) {
  const next = u.role === 'admin' ? 'user' : 'admin'
  const verb = next === 'admin' ? '设为管理员' : '降为普通用户'
  if (!window.confirm(`确定将「${u.name || u.studentId}」${verb}吗？`)) return
  changingId.value = u.id
  try {
    const res = await api.patch(`/admin/users/${u.id}`, { role: next })
    u.role = res.user.role
    if (u.id === auth.user?.id && res.user) auth.setUser({ ...auth.user, ...res.user })
    ui.toast('角色已更新')
    emit('changed')
  } catch (e) {
    ui.toast(e.message || '操作失败', 'error')
  } finally {
    changingId.value = ''
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="admin-stats">
      <div class="admin-stat">
        <span class="admin-stat-ico primary"><UsersIcon :size="18" /></span>
        <div>
          <small>用户总数</small>
          <b>{{ users.length }}</b>
          <em>当前筛选结果</em>
        </div>
      </div>
      <div class="admin-stat">
        <span class="admin-stat-ico gold"><Crown :size="18" /></span>
        <div>
          <small>管理员</small>
          <b>{{ adminCount }}</b>
          <em>可进入管理后台</em>
        </div>
      </div>
      <div class="admin-stat">
        <span class="admin-stat-ico green"><GraduationCap :size="18" /></span>
        <div>
          <small>演示账号</small>
          <b>{{ demoCount }}</b>
          <em>仅供体验演示</em>
        </div>
      </div>
    </div>

    <div class="admin-card">
      <div class="admin-toolbar">
        <div class="admin-search">
          <Search :size="14" />
          <input v-model="q" placeholder="搜索学号 / 姓名 / 学校" @keyup.enter="load()" />
        </div>
        <button
          v-for="f in roleFilters"
          :key="f.value"
          class="admin-chip"
          :class="{ active: role === f.value }"
          @click="((role = f.value), load())"
        >
          {{ f.label }}
        </button>
        <button class="admin-btn sm" :disabled="refreshing" @click="load(true)">
          <RefreshCw :size="12" :class="{ spin: refreshing }" /> 刷新
        </button>
        <span class="admin-toolbar-tip">当前共 {{ users.length }} 位用户</span>
      </div>

      <div v-if="loading" class="admin-state"><Loader2 :size="18" class="spin" /> 正在加载用户…</div>
      <div v-else-if="!users.length" class="admin-state">
        <b>没有匹配的用户</b>
        换个关键词或角色筛选试试
      </div>
      <div v-else class="admin-table-wrap">
        <table class="admin-table">
          <thead>
            <tr>
              <th>用户</th>
              <th>学号</th>
              <th>学校</th>
              <th>角色</th>
              <th>学习数据</th>
              <th>注册时间</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="u in users" :key="u.id">
              <td>
                <b class="cell-title">
                  {{ u.name || '未命名' }}
                  <span v-if="u.isDemo" class="admin-badge gold">演示</span>
                </b>
                <small class="cell-sub">{{ u.id }}</small>
              </td>
              <td>{{ u.studentId || '—' }}</td>
              <td>{{ u.school || '—' }}</td>
              <td>
                <span class="admin-badge" :class="u.role === 'admin' ? 'primary' : ''">
                  <ShieldCheck v-if="u.role === 'admin'" :size="11" />
                  <UserRound v-else :size="11" />
                  {{ u.role === 'admin' ? '管理员' : '普通用户' }}
                </span>
              </td>
              <td>
                <span class="admin-badge">笔记 {{ u.stats?.notes ?? 0 }}</span>
                <span class="admin-badge" style="margin-left: 4px">生词 {{ u.stats?.vocab ?? 0 }}</span>
              </td>
              <td class="time-cell">{{ fmtTime(u.createdAt) }}</td>
              <td class="cell-ops">
                <button
                  class="admin-btn sm"
                  :class="{ danger: u.role === 'admin' }"
                  :disabled="u.id === auth.user?.id || changingId === u.id"
                  :title="u.id === auth.user?.id ? '不能修改自己的角色' : ''"
                  @click="toggleRole(u)"
                >
                  <Loader2 v-if="changingId === u.id" :size="12" class="spin" />
                  {{ u.role === 'admin' ? '降为普通用户' : '设为管理员' }}
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.time-cell {
  color: var(--muted);
  font-size: 11.5px;
  white-space: nowrap;
}
</style>
