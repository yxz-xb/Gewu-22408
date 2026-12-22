# 格物 22408 · 计算机考研全科学习平台

> 面向「政治 + 英语二 + 数学二 + 408」备考组合的一站式学习工作台。把择校、规划、听课、刷题、复盘、笔记和答疑收进同一个地方。

「22408」不是官方考试代码，而是考研计算机圈对 **思想政治理论（101）+ 英语二（204）+ 数学二（302）+ 408 计算机学科专业基础** 这一科目组合的简称。本项目围绕这四门科目（408 进一步拆分为数据结构、计算机组成原理、操作系统、计算机网络）构建完整的学习闭环。

客户端包含 **Web 端（Vue 3 SPA）** 与 **原生微信小程序（`miniprogram/`）**，两者共用同一套 `/api/*` 接口与 JWT 鉴权；管理端与用户端分离为独立布局（`/admin/*`）。

---

## 1. 功能总览

侧边栏即产品大纲，所有页面按以下结构组织：

| 大纲字段 | 页面 | 核心能力 |
| --- | --- | --- |
| 学习总览 | `/` | 目标初试倒计时、今日计划、全科掌握度、近 7 日学习曲线、最近模考、薄弱点与推荐视频、AI 学习建议 |
| 院校库 | `/schools` | 22408 院校数据库（985 / 211 / 双非），按地区、层次、冲刺/稳妥/保底、关键词筛选；院校详情含 2022–2026 历年复试线趋势、单科线、招生信息、与你目标分的差距分析；可加入「目标院校」 |
| 学习路线 | `/routes`、`/routes/:trackId` | 政治、英语二、数学二、408（四门子科目）全程路线；分阶段目标、节点任务、配套精讲视频、练习建议、学时与优先级；节点可勾选完成并持久化进度 |
| 视频精讲 | `/videos`、`/videos/:id` | 主流高效课程精讲库（王道 408、武忠祥高数、李永乐线代、唐迟阅读、田静语法、石雷鹏写作、徐涛政治、腿姐史纲），默认按「推荐学习顺序」（408 → 数学 → 英语 → 政治）逐讲推进，也可切换卡片浏览并按科目/难度筛选；每节课内置 **B 站官方嵌入播放器** 直连名师原课对应分 P，并附完整真实课程目录（点击任意一节即跳转）、B 站直达链接与上一讲/下一讲导航；同时保留自研「图文精讲」分镜模式（章节时间轴、字幕、倍速）；看完后完成 2–3 道课后题并即时判分、记录掌握度 |
| 真题模考 | `/papers`、`/papers/:paperId/practice`、`/attempts/:id` | 2023–2026 政治、英语二、数学二、408 历年真题精编卷。支持「套卷模考」与「逐题练习」；每次开始自动计时（套卷倒计时 180 分钟、逐题计时）；套卷提交后生成 AI 成绩报告（答案与解析、错题点、知识漏洞、薄弱方向、提分建议）；单题提交后即时批改，给出答案、解题思路、解题过程、易错点、AI 错因分析，并生成该题的 AI 讲解视频 |
| 个人笔记 | `/notes` | 分科目笔记，支持新建、编辑、删除、标签、全文检索；在视频页、真题解析页可一键把内容写入笔记并自动关联来源；英语二额外提供「生词本」：阅读解析中点击单词即查释义并自动收录，支持掌握度标记与卡片复习 |
| AI 问答 | `/ai` | **RAG 检索增强 + SSE 流式输出**：对 2754 道真题、20 节精讲视频、27 条教研知识点与你的笔记/错题本建立向量索引（可插拔 Embedding + 向量/词法混合检索 + 启发式重排），检索后再交给 qwen4-max（Anthropic 兼容协议）或免费模型作答；回答附可点击的来源（题目/视频/知识点/笔记/错题）、AI 生成标识与项目内置 Prompt 版本，输入输出经内容审核与提示词注入防护，未配置模型或通道异常时自动回退内置教研知识引擎 |
| 管理后台 | `/admin` | **独立响应式管理端 + RBAC 权限控制**（`admin` / `user`）：运营概览（补偿队列、RAG 索引与评测、**AI 调用观测**、路由 P95、Web Vitals、审计日志）、院校与分数线维护、题库题干/答案/解析维护、视频信息维护、用户角色管理；修改以覆盖补丁保存（字段级类型/大小校验），立即作用于学习端与 RAG，可一键重置 |
| 微信小程序 | `miniprogram/` | 原生微信小程序：**微信头像昵称一键授权登录**（`jscode2session`），总览、真题、练习、错题、AI 问答、院校、视频与「我的」页面；底部 TabBar 带图标，与 Web 端共用同一套接口与学习数据 |
| 个人信息 | `/profile` | 头像、姓名、所在学校（学号为登录账号）、目标院校/专业、目标初试日期、每日学习目标、个人简介；学习统计、数据导出、修改密码、账号与偏好设置 |

### 英语二真题的专属能力

- **逐段翻译**：阅读理解每段英文均可单独展开 AI 参考译文，也可一键显示全文翻译。
- **点词释义**：文中重点词汇可点击，弹出音标、词性、释义与例句；点击即自动记入生词本。
- **生词本联动**：完成阅读后汇总本次查阅词汇，可在「个人笔记 → 生词本」中按掌握度复习。

