<script setup>
/**
 * 小格 · AI 网页学习搭子
 * 角色立绘来自开源项目 claude-desk-pet（MIT License），动作参考 dsh-pet 的玩法重新实现：
 * 多表情逐帧切换 + CSS 动作编排 + Canvas 粒子特效 + 拖拽抛掷反弹 + AI 对话陪伴。
 */
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  MessageCircle,
  X,
  Send,
  Volume2,
  VolumeX,
  Minus,
  RotateCcw,
  Settings2,
  ArrowLeft,
  ArrowLeftRight,
  MoreHorizontal,
} from 'lucide-vue-next'
import api from '@/api'
import MarkdownView from '@/components/MarkdownView.vue'

const route = useRoute()

const STORAGE_KEY = 'yantu_pet_settings_v1'
const STORAGE_VERSION = 2
const GREET_KEY = 'yantu_pet_greeted_v1'
const PET_PERSONAS = {
  claude: {
    key: 'claude',
    name: '小格',
    avatar: '/pet/avatar.png',
    sprite: '',
    idleVideo: '',
    videoBase: '/pet/anim/',
    videos: { lion: 'lion.webm' },
  },
  fish: {
    key: 'fish',
    name: '大肥鱼',
    avatar: '/pet/fish/avatar.png',
    sprite: '/pet/fish/sprite.png',
    idleVideo: '/pet/fish/anim/idle.webm',
    videoBase: '/pet/fish/anim/',
    videos: {
      lion: 'lion.webm',
      spin: 'spin.webm',
      flower: 'flower.webm',
      fireworks: 'fireworks.webm',
      dance: 'dance.webm',
      sleep: 'sleep.webm',
      study: 'study.webm',
      cheer: 'cheer.webm',
      startle: 'startle.webm',
      stretch: 'stretch.webm',
      jump: 'jump.webm',
      shy: 'shy.webm',
      pout: 'pout.webm',
      tickle: 'tickle.webm',
      napwake: 'napwake.webm',
    },
  },
}
const FX_SIZE = 320
const FX_INTERVALS = {
  lion: 680,
  spin: 230,
  flower: 620,
  fireworks: 850,
  dance: 520,
  study: 760,
  cheer: 430,
  jump: 430,
  shy: 640,
  pout: 540,
  tickle: 520,
  startle: 560,
  stretch: 760,
  napwake: 720,
}

const SPRITES = {
  idle: '/pet/sprites/smile.png',
  cheer: '/pet/sprites/confident.png',
  celebrate: '/pet/sprites/confetti.png',
  thinking: '/pet/sprites/smile-closed.png',
  sleep: '/pet/sprites/smile-closed.png',
  typing: '/pet/sprites/typing.png',
  reading: '/pet/sprites/notes.png',
  waiting: '/pet/sprites/knock.png',
  error: '/pet/sprites/panic.png',
  guilty: '/pet/sprites/guilty.png',
  stone: '/pet/sprites/stone.png',
}
const SPRITE_LABELS = {
  idle: '开心',
  cheer: '自信',
  celebrate: '庆祝',
  thinking: '闭眼笑',
  sleep: '打盹',
  typing: '敲键盘',
  reading: '看书',
  waiting: '敲门',
  error: '慌张',
  guilty: '心虚',
  stone: '石化',
}
const SIZE_MAP = { sm: 112, md: 144, lg: 188 }
const SIZES = [
  { key: 'sm', label: '小' },
  { key: 'md', label: '中' },
  { key: 'lg', label: '大' },
]

const ROUTE_TIPS = {
  dashboard: ['今天也一起加油，先把今日计划完成一项吧！', '新的一天，从最小的一步开始就好。'],
  schools: ['择校别只看分数线，也看看复试线和招生人数哦。'],
  routes: ['路线不用一次走完，今天点亮一个节点就很棒。'],
  'route-detail': ['一次只专注一个知识节点，我陪你慢慢啃下来。'],
  videos: ['看完一节记得做课后题，我陪你一起学～'],
  'video-detail': ['先听思路再记结论，有不懂的随时点我。'],
  papers: ['先做一套真题摸底吧，错题交给我帮你记着。'],
  practice: ['认真读题，先圈关键词再下笔，我给你加油！'],
  attempt: ['复盘比分数更重要，看看哪道题还能拿回来。'],
  notes: ['把今天的收获写成一条笔记，复习时超有用。'],
  wrongs: ['错题不是失败，是下一次的得分点，加油！'],
  'wrong-redo': ['重做一遍，把这道题真正变成你的分数。'],
  ai: ['有不懂的直接问我，我会结合你的笔记和错题回答。'],
  profile: ['定好目标和每日时长，学习会更有节奏。'],
}

const ENCOURAGEMENTS = [
  '别急，一步一步来，你已经在往前走了。',
  '累了就伸个懒腰，我帮你看着进度呢。',
  '今天多弄懂一道题，考场上就多一分底气。',
  '错题不是失败，是下一次的得分点，加油！',
  '不用和别人比，比昨天的自己多会一点就好。',
  '深呼吸，先把眼前这一小步走稳。',
  '你认真学习的样子超帅的，我陪你一起！',
  '记不住很正常，多回顾两次就变成你的了。',
  '把大目标拆成今天能完成的小任务，就不难啦。',
]

const quickPrompts = [
  { label: '帮我安排今天的学习', text: '请结合我的学习进度和薄弱点，帮我安排今天的学习任务，给出具体可执行的步骤。' },
  { label: '分析我的薄弱点', text: '分析我最近的薄弱点，并告诉我今天优先补什么、怎么补。' },
  { label: '解释当前页面', dynamic: true },
  { label: '给我打打气', action: 'cheer' },
]

// 仅「舞狮头」保留了 AI 重绘的 Claude 橙发形象视频；其余动作改用 Claude 立绘逐帧 + CSS + Canvas 特效
const ANIM_BASE = '/pet/anim/'
const ACTION_VIDEOS = {
  lion: 'lion.webm',
}

// 动作名、气泡文案与大肥鱼动画一一对应（不额外自造动作）
const ACTION_META = {
  lion: { emoji: '🦁', label: '舞狮头', desc: '醒狮助威，咚咚锵', line: '舞狮头！咚咚锵，给你助威啦～' },
  spin: {
    emoji: '🌀',
    label: '小幅度原地360度旋转展示',
    desc: '原地转一圈',
    line: '小幅度原地360度旋转展示～转一圈，好运都给你！',
  },
  flower: { emoji: '🌸', label: '凭空生花', desc: '变出一束小花', line: '凭空生花～送你一束好心情！' },
  fireworks: { emoji: '🎆', label: '放烟花', desc: '放一场小烟花', line: '放烟花！庆祝今天的小进步～' },
  dance: { emoji: '💃', label: '轻快摇摆舞', desc: '跟着节奏摇起来', line: '轻快摇摆舞～学习也要有松弛感！' },
  sleep: { emoji: '😴', label: '原地小憩沉眠', desc: '眯一会儿，别太累', line: '原地小憩沉眠…有事点我哦～' },
  study: { emoji: '💻', label: '写代码', desc: '打开电脑敲代码', line: '写代码～我打开电脑陪你一起学！' },
  cheer: { emoji: '✨', label: '点击回应-元气挥手', desc: '元气挥手加油', line: '点击回应-元气挥手！加油加油～' },
  startle: { emoji: '😱', label: '被吓一跳', desc: '突然被吓一跳', line: '被吓一跳！哇——' },
  stretch: { emoji: '🥱', label: '超大伸懒腰', desc: '伸个大大的懒腰', line: '超大伸懒腰～伸个懒腰继续学！' },
  jump: { label: '点击回应-开心跃动', line: '点击回应-开心跃动！今天也要元气满满～' },
  shy: { label: '点击回应-害羞惊讶', line: '点击回应-害羞惊讶…被你发现啦～' },
  pout: { label: '点击回应-傲娇生气', line: '点击回应-傲娇生气！哼，快哄哄我～' },
  tickle: { label: '点击回应-挠痒咯咯笑', line: '点击回应-挠痒咯咯笑～哈哈哈别挠啦！' },
  napwake: { label: '打瞌睡被惊醒', line: '打瞌睡被惊醒…我没睡，我在看书！' },
  token: { label: '吃Token', line: '吃Token～啊呜啊呜，知识都吃进脑子里啦！' },
  dove: { label: '变鸽子', line: '变鸽子！咕咕咕～' },
  cat: { label: '撸猫', line: '撸猫～软乎乎的，好治愈！' },
  kite: { label: '放风筝', line: '放风筝～线拉紧一点，飞高高！' },
  balloon: { label: '吹气球', line: '吹气球～呼——再吹大一点！' },
  fu: { label: '写福字', line: '写福字～福气满满，考试顺利！' },
  hum: { label: '悠闲哼歌', line: '悠闲哼歌～♪ 今天心情不错！' },
  record: { label: '轻快记录', line: '轻快记录～把重点都记下来！' },
  think: { label: '深度思考碎碎念', line: '深度思考碎碎念…让我想想这道题～' },
  yawn: { label: '哈欠连天', line: '哈欠连天～有点困了…' },
  mirror: { label: '照镜子', line: '照镜子～今天也状态满满！' },
  watergun: { label: '玩水枪', line: '玩水枪！biu biu biu～' },
  gift: { label: '拆礼物', line: '拆礼物～会是什么呢？' },
  redpacket: { label: '收红包', line: '收红包～谢谢老板！' },
  juggle: { label: '三球抛接', line: '三球抛接～看我的！' },
  gomoku: { label: '下五子棋', line: '下五子棋～这步我要赢啦！' },
  flute: { label: '吹笛子', line: '吹笛子～给你吹一段小曲！' },
  swing: { label: '荡秋千', line: '荡秋千～飞起来啦！' },
  shuttlecock: { label: '踢毽子', line: '踢毽子～一个两个三个！' },
  top: { label: '抽陀螺', line: '抽陀螺～转呀转呀转！' },
  poker: { label: '扑克魔术', line: '扑克魔术～猜猜是哪张？' },
  snowman: { label: '堆雪人', line: '堆雪人～给它戴个帽子！' },
  lantern: { label: '放孔明灯', line: '放孔明灯～许个愿，一定上岸！' },
  riverlantern: { label: '放河灯', line: '放河灯～愿好运顺水而来！' },
}

const funActions = [
  'lion',
  'spin',
  'flower',
  'fireworks',
  'dance',
  'sleep',
  'study',
  'cheer',
  'startle',
  'stretch',
].map((key) => ({ key, ...ACTION_META[key] }))

// Claude 可演绎的动作池：舞狮头使用已重绘的 Claude 视频，其余使用 Claude 立绘逐帧 + 特效
const CLAUDE_ACTION_KEYS = [
  'lion',
  'spin',
  'flower',
  'fireworks',
  'dance',
  'sleep',
  'study',
  'cheer',
  'startle',
  'stretch',
  'jump',
  'shy',
  'pout',
  'tickle',
  'napwake',
]
// 单击随机播放 Claude 的「点击回应」；双击从 Claude 动作池中随机抽一个
const CLICK_ACTION_KEYS = ['cheer', 'jump', 'shy', 'pout', 'tickle']
const RANDOM_ACTION_KEYS = CLAUDE_ACTION_KEYS
const IDLE_ACTION_KEYS = [
  'flower',
  'fireworks',
  'dance',
  'spin',
  'jump',
  'tickle',
  'stretch',
  'cheer',
  'lion',
  'startle',
  'shy',
  'pout',
]

// 视频不可用时的立绘逐帧降级方案
const ACTION_FRAMES = {
  lion: ['cheer', 'celebrate', 'cheer', 'idle'],
  spin: ['celebrate', 'cheer', 'idle'],
  flower: ['cheer', 'celebrate', 'idle'],
  fireworks: ['celebrate', 'cheer', 'celebrate'],
  dance: ['cheer', 'idle', 'celebrate', 'thinking'],
  sleep: ['sleep'],
  study: ['typing', 'reading'],
  cheer: ['cheer', 'celebrate', 'idle'],
  startle: ['error', 'guilty', 'error', 'idle'],
  stretch: ['thinking', 'cheer', 'idle'],
  jump: ['celebrate', 'cheer', 'celebrate', 'idle'],
  shy: ['guilty', 'thinking', 'guilty', 'idle'],
  pout: ['confident', 'cheer', 'confident', 'idle'],
  tickle: ['thinking', 'cheer', 'thinking', 'celebrate'],
  napwake: ['sleep', 'sleep', 'error', 'idle'],
}
const ACTION_INTERVALS = {
  lion: 170,
  spin: 130,
  flower: 190,
  fireworks: 160,
  dance: 150,
  study: 240,
  cheer: 170,
  startle: 150,
  stretch: 200,
  jump: 150,
  shy: 180,
  pout: 160,
  tickle: 150,
  napwake: 180,
}
const ACTION_DURATIONS = {
  lion: 4800,
  spin: 3200,
  flower: 4200,
  fireworks: 5000,
  dance: 5000,
  sleep: 7000,
  study: 8000,
  cheer: 3600,
  startle: 2600,
  stretch: 3600,
  jump: 3200,
  shy: 2600,
  pout: 2800,
  tickle: 2600,
  napwake: 3800,
}

