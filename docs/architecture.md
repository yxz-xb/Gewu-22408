# 架构说明

## 总览

项目采用「Java 核心业务 + Python 内部 AI 服务」双层架构：

```
浏览器 / 小程序
      │ /api/*（JWT）
      ▼
Java 核心业务服务（Spring Boot 3.3.5 / Java 21，容器 8080，宿主机 8000）
  ├── 账号 / JWT / RBAC / 限流 / 安全响应头 / 请求体上限
  ├── 学习业务：判分、错题本、笔记、生词本、仪表盘、学习路线、计划、导出
  ├── 内容目录 + 管理覆盖层 + 审计 + 管理后台
  ├── AI 网关：鉴权与限流后转发 Python 内部服务（JSON 与 SSE 透传）
  └── 托管 frontend/dist（SPA 回退）
      │ 写穿 + outbox 补偿                 │ /internal/ai/*（X-Internal-Key）
      ▼                                     ▼
  MySQL 8（users / gw_docs）          Python AI 服务（FastAPI，内部 8001）
      ▲                                     │ 读取内容目录与学习上下文
      │                                     ▼
  Redis 7 ◄────────────────────────── Java 内部接口 /api/internal/ai/*
  （学习数据 / 会话 / 覆盖 / 限流 / 补偿队列 / Web Vitals）
```

- **对外唯一入口**：Java 服务。前端构建产物、全部 `/api/*` 接口、SSE 流式问答均由 Java 提供。
- **Python 仅负责 AI**：RAG 检索与评测、LLM 调用与降级、AI 安全护栏、AI 调用观测、会话持久化；不直接访问 MySQL，也不暴露宿主机端口。
- **共享 Redis**：学习数据、AI 会话、限流、补偿队列与内容覆盖共用同一 Redis 实例，key 规则保持兼容。
- **MySQL 持久化**：账号写入 `users`；其余学习数据写入通用 JSON 文档表 `gw_docs`，MySQL 故障时进入 Redis 补偿队列由后台定时重放。

## 组件职责

### Java 核心服务（`backend-java`）

| 组件 | 职责 |
| --- | --- |
| `AuthService` / `AuthController` | 注册、登录、演示账号、微信登录、JWT（HS256，claim `sub/tv/exp`）、PBKDF2 密码哈希、资料更新、改密吊销旧令牌、健康检查、Web Vitals / 指标 |
| `CatalogService` / `CatalogController` | 院校 / 路线 / 视频 / 真题查询；叠加内容覆盖层；课程分 P 讲次构造；个人收藏与路线 / 视频 / 试卷进度聚合 |
| `ContentService` / `ContentPatchValidator` | 管理员补丁字段白名单与类型 / 长度 / 范围校验、覆盖记录保存与重置、审计日志、通知 AI 服务清理 RAG 索引 |
| `LearningService` / `LearningController` | 判分编排、错题本、笔记、生词本、仪表盘统计、学习计划、路线节点切换、AI 查词（本地词典 + Python 兜底） |
| `Grader` | 单选 / 多选 / 填空 / 主观题要点覆盖判分、错因分析、微课脚本、套卷报告 |
| `DemoService` | 演示账号与演示学习数据（幂等初始化，真实判分生成错题与报告） |
| `AiClient` / `AiController` | Python 内部服务客户端；AI 状态、会话、问答、SSE 透传网关 |
| `AdminController` | 概览、用户角色、内容补丁 / 重置、审计、RAG 重建 / 评测 / 查询、补偿同步、观测 |
| `InternalController` | 供 Python 调用的内部接口（上下文、语料、试卷、视频、院校、搜索） |
| `DbService` / `PersistenceService` | `users` 与 `gw_docs` 读写、写穿 + outbox 补偿、死信队列、Redis 缓存回源、定时重放 |
| `RedisStore` / `RateLimiter` / `MetricsService` | Redis 访问封装、固定窗口限流（Redis 失败退回本机）、路由延迟分位与 Prometheus 输出 |
| `RequestGuardFilter` | X-Request-ID、安全响应头、请求体大小限制（含 chunked）、访问日志与接口指标 |
| `SpaController` | 托管前端构建产物与 SPA 路由回退 |
| `BootstrapRunner` | 生产配置安全校验、管理员引导创建、演示账号权限降级 |