### 真题解析包含什么

每道题均提供结构化的解析字段：

1. **答案**：正确选项 / 参考答案。
2. **解题思路**：识别题型、定位考点、破题关键。
3. **解题过程**：分步骤推导或排除过程。
4. **易错点**：典型错误与干扰项设计。
5. **AI 错因分析**（单题提交或套卷报告）：错误类型、漏洞定位、掌握度变化、下一步建议。
6. **AI 讲解视频**：根据题目解析自动生成分镜脚本的微课播放器（审题 → 关键概念 → 解题步骤 → 易错提醒），支持播放、暂停、进度拖动与倍速。

---

## 2. 技术架构

```
┌────────────────────────────────────────────────────────────────────┐
│                Vue 3 + TypeScript + Vite 前端（SPA）                │
│  Vue Router · Pinia · SSE 流式问答 · 来源引用 · 管理后台 · Web Vitals │
└──────────────────────────────┬─────────────────────────────────────┘
                               │  /api/*（JWT，JSON / SSE）
┌──────────────────────────────▼─────────────────────────────────────┐
│                 Python · FastAPI 学习与 AI 服务 (:8000)             │
│  认证与 RBAC / 做题判分 / 学习聚合 / 笔记·生词·错题 / 静态资源托管      │
│  RAG 检索（哈希向量索引）→ qwen4-max 流式输出 → 教研引擎兜底           │
│  内容覆盖层（院校·题库·视频）/ 审计日志 / 指标与 Web Vitals 采集        │
└──────┬───────────────────────┬──────────────────────┬──────────────┘
       │ Redis 热数据 + 补偿队列 │ MySQL 持久化          │ HTTP 长连接池
┌──────▼──────────────┐ ┌──────▼──────────────┐ ┌─────▼──────────────┐
│   Redis 7 (:6379)   │ │  MySQL 8 (:3306)    │ │ Java Spring Boot   │
│ 缓存/会话/限流/outbox │ │ 用户/错题/笔记/生词   │ │ 院校/路线/视频/真题 │
│ 内容覆盖缓存/AI 会话  │ │ 做题/覆盖/审计/迁移   │ │ 只读内容目录 (:8080)│
└─────────────────────┘ └─────────────────────┘ └────────────────────┘
```

### 职责边界

| 服务 | 技术栈 | 职责 |
| --- | --- | --- |
| 前端 | Vue 3、Vite、Vue Router、Pinia、marked、DOMPurify、lucide-vue-next | 页面渲染、交互、计时器、精讲播放器、阅读点词、图表 |
| Java 内容服务 | Java 21、Spring Boot 3、Maven | 提供院校、学习路线、视频（含课后题）、真题（公开版与内部完整版）的查询与筛选；数据来自 `backend-java/src/main/resources/data/*.json` |
| Python 学习服务 | Python 3.11+、FastAPI、Uvicorn、redis-py、httpx、PyJWT | 唯一对外 API 网关；用户认证、学习数据持久化、判分与 AI 分析、AI 问答、托管前端构建产物 |
| 存储 | Redis 7 + MySQL 8 | Redis：热数据缓存（笔记/错题/生词/做题记录）、会话、限流计数、补偿队列 `sync:outbox`、内容覆盖缓存；MySQL：用户、错题、笔记、生词、做题记录、内容覆盖、审计日志、迁移记录（Redis 优先读取，缺失时从 MySQL 回源；内置连接池 + 熔断快失败） |
| 微信小程序 | 原生微信小程序（WXML / WXSS / JS） | 微信一键授权登录（头像昵称）、学习总览、真题练习、错题本、AI 问答、院校与视频；通过同一套 JWT 与后端 API 读写学习数据 |

> 设计说明：个人数据写路径为 Redis（在线）+ MySQL（持久化）；MySQL 故障时写操作进入 Redis 补偿队列，恢复后自动重放。Java 服务保持无状态、只读内容目录，管理员修改通过「内容覆盖层」叠加；前端不直接访问 Java，而是通过 Python 网关统一鉴权与转发。

---

## 3. 目录结构