const settings = reactive({ x: null, y: null, hidden: false, size: 'md', sound: false })
const viewport = reactive({ w: 1280, h: 800 })
const ready = ref(false)
const hidden = ref(false)
const sizeKey = ref('md')
const soundOn = ref(false)
const persona = ref('claude')
const x = ref(0)
const y = ref(0)
const menuOpen = ref(false)
const menuView = ref('actions')
const chatOpen = ref(false)
const dragging = ref(false)
const activeAction = ref('')
const actionFrameIndex = ref(0)
const blink = ref(false)
const spriteState = ref('idle')
const bubble = ref('')
const bubbleKey = ref(0)
const input = ref('')
const sending = ref(false)
const sessionId = ref('')
const suggestions = ref([])
const messages = ref([])
const petRef = ref(null)
const chatBody = ref(null)
const inputEl = ref(null)
const fxCanvas = ref(null)
const actionVideoRef = ref(null)
const videoFailed = ref(false)
const videoReady = ref(false)

let bubbleTimer = 0
let stateTimer = 0
let routeTimer = 0
let idleTimer = 0
let actionTimer = 0
let frameTimer = 0
let fxLoopTimer = 0
let blinkTimer = 0
let blinkOffTimer = 0
let microTimer = 0
let idleActionTimer = 0
let videoLoadTimer = 0
let singleClickTimer = 0
let longPressTimer = 0
let longPressFired = false
let lastTapAt = 0
let lastEncourage = ''
let audioCtx = null
let dragStart = { px: 0, py: 0, ox: 0, oy: 0, moved: false }
let dragLast = { x: 0, y: 0, t: 0, vx: 0, vy: 0 }
const fling = { active: false, raf: 0, vx: 0, vy: 0, last: 0, bounced: false }
let fxParticles = []
let fxRaf = 0
let fxLast = 0
let lastClickKey = ''

const petHeight = computed(() => SIZE_MAP[sizeKey.value] || SIZE_MAP.md)
const petBoxW = computed(() => Math.round(petHeight.value * 0.76))
const personaMeta = computed(() => PET_PERSONAS[persona.value] || PET_PERSONAS.claude)
const personaName = computed(() => personaMeta.value.name)
const personaAvatar = computed(() => personaMeta.value.avatar)
const activeVideo = computed(() => {
  if (videoFailed.value) return ''
  const meta = personaMeta.value
  // 大肥鱼模式：待机循环原版待机视频，动作播放对应原版 webm
  if (persona.value === 'fish') {
    if (!activeAction.value) return meta.idleVideo
    const file = meta.videos[activeAction.value]
    return file ? meta.videoBase + file : meta.idleVideo
  }
  // 小格模式：仅舞狮头播放已重绘的 Claude 视频，其余动作走 Claude 立绘 + 特效
  if (!activeAction.value) return ''
  const file = meta.videos[activeAction.value]
  return file ? meta.videoBase + file : ''
})
const usingVideo = computed(() => Boolean(activeVideo.value))
const videoHeight = computed(() => Math.round(petHeight.value / 0.76))
const rootStyle = computed(() => ({
  left: x.value + 'px',
  top: y.value + 'px',
  width: petBoxW.value + 'px',
  '--pet-video-overflow': Math.round(petHeight.value * 0.21) + 'px',
}))
const displaySpriteKey = computed(() => {
  if (activeAction.value) {
    const frames = ACTION_FRAMES[activeAction.value] || ['cheer']
    return frames[actionFrameIndex.value % frames.length]
  }
  if (blink.value && ['idle', 'reading', 'waiting', 'typing'].includes(spriteState.value)) return 'thinking'
  return spriteState.value
})
const displaySprite = computed(() => SPRITES[displaySpriteKey.value] || SPRITES.idle)
const spriteLabel = computed(() => SPRITE_LABELS[displaySpriteKey.value] || '开心')
const floatClasses = computed(() => {
  if (activeAction.value) return `action-${activeAction.value}`
  if (spriteState.value === 'cheer' || spriteState.value === 'celebrate') return 'is-happy'
  if (spriteState.value === 'guilty') return 'is-dragged'
  return ''
})
const bubbleClasses = computed(() => ({
  'bubble-right': x.value + petBoxW.value > viewport.w - 215,
  'bubble-left': x.value < 190,
  'bubble-below': y.value < 135,
}))

const panelStyle = computed(() => {
  const w = Math.min(352, Math.max(270, viewport.w - 24))
  const h = Math.min(510, Math.max(330, viewport.h - 110))
  let left = x.value - w - 14
  if (left < 12) left = x.value + petBoxW.value + 14
  left = Math.min(Math.max(12, left), Math.max(12, viewport.w - w - 12))
  let top = y.value + petHeight.value - h
  top = Math.min(Math.max(12, top), Math.max(12, viewport.h - h - 12))
  return { left: `${left}px`, top: `${top}px`, width: `${w}px`, height: `${h}px` }
})

const menuStyle = computed(() => {
  const w = Math.min(288, Math.max(236, viewport.w - 24))
  const h = menuView.value === 'settings' ? 300 : 492
  let left = x.value + petBoxW.value / 2 - w / 2
  left = Math.min(Math.max(12, left), Math.max(12, viewport.w - w - 12))
  let top = y.value - h - 14
  if (top < 12) top = y.value + petHeight.value + 16
  top = Math.min(Math.max(12, top), Math.max(12, viewport.h - h - 12))
  return { left: `${left}px`, top: `${top}px`, width: `${w}px` }
})

function ambientState() {
  const name = route.name
  if (name === 'ai') return 'thinking'
  if (['practice', 'notes', 'wrong-redo', 'attempt', 'videos', 'video-detail', 'papers'].includes(name))
    return 'reading'
  return 'idle'
}

function clampPos(nx, ny) {
  const pad = 8
  const maxX = Math.max(pad, viewport.w - petBoxW.value - 16)
  const maxY = Math.max(pad, viewport.h - petHeight.value - pad)
  return [Math.min(Math.max(pad, nx), maxX), Math.min(Math.max(pad, ny), maxY)]
}

function defaultPos() {
  // 桌面端默认停在右侧中部最显眼的位置，移动端停在右下角避免遮挡内容
  if (viewport.w < 640) {
    return clampPos(viewport.w - petBoxW.value - 14, viewport.h - petHeight.value - 96)
  }
  const px = viewport.w - petBoxW.value - 26
  const py = Math.round((viewport.h - petHeight.value) * 0.62)
  return clampPos(px, py)
}

function saveSettings() {
  try {
    localStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        v: STORAGE_VERSION,
        x: x.value,
        y: y.value,
        hidden: hidden.value,
        size: sizeKey.value,
        sound: soundOn.value,
        persona: persona.value,
      })
    )
  } catch {
    /* 忽略存储异常 */
  }
}

function loadSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}')
    if (saved && typeof saved === 'object') {
      Object.assign(settings, saved)
      if (saved.v !== STORAGE_VERSION) {
        settings.x = null
        settings.y = null
      }
    }
  } catch {
    /* 忽略损坏的本地配置 */
  }
  if (SIZE_MAP[settings.size]) sizeKey.value = settings.size
  soundOn.value = Boolean(settings.sound)
  hidden.value = Boolean(settings.hidden)
  persona.value = settings.persona === 'fish' ? 'fish' : 'claude'
}

/* ---------------- 音效 ---------------- */
function playSound(kind) {
  if (!soundOn.value) return
  try {
    const audio = new Audio(`/pet/sounds/${kind}.wav`)
    audio.volume = 0.42
    audio.play().catch(() => {})
  } catch {
    /* 浏览器可能禁止自动播放 */
  }
}

function playTone(freq, endFreq, duration = 0.12, volume = 0.12) {
  if (!soundOn.value) return
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext
    if (!Ctx) return
    audioCtx = audioCtx || new Ctx()
    const osc = audioCtx.createOscillator()
    const gain = audioCtx.createGain()
    const now = audioCtx.currentTime
    osc.type = 'sine'
    osc.frequency.setValueAtTime(freq, now)
    osc.frequency.exponentialRampToValueAtTime(Math.max(30, endFreq), now + duration)
    gain.gain.setValueAtTime(volume, now)
    gain.gain.exponentialRampToValueAtTime(0.001, now + duration)
    osc.connect(gain)
    gain.connect(audioCtx.destination)
    osc.start(now)
    osc.stop(now + duration + 0.02)
  } catch {
    /* 忽略音频初始化失败 */
  }
}

function playDrum() {
  if (!soundOn.value) return
  playTone(150, 65, 0.16, 0.16)
  window.setTimeout(() => playTone(180, 75, 0.14, 0.13), 190)
  window.setTimeout(() => playTone(140, 60, 0.18, 0.16), 430)
}

/* ---------------- 气泡 / 状态 ---------------- */
function setState(name, revertMs = 0) {
  spriteState.value = name
  clearTimeout(stateTimer)
  if (revertMs > 0) {
    stateTimer = setTimeout(() => {
      if (!sending.value && !dragging.value && !fling.active && !activeAction.value) {
        spriteState.value = ambientState()
      }
    }, revertMs)
  }
}

function showBubble(text, duration = 5200) {
  bubble.value = text
  bubbleKey.value += 1
  clearTimeout(bubbleTimer)
  bubbleTimer = setTimeout(() => {
    bubble.value = ''
  }, duration)
}

function pickEncouragement() {
  const pool = [...ENCOURAGEMENTS]
  const name = route.name
  if (name === 'practice' || name === 'wrong-redo') {
    pool.push('先圈关键词再下笔，慢慢来，比较快。', '做错也没关系，弄懂错因就是赚到。')
  } else if (name === 'papers') {
    pool.push('套卷别怕分低，先摸清自己的节奏。', '今天先做一套，或者先做十道题都可以。')
  } else if (name === 'videos' || name === 'video-detail') {
    pool.push('看懂不算会，课后题做一遍才算真会。')
  } else if (name === 'notes' || name === 'wrongs') {
    pool.push('整理一遍，比再刷十道题更有用。')
  }
  const hour = new Date().getHours()
  if (hour >= 23 || hour < 6) {
    pool.push('夜深了，学完这一点就早点休息，我陪你收工。')
  }
  let msg = pool[Math.floor(Math.random() * pool.length)]
  if (pool.length > 1) {
    let guard = 0
    while (msg === lastEncourage && guard < 5) {
      msg = pool[Math.floor(Math.random() * pool.length)]
      guard += 1
    }
  }
  lastEncourage = msg
  return msg
}

function cheer(text, state = 'celebrate', duration = 5600) {
  if (hidden.value) return
  const msg = text || pickEncouragement()
  showBubble(msg, duration)
  setState(state, state === 'celebrate' ? 2800 : 2300)
  if (state === 'celebrate') {
    playSound('done')
    spawnConfetti(18)
  }
}

function showRouteTip() {
  if (hidden.value || chatOpen.value || sending.value || menuOpen.value || activeAction.value || fling.active) return
  const tips = ROUTE_TIPS[route.name]
  if (!tips || !tips.length) return
  showBubble(tips[Math.floor(Math.random() * tips.length)], 5200)
}

/* ---------------- Canvas 粒子特效 ---------------- */
function rand(min, max) {
  return min + Math.random() * (max - min)
}
function pick(list) {
  return list[Math.floor(Math.random() * list.length)]
}
function drawStar(ctx, cx, cy, outer, inner, points = 4) {
  ctx.beginPath()
  for (let i = 0; i < points * 2; i++) {
    const r = i % 2 === 0 ? outer : inner
    const a = (Math.PI * i) / points - Math.PI / 2
    const px = cx + Math.cos(a) * r
    const py = cy + Math.sin(a) * r
    if (i === 0) ctx.moveTo(px, py)
    else ctx.lineTo(px, py)
  }
  ctx.closePath()
}

function addFx(list) {
  fxParticles.push(...list)
  if (!fxRaf) {
    fxLast = performance.now()
    fxRaf = requestAnimationFrame(tickFx)
  }
}

