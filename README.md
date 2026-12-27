# 格物 22408 · 计算机考研全科学习平台

> Java（Spring Boot 3 + Java 21）承担核心业务与前端托管，Python（FastAPI）只做 RAG / 大模型 / AI 观测。

面向 22408 考研（政治 · 英语二 · 数学二 · 408）的全科学习平台：院校择校、学习路线、视频精讲、历年真题精编、错题本、笔记、生词本、学习仪表盘，以及带 RAG 来源与调用观测的 AI 助教。

## 1. 功能总览

- **院校库**：82 所 22408 院校，985 / 211 / 双非分层，复试线趋势、招生人数、标签与对比收藏。
- **学习路线**：7 条科目路线（数据结构 / 计组 / 操作系统 / 计网 / 高数 / 英语 / 政治），节点进度与学习计划。
- **视频精讲**：20 节精选精讲 + 11 门 B 站原课分 P 讲次，图文脚本、B 站播放与课后练习，答题自动收录错题；支持年度版本自动更新。
- **内容库自动更新**：院校分数线、真题试卷、视频精讲、学习路线四类内容均支持远端 Feed 定时同步，新一年版本（如 2027 分数线 / 2027 真题 / 2027 课程 / 新路线）校验通过后自动切换并持久化，后台可手动「检查全部更新」。
- **真题精编**：71 套历年真题（政治 / 英语二 / 数学二 / 408），单题 / 套卷练习、服务端判分、AI 错因分析、微课脚本与套卷报告。
- **错题本**：自动收录、按科目 / 难度 / 题型 / 掌握度筛选，独立重做计时与掌握度更新，按 1—2—4—7—15—30 天间隔安排复习。
- **笔记 / 生词本**：Markdown 笔记、搜索、来源关联；生词本三档掌握度、卡片复习、间隔复习调度与 AI 查词。
- **仪表盘**：连续学习天数、今日目标、今日待复习提醒、周曲线、学科进度、薄弱点、推荐视频与每日计划。
- **AI 助教**：SSE 流式问答、RAG 混合检索（向量 + 词法 + 重排）与可点击来源、会话历史、内容安全护栏、LLM 调用观测。
- **管理后台**：RBAC 管理员登录、院校 / 分数线 / 题库 / 视频内容覆盖与重置、视频库版本检查更新、审计日志、用户角色管理、RAG 重建 / 评测、MySQL 补偿同步、Web Vitals 与指标面板。

## 2. 技术架构

```
浏览器 / 小程序
      │  /api/*（JWT 鉴权）
      ▼
┌──────────────────────────────────────────────┐
│  Java 核心业务服务  Spring Boot 3.3 / Java 21 │  ← 对外唯一入口，容器端口 8080（宿主机 8000）
│  · 账号 / JWT / RBAC / 限流 / 安全响应头       │
│  · 做题判分 / 错题本 / 笔记 / 生词本 / 仪表盘   │
│  · 内容目录 / 覆盖层 / 审计 / 管理后台          │
│  · AI 网关（鉴权限流后转发 Python 内部服务）     │
│  · 托管 frontend/dist（SPA 回退）              │
└───────┬───────────────────────┬──────────────┘
        │ 写穿 + outbox 补偿      │ 内部接口 X-Internal-Key
        ▼                       ▼
   MySQL 8（users/gw_docs）   ┌────────────────────────────────────┐
        ▲                     │  Python AI 服务  FastAPI（内部 8001）│
        │                     │  · RAG：可插拔 Embedding（远程/哈希）│
        └───── Redis 7 ◄──────┤    混合检索 + 启发式重排 + 评测集    │
             会话 / 缓存 / 队列│  · LLM：自定义 / 免费网关 / 本地教研   │
                               │  · AI 护栏、提示词注入检测、调用观测   │
                               └────────────────────────────────────┘
```

### 职责边界

