<script setup>
import { ref, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Lock, KeyRound, GraduationCap, IdCard, ArrowRight, ArrowLeft, Sparkles, Check, Loader2, AlertCircle,
  Building2, PlayCircle, FileText, Eye, EyeOff, UserRound, ShieldCheck,
} from 'lucide-vue-next'
import BrandMark from '@/components/BrandMark.vue'
import { useAuthStore } from '@/stores/auth'
import { useUiStore } from '@/stores/ui'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const ui = useUiStore()

const mode = ref('login')
const name = ref('')
const school = ref('')
const studentId = ref('')
const password = ref('')
const confirmPassword = ref('')
const showPwd = ref(false)
const showConfirm = ref(false)
const loading = ref(false)
const demoLoading = ref(false)
const error = ref('')
// 管理员登录：点击「管理员登录」后整个登录面板切换为管理员登录界面
const adminView = ref(false)
const adminAccount = ref('')
const adminPassword = ref('')
const adminLoading = ref(false)
const showAdminPwd = ref(false)

const isLogin = computed(() => mode.value === 'login')

function switchMode(next) {
  mode.value = next
  error.value = ''
}

function openAdminView() {
  adminView.value = true
  error.value = ''
}

function closeAdminView() {
  adminView.value = false
  error.value = ''
}

async function submit() {
  error.value = ''
  const sid = studentId.value.trim()
  if (!sid || !password.value) {
    error.value = '请填写学号和密码'
    return
  }
  if (!isLogin.value) {
    if (!name.value.trim()) {
      error.value = '请填写你的姓名或昵称'
      return
    }
    if (name.value.trim().length > 20) {
      error.value = '姓名/昵称不能超过 20 个字符'
      return
    }
    if (!school.value.trim()) {
      error.value = '请填写你所在的学校'
      return
    }
    if (password.value.length < 6) {
      error.value = '密码至少需要 6 位'
      return
    }
    if (confirmPassword.value !== password.value) {
      error.value = '两次输入的密码不一致，请重新确认'
      return
    }
  }
  loading.value = true
  try {
    if (isLogin.value) await auth.login(sid, password.value)
    else await auth.register({ name: name.value.trim(), school: school.value.trim(), studentId: sid, password: password.value })
    ui.toast(isLogin.value ? `欢迎回来，${auth.displayName}` : '注册成功，开始你的 22408 备考之旅')
    router.replace(route.query.redirect || '/')
  } catch (e) {
    error.value = e.message || '操作失败，请稍后重试'
  } finally {
    loading.value = false
  }
}

async function demoLogin() {
  error.value = ''
  demoLoading.value = true
  try {
    await auth.demo()
    ui.toast('已进入演示账号，学习数据已为你准备好')
    router.replace(route.query.redirect || '/')
  } catch (e) {
    error.value = e.message || '演示账号登录失败，请确认后端服务已启动'
  } finally {
    demoLoading.value = false
  }
}