function tickFx(now) {
  const canvas = fxCanvas.value
  const ctx = canvas?.getContext('2d')
  if (!ctx) {
    fxParticles = []
    fxRaf = 0
    return
  }
  const dpr = Math.min(2, window.devicePixelRatio || 1)
  if (canvas.width !== Math.round(FX_SIZE * dpr)) {
    canvas.width = Math.round(FX_SIZE * dpr)
    canvas.height = Math.round(FX_SIZE * dpr)
  }
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  ctx.clearRect(0, 0, FX_SIZE, FX_SIZE)
  const dt = Math.min(0.05, Math.max(0.008, (now - fxLast) / 1000))
  fxLast = now
  const cx = FX_SIZE / 2
  const cy = FX_SIZE / 2 + 8

  for (const p of fxParticles) {
    if (p.delay > 0) {
      p.delay -= dt * 1000
      continue
    }
    p.life -= dt
    if (p.life <= 0) continue
    p.px = p.x
    p.py = p.y
    const drag = Math.pow(p.drag ?? 0.99, dt * 60)
    p.vx *= drag
    p.vy = (p.vy + (p.g ?? 0) * dt) * drag
    p.x += p.vx * dt
    p.y += p.vy * dt
    if (p.vr) p.rot = (p.rot || 0) + p.vr * dt
    const alpha = Math.max(0, Math.min(1, (p.life / (p.maxLife || 1)) * 1.5))
    ctx.save()
    ctx.globalAlpha = alpha
    ctx.translate(cx + p.x, cy + p.y)
    if (p.type === 'confetti') {
      ctx.rotate(p.rot || 0)
      ctx.fillStyle = p.color
      ctx.fillRect(-p.size / 2, -p.size * 0.32, p.size, p.size * 0.64)
    } else if (p.type === 'spark') {
      ctx.rotate(p.rot || 0)
      ctx.fillStyle = p.color
      ctx.shadowColor = p.color
      ctx.shadowBlur = 8
      drawStar(ctx, 0, 0, p.size, p.size * 0.38, 4)
      ctx.fill()
    } else if (p.type === 'petal') {
      ctx.rotate(p.rot || 0)
      ctx.fillStyle = p.color
      ctx.beginPath()
      ctx.ellipse(0, 0, p.size, p.size * 0.55, 0, 0, Math.PI * 2)
      ctx.fill()
    } else if (p.type === 'flower') {
      ctx.rotate(p.rot || 0)
      ctx.fillStyle = p.color
      for (let k = 0; k < 5; k++) {
        const a = (k / 5) * Math.PI * 2
        ctx.beginPath()
        ctx.arc(Math.cos(a) * p.size * 0.72, Math.sin(a) * p.size * 0.72, p.size * 0.52, 0, Math.PI * 2)
        ctx.fill()
      }
      ctx.fillStyle = '#f2c14e'
      ctx.beginPath()
      ctx.arc(0, 0, p.size * 0.42, 0, Math.PI * 2)
      ctx.fill()
    } else if (p.type === 'fw') {
      ctx.strokeStyle = p.color
      ctx.fillStyle = p.color
      ctx.shadowColor = p.color
      ctx.shadowBlur = 10
      ctx.lineWidth = p.size
      ctx.lineCap = 'round'
      ctx.beginPath()
      ctx.moveTo((p.px ?? p.x) - p.x, (p.py ?? p.y) - p.y)
      ctx.lineTo(0, 0)
      ctx.stroke()
      ctx.beginPath()
      ctx.arc(0, 0, p.size * 0.78, 0, Math.PI * 2)
      ctx.fill()
    } else if (p.type === 'note' || p.type === 'code') {
      ctx.rotate((p.rot || 0) * 0.35)
      ctx.font =
        p.type === 'note'
          ? `600 ${p.size}px Georgia, "Times New Roman", serif`
          : `700 ${p.size}px "JetBrains Mono", Consolas, monospace`
      ctx.fillStyle = p.color
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillText(p.symbol, 0, 0)
    }
    ctx.restore()
  }

  fxParticles = fxParticles.filter((p) => p.life > 0 || p.delay > 0)
  if (fxParticles.length) {
    fxRaf = requestAnimationFrame(tickFx)
  } else {
    fxRaf = 0
    ctx.clearRect(0, 0, FX_SIZE, FX_SIZE)
  }
}

function clearFx() {
  fxParticles = []
  if (fxRaf) {
    cancelAnimationFrame(fxRaf)
    fxRaf = 0
  }
  const ctx = fxCanvas.value?.getContext('2d')
  if (ctx) ctx.clearRect(0, 0, FX_SIZE, FX_SIZE)
}

function spawnConfetti(count = 30, colors = ['#e8743b', '#f2c14e', '#6fbf9c', '#e85d75', '#f4a261', '#fff1d6']) {
  const list = []
  for (let i = 0; i < count; i++) {
    const angle = rand(-Math.PI * 0.92, -Math.PI * 0.08)
    const speed = rand(130, 360)
    const life = rand(1.0, 1.9)
    list.push({
      type: 'confetti',
      x: rand(-24, 24),
      y: rand(-34, 16),
      vx: Math.cos(angle) * speed,
      vy: Math.sin(angle) * speed - 50,
      g: 280,
      drag: 0.986,
      rot: rand(0, Math.PI * 2),
      vr: rand(-10, 10),
      size: rand(7, 12.5),
      color: pick(colors),
      life,
      maxLife: life,
      delay: rand(0, 80),
    })
  }
  addFx(list)
}

function spawnSparks(count = 30, colors = ['#f2c14e', '#ffe394', '#e9a56c', '#fff6d6'], swirl = false) {
  const list = []
  for (let i = 0; i < count; i++) {
    const a = rand(0, Math.PI * 2)
    const r = swirl ? rand(24, 84) : rand(4, 28)
    const life = swirl ? rand(0.8, 1.5) : rand(0.7, 1.3)
    list.push({
      type: 'spark',
      x: Math.cos(a) * r,
      y: Math.sin(a) * r * 0.9,
      vx: swirl ? -Math.sin(a) * rand(90, 190) : Math.cos(a) * rand(50, 160),
      vy: swirl ? Math.cos(a) * rand(60, 140) : Math.sin(a) * rand(50, 150) - 50,
      g: swirl ? -10 : 80,
      drag: 0.986,
      rot: rand(0, Math.PI),
      vr: rand(-5, 5),
      size: rand(3.2, 7),
      color: pick(colors),
      life,
      maxLife: life,
      delay: swirl ? i * 8 : rand(0, 120),
    })
  }
  addFx(list)
}

function spawnFlowers(loop = false) {
  const list = []
  const petalColors = ['#f6a6b8', '#f7c1cf', '#fbe0e6', '#f08a9a', '#fff1f4']
  const petalCount = loop ? 7 : 26
  const flowerCount = loop ? 3 : 9
  for (let i = 0; i < petalCount; i++) {
    const life = rand(1.6, 2.5)
    list.push({
      type: 'petal',
      x: rand(-78, 78),
      y: rand(-20, 36),
      vx: rand(-65, 65),
      vy: rand(-115, -45),
      g: -12,
      drag: 0.992,
      rot: rand(0, Math.PI * 2),
      vr: rand(-2.8, 2.8),
      size: rand(6, 11),
      color: pick(petalColors),
      life,
      maxLife: life,
      delay: rand(0, loop ? 160 : 520),
    })
  }
  for (let i = 0; i < flowerCount; i++) {
    const life = rand(1.8, 2.8)
    list.push({
      type: 'flower',
      x: rand(-84, 84),
      y: rand(-12, 36),
      vx: rand(-30, 30),
      vy: rand(-88, -46),
      g: -8,
      drag: 0.995,
      rot: rand(0, Math.PI * 2),
      vr: rand(-1.4, 1.4),
      size: rand(9, 14),
      color: pick(['#f08a9a', '#f6a6b8', '#f2c14e', '#ffffff']),
      life,
      maxLife: life,
      delay: rand(80, loop ? 220 : 680),
    })
  }
  addFx(list)
}

function spawnFireworks(loop = false) {
  const bursts = loop
    ? [
        {
          delay: 0,
          x: rand(-62, 62),
          y: rand(-118, -66),
          colors: pick([
            ['#f2c14e', '#fff1d6', '#e8743b'],
            ['#6fbf9c', '#f2c14e', '#fff1d6'],
            ['#e85d75', '#f2c14e', '#e9a56c'],
            ['#8fc7e8', '#fff1d6', '#f2c14e'],
          ]),
        },
      ]
    : [
        { delay: 0, x: -68, y: -78, colors: ['#f2c14e', '#fff1d6', '#e8743b'] },
        { delay: 220, x: 70, y: -104, colors: ['#6fbf9c', '#f2c14e', '#fff1d6'] },
        { delay: 460, x: -8, y: -124, colors: ['#e85d75', '#f2c14e', '#e9a56c'] },
        { delay: 720, x: -58, y: -58, colors: ['#e8743b', '#f2c14e', '#fff1d6'] },
        { delay: 940, x: 52, y: -70, colors: ['#6fbf9c', '#fff1d6', '#f08a9a'] },
      ]
  const list = []
  for (const b of bursts) {
    const count = loop ? 34 : 32
    for (let i = 0; i < count; i++) {
      const a = (i / count) * Math.PI * 2 + rand(-0.12, 0.12)
      const speed = rand(95, 230)
      const life = rand(0.95, 1.65)
      list.push({
        type: 'fw',
        x: b.x,
        y: b.y,
        vx: Math.cos(a) * speed,
        vy: Math.sin(a) * speed,
        g: 85,
        drag: 0.97,
        size: rand(2.4, 4.2),
        color: pick(b.colors),
        life,
        maxLife: life,
        delay: b.delay,
      })
    }
  }
  addFx(list)
}

function spawnNotes(loop = false) {
  const list = []
  const colors = ['#e8743b', '#c94f2d', '#6fbf9c', '#e9a56c', '#f2c14e']
  const count = loop ? 4 : 10
  for (let i = 0; i < count; i++) {
    const life = rand(1.3, 2.1)
    list.push({
      type: 'note',
      symbol: pick(['♪', '♫', '♬']),
      x: rand(-82, 82),
      y: rand(-8, 34),
      vx: rand(-32, 32),
      vy: rand(-108, -58),
      g: -10,
      drag: 0.99,
      rot: rand(-0.5, 0.5),
      vr: rand(-1.5, 1.5),
      size: rand(20, 30),
      color: pick(colors),
      life,
      maxLife: life,
      delay: loop ? rand(0, 80) : i * 80,
    })
  }
  addFx(list)
  spawnConfetti(loop ? 7 : 18)
}

function spawnStudyFx(loop = false) {
  const list = []
  const symbols = ['</>', '{ }', '01', '∑', 'π', '∫', 'A+']
  const colors = ['#4f8fbf', '#6fbf9c', '#e8743b', '#c94f2d']
  const count = loop ? 4 : 10
  for (let i = 0; i < count; i++) {
    const life = rand(1.4, 2.1)
    list.push({
      type: 'code',
      symbol: symbols[i % symbols.length],
      x: rand(-82, 82),
      y: rand(-4, 34),
      vx: rand(-28, 28),
      vy: rand(-102, -56),
      g: -8,
      drag: 0.99,
      rot: rand(-0.3, 0.3),
      vr: rand(-0.8, 0.8),
      size: rand(13, 18),
      color: pick(colors),
      life,
      maxLife: life,
      delay: loop ? rand(0, 80) : i * 90,
    })
  }
  addFx(list)
  spawnSparks(loop ? 5 : 12, ['#6fbf9c', '#8fc7e8', '#fff1d6'])
}

function spawnActionFx(kind, loop = false) {
  if (kind === 'lion') {
    spawnConfetti(loop ? 12 : 40, ['#e8743b', '#c94f2d', '#f2c14e', '#ffe394', '#fff1d6'])
    spawnSparks(loop ? 6 : 18, ['#f2c14e', '#ffe394', '#e8743b'])
  } else if (kind === 'spin') {
    spawnSparks(loop ? 12 : 42, ['#f2c14e', '#ffe394', '#e9a56c', '#fff6d6'], true)
    if (!loop) spawnConfetti(16, ['#f2c14e', '#ffe394', '#e8743b'])
  } else if (kind === 'flower') {
    spawnFlowers(loop)
  } else if (kind === 'fireworks') {
    spawnFireworks(loop)
  } else if (kind === 'dance') {
    spawnNotes(loop)
  } else if (kind === 'study') {
    spawnStudyFx(loop)
  } else if (kind === 'cheer' || kind === 'jump') {
    spawnConfetti(loop ? 11 : 36)
    spawnSparks(loop ? 5 : 16)
  } else if (kind === 'shy') {
    spawnSparks(loop ? 4 : 14, ['#f6a6b8', '#f7c1cf', '#fff1f4', '#f2c14e'])
  } else if (kind === 'pout') {
    spawnSparks(loop ? 4 : 14, ['#e8743b', '#f2c14e', '#e85d75'])
  } else if (kind === 'tickle') {
    spawnNotes(loop)
  } else if (kind === 'startle') {
    spawnSparks(loop ? 5 : 18, ['#8fc7e8', '#fff1d6', '#e9a56c'])
  } else if (kind === 'stretch') {
    spawnSparks(loop ? 4 : 12, ['#6fbf9c', '#fff1d6', '#f2c14e'])
  } else if (kind === 'napwake') {
    spawnSparks(loop ? 4 : 12, ['#8fc7e8', '#f2c14e', '#fff1d6'])
  }
}

/* ---------------- 动作播放 ---------------- */
function clearActionTimers() {
  clearTimeout(actionTimer)
  clearInterval(frameTimer)
  clearInterval(fxLoopTimer)
  frameTimer = 0
  fxLoopTimer = 0
}

function finishAction() {
  clearActionTimers()
  clearTimeout(videoLoadTimer)
  videoLoadTimer = 0
  activeAction.value = ''
  actionFrameIndex.value = 0
  videoReady.value = persona.value === 'fish'
  videoFailed.value = false
  clearFx()
  if (!sending.value && !dragging.value && !fling.active) setState(ambientState(), 0)
}

