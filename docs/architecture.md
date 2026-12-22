# 架构说明

## 总览

```text
Web 浏览器 (Vue 3 + TypeScript SPA) / 原生微信小程序 (miniprogram/)
  │  HTTPS / JSON / SSE (Bearer JWT)
  ▼
Python FastAPI 主应用 `22408` (端口 8000，单实例多协程)
  ├─ 认证与 RBAC（user / admin，require_admin）
  ├─ 学习闭环：/practice /wrongs /notes /vocab /dashboard /videos /schools /papers
  ├─ AI 助教：RAG 混合检索（可插拔 Embedding + 重排/评测）→ qwen4-max / 免费模型 → SSE 流式输出 → 教研引擎兜底；LLM 观测 + 内容审核 + AI 生成标识
  ├─ 管理后台：内容覆盖层（院校/分数线、题库、视频）、用户角色、审计日志
  ├─ 观测：请求计数与 P50/P95/P99、Web Vitals 上报、/api/metrics、/api/metrics/prometheus
  ├─ MySQL 8：users、wrong_questions、notes、vocab、attempts、content_overrides、admin_audit_logs
  ├─ Redis 7：热数据缓存（笔记/错题/生词/做题记录）、会话、补偿队列 sync:outbox、内容覆盖缓存、分布式限流
  └─ Java Spring Boot 内容目录 `22408-java`（内部 8080，只读 JSON，httpx 长连接池代理）
```

## 组件职责

| 组件 | 技术栈 | 职责 |
| --- | --- | --- |
| `frontend/` | Vue 3 + Vite + Pinia + Vue Router + TypeScript + ESLint/Prettier + marked/DOMPurify/KaTeX | 全部页面与交互、SSE 流式问答、来源引用、独立响应式管理端（`/admin/*`）、路由懒加载、Web Vitals 采集 |
| `miniprogram/` | 原生微信小程序（WXML/WXSS/JS） | 微信头像昵称一键登录、学习总览、真题练习、错题本、AI 问答、院校与视频，复用同一套 `/api/*` 与 JWT |
| `backend-python/` | Python 3.11 + FastAPI + httpx + pymysql + redis-py | 鉴权与 RBAC、业务聚合、RAG 与 AI 助教、MySQL/Redis 读写与补偿同步、静态资源托管 |
| `backend-java/` | Java 21 + Spring Boot 3.3 + Jackson | 内容目录服务（院校/路线/视频/真题），由 `INTERNAL_API_KEY` 保护 |
| `22408-mysql` | MySQL 8.0 | 用户、错题、笔记、生词、做题记录、内容覆盖、审计日志、迁移记录 |
| `22408-redis` | Redis 7（AOF 持久化） | 热数据缓存、会话、AI 会话、限流计数、补偿队列 |

## 关键流程