- **Java 核心服务**：所有 `/api/*` 对公接口、JWT 鉴权与令牌版本、RBAC、Redis 限流、请求体上限、安全响应头、内容目录与覆盖层、判分与学习数据聚合、MySQL 持久化与 Redis 补偿队列、SPA 托管。
- **Python AI 服务**：只暴露 `/internal/ai/*`（`X-Internal-Key` 校验），包括 AI 问答（同步 / SSE）、会话读写、RAG 索引与检索、RAG 评测、查词兜底、AI 调用观测。学习上下文与内容目录通过 Java 内部接口 `/api/internal/ai/*` 读取，不直接访问 MySQL。
- **共享 Redis**：学习数据、会话、内容覆盖、限流与 Web Vitals 均使用同一 Redis；key 规划保持兼容。
- **MySQL**：`users` 表保存账号；其余学习数据统一落到 `gw_docs(user_id, kind, doc_id, data JSON, updated_at)` 通用文档表（`note / vocab / wrong / attempt / override / audit`），写失败进入 Redis `sync:outbox` 由后台任务重放，超限进入 `sync:dead`。

## 3. 目录结构

```
.
├── backend-java/                     # Java 核心业务服务（Spring Boot 3.3 / Java 21）
│   ├── src/main/java/com/yantu22408/catalog/
│   │   ├── CatalogApplication.java   # 启动入口（@EnableScheduling）
│   │   ├── AuthService / AuthController        # 注册登录、JWT、RBAC、资料、健康检查、Web Vitals
│   │   ├── CatalogService / CatalogController  # 目录、覆盖层合并、路线/视频/试卷个人进度
│   │   ├── ContentService / ContentPatchValidator # 内容补丁校验、覆盖与审计
│   │   ├── LearningService / LearningController   # 做题判分、错题、笔记、生词、仪表盘、AI 查词
│   │   ├── Grader.java               # 判分 / 错因分析 / 微课脚本 / 套卷报告
│   │   ├── DemoService.java          # 演示账号与演示学习数据
│   │   ├── AiClient / AiController   # AI 网关（普通 JSON + SSE 透传）
│   │   ├── AdminController / InternalController # 管理后台与内部 AI 数据接口
│   │   ├── DbService / PersistenceService # MySQL 持久化 + Redis outbox 补偿
│   │   ├── RedisStore / RateLimiter / MetricsService / RequestGuardFilter
│   │   ├── UserArgumentResolver / WebConfig / SpaController / BootstrapRunner
│   │   └── AppProps / JsonUtil / TimeUtil / JwtUtil / PasswordUtil ...
│   ├── src/main/resources/data/      # 只读内容数据（schools/routes/videos/papers）
│   ├── src/test/java/...             # 单元测试（PBKDF2 / JWT / 判分 / 补丁校验 / 数据加载）
│   └── Dockerfile                    # 多阶段：node 构建前端 → JRE 运行（打包宿主机预构建的 Java jar）
├── backend-python/                   # Python AI 服务（仅内部网络）
│   ├── app/ai_main.py                # 入口：/internal/ai/* + SSE 流式问答
│   ├── app/ai_engine.py              # 多模型路由（自定义 / 免费 / 本地教研引擎）与查词
│   ├── app/rag.py / rag_eval.py      # 混合 RAG 检索、可插拔 Embedding、评测集
│   ├── app/ai_guard.py / ai_observability.py / knowledge.py / metrics.py
│   ├── app/catalog.py                # Java 内部接口客户端
│   ├── app/config.py / store.py / utils.py
│   └── tests/                        # AI 服务单测（33 项）
├── frontend/                         # Vue 3 + TypeScript + Vite（构建产物由 Java 托管）
├── miniprogram/                      # 微信小程序
├── docs/                             # 架构 / API / 部署 / 安全 / 隐私 / 评测报告
├── scripts/                          # 数据生成校验、备份、压测、冒烟脚本
├── docker-compose.yml                # mysql / redis / python(AI 内部) / java(对外)
└── .github/workflows/ci.yml          # 前端 / Python AI / Java / 数据校验 / Playwright E2E
```

## 4. 数据设计

### 4.1 Redis Key 规划