```
Learn of 22408/
├── README.md
├── docker-compose.yml
├── .env.example
├── frontend/                     # Vue 3 + TypeScript 前端
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html
│   ├── e2e/                      # Playwright 端到端用例（学习闭环 / AI-RAG / RBAC）
│   ├── tests/                    # Node 内置 test runner（format / SSE 解析单测）
│   └── src/
│       ├── main.ts / App.vue
│       ├── router/index.js       # 用户端 + 独立 /admin/* 路由
│       ├── api/index.ts          # 类型化请求 + SSE 流式消费
│       ├── api/sse.js            # SSE 块解析器（meta / delta / reset / done）
│       ├── types.ts
│       ├── stores/               # auth / ui（TypeScript）
│       ├── styles/               # 设计系统 + admin.css
│       ├── layouts/              # MainLayout.vue / AdminLayout.vue（响应式管理端）
│       ├── components/           # 播放器、题目、阅读、报告、弹窗、ai/、admin/
│       ├── utils/perf.ts         # Web Vitals 采集上报
│       └── views/                # 登录、总览、院校、路线、视频、真题、笔记、AI、个人中心；admin/ 管理子页面
├── miniprogram/                  # 原生微信小程序
│   ├── app.js / app.json / app.wxss
│   ├── project.config.json       # AppID 与开发者工具配置
│   ├── utils/                    # request.js（自动加 /api 前缀与 401 重登）等
│   ├── assets/icons/             # TabBar 与菜单图标
│   └── pages/                    # login / dashboard / papers / practice / wrongs / ai / profile / schools / videos / video
├── backend-java/                 # Spring Boot 内容目录服务
│   ├── pom.xml
│   ├── Dockerfile
│   └── src/main/
│       ├── java/com/yantu22408/catalog/
│       └── resources/data/       # schools / routes / videos / papers JSON
├── backend-python/               # FastAPI 学习与 AI 服务
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── app/
│   │   ├── main.py               # 入口、中间件、路由注册
│   │   ├── config.py             # 环境变量与生产配置校验
│   │   ├── store.py              # Redis 数据访问层（支持 memory:// 开发模式）
│   │   ├── auth.py               # 注册、登录、JWT（tokenVersion）、RBAC
│   │   ├── admin_bootstrap.py    # 管理员引导账号（仅 .env / CLI 创建）
│   │   ├── create_admin.py       # 命令行创建管理员
│   │   ├── catalog.py            # Java 目录客户端（长连接池 + 内容覆盖合并）
│   │   ├── practice.py           # 计时、判分、套卷报告
│   │   ├── ai_engine.py          # 错因分析、AI 微课、AI 助教、流式协议、单词释义
│   │   ├── rag.py                # 哈希向量索引与检索（计算在线程池执行）
│   │   ├── persistence.py        # MySQL 写穿 + Redis 补偿队列 + 缓存回源
│   │   ├── content_admin.py      # 内容覆盖层（院校/题目/视频）校验与审计
│   │   ├── metrics.py            # 请求计数、路由延迟分位、Prometheus 输出
│   │   ├── db.py                 # MySQL 连接池、熔断探测与迁移（0001/0002/0003）
│   │   ├── knowledge.py          # 内置教研知识库
│   │   └── seed.py               # 演示账号数据
│   └── tests/                    # pytest / unittest：接口、RAG、补偿队列、加固、真实 MySQL 集成
├── loadtest/                     # k6 / Locust 压测脚本
├── docs/                         # 架构 / API / 数据 / 部署 / 安全 / 压测报告
└── scripts/                      # 辅助脚本（数据校验、图片变体、热点接口压测等）
```

---

## 4. 数据设计

### 4.1 Redis Key 规划

| Key | 类型 | 说明 |
| --- | --- | --- |
| `user:{uid}` | String(JSON) | 账号（学校 / 学号 / 资料）、密码哈希 |
| `student:{studentId}` | String | 学号到用户 ID 的索引 |
| `u:{uid}:attempts` | List | 做题记录 ID（最新在前） |
| `attempt:{aid}` | String(JSON) | 单次做题记录（开始时间、答案、判分、AI 报告） |
| `u:{uid}:wrongs` | Hash | 错题本：questionId → 错误次数、最近错误时间 |
| `u:{uid}:notes` | Hash | noteId → 笔记 JSON |
| `u:{uid}:vocab` | Hash | 单词 → 释义、来源、掌握度、复习次数 |
| `u:{uid}:route_progress` | Hash | 路线节点 ID → 完成时间 |
| `u:{uid}:video_progress` | Hash | 视频 ID → 观看完成、课后题得分、时间 |
| `u:{uid}:activity` | Hash | 日期 → 学习分钟数、做题数、视频数 |
| `u:{uid}:plan:{date}` | String(JSON) | 当日学习计划 |
| `u:{uid}:ai:sessions` | Hash | 会话 ID → 会话信息 |
| `u:{uid}:ai:messages:{sid}` | List | 会话消息 |
| `u:{uid}:targets` | Set | 目标院校 ID |

### 4.2 内容数据（Java）

- **院校 `schools.json`**：985 / 211 / 双非院校，字段包括地区、层次、冲刺/稳妥/保底、学院专业、2022–2026 历年复试线、2026 单科线、招生人数、复录比、标签、简介。
- **路线 `routes.json`**：7 条路线（政治、英语二、数学二、数据结构、计组、操作系统、计网），每条包含 4 个阶段及节点任务、配套视频、练习建议、学时。
- **视频 `videos.json`**：20 节精讲微课，含讲师、时长、难度、简介、分镜脚本（用于图文精讲模式）、B 站原课直达链接、2–3 道课后题与解析；`meta.biliCourses` 登记 **11 门经过验证的真实 B 站课程**（王道数据结构 / 计组 / 操作系统 / 计网、武忠祥高数、李永乐线代、唐迟阅读、田静句句真研、石雷鹏写作两讲、徐涛马原、腿姐史纲），共 **485 节真实分 P 目录**（标题与时长来自 B 站公开分 P 信息），每节课通过 `biliCourseId` + `biliStart` 映射到对应课程的具体分 P。
- **真题 `papers.json`**：2009–2026 各年度 × 政治 / 英语二 / 数学二 / 408，共 71 套精编卷、2754 道题；含阅读文章（逐段中英对照 + 重点词汇表）、答案、解题思路、解题过程、易错点、知识点、难度与推荐讲解视频。
- **MySQL 持久化**：`users`（账号、个人资料与 `role` 角色）、`wrong_questions`（错题本）、`notes`（笔记，含用户+更新时间/科目索引）、`vocab`（生词本）、`attempts`（做题记录）、`content_overrides`（内容覆盖补丁）、`admin_audit_logs`（管理审计）。写操作同时写 Redis 与 MySQL；MySQL 异常时进入 Redis 队列 `sync:outbox`，后台任务每 10 秒重放补偿，超限进入 `sync:dead`。