async function adminLogin() {
  error.value = ''
  const acc = adminAccount.value.trim()
  if (!acc || !adminPassword.value) {
    error.value = '请填写管理员账号和密码'
    return
  }
  adminLoading.value = true
  try {
    await auth.login(acc, adminPassword.value)
    if (!auth.isAdmin) {
      auth.logout()
      error.value = '该账号不是管理员，请使用管理员账号登录'
      return
    }
    ui.toast('管理员登录成功')
    router.replace('/admin')
  } catch (e) {
    error.value = e.message || '管理员登录失败，请检查账号和密码'
  } finally {
    adminLoading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <!-- 左侧品牌叙事 -->
    <section class="login-art">
      <div class="art-grid" />
      <div class="art-glow art-glow-a" />
      <div class="art-glow art-glow-b" />

      <div class="art-top">
        <BrandMark dark :size="42" />
        <span class="art-edition">2028 考研 · 全科学习工作台</span>
      </div>

      <div class="art-main">
        <div class="kicker art-kicker">GEWU · 22408</div>
        <h1 class="art-title">
          <span class="line">把 22408 的每一步，</span>
          <span class="line">都走成<em>捷径</em>。</span>
        </h1>
        <p class="art-desc">
          政治、英语二、数学二、408。从择校到模考，从错因分析到 AI 讲解，
          把备考路上所有重要的事，收进一张安静而清晰的书桌。
        </p>

        <div class="art-features">
          <div class="art-feature"><span class="feat-ico"><Building2 :size="16" /></span><div><b>82 所 22408 院校 · 历年分数</b><small>985 / 211 / 双非校园实景与趋势</small></div></div>
          <div class="art-feature"><span class="feat-ico"><PlayCircle :size="16" /></span><div><b>全章节视频精讲 · 课后即练</b><small>每章首讲直达 + 每节独立图文精讲与课后题</small></div></div>
          <div class="art-feature"><span class="feat-ico"><FileText :size="16" /></span><div><b>71 套真题 · AI 复盘与错题本</b><small>错题自动归档、按科目由易到难整理</small></div></div>
        </div>
      </div>

      <!-- 漂浮装饰卡片 -->
      <div class="float-card card-a">
        <div class="fc-kicker">今日计划 · 已完成 2/3</div>
        <div class="fc-row"><span class="fc-check done"><Check :size="11" /></span><span>高数 · 极限计算七大方法</span></div>
        <div class="fc-row"><span class="fc-check done"><Check :size="11" /></span><span>2026 英语二阅读精析</span></div>
        <div class="fc-row"><span class="fc-check" /><span>操作系统 · PV 操作专项</span></div>
      </div>

      <div class="float-card card-b">
        <div class="fc-kicker">AI 错因诊断</div>
        <div class="fc-big"><span class="latin">Cache 地址划分</span><i>−5</i></div>
        <div class="fc-bar"><span style="width: 68%" /></div>
        <div class="fc-note">建议回看《Cache 映射方式》并完成 3 道同类题</div>
      </div>

      <div class="float-card card-c">
        <div class="fc-formula">lim<sub>x→0</sub> <span>(tan x − sin x)</span> / x³</div>
        <div class="fc-eq">= <b>1/2</b></div>
      </div>

      <div class="art-foot">
        <span>© 2026 格物 22408</span>
        <span>政治 · 英语二 · 数学二 · 408</span>
      </div>
    </section>

    <!-- 右侧登录面板 -->
    <section class="login-panel">
      <div class="panel-inner">
        <div class="panel-mobile-brand"><BrandMark :size="38" /></div>

        <!-- 用户登录 / 注册 -->
        <template v-if="!adminView">
          <div class="panel-kicker">WELCOME BACK</div>
          <h2 class="panel-title">{{ isLogin ? '回到你的书桌' : '创建你的备考空间' }}</h2>
          <p class="panel-sub">{{ isLogin ? '使用学号和密码登录，继续你的学习进度与做题记录。' : '填写学校与学号完成注册，做题记录、笔记与生词本会保存在你的账号下。' }}</p>

          <div class="mode-tabs">
            <button :class="{ active: isLogin }" type="button" @click="switchMode('login')">登录</button>
            <button :class="{ active: !isLogin }" type="button" @click="switchMode('register')">注册</button>
          </div>

          <form class="login-form" @submit.prevent="submit">
            <div v-if="!isLogin" class="field">
              <label>姓名 / 昵称</label>
              <div class="input-icon">
                <UserRound :size="16" />
                <input v-model="name" class="input" placeholder="填写你的姓名（显示在个人主页与问候语中）" maxlength="20" autocomplete="name" />
              </div>
            </div>
            <div v-if="!isLogin" class="field">
              <label>所在学校</label>
              <div class="input-icon">
                <GraduationCap :size="16" />
                <input v-model="school" class="input" placeholder="例如：华中科技大学" maxlength="30" autocomplete="organization" />
              </div>
            </div>
            <div class="field">
              <label>学号</label>
              <div class="input-icon">
                <IdCard :size="16" />
                <input v-model="studentId" class="input latin-input" placeholder="你的学号" maxlength="20" autocomplete="username" spellcheck="false" />
              </div>
            </div>
            <div class="field">
              <label>密码</label>
              <div class="input-icon">
                <Lock :size="16" />
                <input v-model="password" class="input pwd-input" :type="showPwd ? 'text' : 'password'" :placeholder="isLogin ? '你的密码' : '至少 6 位'" autocomplete="current-password" />
                <button class="pwd-toggle" type="button" tabindex="-1" :aria-label="showPwd ? '隐藏密码' : '显示密码'" @click="showPwd = !showPwd">
                  <EyeOff v-if="showPwd" :size="15" /><Eye v-else :size="15" />
                </button>
              </div>
            </div>
            <div v-if="!isLogin" class="field">
              <label>确认密码</label>
              <div class="input-icon">
                <KeyRound :size="16" />
                <input v-model="confirmPassword" class="input pwd-input" :type="showConfirm ? 'text' : 'password'" placeholder="再输入一次密码" autocomplete="new-password" />
                <button class="pwd-toggle" type="button" tabindex="-1" :aria-label="showConfirm ? '隐藏密码' : '显示密码'" @click="showConfirm = !showConfirm">
                  <EyeOff v-if="showConfirm" :size="15" /><Eye v-else :size="15" />
                </button>
              </div>
            </div>

            <transition name="fade">
              <div v-if="error" class="form-error"><AlertCircle :size="15" /> {{ error }}</div>
            </transition>

            <button class="btn btn-primary btn-lg btn-block" type="submit" :disabled="loading">
              <Loader2 v-if="loading" :size="17" class="spin" />
              <template v-else>{{ isLogin ? '登录并继续学习' : '注册并开始备考' }} <ArrowRight :size="17" /></template>
            </button>
          </form>

          <div class="or-line"><span>或</span></div>

          <button class="btn btn-dark btn-lg btn-block demo-btn" :disabled="demoLoading" @click="demoLogin">
            <Loader2 v-if="demoLoading" :size="17" class="spin" />
            <Sparkles v-else :size="17" />
            {{ demoLoading ? '正在准备演示数据…' : '一键体验演示账号' }}
          </button>
          <p class="demo-hint">演示账号 <b class="latin">202422408</b> · 密码 <b class="latin">22408</b>，含完整做题记录与错题分析</p>

          <div class="admin-switch">
            <button class="admin-link" type="button" @click="openAdminView">
              <ShieldCheck :size="14" />
              <span>管理员登录</span>
              <ArrowRight :size="13" />
            </button>
          </div>

          <p class="panel-foot">登录即表示你同意合理使用学习数据；所有做题记录仅用于生成你的个人学情分析。</p>
        </template>

        <!-- 管理员登录：整个面板切换为独立的管理员登录界面 -->
        <template v-else>
          <div class="admin-head-tag"><ShieldCheck :size="13" /> ADMIN CONSOLE</div>
          <h2 class="panel-title">管理员登录</h2>
          <p class="panel-sub">仅限管理员进入后台，管理院校分数线、题库、视频与用户。</p>

          <form class="login-form admin-form" @submit.prevent="adminLogin">
            <div class="field">
              <label>管理员账号</label>
              <div class="input-icon">
                <UserRound :size="16" />
                <input v-model="adminAccount" class="input latin-input" placeholder="请输入管理员账号" maxlength="20" autocomplete="username" spellcheck="false" />
              </div>
            </div>
            <div class="field">
              <label>密码</label>
              <div class="input-icon">
                <Lock :size="16" />
                <input v-model="adminPassword" class="input pwd-input" :type="showAdminPwd ? 'text' : 'password'" placeholder="请输入管理员密码" autocomplete="current-password" />
                <button class="pwd-toggle" type="button" tabindex="-1" :aria-label="showAdminPwd ? '隐藏密码' : '显示密码'" @click="showAdminPwd = !showAdminPwd">
                  <EyeOff v-if="showAdminPwd" :size="15" /><Eye v-else :size="15" />
                </button>
              </div>
            </div>

            <transition name="fade">
              <div v-if="error" class="form-error"><AlertCircle :size="15" /> {{ error }}</div>
            </transition>

            <button class="btn btn-admin btn-lg btn-block" type="submit" :disabled="adminLoading">
              <Loader2 v-if="adminLoading" :size="17" class="spin" />
              <template v-else>进入管理后台 <ArrowRight :size="17" /></template>
            </button>
          </form>

          <button class="back-link" type="button" @click="closeAdminView">
            <ArrowLeft :size="14" /> 返回用户登录
          </button>

          <p class="panel-foot">管理后台操作将被记录到审计日志中。</p>
        </template>
      </div>
    </section>
  </div>
</template>

<style scoped>
.login-page { min-height: 100vh; display: grid; grid-template-columns: 1.12fr 0.88fr; background: var(--bg); }

/* ---------------- Art side ---------------- */
.login-art {
  position: relative;
  overflow: hidden;
  padding: 38px 52px 30px;
  display: flex;
  flex-direction: column;
  color: #f3ecdd;
  background:
    radial-gradient(700px 500px at 85% 10%, rgba(201, 80, 44, 0.28), transparent 65%),
    radial-gradient(600px 500px at 0% 100%, rgba(70, 130, 108, 0.32), transparent 65%),
    linear-gradient(160deg, #1b2d28 0%, #12201c 100%);
  min-height: 100vh;
}
.art-grid {
  position: absolute; inset: 0;
  background-image: linear-gradient(rgba(243, 236, 221, 0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(243, 236, 221, 0.045) 1px, transparent 1px);
  background-size: 56px 56px;
  mask-image: radial-gradient(ellipse at 40% 40%, black 20%, transparent 78%);
}
.art-glow { position: absolute; border-radius: 50%; filter: blur(10px); pointer-events: none; }
.art-glow-a { width: 420px; height: 420px; right: -160px; top: 22%; background: radial-gradient(circle, rgba(201, 80, 44, 0.18), transparent 70%); }
.art-glow-b { width: 380px; height: 380px; left: -140px; bottom: -100px; background: radial-gradient(circle, rgba(63, 128, 108, 0.2), transparent 70%); }
.art-top { position: relative; z-index: 2; display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.art-edition { font-size: 11.5px; letter-spacing: 0.14em; color: rgba(243, 236, 221, 0.55); border: 1px solid rgba(243, 236, 221, 0.16); padding: 5px 12px; border-radius: 99px; }
.art-main { position: relative; z-index: 2; margin-top: auto; margin-bottom: auto; padding: 38px 0 20px; max-width: 620px; }
.art-kicker { color: #e39a62; margin-bottom: 18px; }
.art-title { font-family: var(--font-serif); font-size: clamp(34px, 3.9vw, 56px); font-weight: 800; line-height: 1.28; letter-spacing: -0.02em; color: #faf4e7; }
.art-title .line { display: block; white-space: nowrap; }
.art-title em { position: relative; display: inline-block; color: #e88c5f; font-style: italic; font-family: var(--font-serif); }
.art-title em::after { content: ""; position: absolute; left: 2px; right: 2px; bottom: 5px; height: 9px; background: rgba(201, 80, 44, 0.32); z-index: -1; border-radius: 3px; transform: rotate(-1.2deg); }
.art-desc { margin-top: 22px; max-width: 470px; font-size: 15px; line-height: 1.9; color: rgba(243, 236, 221, 0.72); }
.art-features { display: flex; flex-direction: column; gap: 13px; margin-top: 30px; }
.art-feature { display: flex; align-items: center; gap: 12px; }
.feat-ico { width: 34px; height: 34px; border-radius: 11px; display: grid; place-items: center; background: rgba(243, 236, 221, 0.08); border: 1px solid rgba(243, 236, 221, 0.12); color: #e39a62; flex: none; }
.art-feature b { display: block; font-size: 13.5px; font-weight: 600; color: #f7f1e4; }
.art-feature small { display: block; font-size: 11.5px; color: rgba(243, 236, 221, 0.5); margin-top: 1px; }

.float-card {
  position: absolute;
  z-index: 3;
  background: rgba(250, 246, 236, 0.97);
  color: #1b2926;
  border-radius: 18px;
  padding: 14px 16px;
  box-shadow: 0 26px 50px -22px rgba(0, 0, 0, 0.55);
  border: 1px solid rgba(255, 255, 255, 0.5);
  animation: float-y 6s ease-in-out infinite;
}
.card-a { right: 34px; top: 16%; width: 240px; transform: rotate(2.2deg); }
.card-b { right: 54px; bottom: 20%; width: 252px; transform: rotate(-2deg); animation-delay: -2s; }
.card-c { right: 300px; bottom: 8%; width: 196px; background: #22362f; color: #f3ecdd; border-color: rgba(255, 255, 255, 0.08); transform: rotate(3deg); animation-delay: -4s; }
.fc-kicker { font-size: 10px; font-weight: 700; letter-spacing: 0.1em; color: #8c958c; text-transform: uppercase; margin-bottom: 9px; }
.card-c .fc-kicker { color: #e39a62; }
.fc-row { display: flex; align-items: center; gap: 8px; font-size: 12px; color: #3d4b46; margin-top: 6px; }
.fc-check { width: 16px; height: 16px; border-radius: 50%; border: 1.5px solid #cfc4ae; display: grid; place-items: center; flex: none; color: #fff; }
.fc-check.done { background: #2e6b57; border-color: #2e6b57; }
.fc-big { display: flex; align-items: center; justify-content: space-between; font-size: 15px; font-weight: 700; font-family: var(--font-serif); }
.fc-big i { font-style: normal; font-family: var(--font-latin); font-size: 13px; color: #b23a2e; background: #f8e0da; padding: 2px 7px; border-radius: 7px; }
.fc-bar { height: 6px; border-radius: 99px; background: #ece4d5; margin: 10px 0 8px; overflow: hidden; }
.fc-bar span { display: block; height: 100%; border-radius: 99px; background: linear-gradient(90deg, #c9502c, #e39a62); }
.fc-note { font-size: 11px; color: #69756e; line-height: 1.55; }
.fc-formula { font-family: var(--font-serif); font-size: 13px; color: #f3ecdd; opacity: 0.85; }
.fc-formula sub { font-size: 10px; }
.fc-eq { margin-top: 6px; font-family: var(--font-display); font-size: 22px; color: #e8a05e; }
.fc-eq b { font-weight: 600; }

.art-foot { position: relative; z-index: 2; display: flex; justify-content: space-between; gap: 12px; font-size: 11px; color: rgba(243, 236, 221, 0.38); letter-spacing: 0.04em; }

/* ---------------- Panel ---------------- */
.login-panel { display: flex; align-items: center; justify-content: center; padding: 36px 32px; background: var(--surface); position: relative; }
.login-panel::before { content: ""; position: absolute; inset: 0; background-image: radial-gradient(rgba(27, 41, 38, 0.04) 0.7px, transparent 0.7px); background-size: 20px 20px; pointer-events: none; }
.panel-inner { position: relative; width: 100%; max-width: 392px; }
.panel-mobile-brand { display: none; margin-bottom: 26px; }
.panel-kicker { font-family: var(--font-latin); font-size: 11px; font-weight: 700; letter-spacing: 0.18em; color: var(--primary); }
.panel-title { margin-top: 10px; font-family: var(--font-serif); font-size: 30px; font-weight: 800; letter-spacing: -0.02em; color: var(--ink); }
.panel-sub { margin-top: 8px; font-size: 13.5px; color: var(--ink-3); }
.mode-tabs { display: flex; gap: 4px; padding: 4px; border-radius: 14px; background: var(--surface-3); margin-top: 26px; }
.mode-tabs button { flex: 1; height: 38px; border-radius: 11px; font-size: 13.5px; font-weight: 600; color: var(--ink-3); transition: all 0.25s var(--ease); }
.mode-tabs button.active { background: var(--surface); color: var(--ink); box-shadow: var(--shadow-sm); }
.login-form { display: flex; flex-direction: column; gap: 15px; margin-top: 20px; }
.latin-input { font-family: var(--font-latin); letter-spacing: 0.04em; }
.pwd-input { padding-right: 44px; }
.pwd-toggle {
  position: absolute; right: 9px; top: 50%; transform: translateY(-50%);
  width: 30px; height: 30px; border-radius: 9px;
  display: grid; place-items: center; color: var(--muted);
  transition: background 0.2s, color 0.2s;
}
.pwd-toggle:hover { color: var(--ink-2); background: var(--surface-3); }
.form-error { display: flex; align-items: center; gap: 7px; font-size: 12.5px; color: var(--danger); background: var(--danger-soft); padding: 9px 12px; border-radius: 10px; }
.login-form .btn { margin-top: 4px; }
.or-line { display: flex; align-items: center; gap: 12px; margin: 20px 0 16px; color: var(--muted); font-size: 12px; }
.or-line::before, .or-line::after { content: ""; flex: 1; height: 1px; background: var(--line); }
.demo-btn { background: #1c2b27; }
.demo-hint { margin-top: 10px; text-align: center; font-size: 11.5px; color: var(--ink-3); line-height: 1.7; }
.demo-hint b { color: var(--ink-2); font-weight: 700; }
.panel-foot { margin-top: 26px; padding-top: 16px; border-top: 1px solid var(--line); font-size: 11px; line-height: 1.7; color: var(--muted); text-align: center; }

@media (max-width: 1180px) {
  .card-c { display: none; }
  .login-art { padding: 32px 36px 26px; }
}
@media (max-width: 980px) {
  .login-page { grid-template-columns: 1fr; }
  .login-art { display: none; }
  .login-panel { min-height: 100vh; padding: 32px 22px; background: var(--bg); }
  .login-panel::before { display: none; }
  .panel-inner { background: var(--surface); border: 1px solid var(--line); border-radius: 24px; padding: 28px 24px; box-shadow: var(--shadow); }
  .panel-mobile-brand { display: block; }
}
/* v3 polish */
.login-panel {
  background:
    radial-gradient(520px 380px at 100% 0%, rgba(201, 80, 44, 0.07), transparent 70%),
    radial-gradient(520px 420px at 0% 100%, rgba(46, 107, 87, 0.09), transparent 70%),
    var(--surface);
}
.panel-inner { animation: panelIn 0.5s var(--ease) both; }
@keyframes panelIn { from { opacity: 0; transform: translateY(12px); } to { opacity: 1; transform: translateY(0); } }
.login-form .input { height: 46px; border-radius: 13px; font-size: 13.5px; }
.login-form .field > label { font-size: 12px; font-weight: 600; letter-spacing: 0.02em; color: var(--ink-2); }
.login-form .input-icon svg { color: var(--muted); }
.login-form .input-icon:focus-within svg { color: var(--primary); }
.mode-tabs { border-radius: 16px; background: var(--surface-3); }
.mode-tabs button { height: 40px; border-radius: 12px; }
.login-form .btn-primary { height: 50px; border-radius: 14px; font-size: 14.5px; }
.demo-btn { height: 48px; border-radius: 14px; }

/* ---------------- 管理员登录切换 ---------------- */
.admin-switch { margin-top: 18px; border-top: 1px dashed var(--line); padding-top: 14px; text-align: center; }
.admin-link {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 12.5px; font-weight: 600; color: var(--ink-3);
  padding: 7px 16px; border-radius: 10px;
  transition: color 0.2s, background 0.2s;
}
.admin-link:hover { color: var(--primary-dark); background: var(--primary-soft); }
.admin-head-tag {
  display: inline-flex; align-items: center; gap: 6px;
  font-family: var(--font-latin); font-size: 10.5px; font-weight: 800; letter-spacing: 0.14em;
  color: #e8eef5; background: linear-gradient(135deg, #2b3a4a, #1b2938);
  padding: 5px 11px; border-radius: 99px;
}
.admin-form { margin-top: 26px; }
.btn-admin {
  height: 50px; border-radius: 14px; font-size: 14.5px; font-weight: 600;
  background: linear-gradient(135deg, #2b3a4a, #1b2938);
  color: #e8eef5; border: 1px solid rgba(255, 255, 255, 0.08);
}
.btn-admin:hover { transform: translateY(-1px); box-shadow: 0 12px 26px -14px rgba(27, 41, 56, 0.65); }
.btn-admin:disabled { opacity: 0.6; transform: none; }
.back-link {
  display: inline-flex; align-items: center; gap: 6px;
  margin-top: 18px; font-size: 12.5px; font-weight: 600; color: var(--ink-3);
  padding: 6px 10px; border-radius: 9px; transition: color 0.2s, background 0.2s;
}
.back-link:hover { color: var(--ink); background: var(--surface-3); }
.float-card { border-radius: 22px; backdrop-filter: blur(8px); }
.login-art::after {
  content: "";
  position: absolute; inset: 0; pointer-events: none;
  background-image: radial-gradient(rgba(243, 236, 221, 0.08) 0.7px, transparent 0.7px);
  background-size: 18px 18px;
  mask-image: linear-gradient(140deg, transparent 20%, black 85%);
}
@media (max-width: 980px) {
  .panel-inner { border-radius: 26px; padding: 30px 24px; }
}
</style>