function startSpriteAction(kind) {
  videoFailed.value = true
  spawnActionFx(kind)
  if (FX_INTERVALS[kind]) {
    fxLoopTimer = window.setInterval(() => {
      if (activeAction.value === kind) spawnActionFx(kind, true)
    }, FX_INTERVALS[kind])
  }
  actionTimer = window.setTimeout(finishAction, ACTION_DURATIONS[kind] || 4200)
}

function playAction(kind) {
  menuOpen.value = false
  clearActionTimers()
  clearTimeout(videoLoadTimer)
  clearTimeout(stateTimer)
  clearFx()
  activeAction.value = kind
  actionFrameIndex.value = 0
  videoFailed.value = false
  videoReady.value = false
  const frames = ACTION_FRAMES[kind] || ['cheer', 'celebrate', 'idle']
  if (frames.length > 1) {
    frameTimer = window.setInterval(() => {
      actionFrameIndex.value = (actionFrameIndex.value + 1) % frames.length
    }, ACTION_INTERVALS[kind] || 170)
  }
  const meta = ACTION_META[kind]
  if (meta?.line) showBubble(meta.line, 5600)
  if (kind === 'lion') {
    playSound('done')
    playDrum()
  } else if (['fireworks', 'dance', 'flower', 'spin', 'cheer', 'jump', 'stretch'].includes(kind)) {
    playSound('done')
  }
  if (persona.value === 'fish') {
    // 大肥鱼模式：动作播放原版动作视频，加载失败时展示静态立绘并按时长结束
    nextTick(() => {
      const video = actionVideoRef.value
      if (!video) {
        startFishFallback(kind)
        return
      }
      try {
        video.loop = false
        video.currentTime = 0
        video.playbackRate = 1
        const played = video.play()
        if (played && typeof played.catch === 'function') {
          played.catch(() => {
            if (activeAction.value === kind && !videoReady.value) startFishFallback(kind)
          })
        }
      } catch {
        startFishFallback(kind)
      }
    })
    videoLoadTimer = window.setTimeout(() => {
      if (activeAction.value === kind && !videoReady.value) startFishFallback(kind)
    }, 2200)
  } else if (ACTION_VIDEOS[kind]) {
    nextTick(() => {
      const video = actionVideoRef.value
      if (!video) {
        startSpriteAction(kind)
        return
      }
      try {
        video.loop = false
        video.currentTime = 0
        video.playbackRate = 1
        const played = video.play()
        if (played && typeof played.catch === 'function') {
          played.catch(() => {
            if (activeAction.value === kind && !videoReady.value) startSpriteAction(kind)
          })
        }
      } catch {
        startSpriteAction(kind)
      }
    })
    // 视频加载超时则降级到立绘特效
    videoLoadTimer = window.setTimeout(() => {
      if (activeAction.value === kind && !videoReady.value) startSpriteAction(kind)
    }, 2200)
  } else {
    startSpriteAction(kind)
  }
}

function startFishFallback(kind) {
  videoFailed.value = true
  clearTimeout(actionTimer)
  actionTimer = window.setTimeout(finishAction, ACTION_DURATIONS[kind] || 4200)
}

function onActionVideoReady() {
  videoReady.value = true
  if (!activeAction.value) return
  clearTimeout(videoLoadTimer)
  clearTimeout(actionTimer)
  // 兜底：视频正常 10 秒左右结束，避免 ended 事件丢失导致动作卡住
  actionTimer = window.setTimeout(finishAction, 13000)
}

function onActionVideoError() {
  clearTimeout(videoLoadTimer)
  if (persona.value === 'fish') {
    videoFailed.value = true
    if (activeAction.value) startFishFallback(activeAction.value)
    return
  }
  if (activeAction.value) startSpriteAction(activeAction.value)
}

// 切换大肥鱼 / 小格形象：保留位置、大小等设置，立即切换对应动作素材与头像
function switchPersona(target) {
  if (!PET_PERSONAS[target] || persona.value === target) return
  finishAction()
  persona.value = target
  menuOpen.value = false
  menuView.value = 'actions'
  videoFailed.value = false
  videoReady.value = false
  saveSettings()
  if (target === 'fish') {
    showBubble('大肥鱼来啦！接下来由我陪你一起学习～', 4200)
  } else {
    showBubble('小格回来啦！继续一起加油～', 4200)
  }
}

// 大肥鱼待机视频随形象/动作切换后自动循环播放
watch([activeVideo, persona], async () => {
  if (!activeVideo.value) return
  await nextTick()
  const video = actionVideoRef.value
  if (!video) return
  const isIdle = persona.value === 'fish' && !activeAction.value
  video.loop = isIdle
  if (!isIdle) return
  try {
    if (video.getAttribute('src') === activeVideo.value) {
      video.currentTime = 0
      const played = video.play()
      if (played && typeof played.catch === 'function') played.catch(() => {})
    }
  } catch {
    /* 自动播放失败时保留静态立绘 */
  }
})

function playClickResponse() {
  if (hidden.value || dragging.value || fling.active) return
  let key = pick(CLICK_ACTION_KEYS)
  let guard = 0
  while (key === lastClickKey && guard < 5) {
    key = pick(CLICK_ACTION_KEYS)
    guard += 1
  }
  lastClickKey = key
  playAction(key)
}

function playRandomAction() {
  if (hidden.value || dragging.value || fling.active) return
  let key = pick(RANDOM_ACTION_KEYS)
  let guard = 0
  while (key === activeAction.value && guard < 6) {
    key = pick(RANDOM_ACTION_KEYS)
    guard += 1
  }
  playAction(key)
}

function toggleMenu() {
  if (hidden.value) return
  clearTimeout(singleClickTimer)
  singleClickTimer = 0
  lastTapAt = 0
  if (menuOpen.value) {
    menuOpen.value = false
    return
  }
  menuOpen.value = true
  menuView.value = 'actions'
  chatOpen.value = false
  bubble.value = ''
  if (activeAction.value) finishAction()
}

function openChatFromMenu() {
  menuOpen.value = false
  if (activeAction.value) finishAction()
  if (!chatOpen.value) toggleChat()
}

function toggleChat() {
  if (hidden.value) return
  chatOpen.value = !chatOpen.value
  menuOpen.value = false
  if (activeAction.value) finishAction()
  if (chatOpen.value) {
    bubble.value = ''
    if (!messages.value.length) {
      messages.value.push({
        role: 'assistant',
        content: `嗨，我是${personaName.value}～ 学习上遇到问题、需要规划，或者想被鼓励，都可以告诉我。`,
      })
    }
    nextTick(() => {
      scrollChat()
      inputEl.value?.focus()
    })
  }
}

function closeChat() {
  chatOpen.value = false
}

function newChat() {
  if (sending.value) return
  sessionId.value = ''
  suggestions.value = []
  input.value = ''
  messages.value = [
    {
      role: 'assistant',
      content: '新的对话开始啦～ 今天想先解决什么问题？',
    },
  ]
  nextTick(() => inputEl.value?.focus())
}

function scrollChat() {
  nextTick(() => {
    if (chatBody.value) chatBody.value.scrollTop = chatBody.value.scrollHeight
  })
}

function buildMessage(raw) {
  const selection = window.getSelection?.()?.toString().trim().slice(0, 600)
  if (selection && selection.length >= 2 && !raw.includes(selection)) {
    const title = route.meta?.title || '学习页面'
    return `我在「${title}」选中了这段内容：\n"""${selection}"""\n请结合它回答：${raw}`
  }
  return raw
}

async function send(text) {
  const raw = String(text ?? input.value).trim()
  if (!raw || sending.value) return
  input.value = ''
  suggestions.value = []
  messages.value.push({ role: 'user', content: raw })
  messages.value.push({ role: 'assistant', content: '', pending: true })
  const idx = messages.value.length - 1
  sending.value = true
  setState('thinking', 0)
  showBubble('让我想想…', 3000)
  scrollChat()
  try {
    const res = await api.post(
      '/ai/chat',
      { message: buildMessage(raw), sessionId: sessionId.value || null },
      { timeout: 90000 }
    )
    sessionId.value = res.sessionId || sessionId.value
    const reply = res.reply || res.messages?.[1]?.content || '我暂时没想好怎么回答，再问我一次吧～'
    messages.value[idx] = { role: 'assistant', content: reply, pending: false }
    suggestions.value = (res.suggestions || []).slice(0, 3)
    setState('cheer', 2600)
    showBubble('搞定啦！还有不懂的继续问我～', 3400)
    playSound('done')
    spawnConfetti(14)
  } catch (e) {
    messages.value[idx] = {
      role: 'assistant',
      content: `呜…我这会儿有点转不过来：${e?.message || '请求失败'}。你可以稍后再试一次，我先陪你缓一缓。`,
      pending: false,
    }
    setState('error', 3000)
    showBubble('出错啦，让我缓一缓…', 3400)
    playSound('error')
  } finally {
    sending.value = false
    scrollChat()
  }
}

function runQuick(prompt) {
  if (prompt.action === 'cheer') {
    const msg = pickEncouragement()
    cheer(msg, 'celebrate', 5200)
    messages.value.push({ role: 'assistant', content: msg })
    scrollChat()
    return
  }
  if (prompt.dynamic) {
    const title = route.meta?.title || '当前页面'
    const selection = window.getSelection?.()?.toString().trim().slice(0, 600)
    let msg = `我正在「${title}」页面（${route.path}），请告诉我这个页面能做什么，以及新手应该从哪里开始。`
    if (selection) msg += ` 另外，请解释我选中的内容："""${selection}"""`
    send(msg)
    return
  }
  send(prompt.text)
}

/* ---------------- 拖拽与反弹物理 ---------------- */
function stopFling() {
  if (!fling.active) return
  fling.active = false
  cancelAnimationFrame(fling.raf)
  saveSettings()
}

function startFling(vx, vy) {
  stopFling()
  fling.active = true
  fling.vx = vx
  fling.vy = vy
  fling.last = performance.now()
  fling.bounced = false
  clearTimeout(stateTimer)
  spriteState.value = 'guilty'
  const step = (now) => {
    if (!fling.active) return
    const dt = Math.min(0.032, Math.max(0.008, (now - fling.last) / 1000))
    fling.last = now
    let nx = x.value + fling.vx * dt
    let ny = y.value + fling.vy * dt
    const minX = 8
    const maxX = Math.max(minX, viewport.w - petBoxW.value - 16)
    const minY = 8
    const maxY = Math.max(minY, viewport.h - petHeight.value - 8)
    let hit = false
    if (nx <= minX) {
      nx = minX
      fling.vx = Math.abs(fling.vx) * 0.68
      hit = true
    } else if (nx >= maxX) {
      nx = maxX
      fling.vx = -Math.abs(fling.vx) * 0.68
      hit = true
    }
    if (ny <= minY) {
      ny = minY
      fling.vy = Math.abs(fling.vy) * 0.68
      hit = true
    } else if (ny >= maxY) {
      ny = maxY
      fling.vy = -Math.abs(fling.vy) * 0.68
      hit = true
    }
    x.value = nx
    y.value = ny
    if (hit && !fling.bounced) {
      fling.bounced = true
      showBubble('哎哟，弹回来啦～', 1900)
      playTone(170, 72, 0.13, 0.14)
      spawnSparks(8, ['#f2c14e', '#fff1d6'])
    }
    const damping = Math.pow(0.982, dt * 60)
    fling.vx *= damping
    fling.vy *= damping
    if (Math.hypot(fling.vx, fling.vy) < 26) {
      fling.active = false
      saveSettings()
      setState(ambientState(), 0)
      return
    }
    fling.raf = requestAnimationFrame(step)
  }
  fling.raf = requestAnimationFrame(step)
}

function clearLongPress() {
  clearTimeout(longPressTimer)
  longPressTimer = 0
}

function onPetPointerDown(e) {
  if (e.pointerType === 'mouse' && e.button !== 0) return
  e.preventDefault()
  stopFling()
  clearTimeout(singleClickTimer)
  singleClickTimer = 0
  dragging.value = true
  longPressFired = false
  dragStart = { px: e.clientX, py: e.clientY, ox: x.value, oy: y.value, moved: false }
  dragLast = { x: e.clientX, y: e.clientY, t: performance.now(), vx: 0, vy: 0 }
  clearLongPress()
  // 与桌宠一致：长按（触屏）或按住不动打开菜单
  longPressTimer = window.setTimeout(() => {
    if (!dragging.value || dragStart.moved) return
    longPressFired = true
    toggleMenu()
  }, 520)
  try {
    petRef.value?.setPointerCapture?.(e.pointerId)
  } catch {
    /* 忽略捕获失败 */
  }
}