> **院校数据说明**
> - 院校库仅收录 **22408**（101 政治 + 204 英语二 + 302 数学二 + 408）院校，共 82 所；已移除考 11408 的杭州电子科技大学，不再混入 22408 列表。
> - 分数线为公开信息与演示性整理数据，**仅用于产品演示与择校参考，不构成报考依据**，请以各院校研究生院官网当年招生目录为准。

> **数据说明**
> - 院校名单参考公开的 22408 院校汇总整理，分数线为公开信息与演示性整理数据，**仅用于产品演示与择校参考，不构成报考依据**，请以各院校研究生院官网为准。
> - 真题为贴合考纲与历年考点的**精编教研题**，用于展示完整的做题、判分与 AI 解析流程，并非官方原卷逐字收录。
> - 视频为内置的 AI 互动精讲微课（图文分镜 + 字幕 + 课后题）；名师原课通过 **B 站官方嵌入播放器**（`player.bilibili.com` iframe）接入并直连对应分 P，课程目录来自 B 站公开分 P 元数据，**未下载、未转存任何视频文件**，播放体验由 B 站官方播放器提供。

---

## 5. API 一览（统一经 Python 网关 `/api`）

### 认证与个人
- `POST /api/auth/register` 注册（所在学校、学号、密码；学号唯一；公开注册永远是普通用户）
- `POST /api/auth/login` 登录（学号 + 密码；管理员使用同一接口）
- `POST /api/auth/demo` 一键登录演示账号（普通用户；受 `ALLOW_DEMO_LOGIN` 与 `SEED_DEMO` 控制）
- `POST /api/auth/wechat` 微信小程序登录（`code` → `jscode2session` → openid → 自动建档/登录）
- `POST /api/profile/password` 修改密码（旧 token 立即失效，返回新 token）
- `GET /api/auth/me` 当前用户
- `PUT /api/profile` 更新个人资料与目标
- `GET /api/profile/export` 导出个人学习数据

### 内容目录（Python 代理 Java）
- `GET /api/taxonomy` 科目与统计概览
- `GET /api/schools?keyword=&region=&level=&tier=` 院校列表
- `GET /api/schools/{id}` 院校详情
- `POST /api/schools/{id}/target` 加入/移出目标院校
- `GET /api/routes` / `GET /api/routes/{trackId}` 学习路线
- `GET /api/videos?subject=&difficulty=&keyword=` 视频列表
- `GET /api/videos/{id}` 视频详情（公开版不含课后题答案；含 `biliCourse` 真实 B 站课程目录与 `biliStart` 起始分 P）
- `POST /api/videos/{id}/quiz` 提交课后题，返回判分与解析
- `GET /api/papers?subject=&year=&keyword=` 试卷列表
- `GET /api/papers/{id}` 试卷详情（公开版不含答案与解析）
- `GET /api/search?q=` 全局搜索（院校 / 路线 / 视频 / 试卷 / 笔记）

### 做题与 AI
- `POST /api/practice/start` 开始做题（`paperId`、`mode=paper|single`、`questionId`）
- `POST /api/practice/{attemptId}/submit` 提交答案，返回判分、解析与 AI 报告
- `GET /api/practice/attempts` 做题历史
- `GET /api/practice/attempts/{attemptId}` 历史详情
- `POST /api/ai/micro-lesson` 生成题目讲解视频分镜
- `POST /api/ai/word` 单词释义（可自动收录生词本）
- `POST /api/ai/chat` AI 助教对话（RAG 检索，返回 `sources` 来源）
- `POST /api/ai/chat/stream` SSE 流式问答（`meta` / `delta` / 可选 `reset` / `done` 事件；上游中断后仅本地教研引擎兜底一次）
- `GET /api/ai/sessions` / `GET /api/ai/sessions/{id}` / `DELETE /api/ai/sessions/{id}` 会话管理
- `POST /api/metrics/web-vitals` 首屏 Web Vitals 上报

### 管理后台（需管理员角色）
- `GET /api/admin/overview` 运营概览（用户、MySQL 计数、补偿队列、RAG、路由延迟、Web Vitals、审计）
- `GET /api/admin/users` / `PATCH /api/admin/users/{uid}` 用户列表与角色调整
- `PATCH /api/admin/schools/{id}` / `DELETE /api/admin/schools/{id}/override` 院校与分数线覆盖 / 重置
- `GET /api/admin/papers/{id}`、`PATCH /api/admin/papers/{paperId}/questions/{questionId}`、`DELETE .../override` 题库维护
- `PATCH /api/admin/videos/{id}` / `DELETE /api/admin/videos/{id}/override` 视频维护
- `GET /api/admin/overrides`、`GET /api/admin/audit-logs` 覆盖与审计
- `POST /api/admin/rag/rebuild`、`GET /api/admin/rag/query?q=`、`POST /api/admin/sync/flush`、`GET /api/admin/web-vitals`
- `GET /api/metrics`（管理员）/ `GET /api/metrics/prometheus`（`X-Internal-Key`）