| Key | 类型 | 用途 |
| --- | --- | --- |
| `user:{uid}` / `student:{sid}` / `users:index` | String / String / Set | 用户文档缓存、学号索引、用户集合 |
| `u:{uid}:notes` / `u:{uid}:vocab` / `u:{uid}:wrongs` | Hash | 笔记 / 生词本 / 错题本（field 为 id / word / questionId） |
| `u:{uid}:attempts` / `attempt:{aid}` | List / String | 做题记录索引（新记录在前）与详情 |
| `u:{uid}:route_progress` / `u:{uid}:video_progress` | Hash | 路线节点完成时间 / 视频完成与测验成绩 |
| `u:{uid}:activity` / `u:{uid}:plan:{day}` | Hash / String(JSON) | 每日学习活动 / 当日计划 |
| `u:{uid}:targets` | Set | 收藏的目标院校 |
| `u:{uid}:ai:sessions` / `u:{uid}:ai:messages:{sid}` | Hash / List | AI 会话与消息（Python 写入） |
| `content:override:{kind}` | Hash | 内容覆盖补丁（school / question / video） |
| `admin:audit` | List | 管理操作审计（最近 500 条） |
| `sync:outbox` / `sync:dead` | List | MySQL 补偿队列 / 死信队列 |
| `rl:{scope}:{ip}:{window}` | String | 分布式固定窗口限流 |
| `metrics:web_vitals:{NAME}` / `:count` | List / Hash | 前端 Web Vitals 采样与计数 |

### 4.2 MySQL 表

- `users`：与历史结构兼容（含 `role`、`data JSON` 完整用户文档）。
- `gw_docs`：`(user_id, kind, doc_id)` 主键 + `data JSON` + `updated_at`，承载笔记、生词、错题、做题记录、内容覆盖、审计日志。
- Redis 缺失时按 `u:{uid}:{kind}:hydrated` 标记从 MySQL 回源并回填缓存（30 分钟 TTL）。

## 5. API 一览（统一由 Java 服务 `/api` 提供）

### 认证与个人

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/auth/register` | 注册（学号 4–20 位；公开注册恒为普通用户） |
| POST | `/api/auth/login` | 学号 / 密码登录（含演示账号分支） |
| POST | `/api/auth/demo` | 一键体验演示账号 |
| POST | `/api/auth/wechat` | 微信小程序 jscode2session 登录 |
| GET | `/api/auth/me` | 当前用户 + 快速学习统计 |
| PUT | `/api/profile` | 更新资料 / 目标院校 / 备考目标 / 偏好 |
| POST | `/api/profile/password` | 修改密码并吊销旧令牌 |
| GET | `/api/profile/export` | 导出个人学习数据 |
| GET | `/api/health` | 探活（生产仅布尔值；开发含诊断信息） |
| POST/GET | `/api/metrics/web-vitals`、`/api/metrics`、`/api/metrics/prometheus` | Web Vitals 上报、管理员指标、Prometheus 抓取 |

### 内容目录

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/taxonomy` | 学科与科目结构 |
| GET | `/api/schools`、`/api/schools/{id}` | 院校列表 / 详情（含收藏与主目标标记） |
| POST | `/api/schools/{id}/target` | 收藏 / 取消收藏目标院校 |
| GET | `/api/routes`、`/api/routes/{trackId}` | 学习路线（含节点进度） |
| POST | `/api/progress/routes/toggle` | 切换路线节点完成状态 |
| GET | `/api/videos`、`/api/videos/{id}` | 视频列表 / 详情（含 `course-{id}-p{n}` 原课讲次） |
| POST | `/api/videos/{id}/quiz` | 提交课后练习并判分、收录错题 |
| GET | `/api/papers`、`/api/papers/{id}` | 真题列表 / 详情（含历史作答统计） |
| GET | `/api/search`、`/api/glossary` | 全局搜索（含笔记）/ 词表查询 |