function onPointerMove(e) {
  if (!dragging.value) return
  const dx = e.clientX - dragStart.px
  const dy = e.clientY - dragStart.py
  const now = performance.now()
  const dt = now - dragLast.t
  if (dt > 0 && dt < 220) {
    const ivx = ((e.clientX - dragLast.x) / dt) * 1000
    const ivy = ((e.clientY - dragLast.y) / dt) * 1000
    dragLast.vx = dragLast.vx * 0.55 + ivx * 0.45
    dragLast.vy = dragLast.vy * 0.55 + ivy * 0.45
  } else if (dt >= 220) {
    dragLast.vx = 0
    dragLast.vy = 0
  }
  dragLast.x = e.clientX
  dragLast.y = e.clientY
  dragLast.t = now
  if (!dragStart.moved && Math.hypot(dx, dy) > 5) {
    dragStart.moved = true
    clearLongPress()
    menuOpen.value = false
    if (activeAction.value) finishAction()
    setState('guilty', 0)
    showBubble('轻点一下放我下来，甩出去还会弹哦～', 2400)
  }
  if (dragStart.moved) {
    const [nx, ny] = clampPos(dragStart.ox + dx, dragStart.oy + dy)
    x.value = nx
    y.value = ny
  }
}

function onPointerUp(e) {
  if (!dragging.value) return
  dragging.value = false
  clearLongPress()
  try {
    petRef.value?.releasePointerCapture?.(e.pointerId)
  } catch {
    /* 忽略释放失败 */
  }
  if (dragStart.moved) {
    const idle = performance.now() - dragLast.t
    let vx = idle > 140 ? 0 : dragLast.vx
    let vy = idle > 140 ? 0 : dragLast.vy
    const speed = Math.hypot(vx, vy)
    if (speed > 1500) {
      vx = (vx / speed) * 1500
      vy = (vy / speed) * 1500
    }
    if (Math.hypot(vx, vy) > 90) {
      startFling(vx, vy)
    } else {
      saveSettings()
      setState(ambientState(), 0)
      showBubble('就待在这里陪你啦～', 2400)
    }
    return
  }
  if (longPressFired) {
    longPressFired = false
    return
  }
  handlePetTap()
}

// 与桌宠一致：单击播放随机「点击回应」，双击播放随机动作
function handlePetTap() {
  const now = performance.now()
  if (now - lastTapAt < 300) {
    lastTapAt = 0
    clearTimeout(singleClickTimer)
    singleClickTimer = 0
    playRandomAction()
    return
  }
  lastTapAt = now
  clearTimeout(singleClickTimer)
  singleClickTimer = window.setTimeout(() => {
    singleClickTimer = 0
    lastTapAt = 0
    playClickResponse()
  }, 280)
}

/* ---------------- 显示 / 设置 ---------------- */
function hidePet() {
  stopFling()
  finishAction()
  hidden.value = true
  chatOpen.value = false
  menuOpen.value = false
  bubble.value = ''
  saveSettings()
}

function restorePet() {
  hidden.value = false
  menuOpen.value = false
  const [nx, ny] = clampPos(x.value, y.value)
  x.value = nx
  y.value = ny
  saveSettings()
  setState('cheer', 2300)
  showBubble('我回来啦！单击互动，双击随机动作，右键或长按打开菜单～', 4800)
  spawnConfetti(14)
}

function setSize(key) {
  if (!SIZE_MAP[key]) return
  sizeKey.value = key
  nextTick(() => {
    const [nx, ny] = clampPos(x.value, y.value)
    x.value = nx
    y.value = ny
    saveSettings()
  })
}

function toggleSound() {
  soundOn.value = !soundOn.value
  saveSettings()
  if (soundOn.value) playSound('done')
}

function resetPosition() {
  stopFling()
  const [dx, dy] = defaultPos()
  x.value = dx
  y.value = dy
  menuOpen.value = false
  saveSettings()
  setState('cheer', 1800)
  showBubble('回到最显眼的位置啦～', 2600)
}

function onResize() {
  viewport.w = window.innerWidth
  viewport.h = window.innerHeight
  if (!ready.value) return
  if (fling.active) stopFling()
  const [nx, ny] = clampPos(x.value, y.value)
  x.value = nx
  y.value = ny
}

function onWindowClick(e) {
  if (!menuOpen.value) return
  const target = e.target
  if (target?.closest?.('.pet-root, .pet-actions, .pet-restore, .pet-chat')) return
  menuOpen.value = false
}

function onGlobalKeydown(e) {
  if (e.key === 'Escape') {
    if (menuOpen.value) menuOpen.value = false
    else if (chatOpen.value) chatOpen.value = false
  }
}

function onVisibilityChange() {
  if (document.hidden) {
    clearTimeout(bubbleTimer)
  }
}

function onIdleTick() {
  if (hidden.value || chatOpen.value || sending.value || dragging.value || menuOpen.value || activeAction.value) return
  if (fling.active || activeAction.value) return
  if (document.visibilityState === 'hidden' || bubble.value) return
  if (Math.random() < 0.3) return
  showBubble(pickEncouragement(), 5200)
  setState('cheer', 2200)
}

// 与桌宠一致：空闲一段时间后随机播一段动作（不打扰聊天/菜单/拖拽）
function scheduleIdleAction() {
  clearTimeout(idleActionTimer)
  idleActionTimer = window.setTimeout(
    () => {
      if (
        !hidden.value &&
        !chatOpen.value &&
        !menuOpen.value &&
        !sending.value &&
        !dragging.value &&
        !fling.active &&
        !activeAction.value &&
        !bubble.value &&
        document.visibilityState === 'visible'
      ) {
        playAction(pick(IDLE_ACTION_KEYS))
      }
      scheduleIdleAction()
    },
    32000 + Math.random() * 24000
  )
}

onMounted(() => {
  viewport.w = window.innerWidth
  viewport.h = window.innerHeight
  loadSettings()
  const [dx, dy] = defaultPos()
  const hasSavedPos = settings.x !== null && settings.x !== undefined && settings.y !== null && settings.y !== undefined
  const nx = hasSavedPos && Number.isFinite(Number(settings.x)) ? Number(settings.x) : dx
  const ny = hasSavedPos && Number.isFinite(Number(settings.y)) ? Number(settings.y) : dy
  const [cx, cy] = clampPos(nx, ny)
  x.value = cx
  y.value = cy
  ready.value = true
  spriteState.value = ambientState()
  saveSettings()

  window.addEventListener('pointermove', onPointerMove, { passive: true })
  window.addEventListener('pointerup', onPointerUp)
  window.addEventListener('pointercancel', onPointerUp)
  window.addEventListener('resize', onResize)
  window.addEventListener('keydown', onGlobalKeydown)
  window.addEventListener('click', onWindowClick)
  document.addEventListener('visibilitychange', onVisibilityChange)
  idleTimer = window.setInterval(onIdleTick, 56000)
  scheduleIdleAction()
  blinkTimer = window.setInterval(() => {
    if (hidden.value || dragging.value || activeAction.value) return
    if (!['idle', 'reading', 'waiting', 'typing'].includes(spriteState.value)) return
    blink.value = true
    clearTimeout(blinkOffTimer)
    blinkOffTimer = window.setTimeout(() => {
      blink.value = false
    }, 150)
  }, 3600)
  microTimer = window.setInterval(() => {
    if (hidden.value || dragging.value || activeAction.value || menuOpen.value || sending.value || fling.active) return
    if (spriteState.value !== ambientState()) return
    if (Math.random() < 0.55) setState('cheer', 1600)
  }, 17000)

  window.setTimeout(() => {
    // 用户已经触发动作、打开菜单或开始对话时不再用开场白覆盖当前气泡
    if (
      hidden.value ||
      activeAction.value ||
      menuOpen.value ||
      chatOpen.value ||
      sending.value ||
      dragging.value ||
      fling.active
    )
      return
    let greeted = false
    try {
      greeted = sessionStorage.getItem(GREET_KEY) === '1'
      sessionStorage.setItem(GREET_KEY, '1')
    } catch {
      /* 忽略存储异常 */
    }
    if (!greeted) {
      cheer(
        `嗨，我是${personaName.value}，你的 AI 学习搭子～ 单击互动，双击随机动作，右键或长按打开菜单。`,
        'cheer',
        6800
      )
    } else {
      showRouteTip()
    }
  }, 900)
})

onBeforeUnmount(() => {
  stopFling()
  clearActionTimers()
  clearFx()
  clearTimeout(bubbleTimer)
  clearTimeout(stateTimer)
  clearTimeout(routeTimer)
  clearTimeout(blinkOffTimer)
  clearInterval(idleTimer)
  clearInterval(blinkTimer)
  clearInterval(microTimer)
  clearTimeout(idleActionTimer)
  clearTimeout(videoLoadTimer)
  clearTimeout(singleClickTimer)
  clearLongPress()
  window.removeEventListener('pointermove', onPointerMove)
  window.removeEventListener('pointerup', onPointerUp)
  window.removeEventListener('pointercancel', onPointerUp)
  window.removeEventListener('resize', onResize)
  window.removeEventListener('keydown', onGlobalKeydown)
  window.removeEventListener('click', onWindowClick)
  document.removeEventListener('visibilitychange', onVisibilityChange)
})

watch(
  () => route.fullPath,
  () => {
    clearTimeout(routeTimer)
    if (!sending.value && !activeAction.value && !fling.active) setState(ambientState(), 0)
    routeTimer = window.setTimeout(showRouteTip, 800)
  }
)
</script>