### 笔记、生词本、进度
- `GET /api/notes` / `POST /api/notes`、`GET/PUT/DELETE /api/notes/{id}` 笔记
- `GET /api/wrongs?subject=&type=&difficulty=&mastered=&sort=` 我的错题（按科目分组、默认难度由易到难、含解析与练习次数）
- `PATCH /api/wrongs/{questionId}` 标记掌握 / 备注；`DELETE /api/wrongs/{questionId}` 移出错题本
- `GET /api/vocab`、`POST /api/vocab`、`PATCH /api/vocab/{word}`、`DELETE /api/vocab/{word}`、`POST /api/vocab/review` 生词本
- `POST /api/progress/routes/toggle` 路线节点完成状态
- `POST /api/dashboard/plan/toggle` 今日计划完成状态
- `GET /api/dashboard` 学习总览聚合数据

---

## 6. 快速启动

### 方式一：Docker Compose（推荐）

```bash
cp .env.example .env
docker compose up -d --build
# 主应用容器 22408（前端 + Python API）: http://localhost:8000
# Java 内容服务容器 22408-java: http://127.0.0.1:8088
# MySQL 容器 22408-mysql: 127.0.0.1:23306（账号见 .env）
# Redis 容器 22408-redis: 127.0.0.1:6379（已启用 requirepass，密码见 .env）
```

> 安全说明：部署前请在 `.env` 中填写随机强密码（`MYSQL_ROOT_PASSWORD`、`MYSQL_PASSWORD`、`REDIS_PASSWORD`、`JWT_SECRET`、`INTERNAL_API_KEY`），不要沿用示例值；MySQL/Redis/Java 仅绑定 `127.0.0.1`，只对外暴露主应用端口。

> 前端由 `frontend/` 在镜像构建阶段编译，后端 Python 通过 MySQL 存储用户与错题；也可以按下方「本地开发」分别启动四个服务。

### 方式二：本地开发

前置：Java 21 + Maven 3.9+、Python 3.11+、Node.js 20+、Redis 7（或使用 `REDIS_URL=memory://` 内存模式快速预览）。

```bash
# 1) Redis
docker run -d --name yantu-redis -p 6379:6379 redis:7-alpine

# 2) Java 内容服务
cd backend-java
mvn spring-boot:run

# 3) Python 学习服务（新终端）
cd backend-python
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# 4) 前端开发（新终端）
cd frontend
npm install
npm run dev          # http://localhost:5173 ，/api 代理到 8000
```

快速预览（无需 Redis）：在 `backend-python` 下设置 `REDIS_URL=memory://` 后启动即可，数据仅保存在进程内。

生产构建：

```bash
cd frontend && npm run build
# 构建产物 frontend/dist 由 Python 服务自动托管（STATIC_DIR 默认 ../frontend/dist）
```

### 演示账号

- 学号：`202422408`
- 密码：`22408`
- 登录页可点击「一键体验演示账号」，系统会自动写入演示学习记录。演示账号固定为**普通用户**，没有管理权限；生产环境建议设置 `ALLOW_DEMO_LOGIN=false`、`SEED_DEMO=false`。

### 注册与登录

- 注册填写：所在学校、学号、密码（至少 6 位）、确认密码；学号全局唯一，作为登录账号；昵称默认取学号，可在「个人信息」页随时修改。
- **管理员登录**：登录页左侧品牌区底部提供「管理员登录」入口，切换为管理员账号密码表单；登录成功进入独立的响应式管理端 `/admin`。管理员账号只由 `.env` 的 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 启动引导或 `python -m app.create_admin <登录名>` 创建，公开注册不可能获得管理员权限。本地开发默认引导账号 `yxz-xb` / `123456`（见 `.env`，生产必须改为强密码）。
- **微信小程序登录**：`miniprogram/` 使用微信头像昵称一键授权登录（`wx.login` + `POST /api/auth/wechat`），首次登录自动建档为普通用户；开发联调可在 `.env` 设置 `WX_DEV_MODE=true`（仅非生产环境生效），生产环境配置 `WX_APPID` / `WX_SECRET` 后走 `jscode2session`。