### 做题、学习数据与 AI

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/practice/start`、`/api/practice/{attemptId}/submit` | 开始（复用进行中记录）/ 提交判分 |
| GET | `/api/practice/attempts`、`/api/practice/attempts/{id}` | 做题历史 / 详情 |
| GET/PATCH/DELETE | `/api/wrongs*` | 错题列表、详情、重做、掌握度、删除 |
| GET/POST/PUT/DELETE | `/api/notes*` | 笔记 CRUD |
| GET/POST/PATCH/DELETE | `/api/vocab*` | 生词本 CRUD、复习、统计 |
| GET | `/api/dashboard`、POST `/api/dashboard/plan/toggle` | 仪表盘与每日计划 |
| POST | `/api/ai/micro-lesson` | AI 微课脚本（Java 本地生成） |
| POST | `/api/ai/word` | AI 查词（Java 查词 + Python 词典兜底） |
| GET | `/api/ai/status` | AI 服务状态（代理 Python） |
| GET/DELETE | `/api/ai/sessions*` | AI 会话列表 / 详情 / 删除 |
| POST | `/api/ai/chat`、`/api/ai/chat/stream` | AI 问答（普通 JSON / SSE 流式，经 Java 鉴权限流后透传） |

### 管理后台（需管理员角色）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/admin/overview`、`/api/admin/users`、`/api/admin/audit-logs` | 概览 / 用户 / 审计 |
| PATCH | `/api/admin/users/{uid}` | 调整角色（不可取消自己） |
| GET | `/api/admin/overview`、`/api/admin/papers/{paperId}`、`/api/admin/overrides` | 概览、管理员试卷详情、覆盖列表 |
| PATCH/DELETE | `/api/admin/schools/{id}`、`/api/admin/papers/{paperId}/questions/{qid}`、`/api/admin/videos/{id}`（及 `/override`） | 内容补丁 / 软删除 / 重置覆盖 |
| GET/POST | `/api/admin/catalog/sync/status`、`/api/admin/catalog/sync` | 查看四类内容库版本与最近同步状态 / 立即检查全部更新（可选 `?kind=schools|routes|videos|papers`） |
| GET/POST | `/api/admin/videos/sync/status`、`/api/admin/videos/sync` | 视频库版本与手动检查更新（`catalog/sync` 的视频别名） |
| POST/GET | `/api/admin/rag/rebuild`、`/api/admin/rag/eval`、`/api/admin/rag/query` | RAG 运维（代理 Python） |
| POST | `/api/admin/sync/flush` | 手动重放 MySQL 补偿队列 |
| GET | `/api/admin/web-vitals`、`/api/admin/ai/observability` | Web Vitals 与 LLM 调用观测 |

### 内部接口（仅服务间，`X-Internal-Key` 校验）

- Java → Python（Python 监听 8001）：`/internal/ai/status`、`/internal/ai/chat`、`/internal/ai/chat/stream`、`/internal/ai/sessions*`、`/internal/ai/word-lookup`、`/internal/ai/rag/rebuild|invalidate|query|eval`、`/internal/ai/observability`、`/internal/ai/overview`。
- Python → Java：`/api/internal/ai/context/{uid}`、`/api/internal/ai/corpus/{uid}`、`/api/internal/ai/papers`、`/api/internal/ai/papers/{id}`、`/api/internal/ai/videos`、`/api/internal/ai/schools`、`/api/internal/ai/search`。

## 6. 快速启动

### 方式一：Docker Compose（推荐）

```bash
cp .env.example .env
# 编辑 .env：填写随机的 MySQL / Redis / JWT_SECRET / INTERNAL_API_KEY

# 先构建 Java jar（Java 镜像直接打包运行产物，无需在容器内拉取 Maven 依赖）
(cd backend-java && mvn -q -B package -DskipTests)

# 前端会在 Java 镜像的多阶段构建中自动执行 npm ci + npm run build，无需手动构建 dist
docker compose up -d --build
# 主应用（Java 核心 + 前端 + AI 网关）: http://localhost:8000
# Python AI 服务：仅容器内网 8001（不暴露宿主机端口）
# MySQL 容器 22408-mysql: 127.0.0.1:23306
# Redis 容器 22408-redis: 127.0.0.1:6379（requirepass）
```

