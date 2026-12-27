<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import {
  UserRound, Target, CalendarDays, Clock3, Flame, BookOpen, FileText, NotebookPen, BookMarked,
  Save, Download, LogOut, Loader2, GraduationCap, Bell, Volume2, Timer, Palette, AlertCircle, Check,
  Trophy, Sparkles, Route as RouteIcon, ShieldCheck, ChevronRight, IdCard, KeyRound,
} from 'lucide-vue-next'
import api from '@/api'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'
import { SUBJECT_ORDER, subjectMeta } from '@/utils/subjects'
import { downloadJson, formatDate, formatMinutes, percent, todayStr } from '@/utils/format'
import ProgressRing from '@/components/ProgressRing.vue'
import SubjectBadge from '@/components/SubjectBadge.vue'

const router = useRouter()
const auth = useAuthStore()
const ui = useUiStore()

const loading = ref(true)
const error = ref('')
const saving = ref(false)
const exporting = ref(false)
const dirty = ref(false)
const schools = ref([])
const stats = ref({})
const subjects = ref([])
const daysToExam = ref(0)
const savedAt = ref('')

// 改密
const pwdOpen = ref(false)
const pwdForm = reactive({ oldPassword: '', newPassword: '', confirm: '' })
const pwdSaving = ref(false)

const COLORS = ['#C9502C', '#2E6B57', '#3D5A80', '#B8832C', '#8A5A9E', '#A8583E']

const form = reactive({
  name: '', school: '', bio: '', avatarColor: '#C9502C',
  targetSchoolId: '', targetMajor: '', examYear: 2028, examDate: '2027-12-25',
  dailyGoalMinutes: 300, weeklyGoalQuestions: 120,
  preferences: { emailReminder: true, sound: false, showTimer: true },
})

const user = computed(() => auth.user || {})
const goalPercent = computed(() => Math.min(100, Math.round((Number(stats.value.weekMinutes || 0) / Math.max(1, Number(form.dailyGoalMinutes) * 7)) * 100)))

function markDirty() { dirty.value = true }

function applyUser(u) {
  form.name = u.name || ''
  form.school = u.school || ''
  form.bio = u.bio || ''
  form.avatarColor = u.avatarColor || '#C9502C'
  form.targetSchoolId = u.targetSchoolId || ''
  form.targetMajor = u.targetMajor || ''
  form.examYear = u.examYear || 2028
  form.examDate = u.examDate || '2027-12-25'
  form.dailyGoalMinutes = u.dailyGoalMinutes || 300
  form.weeklyGoalQuestions = u.weeklyGoalQuestions || 120
  form.preferences = { emailReminder: true, sound: false, showTimer: true, ...(u.preferences || {}) }
  dirty.value = false
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [me, dash, schoolRes] = await Promise.all([
      api.get('/auth/me'),
      api.get('/dashboard'),
      api.get('/schools', { sort: 'name' }).catch(() => ({ items: [] })),
    ])
    auth.setUser(me)
    applyUser(me)
    stats.value = { ...(me.stats || {}), ...(dash.stats || {}), weekMinutes: dash.stats?.weekMinutes || 0, studyDays: dash.stats?.studyDays || 0, streak: dash.stats?.streak || 0, totalMinutes: dash.stats?.totalMinutes || 0, completedVideos: dash.stats?.completedVideos || 0, routeDone: dash.stats?.routeDone || 0 }
    subjects.value = dash.subjects || []
    daysToExam.value = dash.daysToExam || 0
    schools.value = schoolRes.items || []
    savedAt.value = me.updatedAt || ''
  } catch (e) {
    error.value = e.message || '个人信息加载失败'
  } finally {
    loading.value = false
  }
}