### 环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis 连接串；`memory://` 使用进程内兼容存储 |
| `JAVA_BASE_URL` | `http://localhost:8080` | Java 内容服务地址 |
| `MYSQL_HOST` / `MYSQL_PORT` | 空 / `3306` | MySQL 主机与端口；未设置 `MYSQL_HOST` 时本地退回仅 Redis |
| `MYSQL_USER` / `MYSQL_PASSWORD` / `MYSQL_DATABASE` | `root` / 空 / `yantu22408` | MySQL 连接信息（Docker 部署默认为 `yantu` / `yantu22408` / `yantu22408`） |
| `FREE_LLM_ENABLED` | `true` | 未配置自有 `LLM_API_KEY` 时自动调用免费大模型（Pollinations 等），失败回退教研引擎 |
| `FREE_LLM_BASE_URL` / `FREE_LLM_MODEL` | `https://text.pollinations.ai/openai` / `openai` | 免费 OpenAI 兼容接口地址与模型 |
| `JWT_SECRET` | `yantu-22408-dev-secret-change-me` | JWT 签名密钥 |
| `STATIC_DIR` | `../frontend/dist` | 前端构建产物目录 |
| `SEED_DEMO` | `true` | 是否允许初始化演示账号 |
| `LLM_API_KEY` | 空 | 可选，OpenAI 兼容接口密钥；不配置时使用内置教研知识引擎 |
| `LLM_BASE_URL` | `https://api.openai.com/v1` | 可选，大模型接口地址 |
| `LLM_MODEL` | `gpt-4o-mini` | 可选，大模型名称 |
| `APP_ENV` | `development` | `production` 时校验密钥、关闭接口文档与微信开发降级、下发 HSTS、精简 `/api/health` 细节 |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` / `ADMIN_NAME` | 空 | 管理员引导账号，启动时仅当账号不存在才创建；`docker-compose.yml` 默认 `yxz-xb` / `123456`（仅本地开发） |
| `ALLOW_DEMO_LOGIN` | `true` | 是否开放演示登录入口（生产建议 `false`） |
| `TRUST_PROXY` / `TRUSTED_PROXIES` | `false` / `127.0.0.1,::1` | 反向代理下才解析 `X-Forwarded-For`，且仅信任列出的代理 IP |
| `WX_APPID` / `WX_SECRET` / `WX_DEV_MODE` | 空 / 空 / `false` | 微信小程序登录配置；`WX_DEV_MODE` 仅非生产环境生效 |
| `MAX_BODY_BYTES` | `262144` | 单次请求体上限（字节），超出返回 413 |
| `SYNC_INTERVAL_SECONDS` | `10` | MySQL 补偿队列后台重放间隔（秒） |
| `OUTBOX_MAX_RETRIES` | `5` | 单条补偿操作最大重试次数，超限进入死信 `sync:dead` |
| `OUTBOX_MAX_SIZE` | `2000` | 补偿队列长度上限，超出丢弃最旧操作并告警 |
| `EMBEDDING_PROVIDER` | `auto` | `auto`（有 Key+URL 用远程 Embedding，否则本地哈希） / `api` / `hash` |
| `EMBEDDING_BASE_URL` / `EMBEDDING_API_KEY` / `EMBEDDING_MODEL` | 空 / 空 / `text-embedding-3-small` | OpenAI 兼容 `/embeddings` 接口配置；失败自动降级本地哈希向量 |
| `RAG_HYBRID_ALPHA` / `RAG_RERANK` | `0.65` / `true` | 向量分与词法覆盖分权重、标题命中/覆盖度启发式重排开关 |
| `AI_CONTENT_MODERATION` | `true` | AI 输入清洗、提示词注入检测、违规短语拦截与输出审核 |

---

## 7. 设计系统

- **风格**：纸张质感 + 墨绿 + 朱砂橙的编辑式学习桌面，强调「书卷气」与长时间阅读舒适度。
- **色彩**：背景 `#F5F1E8`、卡片 `#FFFDF8`、墨色 `#1E2A28`、朱砂 `#C9502C`、松石绿 `#2E6B57`、琥珀 `#B8832C`、学院蓝 `#3D5A80`。
- **字体**：标题 Noto Serif SC / 华文中宋 / 宋体；正文 Noto Sans SC / 微软雅黑；拉丁数字使用 Fraunces / Manrope。
- **组件**：圆角卡片、细描边、低饱和阴影、章节序号、票据式真题卡、手绘感趋势图、进度环与热力条。

---

## 8. 已实现清单