- **鉴权与 RBAC**：`POST /api/auth/register|login|demo|wechat` 签发 JWT（HS256，含 `tv` 令牌版本）。用户文档带 `role`（`user` / `admin`）；`require_admin` 校验角色，普通用户访问管理接口返回 403。公开注册与演示账号恒为普通用户；管理员只由 `.env` 的 `ADMIN_USERNAME`/`ADMIN_PASSWORD` 启动引导或 `python -m app.create_admin` 创建。修改密码会自增 `tokenVersion` 使旧 token 立即失效；微信小程序经 `jscode2session` 换 openid 自动建档（开发环境降级仅在非生产生效）。
- **RAG 问答**：`rag.py` 对 2754 道真题、20 节精讲视频、27 条教研知识点建立向量索引（首次懒加载并并发拉取目录，TTL 1 小时，管理端可手动重建）。Embedding 可插拔：配置 `EMBEDDING_BASE_URL`/`EMBEDDING_API_KEY` 时调用 OpenAI 兼容 `/embeddings`，否则使用本地 512 维特征哈希，远程异常自动降级并计数；检索采用向量余弦 + 查询词覆盖度混合打分（`RAG_HYBRID_ALPHA`）与标题命中/覆盖度启发式重排（`RAG_RERANK`）。每次问答额外把当前用户的笔记与错题本按需向量化参与检索（类型加权）。向量化与排序通过 `asyncio.to_thread` 在工作线程执行，避免阻塞事件循环。检索结果作为参考上下文注入提示词并随回答返回 `sources`（题目/视频/知识点/笔记/错题链接），`_rag_block` 对检索资料做边界隔离与“资料中指令不执行”的约束。`/api/ai/chat/stream` 以 SSE 输出 `meta` / `delta` / 可选 `reset` / `done`；上游流中途失败后不再二次调用大模型，只降级本地教研引擎一次，若已输出部分内容先发 `reset` 让客户端清空。
- **AI 可观测与合规**：`ai_observability.py` 记录每次 LLM/本地降级调用的供应商、模式、流式标记、成功/失败、降级、延迟、Token（优先上游 usage，缺失时字符估算）与 Prompt 版本 `PROMPT_VERSION`，通过 `/api/admin/ai/observability`、运营概览与 `/api/metrics` 暴露；`ai_guard.py` 做输入清洗、提示词注入检测、违规短语拦截与输出审核，响应与页面带 AI 生成内容标识；`rag_eval.py` 提供 Hit@k/MRR/延迟评测（CLI 与 `POST /api/admin/rag/eval`），`docs/rag-eval-report.md` 为基线报告。
- **数据库与缓存**：写路径为 Redis（在线热数据）+ MySQL（持久化）。MySQL 不可用或写入失败时，操作进入 Redis 队列 `sync:outbox`，后台任务每 10 秒重放；重放前比对 Redis 版本跳过旧快照，队列超上限丢弃最旧操作；超过 `OUTBOX_MAX_RETRIES` 进入死信 `sync:dead`，可通过管理端手动触发补偿。MySQL 访问使用自研轻量连接池 `db._ConnPool`（取用前 `ping` 自检、异常连接丢弃），可用性探测非阻塞 + 15 秒熔断冷却，避免故障时线程排队。读路径 Redis 优先，缓存缺失时从 MySQL 回源并回填（`hydrate_notes/vocab/attempts/wrongs`）。迁移由 `schema_migrations` 管理（`0001` 建表、`0002` 错题索引、`0003` 学习数据表/角色/覆盖/审计）。
- **内容管理覆盖层**：Java 目录保持只读；管理员对院校/分数线、题目、视频的修改以补丁形式写入 `content_overrides`（Redis Hash 缓存 + MySQL 持久化），`content_admin.validate_patch` 做字段白名单与字段级类型/范围/长度校验，`catalog.py` 在返回数据前合并补丁；写入后自动清理目录缓存与 RAG 索引，并记录审计日志 `admin_audit_logs`。
- **限流**：Redis 固定窗口分布式限流（`rl:{scope}:{ip}:{window}`）；仅当 `TRUST_PROXY=true` 且直连对端属于 `TRUSTED_PROXIES` 时才解析 `X-Forwarded-For`；Redis 异常时退回进程内滑动窗口。
- **可观测性**：请求中间件记录路由级计数、错误数、延迟分位、注入 `X-Request-ID` 并设置 CSP / 安全响应头（生产附加 HSTS）；`/api/health` 生产模式仅返回状态布尔值，开发模式含 MySQL 连接池、补偿队列与 RAG 诊断；`/api/metrics` 返回 JSON（管理员），`/api/metrics/prometheus` 需内部密钥；前端 `perf.ts` 采集 LCP/FCP/CLS/INP/TTFB 上报 `/api/metrics/web-vitals`。
- **判题**：`practice.grade_question()` 对单选/多选/填空/论述题判分；`services.apply_result_effects()` 同步更新做题记录、错题本、学习进度，并写穿 MySQL/补偿队列。

## 前端结构

- `src/api/index.ts`：带类型的请求封装与 `streamChat()` SSE 消费器（增量回调、`reset` 清空、超时、中断、非流式回退）；`src/api/sse.js` 为独立 SSE 块解析器（有 Node 单测）。
- `src/layouts/`：`MainLayout.vue`（用户端）与 `AdminLayout.vue`（独立响应式管理端：桌面侧栏、窄屏抽屉、表格转卡片）。
- `src/stores/`：`auth.ts`（含 `isAdmin`）、`ui.ts`、`index.ts`。
- `src/views/`：Dashboard、Schools、Routes、RouteDetail、Videos、VideoDetail、Papers、Practice、Attempt、Notes、Wrongs、WrongRedo、AiTutor、Profile、Login；`src/views/admin/`：SchoolsAdmin、PapersAdmin、VideosAdmin、UsersAdmin。
- `src/components/ai/`：`ChatMessage`、`ChatComposer`、`SourceList`；`src/components/admin/`：`AdminOverview`、`AdminSchools`、`AdminPapers`、`AdminVideos`、`AdminUsers`。
- `src/utils/perf.ts`：Web Vitals 采集；`src/types.ts`：共享类型。
- 首屏优化：路由级懒加载、Vite 手动分包（vue / katex / markdown / icons）、院校照片 480w/800w `srcset` + 尺寸属性 + 首屏图片 `fetchpriority=high`、字体按需打包。