async function save() {
  if (saving.value) return
  if (!form.name.trim()) {
    ui.toast('昵称不能为空', 'error')
    return
  }
  if (!form.examDate) {
    ui.toast('请选择目标初试日期', 'error')
    return
  }
  saving.value = true
  try {
    const res = await api.put('/profile', {
      name: form.name.trim(), school: form.school.trim(), bio: form.bio, avatarColor: form.avatarColor,
      targetSchoolId: form.targetSchoolId, targetMajor: form.targetMajor,
      examYear: Number(form.examYear), examDate: form.examDate,
      dailyGoalMinutes: Number(form.dailyGoalMinutes), weeklyGoalQuestions: Number(form.weeklyGoalQuestions),
      preferences: { ...form.preferences },
    })
    auth.setUser(res)
    stats.value = { ...stats.value, ...(res.stats || {}) }
    savedAt.value = res.updatedAt || new Date().toISOString()
    dirty.value = false
    const target = new Date(form.examDate + 'T00:00:00')
    daysToExam.value = Math.max(0, Math.ceil((target.getTime() - Date.now()) / 86400000))
    ui.toast('个人信息已保存')
  } catch (e) {
    ui.toast(e.message || '保存失败，请稍后重试', 'error')
  } finally {
    saving.value = false
  }
}

async function exportData() {
  if (exporting.value) return
  exporting.value = true
  try {
    const data = await api.get('/profile/export')
    downloadJson(data, `gewu22408-${(user.value.name || 'me').replace(/\s+/g, '')}-${todayStr()}.json`)
    ui.toast('学习数据已导出为 JSON 文件')
  } catch (e) {
    ui.toast(e.message || '导出失败', 'error')
  } finally {
    exporting.value = false
  }
}

function logout() {
  auth.logout()
  router.replace('/login')
}

async function changePassword() {
  if (pwdSaving.value) return
  if (!pwdForm.oldPassword || !pwdForm.newPassword) {
    ui.toast('请填写原密码和新密码', 'error')
    return
  }
  if (pwdForm.newPassword.length < 6) {
    ui.toast('新密码至少 6 位', 'error')
    return
  }
  if (pwdForm.newPassword !== pwdForm.confirm) {
    ui.toast('两次输入的新密码不一致', 'error')
    return
  }
  pwdSaving.value = true
  try {
    const res = await api.post('/profile/password', {
      oldPassword: pwdForm.oldPassword,
      newPassword: pwdForm.newPassword,
    })
    // 改密后旧 token 全部失效，用新 token 重登
    if (res?.token) auth.setSession({ token: res.token, user: auth.user })
    pwdOpen.value = false
    pwdForm.oldPassword = pwdForm.newPassword = pwdForm.confirm = ''
    ui.toast('密码已修改，旧登录已失效')
  } catch (e) {
    ui.toast(e.message || '修改密码失败', 'error')
  } finally {
    pwdSaving.value = false
  }
}

function onBeforeUnload(e) {
  if (dirty.value) {
    e.preventDefault()
    e.returnValue = ''
  }
}

onMounted(() => {
  load()
  window.addEventListener('beforeunload', onBeforeUnload)
})
onBeforeUnmount(() => window.removeEventListener('beforeunload', onBeforeUnload))
</script>