- [x] README 与架构设计
- [x] Java 内容目录服务与种子数据（82 所院校 / 7 条路线 / 20 节精讲 / 71 套真题）
- [x] Python 学习服务、Redis 存储与 AI 引擎（支持 `memory://` 免 Redis 预览）
- [x] 前端基础框架、登录注册（学校 + 学号）与学习总览
- [x] 院校库、学习路线、视频精讲
- [x] 接入真实 B 站课程：11 门验证过 BV 的名师原课（官方嵌入播放器直连分 P、485 节真实目录、按学习顺序推进、上一讲/下一讲）
- [x] 真题模考、AI 解析、英语阅读与生词本
- [x] 个人笔记、AI 问答、个人中心
- [x] Docker Compose 一键部署（`docker-compose.yml` + `.env.example` + 双后端 Dockerfile）
- [x] 联调与浏览器验收（注册 / 登录 / 七大页面 / 演示账号全流程通过）
- [x] 主界面 3D 立体化升级（3D 学科叠层、倾斜卡片、倒计时立体卡片）
- [x] 院校库仅保留 22408 院校（82 所），居中详情弹窗展示真实校园实景照片（本地缓存 `frontend/public/schools/`）与学校特色
- [x] 视频精讲按课程列出第一章到最后一章的完整章节，点击章节直达本章第一讲；播放器右侧「图文精讲」逐节独立讲解本讲内容
- [x] 登录/注册新增姓名（昵称）字段，注册后作为个人主页称呼
- [x] 学习路线全阶段完整大纲（7 条路线 × 4 阶段，共 84 个模块）
- [x] 视频按「科目 → 章节 → 课程讲次区间」组织，每节独立总结与独立图文精讲抽屉
- [x] 个人笔记新增「我的错题」：按科目分组、由易到难、记录出错与练习次数、解析与掌握状态
- [x] AI 问答自动调用免费大模型并注入用户水平/进度上下文，失败时回退教研引擎
- [x] MySQL 持久化用户与错题，Docker 部署四容器（22408 / 22408-java / 22408-mysql / 22408-redis）
- [x] **AI 问答 RAG + SSE**：真题/视频/知识点/笔记/错题本向量检索，来源可跳转，qwen4-max 流式输出与教研引擎兜底
- [x] **数据库/缓存工程化**：笔记、生词、做题记录迁入 MySQL（迁移 0003 + 索引），Redis 优先读取与回源，MySQL 故障进入 Redis 补偿队列自动重放
- [x] **管理后台 + RBAC**：`admin/user` 角色、内容覆盖层（院校分数线/题库/视频）、审计日志、用户角色管理、管理端前端页面
- [x] **限流升级**：Redis 固定窗口分布式限流 + 真实 IP 透传 + Redis 异常回退进程内限流
- [x] **可观测性**：路由级 P50/P95/P99、Prometheus 指标、`X-Request-ID`、前端 Web Vitals 上报与管理端展示
- [x] **测试与压测**：后端 54 个 pytest 用例（接口/RAG/补偿队列/连接池/熔断/补丁校验/SSE 降级/AI 护栏/观测/评测/生产配置）+ 5 个真实 MySQL 集成用例（CI `python-mysql` job）、前端单测、k6/Locust/本地基准脚本、实测 QPS/P95 报告、Playwright AI-RAG 与 RBAC 用例
- [x] **前端工程化**：TypeScript + ESLint + Prettier、AI/管理页面组件拆分、院校图片 480w/800w `srcset`、Vite 手动分包
- [x] **微信小程序端**：原生小程序（`miniprogram/`），微信头像昵称一键登录、总览/真题/练习/错题/AI/院校/视频/我的，TabBar 图标与统一品牌视觉，与 Web 端共用接口与学习数据
- [x] **独立管理端**：响应式 `AdminLayout` + 运营概览/院校分数线/题库/视频/用户管理，补丁字段级类型与大小校验，表格与表单窄屏适配
- [x] **安全加固**：管理员仅经 `.env` 引导或 CLI 创建、公开注册与演示账号恒为普通用户、改密吊销旧 token、可信代理 IP 限流、请求体上限、生产健康检查脱敏、CSP/HSTS
- [x] **稳定性优化**：自研 MySQL 连接池 + 非阻塞探测熔断快失败、RAG 向量计算线程卸载、SSE 上游中断后单次本地降级 + `reset` 事件、补偿队列乱序保护与容量上限
- [x] **测试补齐**：前端 SSE 解析单测、Playwright AI-RAG 与 RBAC E2E、真实 MySQL 集成测试（CI `python-mysql` job）
- [x] **AI 企业化能力**：可插拔 Embedding（远程 OpenAI 兼容 `/embeddings` 自动降级本地哈希）、混合检索 + 启发式重排、RAG 评测集（Hit@5 100% / MRR 1.0，见 `docs/rag-eval-report.md`）、LLM 调用观测（延迟/Token/降级/Prompt 版本，管理端面板）、输入输出内容审核与 AI 生成标识


---

## 9. 工程化与运维

### 运行测试

```bash
# 后端单测 + 接口集成测试（不依赖外部服务与外网；未配置 MYSQL_HOST 时真实 MySQL 用例自动跳过）
cd backend-python
python -m pytest tests -q

# 真实 MySQL 集成测试（需先设置 MYSQL_HOST / MYSQL_PORT / MYSQL_USER / MYSQL_PASSWORD / MYSQL_DATABASE）
python -m unittest tests.test_mysql_integration -v

# RAG 检索评测（需要 Java 内容服务可用；输出 Hit@k / MRR / 平均延迟报告）
python -m app.rag_eval --k 5 --out ../docs/rag-eval-report.md

# 前端单元测试 / 类型检查 / Lint / 生产构建校验
cd frontend && npm test && npm run typecheck && npm run lint && npm run build

# 端到端冒烟（需要后端 8000 已启动）
python -X utf8 scripts/_smoke.py
```

仓库提供 `.github/workflows/ci.yml`（Push/PR 自动执行前端单测/类型检查/Lint/格式/构建、Python 单元与接口集成测试、`python-mysql` 真实 MySQL 8 集成测试、Java 打包、数据校验与 Playwright E2E）。

### 数据备份

```bash
bash scripts/backup.sh
# 输出到 backups/<时间戳>/mysql.sql.gz 与 redis.rdb
```

### 安全基线