<template>
  <teleport to="body">
    <div v-if="ready && !hidden" class="pet-layer">
      <transition name="pet-pop">
        <section
          v-if="chatOpen"
          class="pet-chat"
          :style="panelStyle"
          :aria-label="`${personaName} AI 学习搭子对话`"
          @pointerdown.stop
          @click.stop
        >
          <header class="pc-head">
            <div class="pc-id">
              <span class="pc-avatar-wrap"><img :src="personaAvatar" alt="" /></span>
              <div>
                <b>{{ personaName }} · AI 学习搭子</b>
                <span><i class="pc-online" /> 在线陪你学习</span>
              </div>
            </div>
            <div class="pc-head-actions">
              <button type="button" title="新对话" aria-label="新对话" @click="newChat">
                <RotateCcw :size="14" />
              </button>
              <button type="button" title="收起对话" aria-label="收起对话" @click="closeChat"><X :size="15" /></button>
            </div>
          </header>

          <div ref="chatBody" class="pc-body">
            <div v-for="(m, i) in messages" :key="i" class="pc-msg" :class="m.role">
              <template v-if="m.role === 'assistant'">
                <img class="pc-msg-avatar" :src="personaAvatar" :alt="personaName" />
                <div class="pc-bubble">
                  <div v-if="m.pending" class="pc-typing"><span /><span /><span /></div>
                  <MarkdownView v-else :content="m.content" />
                </div>
              </template>
              <template v-else>
                <div class="pc-bubble user">{{ m.content }}</div>
              </template>
            </div>

            <div v-if="messages.length <= 1 && !sending" class="pc-quick">
              <button v-for="q in quickPrompts" :key="q.label" type="button" @click="runQuick(q)">{{ q.label }}</button>
            </div>
            <div v-if="suggestions.length" class="pc-suggest">
              <button v-for="s in suggestions" :key="s" type="button" @click="send(s)">{{ s }}</button>
            </div>
          </div>

          <form class="pc-compose" @submit.prevent="send()">
            <textarea
              ref="inputEl"
              v-model="input"
              rows="1"
              :placeholder="`问${personaName}：这道题怎么做 / 帮我安排今天…`"
              @keydown.enter.exact.prevent="send()"
            />
            <button type="submit" :disabled="sending || !input.trim()" aria-label="发送">
              <Send :size="15" />
            </button>
          </form>
          <div class="pc-foot">回答由 AI 生成，仅供学习参考 · 拖动{{ personaName }}可换位置</div>
        </section>
      </transition>

      <div class="pet-root" :class="{ dragging }" :style="rootStyle">
        <transition name="pet-bubble">
          <div
            v-if="bubble"
            :key="bubbleKey"
            class="pet-bubble"
            :class="[bubbleClasses, { 'bubble-video': usingVideo }]"
          >
            {{ bubble }}
          </div>
        </transition>

        <transition name="pet-pop">
          <div v-if="menuOpen" class="pet-actions" :style="menuStyle" @pointerdown.stop @click.stop>
            <template v-if="menuView === 'actions'">
              <header class="pa-head">
                <div class="pa-title">
                  <b>{{ personaName }} · 想做什么？</b>
                  <span>点一下，我陪你玩会儿或帮你学习</span>
                </div>
                <button type="button" class="pa-close" aria-label="关闭菜单" @click="menuOpen = false">
                  <X :size="14" />
                </button>
              </header>

              <div class="pa-func">
                <button type="button" class="pa-func-btn primary" @click="openChatFromMenu">
                  <MessageCircle :size="15" /><span>AI 问答</span>
                </button>
                <button type="button" class="pa-func-btn" @click="menuView = 'settings'">
                  <Settings2 :size="15" /><span>设置</span>
                </button>
                <button type="button" class="pa-func-btn danger" @click="hidePet">
                  <Minus :size="15" /><span>隐藏</span>
                </button>
              </div>

              <div class="pa-label">休闲动作</div>
              <div class="pa-actions">
                <button
                  v-for="a in funActions"
                  :key="a.key"
                  type="button"
                  class="pa-action"
                  :class="'act-' + a.key"
                  @click="playAction(a.key)"
                >
                  <span class="pa-emoji">{{ a.emoji }}</span>
                  <span class="pa-action-main"
                    ><b>{{ a.label }}</b
                    ><small>{{ a.desc }}</small></span
                  >
                </button>
              </div>
              <div class="pa-tip">单击互动 · 双击随机动作 · 右键/长按打开菜单 · 拖动可换位置并反弹</div>
            </template>

            <template v-else>
              <header class="pa-head">
                <button type="button" class="pa-back" aria-label="返回动作菜单" @click="menuView = 'actions'">
                  <ArrowLeft :size="14" />
                </button>
                <div class="pa-title">
                  <b>{{ personaName }}设置</b>
                  <span>调整形象、大小、提示音和位置</span>
                </div>
                <button type="button" class="pa-close" aria-label="关闭设置" @click="menuOpen = false">
                  <X :size="14" />
                </button>
              </header>
              <div class="pa-set-row">
                <span>大小</span>
                <div class="pm-sizes">
                  <button
                    v-for="s in SIZES"
                    :key="s.key"
                    type="button"
                    :class="{ active: sizeKey === s.key }"
                    @click="setSize(s.key)"
                  >
                    {{ s.label }}
                  </button>
                </div>
              </div>
              <button
                type="button"
                class="pa-set-item"
                @click="switchPersona(persona === 'claude' ? 'fish' : 'claude')"
              >
                <ArrowLeftRight :size="15" />
                <span>{{ persona === 'claude' ? '切换为大肥鱼' : '切换为小格' }}</span>
                <em>{{ persona === 'claude' ? '大肥鱼' : '小格' }}</em>
              </button>
              <button type="button" class="pa-set-item" @click="toggleSound">
                <component :is="soundOn ? Volume2 : VolumeX" :size="15" />
                <span>提示音</span>
                <em>{{ soundOn ? '开' : '关' }}</em>
              </button>
              <button type="button" class="pa-set-item" @click="resetPosition">
                <RotateCcw :size="15" /><span>回到默认位置</span>
              </button>
              <button type="button" class="pa-set-item danger" @click="hidePet">
                <Minus :size="15" /><span>隐藏{{ personaName }}</span>
              </button>
              <div class="pa-tip">拖动{{ personaName }}可移动，甩出去会在窗口边缘反弹</div>
            </template>
          </div>
        </transition>

        <div
          ref="petRef"
          class="pet-stage"
          :style="{ height: petHeight + 'px' }"
          role="button"
          tabindex="0"
          :aria-label="
            menuOpen ? `关闭${personaName}功能菜单` : `${personaName}：单击互动，双击随机动作，右键或长按打开菜单`
          "
          @pointerdown="onPetPointerDown"
          @click.stop
          @contextmenu.prevent="toggleMenu"
          @keydown.enter.prevent="toggleMenu"
          @keydown.space.prevent="toggleMenu"
        >
          <span class="pet-shadow" />
          <span
            v-if="activeAction && !usingVideo && persona === 'claude'"
            class="pet-aura"
            :class="'aura-' + activeAction"
            aria-hidden="true"
          />
          <canvas
            v-if="!usingVideo && persona === 'claude'"
            ref="fxCanvas"
            class="pet-fx"
            width="320"
            height="320"
            aria-hidden="true"
          />

          <transition name="pet-pop">
            <div
              v-if="activeAction === 'lion' && !usingVideo && persona === 'claude'"
              class="pet-lion"
              aria-hidden="true"
            >
              <svg viewBox="0 0 140 120">
                <defs>
                  <radialGradient id="lionFace" cx="50%" cy="42%" r="62%">
                    <stop offset="0%" stop-color="#f47a4a" />
                    <stop offset="100%" stop-color="#c43a1f" />
                  </radialGradient>
                  <linearGradient id="lionGold" x1="0" y1="0" x2="1" y2="1">
                    <stop offset="0%" stop-color="#ffe394" />
                    <stop offset="100%" stop-color="#d99a2b" />
                  </linearGradient>
                </defs>
                <g fill="#fff7ea" stroke="#e8743b" stroke-width="3">
                  <circle cx="24" cy="44" r="15" />
                  <circle cx="22" cy="68" r="15" />
                  <circle cx="34" cy="90" r="14" />
                  <circle cx="116" cy="44" r="15" />
                  <circle cx="118" cy="68" r="15" />
                  <circle cx="106" cy="90" r="14" />
                  <circle cx="42" cy="22" r="14" />
                  <circle cx="70" cy="14" r="15" />
                  <circle cx="98" cy="22" r="14" />
                </g>
                <path d="M30 30 Q16 10 40 16 Z" fill="url(#lionGold)" stroke="#b8832c" stroke-width="3" />
                <path d="M110 30 Q124 10 100 16 Z" fill="url(#lionGold)" stroke="#b8832c" stroke-width="3" />
                <path
                  d="M70 16 Q62 2 54 10 Q66 10 70 22 Q74 10 86 10 Q78 2 70 16Z"
                  fill="url(#lionGold)"
                  stroke="#b8832c"
                  stroke-width="2.5"
                />
                <ellipse cx="70" cy="66" rx="43" ry="38" fill="url(#lionFace)" stroke="#8f2412" stroke-width="4" />
                <circle cx="70" cy="36" r="11" fill="url(#lionGold)" stroke="#a86a1c" stroke-width="3" />
                <circle cx="70" cy="36" r="4.5" fill="#fff8dc" />
                <path d="M34 52 Q48 38 62 50" fill="none" stroke="#fff7ea" stroke-width="8" stroke-linecap="round" />
                <path d="M106 52 Q92 38 78 50" fill="none" stroke="#fff7ea" stroke-width="8" stroke-linecap="round" />
                <circle cx="48" cy="64" r="12" fill="#fff8ea" stroke="#8f2412" stroke-width="2.5" />
                <circle cx="92" cy="64" r="12" fill="#fff8ea" stroke="#8f2412" stroke-width="2.5" />
                <circle cx="50" cy="65" r="6.5" fill="#1d2b25" />
                <circle cx="90" cy="65" r="6.5" fill="#1d2b25" />
                <circle cx="47" cy="62" r="2.2" fill="#fff" />
                <circle cx="87" cy="62" r="2.2" fill="#fff" />
                <circle cx="34" cy="78" r="7" fill="#ff9a7a" opacity=".75" />
                <circle cx="106" cy="78" r="7" fill="#ff9a7a" opacity=".75" />
                <ellipse cx="70" cy="78" rx="10" ry="7" fill="url(#lionGold)" stroke="#a86a1c" stroke-width="2.5" />
                <path
                  d="M42 88 Q70 108 98 88 Q70 98 42 88 Z"
                  fill="#7d1a12"
                  stroke="#fff7ea"
                  stroke-width="4"
                  stroke-linejoin="round"
                />
                <path d="M56 93 Q70 101 84 93" fill="none" stroke="#ffb199" stroke-width="3" stroke-linecap="round" />
                <path
                  d="M20 78 Q8 74 4 78 M20 86 Q8 88 4 94 M120 78 Q132 74 136 78 M120 86 Q132 88 136 94"
                  fill="none"
                  stroke="#fff7ea"
                  stroke-width="2.5"
                  stroke-linecap="round"
                />
              </svg>
            </div>
          </transition>

          <transition name="pet-pop">
            <div
              v-if="
                !usingVideo &&
                persona === 'claude' &&
                (activeAction === 'sleep' || (activeAction === 'napwake' && displaySpriteKey === 'sleep'))
              "
              class="pet-zzz"
              aria-hidden="true"
            >
              <span>Z</span><span>z</span><span>z</span>
            </div>
          </transition>

          <div v-if="!usingVideo" class="pet-float" :class="persona === 'fish' ? '' : floatClasses">
            <img
              :key="persona === 'fish' ? 'fish' : displaySpriteKey"
              :src="persona === 'fish' ? personaMeta.sprite : displaySprite"
              class="pet-sprite"
              :style="{ height: petHeight + 'px' }"
              :alt="`${personaName} · ${persona === 'fish' ? '待机' : spriteLabel}`"
              draggable="false"
            />
          </div>
          <div v-else class="pet-video-wrap" :class="{ 'is-ready': videoReady }">
            <video
              ref="actionVideoRef"
              class="pet-video"
              :src="activeVideo"
              :loop="persona === 'fish' && !activeAction"
              :style="{ height: videoHeight + 'px', top: -Math.round(videoHeight * 0.158) + 'px' }"
              autoplay
              muted
              playsinline
              preload="auto"
              aria-hidden="true"
              @loadeddata="onActionVideoReady"
              @canplay="onActionVideoReady"
              @ended="finishAction"
              @error="onActionVideoError"
            />
          </div>
        </div>

        <button
          type="button"
          class="pet-more"
          title="打开菜单（右键 / 长按）"
          :aria-label="`打开${personaName}菜单`"
          @pointerdown.stop
          @click.stop="toggleMenu"
        >
          <MoreHorizontal :size="15" />
        </button>

        <div v-if="spriteState === 'reading' && !dragging && !menuOpen && !activeAction" class="pet-status">
          <span class="pet-status-dot" /> 陪你学习中
        </div>
      </div>
    </div>

    <transition name="pet-pop">
      <button
        v-if="ready && hidden"
        type="button"
        class="pet-restore"
        :title="`召唤${personaName}`"
        :aria-label="`召唤${personaName}`"
        @click="restorePet"
      >
        <span class="pet-restore-avatar"><img :src="personaAvatar" alt="" /></span>
        <span>召唤{{ personaName }}</span>
      </button>
    </transition>
  </teleport>
</template>

<style scoped>
/* ---------------- 宠物主体 ---------------- */
.pet-layer {
  position: fixed;
  inset: 0;
  z-index: 5000;
  pointer-events: none;
}

.pet-root {
  position: fixed;
  z-index: 5002;
  pointer-events: none;
  user-select: none;
  -webkit-user-select: none;
}

.pet-stage {
  position: relative;
  width: 100%;
  min-height: 110px;
  display: grid;
  place-items: end center;
  pointer-events: auto;
  cursor: grab;
  touch-action: none;
  outline: none;
}
.pet-stage:active,
.pet-root.dragging .pet-stage {
  cursor: grabbing;
}
.pet-stage:focus-visible {
  outline: 2px solid rgba(201, 79, 45, 0.45);
  outline-offset: 6px;
  border-radius: 20px;
}

.pet-shadow {
  position: absolute;
  left: 50%;
  bottom: 2px;
  width: 58%;
  height: 14px;
  transform: translateX(-50%);
  border-radius: 50%;
  background: radial-gradient(ellipse, rgba(23, 33, 30, 0.28), transparent 70%);
  filter: blur(2px);
  z-index: 0;
}

.pet-aura {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 190px;
  height: 190px;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  filter: blur(20px);
  opacity: 0.55;
  z-index: 0;
  pointer-events: none;
  animation: aura-pulse 1.6s ease-in-out infinite;
}
.aura-lion {
  background: radial-gradient(circle, rgba(242, 193, 78, 0.75), rgba(201, 79, 45, 0.25) 55%, transparent 72%);
}
.aura-spin {
  background: radial-gradient(circle, rgba(242, 193, 78, 0.8), rgba(233, 165, 108, 0.28) 55%, transparent 72%);
}
.aura-flower {
  background: radial-gradient(circle, rgba(246, 166, 184, 0.75), rgba(242, 193, 78, 0.2) 55%, transparent 72%);
}
.aura-fireworks {
  background: radial-gradient(circle, rgba(232, 93, 117, 0.55), rgba(111, 191, 156, 0.3) 50%, transparent 72%);
}
.aura-dance {
  background: radial-gradient(circle, rgba(232, 93, 117, 0.55), rgba(242, 193, 78, 0.28) 55%, transparent 72%);
}
.aura-study {
  background: radial-gradient(circle, rgba(79, 143, 191, 0.5), rgba(111, 191, 156, 0.25) 55%, transparent 72%);
}
.aura-cheer {
  background: radial-gradient(circle, rgba(242, 193, 78, 0.7), rgba(232, 116, 59, 0.25) 55%, transparent 72%);
}
.aura-sleep {
  background: radial-gradient(circle, rgba(143, 199, 232, 0.4), transparent 68%);
}
.aura-jump {
  background: radial-gradient(circle, rgba(242, 193, 78, 0.72), rgba(232, 116, 59, 0.26) 55%, transparent 72%);
}
.aura-shy {
  background: radial-gradient(circle, rgba(246, 166, 184, 0.66), rgba(242, 193, 78, 0.2) 55%, transparent 72%);
}
.aura-pout {
  background: radial-gradient(circle, rgba(232, 93, 117, 0.55), rgba(242, 193, 78, 0.24) 55%, transparent 72%);
}
.aura-tickle {
  background: radial-gradient(circle, rgba(232, 93, 117, 0.5), rgba(111, 191, 156, 0.24) 55%, transparent 72%);
}
.aura-startle {
  background: radial-gradient(circle, rgba(143, 199, 232, 0.55), rgba(255, 241, 214, 0.24) 55%, transparent 72%);
}
.aura-stretch {
  background: radial-gradient(circle, rgba(111, 191, 156, 0.5), rgba(242, 193, 78, 0.22) 55%, transparent 72%);
}
.aura-napwake {
  background: radial-gradient(circle, rgba(143, 199, 232, 0.48), rgba(242, 193, 78, 0.22) 55%, transparent 72%);
}