- `GET /api/health` 可查看 `redis / mysql / java` 等状态；生产环境（`APP_ENV=production`）仅返回布尔值。
- 演示账号：`202422408` / `22408`（`SEED_DEMO=true` 且 `ALLOW_DEMO_LOGIN=true` 时可用；演示账号恒为普通用户）。
- 管理员账号：启动时按 `.env` 的 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 引导创建（仅当账号不存在）；登录页「管理员登录」入口进入 `/admin`。

### 方式二：本地开发

```bash
# 1) 启动依赖（Redis / 可选 MySQL）
docker compose up -d redis mysql

# 2) 启动 Python AI 服务（内部 8001）
cd backend-python
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # Linux/macOS 用 .venv/bin/pip
set REDIS_URL=redis://:<REDIS_PASSWORD>@127.0.0.1:6379/0
set JAVA_BASE_URL=http://127.0.0.1:8080
set INTERNAL_API_KEY=<与 Java 相同的内部密钥>
.venv/Scripts/python -m uvicorn app.ai_main:app --host 127.0.0.1 --port 8001

# 3) 启动 Java 核心服务（对外 8080，可托管 frontend/dist）
cd backend-java
mvn spring-boot:run
# 或：java -jar target/catalog-service-1.0.0.jar

# 4) 前端开发（可选）
cd frontend
npm ci
npm run dev
```

Java 本地运行所需关键环境变量：`REDIS_HOST` / `REDIS_PORT` / `REDIS_PASSWORD`、`MYSQL_HOST`（不设置则仅用 Redis）/ `MYSQL_PORT` / `MYSQL_USER` / `MYSQL_PASSWORD` / `MYSQL_DATABASE`、`JWT_SECRET`、`INTERNAL_API_KEY`、`AI_SERVICE_URL=http://127.0.0.1:8001`、`ADMIN_USERNAME` / `ADMIN_PASSWORD`、`APP_STATIC_DIR=frontend/dist`。完整清单见 `.env.example`。

## 7. 环境变量

见 [.env.example](.env.example)（含注释）：数据库与 Redis、JWT 与内部密钥、管理员引导、演示开关、请求体上限、反向代理信任、微信小程序、LLM / 免费模型 / Anthropic 兼容协议、Embedding 提供方、混合检索权重与重排、AI 内容审核等。

生产模式（`APP_ENV=production`）启动时会强制校验：`JWT_SECRET` ≥ 32 位、`INTERNAL_API_KEY` ≥ 16 位、`ADMIN_PASSWORD` ≥ 8 位（如配置）、关闭 `WX_DEV_MODE`、`ALLOW_DEMO_LOGIN=false` 且 `SEED_DEMO=false`，否则拒绝启动。

## 8. 已实现清单

- Java 核心业务后端 + Python 内部 AI 服务双层架构，共享 Redis 与 MySQL 持久化。
- 账号体系：PBKDF2-SHA256（120k 次）密码哈希、HS256 JWT（含令牌版本吊销）、微信登录、管理员引导、RBAC、演示账号。
- 学习闭环：视频课后练习、真题单题 / 套卷练习、服务端判分（单选 / 多选 / 填空 / 主观题要点覆盖）、错题本与重做、笔记、生词本、学习路线、每日计划、仪表盘与导出。
- 内容体系：院校 / 路线 / 视频 / 真题只读目录 + 管理员覆盖层（字段白名单与类型校验、软删除、重置、审计）。
- AI 能力：RAG 混合检索（远程 Embedding 或本地哈希 512 维、词法覆盖、重排）、RAG 评测集（Hit@k / MRR）、多模型路由与降级、SSE 流式问答、内容审核与提示词注入防护、输出安全兜底、LLM 调用观测（延迟 / Token / 降级 / Prompt 版本）。
- 可靠性与安全：MySQL 写穿 + Redis outbox 补偿 + 死信队列、Redis 回源、Redis 分布式限流、请求体上限、安全响应头与 CSP、审计日志、生产配置强校验。
- 前端：Vue 3 + TypeScript + Vite，管理后台概览 / 院校 / 题库 / 视频 / 用户，AI 助教会话与 RAG 来源展示；微信小程序；Playwright E2E。