- `.env` 保存强随机密钥并加入 `.gitignore`，不要提交到版本库；生产模式（`APP_ENV=production`）启动时校验 `JWT_SECRET` / `INTERNAL_API_KEY` / `ADMIN_PASSWORD`，不合格拒绝启动；
- Redis 启用 `requirepass`，MySQL / Redis / Java 端口只绑定 `127.0.0.1`；CORS 白名单由 `CORS_ORIGINS` 控制；
- 管理员仅通过 `.env` 引导或 CLI 创建，公开注册永远普通用户；密码修改后 `tokenVersion` 自增使旧 token 立即失效；
- 登录 / 注册 / 演示登录 / 微信登录 / 查词 / AI 问答均有 Redis 分布式限流（429），仅 `TRUST_PROXY=true` 且直连可信代理时解析 `X-Forwarded-For`；
- 请求体大小上限（256KB）、Pydantic 字段长度限制、管理补丁按字段类型/范围校验、参数化 SQL、前端 Markdown DOMPurify；
- 安全响应头含 CSP 与生产 HSTS；生产环境 `/api/health` 仅返回状态布尔值，不暴露内部主机/队列/索引细节。
- 详细基线与上线检查清单见 [docs/security.md](docs/security.md)。

### 已知限制

- **院校分数线**：分数线为公开信息与演示性整理数据，非全部院校的官方录取平均分；请以各校研招网当年招生目录/复试细则为准。
- **院校图片**：校园照片来自公开图片搜索并本地缓存压缩为 WebP，仅作界面示意，版权归原作者/学校所有。
- **AI 问答**：默认并发尝试 Kilo / OVHcloud 等公共免费通道，可能因第三方限流而回退到本地教研知识引擎；需要稳定回答时请配置 `DASHSCOPE_API_KEY`（千问）或 `ARK_API_KEY`（豆包）。
- **AI 学习数据**：用户、错题、笔记、生词、做题记录、内容覆盖与审计日志写入 MySQL，同时 Redis 作为热数据缓存；MySQL 故障时写操作进入 `sync:outbox` 补偿队列，恢复后自动重放（超过重试上限进入 `sync:dead` 需人工处理）。
- **RAG 索引**：支持可插拔 Embedding（配置 `EMBEDDING_*` 走远程 `/embeddings`，否则本地特征哈希 512 维），向量索引驻留进程内存而非外部向量库，首次构建约 2—4 秒（2801 篇文档），适合单机与中小规模部署；向量化与排序已通过 `asyncio.to_thread` 移至工作线程；数据规模扩大后可替换为独立向量库（Milvus / pgvector）并复用同一 `retrieve()` 接口。
- **AI 合规**：当前内置内容审核为轻量规则（提示词注入正则 + 违规短语），无法覆盖所有风险内容；面向公众上线前建议接入专业内容安全服务，并按 [docs/privacy.md](docs/privacy.md) 补充用户协议与隐私政策。
- **微信小程序**：生产发布需要真实 AppID / AppSecret 与已备案的 HTTPS 请求域名，并关闭 `WX_DEV_MODE`；当前微信头像保存为 URL 字符串（`avatarUrl`），未做图片转存，长期使用建议转存到自有对象存储。
- **Java 内容服务**：目前为只读内容目录服务（数据来自打包 JSON），主要负责服务拆分与内部 `INTERNAL_API_KEY` 鉴权边界，并非高并发写入的微服务；若后续要承载动态内容写入，需要补充数据库与缓存层。


---

## 10. 文档索引

- [架构说明](docs/architecture.md)
- [API 说明](docs/api.md)
- [内容与数据说明](docs/data.md)
- [部署与运维手册](docs/deployment.md)
- [安全基线与上线检查清单](docs/security.md)
- [隐私与 AI 合规说明](docs/privacy.md)
- [RAG 检索评测报告](docs/rag-eval-report.md)
- [热点接口压测报告](docs/loadtest-report.md)
- [生产 Nginx 反向代理示例](deploy/nginx.conf.example)

### 扩展测试命令

```bash
# 前端工具函数单测（Node 内置 test runner）
cd frontend && npm test

# 前端端到端测试（需先启动应用；CI 使用独立 Redis + Java 服务）
cd frontend && npm run test:e2e
# 覆盖：学习闭环（错题本/重做）、AI 流式问答与 RAG 来源、RBAC 管理后台

# 热点接口压测（输出 QPS / P50 / P95 / P99，写入 docs/loadtest-report.md）
python scripts/bench_hot.py --base http://127.0.0.1:8000 --concurrency 20 --duration 8 --out docs/loadtest-report.md

# k6 / Locust 压测（可选，需自行安装）
k6 run -e BASE_URL=http://127.0.0.1:8000 loadtest/k6-hot-paths.js
locust -f loadtest/locustfile.py --host http://127.0.0.1:8000 --headless -u 50 -r 5 -t 60s

# Java 内容数据测试
cd backend-java && mvn -q test

# 内容数据完整度校验
python scripts/validate_data.py
```

### Playwright 端到端测试说明

`frontend/e2e/learning-flow.spec.js` 覆盖核心学习闭环：

`注册测试账号 → 页面登录 → 逐题练习故意答错 → 错题本收录 → 错题重做计时 → 重新作答正确 → 返回错题本`

- 本地运行：先 `docker compose up -d`，再执行 `cd frontend && npm run test:e2e`
- 浏览器安装：`cd frontend && npx playwright install chromium`
- CI：`.github/workflows/ci.yml` 的 `e2e` 任务使用 Redis service + Java jar + Python uvicorn + Playwright Chromium 独立启动并运行