.pet-fx {
  position: absolute;
  left: 50%;
  top: 50%;
  width: 320px;
  height: 320px;
  transform: translate(-50%, -50%);
  pointer-events: none;
  z-index: 4;
}

.pet-video-wrap {
  position: absolute;
  inset: 0;
  z-index: 3;
  pointer-events: none;
  opacity: 0;
  transition: opacity 0.16s ease;
}
.pet-video-wrap.is-ready {
  opacity: 1;
}
.pet-video {
  position: absolute;
  left: 50%;
  width: auto;
  max-width: none;
  transform: translateX(-50%);
  filter: drop-shadow(0 12px 14px rgba(23, 33, 30, 0.2));
  pointer-events: none;
  user-select: none;
}
.pet-bubble.bubble-video {
  bottom: calc(100% + var(--pet-video-overflow, 0px) + 8px);
}

.pet-float {
  position: relative;
  z-index: 3;
  width: 100%;
  height: 100%;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  transform-origin: 50% 92%;
  animation: pet-breathe 3.8s ease-in-out infinite;
  will-change: transform;
}
.pet-sprite {
  display: block;
  width: auto;
  max-width: none;
  filter: drop-shadow(0 12px 14px rgba(23, 33, 30, 0.2));
  pointer-events: none;
  animation: pet-frame-in 0.16s ease;
}
.pet-root.dragging .pet-float {
  animation: none;
}
.pet-root.dragging .pet-sprite {
  filter: drop-shadow(0 20px 18px rgba(23, 33, 30, 0.28));
}

/* 状态与动作编排 */
.pet-float.is-happy {
  animation: pet-happy 0.62s var(--ease) infinite alternate;
}
.pet-float.is-dragged {
  animation: pet-dragged 0.55s ease-in-out infinite alternate;
}
.pet-float.action-lion {
  animation: lion-hop 0.42s ease-in-out infinite alternate;
}
.pet-float.action-spin {
  animation: pet-spin 0.8s cubic-bezier(0.4, 0, 0.2, 1) 2;
  transform-origin: 50% 60%;
}
.pet-float.action-flower {
  animation: flower-sway 1.3s ease-in-out infinite;
}
.pet-float.action-fireworks {
  animation: firework-hop 0.58s ease-in-out infinite alternate;
}
.pet-float.action-dance {
  animation: dance-sway 0.5s ease-in-out infinite alternate;
}
.pet-float.action-sleep {
  animation: sleep-breathe 3.2s ease-in-out infinite;
}
.pet-float.action-study {
  animation: study-type 0.32s ease-in-out infinite alternate;
}
.pet-float.action-cheer {
  animation: pet-happy 0.5s var(--ease) infinite alternate;
}
.pet-float.action-jump {
  animation: pet-happy 0.44s var(--ease) infinite alternate;
}
.pet-float.action-shy {
  animation: shy-sway 1.1s ease-in-out infinite;
}
.pet-float.action-pout {
  animation: pout-shake 0.4s ease-in-out infinite alternate;
}
.pet-float.action-tickle {
  animation: dance-sway 0.42s ease-in-out infinite alternate;
}
.pet-float.action-startle {
  animation: startle-jump 0.34s ease-out infinite alternate;
}
.pet-float.action-stretch {
  animation: stretch-up 1.2s ease-in-out infinite alternate;
  transform-origin: 50% 96%;
}
.pet-float.action-napwake {
  animation: nap-wake 0.9s ease-in-out infinite alternate;
}

.pet-lion {
  position: absolute;
  left: 50%;
  top: -32px;
  width: 116px;
  z-index: 5;
  pointer-events: none;
  transform: translateX(-50%);
  filter: drop-shadow(0 10px 12px rgba(23, 33, 30, 0.28));
  animation: lion-head 0.42s ease-in-out infinite alternate;
}
.pet-lion svg {
  display: block;
  width: 100%;
  height: auto;
}

.pet-zzz {
  position: absolute;
  right: -14px;
  top: 8px;
  z-index: 6;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  pointer-events: none;
  font-family: var(--font-display);
  font-style: italic;
  font-weight: 700;
  color: #2c7a62;
  text-shadow:
    0 2px 0 #fff,
    0 4px 8px rgba(35, 92, 74, 0.2);
}
.pet-zzz span {
  line-height: 1;
  animation: pet-z 2s ease-in-out infinite;
}
.pet-zzz span:nth-child(1) {
  font-size: 22px;
}
.pet-zzz span:nth-child(2) {
  font-size: 17px;
  margin-right: -8px;
  animation-delay: 0.35s;
}
.pet-zzz span:nth-child(3) {
  font-size: 13px;
  margin-right: -14px;
  animation-delay: 0.7s;
}

.pet-bubble {
  position: absolute;
  left: 50%;
  bottom: calc(100% + 8px);
  transform: translateX(-50%);
  width: max-content;
  max-width: 232px;
  padding: 9px 12px;
  border-radius: 14px;
  background: #fffaf3;
  border: 1.5px solid #e8743b;
  color: #3a2a1a;
  font-size: 12.5px;
  line-height: 1.6;
  font-weight: 500;
  box-shadow: 0 14px 30px -16px rgba(58, 42, 26, 0.45);
  pointer-events: none;
  z-index: 9;
  white-space: normal;
  word-break: break-word;
}
.pet-bubble::after {
  content: '';
  position: absolute;
  left: 50%;
  bottom: -6px;
  width: 10px;
  height: 10px;
  transform: translateX(-50%) rotate(45deg);
  background: #fffaf3;
  border-right: 1.5px solid #e8743b;
  border-bottom: 1.5px solid #e8743b;
  border-radius: 0 0 3px 0;
}
.pet-bubble.bubble-right {
  left: auto;
  right: -4px;
  transform: none;
}
.pet-bubble.bubble-right::after {
  left: auto;
  right: 26px;
  transform: rotate(45deg);
}
.pet-bubble.bubble-left {
  left: -4px;
  transform: none;
}
.pet-bubble.bubble-left::after {
  left: 26px;
  transform: rotate(45deg);
}
.pet-bubble.bubble-below {
  bottom: auto;
  top: calc(100% + 8px);
}
.pet-bubble.bubble-below::after {
  bottom: auto;
  top: -6px;
  border-right: none;
  border-bottom: none;
  border-left: 1.5px solid #e8743b;
  border-top: 1.5px solid #e8743b;
  border-radius: 3px 0 0 0;
}

.pet-bubble-enter-active,
.pet-bubble-leave-active {
  transition:
    opacity 0.22s ease,
    transform 0.26s var(--ease);
}
.pet-bubble-enter-from,
.pet-bubble-leave-to {
  opacity: 0;
  transform: translateY(6px) scale(0.95);
}

.pet-more {
  position: absolute;
  top: -6px;
  right: -10px;
  z-index: 8;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: rgba(255, 250, 243, 0.94);
  border: 1px solid var(--line-strong);
  color: var(--ink-3);
  box-shadow: 0 6px 14px -8px rgba(23, 33, 30, 0.45);
  opacity: 0;
  pointer-events: auto;
  transition:
    opacity 0.18s,
    transform 0.18s,
    border-color 0.18s,
    color 0.18s;
}
.pet-root:hover .pet-more,
.pet-more:focus-visible {
  opacity: 1;
}
.pet-more:hover {
  border-color: var(--primary);
  color: var(--primary-dark);
  transform: translateY(-1px);
}
@media (hover: none) {
  .pet-more {
    opacity: 0.78;
  }
}

.pet-status {
  position: absolute;
  left: 50%;
  bottom: -18px;
  transform: translateX(-50%);
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: 999px;
  background: rgba(23, 33, 30, 0.82);
  color: #f6f0e3;
  font-size: 10px;
  white-space: nowrap;
  backdrop-filter: blur(6px);
  pointer-events: none;
  z-index: 5;
}
.pet-status-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #e9a56c;
  box-shadow: 0 0 0 3px rgba(233, 165, 108, 0.18);
}

@keyframes pet-breathe {
  0%,
  100% {
    transform: translateY(0) scaleY(1);
  }
  50% {
    transform: translateY(-4px) scaleY(1.015);
  }
}
@keyframes pet-frame-in {
  from {
    opacity: 0.65;
    transform: translateY(2px) scale(0.985);
  }
  to {
    opacity: 1;
    transform: translateY(0) scale(1);
  }
}
@keyframes pet-happy {
  0% {
    transform: translateY(0) scale(1) rotate(-1deg);
  }
  100% {
    transform: translateY(-11px) scale(1.025) rotate(1.5deg);
  }
}
@keyframes pet-dragged {
  0% {
    transform: rotate(-5deg) scale(1.02);
  }
  100% {
    transform: rotate(5deg) scale(1.02);
  }
}
@keyframes shy-sway {
  0%,
  100% {
    transform: translateY(0) rotate(-3deg) scale(0.99);
  }
  50% {
    transform: translateY(-5px) rotate(3deg) scale(1.01);
  }
}
@keyframes pout-shake {
  0% {
    transform: translateX(-4px) rotate(-2deg);
  }
  100% {
    transform: translateX(4px) rotate(2deg);
  }
}
@keyframes startle-jump {
  0% {
    transform: translateY(0) scale(1);
  }
  60% {
    transform: translateY(-16px) scale(1.04);
  }
  100% {
    transform: translateY(-10px) scale(1.02);
  }
}
@keyframes stretch-up {
  0% {
    transform: translateY(0) scale(1, 1);
  }
  100% {
    transform: translateY(-12px) scale(0.97, 1.06);
  }
}
@keyframes nap-wake {
  0%,
  100% {
    transform: translateY(2px) rotate(-2deg) scale(0.98);
  }
  50% {
    transform: translateY(-10px) rotate(2deg) scale(1.03);
  }
}
@keyframes lion-hop {
  0% {
    transform: translateX(-8px) translateY(0) rotate(-4deg);
  }
  100% {
    transform: translateX(8px) translateY(-11px) rotate(4deg);
  }
}
@keyframes lion-head {
  from {
    transform: translateX(-50%) translateX(-7px) rotate(-8deg) scale(1);
  }
  to {
    transform: translateX(-50%) translateX(7px) rotate(8deg) scale(1.04);
  }
}
@keyframes pet-spin {
  0% {
    transform: rotate(0deg) scale(1);
  }
  45% {
    transform: rotate(200deg) scale(1.05);
  }
  100% {
    transform: rotate(360deg) scale(1);
  }
}
@keyframes flower-sway {
  0%,
  100% {
    transform: translateY(0) rotate(-2.5deg);
  }
  50% {
    transform: translateY(-8px) rotate(2.5deg);
  }
}
@keyframes firework-hop {
  0% {
    transform: translateY(0) scale(1);
  }
  100% {
    transform: translateY(-14px) scale(1.03);
  }
}
@keyframes dance-sway {
  0% {
    transform: translateX(-12px) translateY(0) rotate(-6deg) scale(1.01);
  }
  100% {
    transform: translateX(12px) translateY(-8px) rotate(6deg) scale(1.01);
  }
}
@keyframes sleep-breathe {
  0%,
  100% {
    transform: translateY(0) scale(1) rotate(-1deg);
  }
  50% {
    transform: translateY(3px) scale(0.985, 1.015) rotate(1deg);
  }
}
@keyframes study-type {
  0% {
    transform: translateY(0) rotate(-1deg);
  }
  100% {
    transform: translateY(-3px) rotate(1deg);
  }
}
@keyframes pet-z {
  0% {
    transform: translate(0, 6px) scale(0.8);
    opacity: 0;
  }
  40% {
    opacity: 1;
  }
  100% {
    transform: translate(8px, -18px) scale(1.1);
    opacity: 0;
  }
}
@keyframes aura-pulse {
  0%,
  100% {
    transform: translate(-50%, -50%) scale(0.9);
    opacity: 0.45;
  }
  50% {
    transform: translate(-50%, -50%) scale(1.12);
    opacity: 0.65;
  }
}