<template>
  <div class="page profile-page">
    <div class="page-head">
      <div>
        <div class="kicker">PROFILE · 学习档案</div>
        <h1>个人信息</h1>
        <p class="lead">管理你的目标院校、初试日期与每日学习目标。你的做题记录、笔记与生词本都会保存在个人账号下，可随时导出。</p>
      </div>
      <div class="head-actions">
        <span v-if="dirty" class="dirty-tip"><i class="dot" /> 有未保存的修改</span>
        <button class="btn btn-soft" :disabled="exporting" @click="exportData">
          <Loader2 v-if="exporting" :size="15" class="spin" /><Download v-else :size="15" /> 导出学习数据
        </button>
        <button class="btn btn-primary" :disabled="saving || !dirty" @click="save">
          <Loader2 v-if="saving" :size="15" class="spin" /><Save v-else :size="15" /> {{ saving ? '保存中…' : '保存修改' }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="profile-skeleton">
      <div class="skeleton" style="height: 560px; border-radius: 24px" />
      <div class="skeleton" style="height: 560px; border-radius: 24px" />
    </div>

    <div v-else-if="error" class="card card-pad">
      <div class="empty-state">
        <AlertCircle :size="28" />
        <h4>个人信息暂时无法加载</h4>
        <p>{{ error }}</p>
        <button class="btn btn-primary" @click="load">重新加载</button>
      </div>
    </div>

    <div v-else class="profile-grid">
      <!-- Left summary -->
      <aside class="profile-summary">
        <div class="ps-card card">
          <div class="ps-top">
            <span class="ps-avatar" :style="{ background: form.avatarColor }">{{ (form.name || '同').slice(0, 1) }}</span>
            <div class="ps-id">
              <h2>{{ form.name || '同学' }}</h2>
              <div class="ps-school"><GraduationCap :size="13" /> {{ form.school || '未填写学校' }}<span v-if="user.studentId" class="ps-sid">学号 {{ user.studentId }}</span></div>
              <div class="ps-badges">
                <span class="tag solid-primary"><Sparkles :size="11" /> 22408 备考中</span>
                <span v-if="user.isDemo" class="tag">演示账号</span>
              </div>
            </div>
          </div>
          <p class="ps-bio">{{ form.bio || '这个人很认真，还没有写下简介。' }}</p>

          <div class="ps-target">
            <div class="ps-target-row">
              <span><Target :size="14" /> 目标院校</span>
              <b>{{ user.targetSchoolName || '尚未设置' }}</b>
            </div>
            <div class="ps-target-row">
              <span><GraduationCap :size="14" /> 目标专业</span>
              <b>{{ user.targetMajor || '尚未设置' }}</b>
            </div>
            <div class="ps-target-row">
              <span><CalendarDays :size="14" /> 初试日期</span>
              <b>{{ form.examDate || '—' }} <em v-if="daysToExam">· 还有 {{ daysToExam }} 天</em></b>
            </div>
            <div class="ps-target-row">
              <span><Clock3 :size="14" /> 每日目标</span>
              <b>{{ form.dailyGoalMinutes }} 分钟</b>
            </div>
          </div>

          <div class="ps-goal">
            <div class="row-between">
              <span>本周学习投入</span>
              <b class="latin">{{ formatMinutes(stats.weekMinutes || 0) }} / {{ Math.round(form.dailyGoalMinutes * 7 / 60) }} 小时</b>
            </div>
            <div class="progress-track mt-8"><span class="progress-fill" :style="{ width: goalPercent + '%', background: 'var(--primary)' }" /></div>
          </div>
        </div>

        <div class="ps-card card card-pad">
          <div class="kicker no-line">LEARNING SNAPSHOT</div>
          <h3 class="ps-title">学习数据</h3>
          <div class="stat-grid">
            <div><span class="sg-ico"><Flame :size="16" /></span><b class="display">{{ stats.streak ?? 0 }}</b><small>连续学习天数</small></div>
            <div><span class="sg-ico"><Clock3 :size="16" /></span><b class="display">{{ Math.round((stats.totalMinutes || 0) / 60) }}<i>h</i></b><small>累计学习时长</small></div>
            <div><span class="sg-ico"><FileText :size="16" /></span><b class="display">{{ stats.questionsDone ?? 0 }}</b><small>累计做题数</small></div>
            <div><span class="sg-ico"><Trophy :size="16" /></span><b class="display">{{ percent(stats.accuracy || 0) }}</b><small>整体正确率</small></div>
            <div><span class="sg-ico"><NotebookPen :size="16" /></span><b class="display">{{ stats.notesCount ?? 0 }}</b><small>个人笔记</small></div>
            <div><span class="sg-ico"><BookMarked :size="16" /></span><b class="display">{{ stats.vocabCount ?? 0 }}</b><small>生词本词汇</small></div>
          </div>
          <div class="ps-subjects" v-if="subjects.length">
            <div v-for="s in subjects" :key="s.id" class="ps-subject">
              <div class="row-between">
                <span class="row gap-8"><i class="dot" :style="{ background: subjectMeta(s.id).color }" /> {{ subjectMeta(s.id).short }}</span>
                <b class="latin">{{ s.progress }}%</b>
              </div>
              <div class="progress-track"><span class="progress-fill" :style="{ width: s.progress + '%', background: subjectMeta(s.id).color }" /></div>
            </div>
          </div>
          <div class="ps-foot">
            <ShieldCheck :size="14" />
            <span>做题记录、笔记、生词本与目标设置均保存在你的个人账号下。</span>
          </div>
        </div>
      </aside>

      <!-- Right form -->
      <div class="profile-form">
        <section class="card card-pad form-card">
          <div class="fc-head">
            <span class="fc-ico"><UserRound :size="18" /></span>
            <div><h3>基本信息</h3><p>用于登录后的称呼与个人主页展示</p></div>
          </div>
          <div class="form-grid">
            <div class="field">
              <label>昵称</label>
              <input v-model="form.name" class="input" maxlength="20" placeholder="怎么称呼你？" @input="markDirty" />
            </div>
            <div class="field">
              <label><GraduationCap :size="13" /> 所在学校</label>
              <input v-model="form.school" class="input" maxlength="30" placeholder="例如：华中科技大学" @input="markDirty" />
            </div>
            <div class="field">
              <label><IdCard :size="13" /> 学号（登录账号）</label>
              <input :value="user.studentId" class="input latin-input" disabled />
            </div>
            <div class="field span-2">
              <label>个人简介</label>
              <textarea v-model="form.bio" class="textarea" rows="3" maxlength="200" placeholder="写一句给自己的备考宣言…" @input="markDirty" />
              <span class="field-hint">{{ form.bio.length }} / 200</span>
            </div>
            <div class="field span-2">
              <label><Palette :size="13" /> 头像颜色</label>
              <div class="color-row">
                <button v-for="c in COLORS" :key="c" class="color-dot" :class="{ active: form.avatarColor === c }" :style="{ background: c }" :aria-label="`选择颜色 ${c}`" @click="form.avatarColor = c; markDirty()">
                  <Check v-if="form.avatarColor === c" :size="14" />
                </button>
                <span class="color-preview" :style="{ background: form.avatarColor }">{{ (form.name || '同').slice(0, 1) }}</span>
                <span class="small muted">头像由昵称首字与所选颜色自动生成</span>
              </div>
            </div>
          </div>
        </section>

        <section class="card card-pad form-card">
          <div class="fc-head">
            <span class="fc-ico green"><Target :size="18" /></span>
            <div><h3>目标设置</h3><p>用于学习总览倒计时、院校差距与 AI 学习建议</p></div>
          </div>
          <div class="form-grid">
            <div class="field span-2">
              <label>目标院校</label>
              <select v-model="form.targetSchoolId" class="select" @change="markDirty">
                <option value="">暂未设置目标院校</option>
                <option v-for="s in schools" :key="s.id" :value="s.id">{{ s.name }} · {{ s.province }} · {{ s.level }} · {{ s.latestYear || 2026 }} 复试线 {{ s.latestScore ?? s.score2026 }}</option>
              </select>
              <span class="field-hint">目标院校会同步显示在侧边栏与学习总览；也可以在「院校库」中随时更改。</span>
            </div>
            <div class="field">
              <label>报考专业 / 方向</label>
              <input v-model="form.targetMajor" class="input" maxlength="60" placeholder="例如：计算机技术（085404）" @input="markDirty" />
            </div>
            <div class="field">
              <label>目标入学年份</label>
              <select v-model.number="form.examYear" class="select" @change="markDirty">
                <option v-for="y in [2027, 2028, 2029, 2030]" :key="y" :value="y">{{ y }} 级</option>
              </select>
            </div>
            <div class="field">
              <label><CalendarDays :size="13" /> 目标初试日期</label>
              <input v-model="form.examDate" type="date" class="input" @change="markDirty" />
            </div>
            <div class="field">
              <label><Clock3 :size="13" /> 每日学习目标（分钟）</label>
              <input v-model.number="form.dailyGoalMinutes" type="number" min="30" max="900" step="15" class="input" @input="markDirty" />
            </div>
            <div class="field">
              <label><Trophy :size="13" /> 每周做题目标（题）</label>
              <input v-model.number="form.weeklyGoalQuestions" type="number" min="10" max="1000" step="10" class="input" @input="markDirty" />
            </div>
          </div>
        </section>

        <section class="card card-pad form-card">
          <div class="fc-head">
            <span class="fc-ico gold"><Bell :size="18" /></span>
            <div><h3>偏好设置</h3><p>控制学习提醒与答题体验</p></div>
          </div>
          <div class="toggle-list">
            <div class="toggle-item">
              <span class="ti-ico"><Bell :size="17" /></span>
              <div class="ti-main"><b>学习提醒</b><p>每日计划未完成时，在总览页给出提醒</p></div>
              <button class="switch" :class="{ on: form.preferences.emailReminder }" role="switch" :aria-checked="form.preferences.emailReminder" @click="form.preferences.emailReminder = !form.preferences.emailReminder; markDirty()"><i /></button>
            </div>
            <div class="toggle-item">
              <span class="ti-ico"><Volume2 :size="17" /></span>
              <div class="ti-main"><b>提示音</b><p>提交答案、完成计划时播放轻提示音（浏览器需允许声音）</p></div>
              <button class="switch" :class="{ on: form.preferences.sound }" role="switch" :aria-checked="form.preferences.sound" @click="form.preferences.sound = !form.preferences.sound; markDirty()"><i /></button>
            </div>
            <div class="toggle-item">
              <span class="ti-ico"><Timer :size="17" /></span>
              <div class="ti-main"><b>答题计时显示</b><p>做题时在顶部持续显示计时器与剩余时间提醒</p></div>
              <button class="switch" :class="{ on: form.preferences.showTimer }" role="switch" :aria-checked="form.preferences.showTimer" @click="form.preferences.showTimer = !form.preferences.showTimer; markDirty()"><i /></button>
            </div>
          </div>
        </section>

        <section class="card card-pad form-card account-card">
          <div class="fc-head">
            <span class="fc-ico blue"><ShieldCheck :size="18" /></span>
            <div><h3>数据与账号</h3><p>你的数据可以随时导出；退出登录不会删除任何学习记录</p></div>
          </div>
          <div class="account-actions">
            <button class="account-item" :disabled="exporting" @click="exportData">
              <span class="ai-ico"><Download :size="18" /></span>
              <span class="ai-main"><b>导出全部学习数据</b><small>个人信息、做题记录、笔记、生词本、进度与错题（JSON）</small></span>
              <ChevronRight :size="16" />
            </button>
            <button class="account-item" @click="router.push('/notes?tab=vocab')">
              <span class="ai-ico"><BookMarked :size="18" /></span>
              <span class="ai-main"><b>打开生词本</b><small>复习英语阅读中收藏的词汇</small></span>
              <ChevronRight :size="16" />
            </button>
            <button class="account-item" @click="pwdOpen = !pwdOpen">
              <span class="ai-ico"><KeyRound :size="18" /></span>
              <span class="ai-main"><b>修改登录密码</b><small>改密后所有旧登录立即失效</small></span>
              <ChevronRight :size="16" class="acc-chevron" :class="{ open: pwdOpen }" />
            </button>
            <div v-if="pwdOpen" class="pwd-panel">
              <div class="field">
                <label>原密码</label>
                <input v-model="pwdForm.oldPassword" type="password" class="input" placeholder="输入当前密码" autocomplete="current-password" />
              </div>
              <div class="field">
                <label>新密码</label>
                <input v-model="pwdForm.newPassword" type="password" class="input" placeholder="至少 6 位" autocomplete="new-password" />
              </div>
              <div class="field">
                <label>确认新密码</label>
                <input v-model="pwdForm.confirm" type="password" class="input" placeholder="再输入一次新密码" autocomplete="new-password" />
              </div>
              <div class="pwd-actions">
                <button class="btn btn-soft" @click="pwdOpen = false">取消</button>
                <button class="btn btn-primary" :disabled="pwdSaving" @click="changePassword">
                  <Loader2 v-if="pwdSaving" :size="15" class="spin" /> 确认修改
                </button>
              </div>
            </div>
            <button class="account-item danger" @click="logout">
              <span class="ai-ico"><LogOut :size="18" /></span>
              <span class="ai-main"><b>退出登录</b><small>当前账号：{{ user.studentId || '未登录' }}</small></span>
              <ChevronRight :size="16" />
            </button>
          </div>
          <div class="save-bar">
            <span class="small muted">{{ dirty ? '修改尚未保存，保存后立即生效。' : savedAt ? `上次保存：${formatDate(savedAt, true)}` : '所有更改已保存' }}</span>
            <button class="btn btn-primary" :disabled="saving || !dirty" @click="save">
              <Loader2 v-if="saving" :size="15" class="spin" /><Save v-else :size="15" /> {{ saving ? '保存中…' : '保存修改' }}
            </button>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<style scoped>
.head-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.dirty-tip { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 600; color: var(--primary-dark); }
.dirty-tip .dot { background: var(--primary); animation: pulse-soft 1.6s ease infinite; }
.profile-skeleton { display: grid; grid-template-columns: 360px 1fr; gap: 20px; }
.profile-grid { display: grid; grid-template-columns: 356px minmax(0, 1fr); gap: 20px; align-items: start; }

.profile-summary { display: flex; flex-direction: column; gap: 16px; position: sticky; top: calc(var(--topbar-h) + 16px); }
.ps-card { padding: 22px; }
.ps-top { display: flex; align-items: center; gap: 14px; }
.ps-avatar { width: 66px; height: 66px; border-radius: 20px; display: grid; place-items: center; color: #fff8ef; font-family: var(--font-serif); font-size: 28px; font-weight: 800; flex: none; box-shadow: 0 14px 26px -14px rgba(27, 41, 38, 0.5); }
.ps-id { min-width: 0; }
.ps-id h2 { font-family: var(--font-serif); font-size: 22px; font-weight: 800; color: var(--ink); line-height: 1.25; }
.ps-school { display: flex; align-items: center; gap: 5px; margin-top: 3px; font-size: 12px; color: var(--ink-3); flex-wrap: wrap; }
.ps-school svg { color: var(--primary); flex: none; }
.ps-sid { font-family: var(--font-latin); font-size: 11px; padding: 1px 7px; border-radius: 99px; background: var(--surface-3); border: 1px solid var(--line); color: var(--ink-2); letter-spacing: 0.03em; }
.ps-badges { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 7px; }
.ps-badges .tag { font-size: 10.5px; padding: 2px 7px; }
.ps-bio { margin-top: 14px; padding: 11px 12px; border-radius: 12px; background: var(--surface-2); border: 1px solid var(--line); font-size: 12.5px; line-height: 1.75; color: var(--ink-2); }
.ps-target { margin-top: 14px; display: flex; flex-direction: column; gap: 9px; }
.ps-target-row { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; font-size: 12.5px; }
.ps-target-row span { display: inline-flex; align-items: center; gap: 5px; color: var(--ink-3); flex: none; }
.ps-target-row span svg { color: var(--primary); }
.ps-target-row b { font-weight: 600; color: var(--ink); text-align: right; }
.ps-target-row em { font-style: normal; font-family: var(--font-latin); font-size: 11px; color: var(--primary-dark); margin-left: 3px; }
.ps-goal { margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--line); font-size: 12px; color: var(--ink-3); }
.ps-goal b { color: var(--ink); font-weight: 700; }
.ps-goal .progress-track { height: 6px; }
.ps-title { font-family: var(--font-serif); font-size: 18px; font-weight: 800; color: var(--ink); margin-top: 2px; margin-bottom: 12px; }
.stat-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; }
.stat-grid > div { background: var(--surface-2); border: 1px solid var(--line); border-radius: 13px; padding: 11px 12px; }
.sg-ico { display: inline-grid; place-items: center; width: 28px; height: 28px; border-radius: 9px; background: var(--surface); color: var(--primary); margin-bottom: 5px; }
.stat-grid b { display: block; font-family: var(--font-display); font-size: 25px; font-weight: 600; color: var(--ink); line-height: 1.1; }
.stat-grid b i { font-style: normal; font-size: 12px; opacity: 0.55; margin-left: 1px; }
.stat-grid small { display: block; margin-top: 2px; font-size: 10.5px; color: var(--ink-3); }
.ps-subjects { margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--line); display: flex; flex-direction: column; gap: 10px; }
.ps-subject .row-between { font-size: 12px; color: var(--ink-2); }
.ps-subject b { color: var(--ink); }
.ps-subject .progress-track { height: 5px; margin-top: 5px; }
.ps-foot { display: flex; align-items: flex-start; gap: 6px; margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--line); font-size: 11px; line-height: 1.65; color: var(--muted); }
.ps-foot svg { color: var(--green); flex: none; margin-top: 2px; }