## 9. 工程化与运维

### 运行测试

```bash
# Java 核心服务单元测试（PBKDF2 兼容向量 / JWT / 判分 / 补丁校验 / 数据加载 / 间隔复习调度）
# 设置 MYSQL_HOST / REDIS_HOST 时会额外执行真实 MySQL + Redis 集成测试（建表、文档读写、写穿与 outbox 补偿、缓存回源），否则自动跳过
cd backend-java && mvn -q -B test

# Python AI 服务单元测试（RAG / Embedding / 评测 / 观测 / 护栏 / 内部接口 / SSE）
cd backend-python
python -m unittest discover -s tests -v

# 前端单测 / 类型检查 / Lint / 格式 / 构建
cd frontend && npm test && npm run typecheck && npm run lint && npm run format:check && npm run build

# 端到端测试（先启动 Java 主服务与 Python AI 服务）
# 示例：Java 监听 8000、Python 监听 8001，E2E 默认访问 http://127.0.0.1:8000
cd frontend && npx playwright test
```

CI（[.github/workflows/ci.yml](.github/workflows/ci.yml)）包含：`frontend`、`python-tests`、`java-build`（MySQL 8 + Redis 7 service，真实执行 `MysqlPersistenceTest`）、`validate-data`、`e2e`（独立 Redis + Python AI + Java 核心，真实启动后运行 Playwright）。

### RAG 评测

- 管理后台「运营概览 → 运行 RAG 评测」或 `POST /api/admin/rag/eval`（代理 Python `POST /internal/ai/rag/eval`），输出 Hit@5 / MRR / 平均延迟并写入审计日志。
- 离线评测：`cd backend-python && python -m app.rag_eval --k 5`（需要 Java 核心服务可用以提供内容目录），评测集覆盖 408 / 数学二 / 英语二 / 政治共 30 条查询，报告见 [docs/rag-eval-report.md](docs/rag-eval-report.md)。

### 备份

`bash scripts/backup.sh` 导出 MySQL（`mysqldump`）与 Redis RDB 到 `backups/<时间戳>/`。

### 安全基线

- 生产配置强校验、演示账号禁止管理员角色、公开注册恒为普通用户、管理员仅经 `.env` 引导创建。
- JWT 校验签名 / 过期 / `tokenVersion`，改密后旧令牌立即失效；401/403 错误信息统一。
- Redis 固定窗口限流（注册 / 登录 / 演示 / 改密 / 微信 / AI 问答 / 查词 / Web Vitals），仅当直连对端为可信代理且开启 `TRUST_PROXY` 时才信任 `X-Forwarded-For`。
- 请求体大小上限（含 chunked）、安全响应头（CSP / X-Frame-Options / nosniff / Permissions-Policy / HSTS）、请求 ID 透传。
- 内容管理补丁字段白名单 + 类型 / 长度 / 范围校验；审计日志记录操作者、目标与明细。
- AI 输入审核、提示词注入检测、输出违规词拦截与安全兜底；内部接口双向 `X-Internal-Key` 校验，Python 服务不对公网暴露端口。

### 已知限制

- AI 免费模型网关可能限流或超时，默认自动降级到内置教研知识引擎；RAG 远程 Embedding 失败自动回退本地哈希向量。
- Playwright 在本地如未安装浏览器，可通过 `E2E_CHROMIUM_EXECUTABLE` 指定 Chromium / Chrome 路径。
- `backend-java/src/main/resources/data/papers.json` 体积约 7.9MB，首次加载与 RAG 构建需要数秒。

## 10. 文档索引

- [架构说明](docs/architecture.md)
- [API 文档](docs/api.md)
- [部署与运维手册](docs/deployment.md)
- [安全基线与检查清单](docs/security.md)
- [数据说明](docs/data.md)
- [隐私说明](docs/privacy.md)
- [RAG 评测报告](docs/rag-eval-report.md)
- [压测报告](docs/loadtest-report.md)