/* ---------------- 点击后弹出的功能 / 动作面板 ---------------- */
.pet-actions {
  position: fixed;
  z-index: 5006;
  padding: 12px;
  border-radius: 16px;
  background: linear-gradient(165deg, #fffefa 0%, #fbf6ec 100%);
  border: 1px solid var(--line);
  box-shadow:
    0 28px 52px -24px rgba(15, 28, 24, 0.55),
    0 10px 20px -14px rgba(15, 28, 24, 0.32),
    inset 0 1px 0 rgba(255, 255, 255, 0.95);
  color: var(--ink);
  pointer-events: auto;
  max-height: calc(100vh - 24px);
  overflow-y: auto;
}
.pa-head {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}
.pa-title {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.pa-title b {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 700;
  color: var(--ink);
}
.pa-title span {
  font-size: 10.5px;
  color: var(--ink-3);
}
.pa-close,
.pa-back {
  width: 26px;
  height: 26px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  color: var(--ink-3);
  flex: none;
  transition:
    background 0.18s,
    color 0.18s;
}
.pa-close:hover,
.pa-back:hover {
  background: var(--surface-3);
  color: var(--ink);
}

.pa-func {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 6px;
  margin-top: 11px;
}
.pa-func-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  height: 52px;
  border-radius: 11px;
  border: 1px solid var(--line);
  background: var(--surface);
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-2);
  transition:
    transform 0.2s var(--ease),
    border-color 0.2s,
    box-shadow 0.2s,
    background 0.2s;
}
.pa-func-btn:hover {
  transform: translateY(-2px);
  border-color: var(--line-strong);
  box-shadow: 0 10px 16px -12px rgba(23, 33, 30, 0.35);
}
.pa-func-btn.primary {
  background: linear-gradient(160deg, #fff0e8 0%, #f8e2d6 100%);
  border-color: #f0c8b4;
  color: var(--primary-dark);
}
.pa-func-btn.primary:hover {
  border-color: var(--primary);
}
.pa-func-btn.danger {
  color: var(--danger);
}
.pa-func-btn.danger:hover {
  background: var(--danger-soft);
  border-color: rgba(178, 58, 46, 0.25);
}

.pa-label {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 11px 2px 6px;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.14em;
  color: var(--muted);
}
.pa-label::after {
  content: '';
  flex: 1;
  height: 1px;
  background: var(--line);
}

.pa-actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}
.pa-action {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px;
  border-radius: 11px;
  border: 1px solid var(--line);
  background: var(--surface);
  text-align: left;
  transition:
    transform 0.2s var(--ease),
    border-color 0.2s,
    box-shadow 0.2s,
    background 0.2s;
}
.pa-action:hover {
  transform: translateY(-2px);
  border-color: var(--line-strong);
  background: #fffefb;
  box-shadow: 0 10px 18px -14px rgba(23, 33, 30, 0.35);
}
.pa-action.act-lion {
  background: linear-gradient(155deg, #fff4e8 0%, #ffe7d6 100%);
  border-color: #f0c3a6;
}
.pa-action.act-lion:hover {
  border-color: var(--primary);
  box-shadow: 0 12px 20px -14px rgba(201, 79, 45, 0.55);
}
.pa-emoji {
  font-size: 20px;
  line-height: 1;
  flex: none;
}
.pa-action-main {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}
.pa-action-main b {
  font-size: 11.5px;
  font-weight: 700;
  color: var(--ink);
  white-space: normal;
  line-height: 1.25;
  word-break: break-word;
}
.pa-action-main small {
  font-size: 9.5px;
  line-height: 1.35;
  color: var(--ink-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.pa-tip {
  margin-top: 9px;
  padding-top: 8px;
  border-top: 1px dashed var(--line);
  font-size: 9.5px;
  line-height: 1.5;
  color: var(--muted);
  text-align: center;
}

.pa-set-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 4px 6px;
  font-size: 11.5px;
  color: var(--ink-3);
}
.pm-sizes {
  display: flex;
  gap: 4px;
}
.pm-sizes button {
  height: 26px;
  padding: 0 10px;
  border-radius: 7px;
  border: 1px solid var(--line);
  background: var(--surface-2);
  font-size: 11px;
  color: var(--ink-2);
  transition: all 0.18s;
}
.pm-sizes button:hover {
  border-color: var(--line-strong);
  color: var(--ink);
}
.pm-sizes button.active {
  background: var(--green-deep);
  border-color: var(--green-deep);
  color: #f6f0e3;
}
.pa-set-item {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 8px;
  border-radius: 9px;
  color: var(--ink-2);
  font-size: 12px;
  text-align: left;
  transition:
    background 0.18s,
    color 0.18s;
}
.pa-set-item:hover {
  background: var(--surface-2);
  color: var(--ink);
}
.pa-set-item em {
  margin-left: auto;
  font-style: normal;
  font-size: 11px;
  color: var(--muted);
}
.pa-set-item.danger {
  color: var(--danger);
}
.pa-set-item.danger:hover {
  background: var(--danger-soft);
}

/* ---------------- 聊天面板 ---------------- */
.pet-chat {
  position: fixed;
  z-index: 5005;
  display: flex;
  flex-direction: column;
  min-height: 0;
  border-radius: 18px;
  overflow: hidden;
  background: var(--surface);
  border: 1px solid var(--line);
  box-shadow:
    0 30px 60px -28px rgba(15, 28, 24, 0.55),
    0 10px 20px -14px rgba(15, 28, 24, 0.35),
    inset 0 1px 0 rgba(255, 255, 255, 0.9);
  pointer-events: auto;
}
.pc-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 13px;
  background:
    radial-gradient(220px 120px at 100% 0%, rgba(201, 79, 45, 0.22), transparent 70%),
    linear-gradient(135deg, #1b302a 0%, #13211d 100%);
  color: #f6f0e3;
}
.pc-id {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}
.pc-avatar-wrap {
  width: 34px;
  height: 34px;
  border-radius: 11px;
  background: #fff6e9;
  overflow: hidden;
  flex: none;
  display: grid;
  place-items: center;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.8),
    0 6px 12px -8px rgba(0, 0, 0, 0.6);
}
.pc-avatar-wrap img {
  width: 34px;
  height: 36px;
  object-fit: cover;
  object-position: top center;
  margin-top: 2px;
}
.pc-id b {
  display: block;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.01em;
}
.pc-id span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 1px;
  font-size: 10.5px;
  color: rgba(246, 240, 227, 0.62);
}
.pc-online {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #7fd3ae;
  box-shadow: 0 0 0 3px rgba(127, 211, 174, 0.16);
}
.pc-head-actions {
  display: flex;
  align-items: center;
  gap: 4px;
  flex: none;
}
.pc-head-actions button {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  color: rgba(246, 240, 227, 0.72);
  transition:
    background 0.18s,
    color 0.18s;
}
.pc-head-actions button:hover {
  background: rgba(246, 240, 227, 0.14);
  color: #fff;
}

.pc-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 14px 13px 10px;
  display: flex;
  flex-direction: column;
  gap: 11px;
  background: radial-gradient(360px 220px at 100% 0%, rgba(201, 79, 45, 0.05), transparent 70%), var(--surface-2);
}
.pc-msg {
  display: flex;
  align-items: flex-start;
  gap: 7px;
  max-width: 100%;
}
.pc-msg.user {
  justify-content: flex-end;
}
.pc-msg-avatar {
  width: 26px;
  height: 30px;
  object-fit: cover;
  object-position: top center;
  border-radius: 8px;
  background: #fff6e9;
  flex: none;
  margin-top: 1px;
  box-shadow: 0 3px 6px -4px rgba(23, 33, 30, 0.3);
}
.pc-bubble {
  max-width: 84%;
  padding: 9px 11px;
  border-radius: 4px 13px 13px 13px;
  background: var(--surface);
  border: 1px solid var(--line);
  box-shadow: 0 8px 18px -16px rgba(23, 33, 30, 0.35);
  color: var(--ink-2);
  font-size: 12.5px;
  line-height: 1.65;
  min-width: 0;
  overflow-wrap: anywhere;
}
.pc-bubble.user {
  border-radius: 13px 4px 13px 13px;
  background: linear-gradient(160deg, #21413a, #172e28);
  border-color: transparent;
  color: #f7f2e6;
  box-shadow: 0 8px 18px -14px rgba(23, 33, 30, 0.55);
  white-space: pre-wrap;
}
.pc-bubble :deep(.prose) {
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--ink-2);
}
.pc-bubble :deep(.prose h1),
.pc-bubble :deep(.prose h2),
.pc-bubble :deep(.prose h3) {
  font-size: 13.5px;
  margin: 0.7em 0 0.35em;
}
.pc-bubble :deep(.prose p) {
  margin: 0.42em 0;
}
.pc-bubble :deep(.prose ul),
.pc-bubble :deep(.prose ol) {
  margin: 0.42em 0;
  padding-left: 1.15em;
}
.pc-bubble :deep(.prose li) {
  margin: 0.2em 0;
}
.pc-bubble :deep(.prose code) {
  font-size: 11.5px;
}
.pc-bubble :deep(.prose pre) {
  padding: 9px 10px;
  border-radius: 9px;
  margin: 0.5em 0;
}
.pc-bubble :deep(.prose pre code) {
  font-size: 11px;
}
.pc-bubble :deep(.prose table) {
  font-size: 11.5px;
}

.pc-typing {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 2px;
}
.pc-typing span {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--primary);
  opacity: 0.35;
  animation: pc-dot 1s ease-in-out infinite;
}
.pc-typing span:nth-child(2) {
  animation-delay: 0.16s;
}
.pc-typing span:nth-child(3) {
  animation-delay: 0.32s;
}
@keyframes pc-dot {
  0%,
  100% {
    transform: translateY(0);
    opacity: 0.3;
  }
  50% {
    transform: translateY(-4px);
    opacity: 1;
  }
}

.pc-quick {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 2px;
}
.pc-quick button,
.pc-suggest button {
  padding: 6px 10px;
  border-radius: 9px;
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--ink-2);
  font-size: 11.5px;
  line-height: 1.4;
  text-align: left;
  transition: all 0.18s;
}
.pc-quick button:hover,
.pc-suggest button:hover {
  border-color: var(--primary);
  color: var(--primary-dark);
  background: var(--primary-soft);
  transform: translateY(-1px);
}
.pc-suggest {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-top: 2px;
}

.pc-compose {
  display: flex;
  align-items: flex-end;
  gap: 7px;
  padding: 10px 11px 8px;
  border-top: 1px solid var(--line);
  background: var(--surface);
}
.pc-compose textarea {
  flex: 1;
  min-height: 36px;
  max-height: 96px;
  resize: none;
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 8px 10px;
  background: var(--surface-2);
  color: var(--ink);
  font-size: 12.5px;
  line-height: 1.55;
  outline: none;
  transition:
    border-color 0.2s,
    box-shadow 0.2s,
    background 0.2s;
  field-sizing: content;
}
.pc-compose textarea:focus {
  border-color: var(--primary);
  background: var(--surface);
  box-shadow: 0 0 0 3px rgba(201, 79, 45, 0.1);
}
.pc-compose textarea::placeholder {
  color: var(--muted);
}
.pc-compose > button {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: grid;
  place-items: center;
  background: var(--primary);
  color: #fffaf5;
  flex: none;
  box-shadow:
    0 3px 0 #8f3419,
    0 8px 14px -10px rgba(201, 79, 45, 0.8);
  transition:
    background 0.18s,
    transform 0.18s,
    opacity 0.18s;
}
.pc-compose > button:hover:not(:disabled) {
  background: var(--primary-dark);
}
.pc-compose > button:active:not(:disabled) {
  transform: translateY(2px);
  box-shadow: 0 1px 0 #8f3419;
}
.pc-compose > button:disabled {
  opacity: 0.45;
  cursor: not-allowed;
  box-shadow: none;
}
.pc-foot {
  padding: 0 12px 8px;
  background: var(--surface);
  font-size: 9.5px;
  color: var(--muted);
  text-align: center;
}

/* ---------------- 隐藏后的召唤入口 ---------------- */
.pet-restore {
  position: fixed;
  right: 18px;
  bottom: 84px;
  z-index: 5000;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  height: 40px;
  padding: 0 12px 0 6px;
  border-radius: 999px;
  background: var(--surface);
  border: 1px solid var(--line);
  color: var(--ink-2);
  font-size: 12px;
  font-weight: 600;
  box-shadow:
    0 14px 28px -18px rgba(23, 33, 30, 0.5),
    inset 0 1px 0 rgba(255, 255, 255, 0.9);
  transition:
    transform 0.2s var(--ease),
    border-color 0.2s,
    box-shadow 0.2s;
}
.pet-restore:hover {
  transform: translateY(-2px);
  border-color: var(--primary);
  color: var(--primary-dark);
  box-shadow: 0 18px 30px -18px rgba(23, 33, 30, 0.55);
}
.pet-restore-avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  background: #fff6e9;
  overflow: hidden;
  display: grid;
  place-items: center;
  border: 1px solid var(--line);
  flex: none;
}
.pet-restore-avatar img {
  width: 28px;
  height: 32px;
  object-fit: cover;
  object-position: top center;
  margin-top: 2px;
}

/* 过渡 */
.pet-pop-enter-active,
.pet-pop-leave-active {
  transition:
    opacity 0.22s ease,
    transform 0.25s var(--ease);
}
.pet-pop-enter-from,
.pet-pop-leave-to {
  opacity: 0;
  transform: translateY(10px) scale(0.96);
}

@media (max-width: 640px) {
  .pet-restore {
    right: 12px;
    bottom: 78px;
  }
  .pet-bubble {
    max-width: 190px;
    font-size: 12px;
  }
  .pet-lion {
    width: 98px;
    top: -24px;
  }
  .pet-fx {
    width: 280px;
    height: 280px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .pet-float,
  .pet-lion,
  .pet-zzz span,
  .pet-aura,
  .pc-typing span {
    animation: none !important;
  }
}
</style>