.profile-form { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
.form-card { padding: 22px 24px; }
.fc-head { display: flex; align-items: center; gap: 11px; margin-bottom: 16px; }
.fc-ico { width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center; background: var(--primary-soft); color: var(--primary-dark); flex: none; }
.fc-ico.green { background: var(--green-soft); color: var(--green); }
.fc-ico.gold { background: var(--gold-soft); color: #8a611d; }
.fc-ico.blue { background: var(--blue-soft); color: var(--blue); }
.fc-head h3 { font-family: var(--font-serif); font-size: 18px; font-weight: 800; color: var(--ink); line-height: 1.3; }
.fc-head p { margin-top: 1px; font-size: 11.5px; color: var(--ink-3); }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.span-2 { grid-column: 1 / -1; }
.field label { display: inline-flex; align-items: center; gap: 4px; }
.field label svg { color: var(--primary); }
.field-hint { font-size: 11px; line-height: 1.6; color: var(--muted); }
.field .input:disabled { background: var(--surface-3); color: var(--ink-3); cursor: not-allowed; }
.latin-input { font-family: var(--font-latin); letter-spacing: 0.05em; }
.color-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.color-dot { width: 32px; height: 32px; border-radius: 10px; display: grid; place-items: center; color: #fff; border: 2px solid transparent; transition: all 0.2s var(--ease); }
.color-dot:hover { transform: scale(1.08); }
.color-dot.active { border-color: var(--surface); box-shadow: 0 0 0 2px var(--ink); }
.color-preview { width: 34px; height: 34px; border-radius: 11px; display: grid; place-items: center; color: #fff8ef; font-family: var(--font-serif); font-weight: 700; font-size: 15px; margin-left: 6px; }

.toggle-list { display: flex; flex-direction: column; }
.toggle-item { display: flex; align-items: center; gap: 12px; padding: 12px 0; }
.toggle-item + .toggle-item { border-top: 1px dashed var(--line); }
.ti-ico { width: 36px; height: 36px; border-radius: 11px; background: var(--surface-2); border: 1px solid var(--line); display: grid; place-items: center; color: var(--ink-2); flex: none; }
.ti-main { flex: 1; min-width: 0; }
.ti-main b { display: block; font-size: 13.5px; font-weight: 600; color: var(--ink); }
.ti-main p { margin-top: 2px; font-size: 11.5px; color: var(--ink-3); line-height: 1.55; }
.switch { width: 44px; height: 25px; border-radius: 99px; background: var(--surface-3); border: 1px solid var(--line); position: relative; flex: none; transition: all 0.25s var(--ease); }
.switch i { position: absolute; left: 3px; top: 50%; width: 17px; height: 17px; border-radius: 50%; background: #fff; box-shadow: 0 2px 5px rgba(27, 41, 38, 0.25); transform: translateY(-50%); transition: all 0.25s var(--ease); }
.switch.on { background: var(--green); border-color: var(--green); }
.switch.on i { left: 22px; }

.account-actions { display: flex; flex-direction: column; gap: 8px; }
.account-item { display: flex; align-items: center; gap: 11px; width: 100%; padding: 11px 12px; border-radius: 13px; border: 1px solid var(--line); background: var(--surface-2); text-align: left; transition: all 0.2s; }
.account-item:hover { border-color: var(--line-strong); background: var(--surface); box-shadow: var(--shadow-xs); }
.ai-ico { width: 36px; height: 36px; border-radius: 11px; display: grid; place-items: center; background: var(--surface); border: 1px solid var(--line); color: var(--ink-2); flex: none; }
.ai-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 1px; }
.ai-main b { font-size: 13px; font-weight: 600; color: var(--ink); }
.ai-main small { font-size: 11px; color: var(--ink-3); line-height: 1.5; }
.account-item > svg { color: var(--muted); flex: none; }
.account-item.danger .ai-ico { color: var(--danger); background: var(--danger-soft); border-color: transparent; }
.account-item.danger .ai-main b { color: var(--danger); }
.acc-chevron { transition: transform 0.2s var(--ease); }
.acc-chevron.open { transform: rotate(90deg); }
.pwd-panel { display: flex; flex-direction: column; gap: 10px; padding: 14px; border-radius: 13px; border: 1px dashed var(--line); background: var(--surface-2); margin-left: 4px; }
.pwd-panel .field { display: flex; flex-direction: column; gap: 5px; }
.pwd-panel label { font-size: 12px; font-weight: 600; color: var(--ink-2); }
.pwd-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 2px; }
.save-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-top: 16px; padding-top: 14px; border-top: 1px dashed var(--line); flex-wrap: wrap; }

@media (max-width: 1080px) {
  .profile-grid, .profile-skeleton { grid-template-columns: 1fr; }
  .profile-summary { position: static; display: grid; grid-template-columns: 1fr 1fr; align-items: start; }
}
@media (max-width: 760px) {
  .profile-summary { grid-template-columns: 1fr; }
  .form-grid { grid-template-columns: 1fr; }
  .form-card { padding: 18px 16px; }
  .head-actions { width: 100%; }
  .head-actions .btn { flex: 1; }
}
</style>
