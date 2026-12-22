# 格物 22408 · 计算机考研全科学习平台

> 面向「政治 + 英语二 + 数学二 + 408」备考组合的一站式学习工作台。把择校、规划、听课、刷题、复盘、笔记和答疑收进同一个地方。

「22408」不是官方考试代码，而是考研计算机圈对 **思想政治理论（101）+ 英语二（204）+ 数学二（302）+ 408 计算机学科专业基础** 这一科目组合的简称。本项目围绕这四门科目（408 进一步拆分为数据结构、计算机组成原理、操作系统、计算机网络）构建完整的学习闭环。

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
| AI 问答 | `/ai` | 多会话 AI 助教，可结合你的真实做题数据生成周计划、薄弱点诊断、错题复盘、概念讲解与择校建议；支持可选的大模型接入，未配置时使用内置教研知识引擎 |
| 个人信息 | `/profile` | 头像、姓名、所在学校（学号为登录账号）、目标院校/专业、目标初试日期、每日学习目标、个人简介；学习统计、数据导出、账号与偏好设置 |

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
┌──────────────────────────────────────────────────────────────┐
│                     Vue 3 + Vite 前端（SPA）                  │
│  Vue Router · Pinia · Lucide Icons · 自研 SVG 图表与播放器     │
└───────────────────────────────┬──────────────────────────────┘
                                │  /api/*（JWT）
┌───────────────────────────────▼──────────────────────────────┐
│                Python · FastAPI 学习与 AI 服务 (:8000)        │
│  认证 / 个人信息 / 做题计时与判分 / AI 报告 / AI 微课 / 问答     │
│  笔记 / 生词本 / 路线与视频进度 / 学习总览聚合 / 静态资源托管     │
└───────────────┬───────────────────────────────┬──────────────┘
                │ Redis（个人数据与学习记录）       │ HTTP（目录查询、内部完整题目）
┌───────────────▼───────────────┐   ┌───────────▼──────────────┐
│        Redis 7 (:6379)        │   │ Java · Spring Boot (:8080)│
│ 个人信息、做题记录、错题、笔记  │   │ 院校 / 路线 / 视频 / 真题  │
│ 生词本、进度、会话、活动统计    │   │ 筛选、检索、内容只读服务    │
└───────────────────────────────┘   └───────────────────────────┘
```

### 职责边界

| 服务 | 技术栈 | 职责 |
| --- | --- | --- |
| 前端 | Vue 3、Vite、Vue Router、Pinia、marked、DOMPurify、lucide-vue-next | 页面渲染、交互、计时器、精讲播放器、阅读点词、图表 |
| Java 内容服务 | Java 21、Spring Boot 3、Maven | 提供院校、学习路线、视频（含课后题）、真题（公开版与内部完整版）的查询与筛选；数据来自 `backend-java/src/main/resources/data/*.json` |
| Python 学习服务 | Python 3.11+、FastAPI、Uvicorn、redis-py、httpx、PyJWT | 唯一对外 API 网关；用户认证、学习数据持久化、判分与 AI 分析、AI 问答、托管前端构建产物 |
| 存储 | Redis 7（Python 通过 `redis.asyncio` 访问） | 个人信息、做题记录、错题本、笔记、生词本、学习进度、AI 会话、每日活动统计 |

> 设计说明：所有**个人数据**均由 Python 服务写入 Redis，Java 服务保持无状态、只读内容目录；前端不直接访问 Java，而是通过 Python 网关统一鉴权与转发。

---

## 3. 目录结构

```
Learn of 22408/
├── README.md
├── docker-compose.yml
├── .env.example
├── frontend/                     # Vue 3 前端
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html
│   └── src/
│       ├── main.js / App.vue
│       ├── router/index.js
│       ├── api/index.js
│       ├── stores/               # auth / ui
│       ├── styles/               # 设计系统
│       ├── layouts/MainLayout.vue
│       ├── components/           # 播放器、题目、阅读、报告、弹窗等
│       └── views/                # 登录、总览、院校、路线、视频、真题、笔记、AI、个人中心
├── backend-java/                 # Spring Boot 内容目录服务
│   ├── pom.xml
│   ├── Dockerfile
│   └── src/main/
│       ├── java/com/yantu22408/catalog/
│       └── resources/data/       # schools / routes / videos / papers JSON
├── backend-python/               # FastAPI 学习与 AI 服务
│   ├── requirements.txt
│   ├── Dockerfile
│   └── app/
│       ├── main.py               # 入口、静态资源、路由注册
│       ├── config.py
│       ├── store.py              # Redis 数据访问层（支持 memory:// 开发模式）
│       ├── auth.py               # 注册、登录、JWT
│       ├── catalog.py            # Java 目录客户端
│       ├── practice.py           # 计时、判分、套卷报告
│       ├── ai_engine.py          # 错因分析、AI 微课、AI 助教、单词释义
│       ├── notes.py / vocab.py / progress.py / dashboard.py
│       ├── knowledge.py          # 内置教研知识库
│       └── seed.py               # 演示账号数据
└── scripts/                      # 本地辅助脚本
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
- **MySQL 持久化**：`users`（账号与个人资料）、`wrong_questions`（错题本：科目、题型、难度、题干、选项、答案、解析、出错次数、练习次数、连续答对次数、掌握状态）；Redis 仍用于学习进度、会话与缓存。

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
- `POST /api/auth/register` 注册（所在学校、学号、密码；学号唯一）
- `POST /api/auth/login` 登录（学号 + 密码）
- `POST /api/auth/demo` 一键登录演示账号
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
- `POST /api/ai/chat` AI 助教对话
- `GET /api/ai/sessions` / `GET /api/ai/sessions/{id}` / `DELETE /api/ai/sessions/{id}` 会话管理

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
- 登录页可点击「一键体验演示账号」，系统会自动写入演示学习记录。

### 注册与登录

- 注册填写：所在学校、学号、密码（至少 6 位）、确认密码；学号全局唯一，作为登录账号。
- 登录使用学号 + 密码；昵称默认取学号，可在「个人信息」页随时修改。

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


---

## 9. 工程化与运维

### 运行测试

```bash
# 后端核心逻辑单元测试（不依赖数据库/外网）
cd backend-python
python -m unittest discover -s tests -v

# 前端生产构建校验
cd frontend && npm run build

# 端到端冒烟（需要后端 8000 已启动）
python -X utf8 scripts/_smoke.py
```

仓库提供 `.github/workflows/ci.yml`（Push/PR 自动执行前端构建、Python 单元测试、Java 打包）。

### 数据备份

```bash
bash scripts/backup.sh
# 输出到 backups/<时间戳>/mysql.sql.gz 与 redis.rdb
```

### 安全基线

- `.env` 保存强随机密钥并加入 `.gitignore`，不要提交到版本库；
- Redis 启用 `requirepass`，MySQL / Redis / Java 端口只绑定 `127.0.0.1`；
- CORS 白名单由 `CORS_ORIGINS` 控制；
- 登录 / 注册 / 演示登录接口带内存频率限制（429）。

### 已知限制

- **院校分数线**：分数线为公开信息与演示性整理数据，非全部院校的官方录取平均分；请以各校研招网当年招生目录/复试细则为准。
- **院校图片**：校园照片来自公开图片搜索并本地缓存压缩为 WebP，仅作界面示意，版权归原作者/学校所有。
- **AI 问答**：默认并发尝试 Kilo / OVHcloud 等公共免费通道，可能因第三方限流而回退到本地教研知识引擎；需要稳定回答时请配置 `DASHSCOPE_API_KEY`（千问）或 `ARK_API_KEY`（豆包）。
- **AI 学习数据**：用户账号与错题本写入 MySQL，笔记/生词/做题历史/进度等写入 Redis（AOF 持久化）。


---

## 10. 文档索引

- [架构说明](docs/architecture.md)
- [API 说明](docs/api.md)
- [内容与数据说明](docs/data.md)
- [部署与运维手册](docs/deployment.md)
- [安全基线与上线检查清单](docs/security.md)
- [生产 Nginx 反向代理示例](deploy/nginx.conf.example)

### 扩展测试命令

```bash
# 前端工具函数单测（Node 内置 test runner）
cd frontend && npm test

# 前端端到端测试（需先启动应用；CI 使用独立 Redis + Java 服务）
cd frontend && npm run test:e2e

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