### Python AI 服务（`backend-python`）

| 组件 | 职责 |
| --- | --- |
| `ai_main.py` | FastAPI 入口：`/internal/ai/*` 接口、内部密钥中间件、聊天（同步 / SSE）与会话读写 |
| `ai_engine.py` | 自定义 LLM / 免费模型网关 / 本地教研知识引擎路由、流式输出、查词兜底 |
| `rag.py` / `rag_eval.py` | 全局索引（知识点 + 视频 + 真题）与用户私有文档（笔记 + 错题）；可插拔 Embedding（远程 / 本地哈希 512 维）、混合检索与启发式重排；评测集 |
| `ai_guard.py` | 输入清洗、提示词注入与内容审核、输出安全拦截 |
| `ai_observability.py` | LLM 调用观测：延迟、Token 估算 / 用量、降级次数、Prompt 版本、最近调用 |
| `catalog.py` | Java 内部接口客户端（带内存缓存） |
| `store.py` / `metrics.py` / `knowledge.py` | Redis 连接（支持 `memory://` 测试）、进程内指标、教研知识库 |

### 前端与小程序

- `frontend/`：Vue 3 + TypeScript + Vite，包含学习工作台、AI 助教、管理后台（概览 / 院校 / 题库 / 视频 / 用户）。
- `miniprogram/`：微信小程序，调用同一套 `/api/auth/*` 与学习接口。

## 关键流程

### 1) 做题判分

`POST /api/practice/start` → Java 校验试卷与题目（合并内容覆盖层）→ 复用未过期进行中记录或新建 `attempt` → `POST /api/practice/{id}/submit` → `Grader` 逐题判分并生成错因分析 / 微课 / 套卷报告 → Redis 写入做题记录并 `applyResultEffects` 更新错题本 → 异步落 MySQL（失败入 outbox）。

### 2) AI 问答（SSE）

浏览器 → Java `POST /api/ai/chat/stream`（JWT 校验 + Redis 限流）→ `AiClient` 携带 `X-Internal-Key` 请求 Python `/internal/ai/chat/stream` → Python 校验护栏 → 读取 Java `/api/internal/ai/context/{uid}` 与 `/corpus/{uid}` → RAG 检索 → 选择模型或本地引擎 → 以 SSE（meta / delta / reset / done）返回 → Java 原样透传并持久化会话消息到 Redis。

### 3) 内容覆盖与 RAG 刷新

管理员 `PATCH /api/admin/schools/{id}` → 校验补丁 → 写入 Redis `content:override:{kind}` 与 MySQL `gw_docs` → 记录审计 → 异步通知 Python `/internal/ai/rag/invalidate`；后续读取目录时实时合并覆盖层。

### 4) MySQL 补偿

写入先更新 Redis 并尝试同步 MySQL；失败时写入 `sync:outbox`。后台任务每 10 秒重放，重试超过上限进入 `sync:dead`；Redis 缓存缺失时按 hydrated 标记从 MySQL 回源。

## 非功能设计

- **一致性**：outbox 乱序保护（Redis 已更新到更新版本时跳过旧快照）。
- **可观测性**：Java 访问日志、路由 P50/P95/P99、Prometheus 指标、Web Vitals 汇总；Python LLM 调用观测与 RAG 命中指标，管理后台统一展示。
- **安全**：JWT 令牌版本、RBAC、限流、请求体上限、安全响应头、内容补丁校验、审计、内部服务密钥隔离、生产配置强校验。
- **降级**：MySQL 故障 → Redis + outbox；AI 服务故障 → 健康检查降级、管理后台仍可用；免费模型 / 远程 Embedding 失败 → 本地教研引擎 / 哈希向量。
