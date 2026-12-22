# API 说明

- 主服务 Base URL：`/api`（默认 `http://127.0.0.1:8000/api`）
- 鉴权：除 `/api/auth/register`、`/api/auth/login`、`/api/auth/demo`、`/api/auth/wechat`、`/api/health`、`/api/metrics/web-vitals`、`/api/taxonomy`（401 探测）、静态站点外，均需 `Authorization: Bearer <JWT>`。
- 响应格式：JSON；出错时 `{ "detail": "..." }`；429 表示触发频率限制。
- Java 内容服务仅供 Python 内部调用，需 `X-Internal-Key`/`INTERNAL_API_KEY`，不直接对公网开放。

## 认证与用户
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/auth/register` | 注册：`school`、`studentId`、`password`、可选 `name` |
| POST | `/auth/login` | 学号 + 密码登录（管理员使用同一接口，账号由 `.env` 引导或 CLI 创建） |
| POST | `/auth/demo` | 演示账号登录（可用 `ALLOW_DEMO_LOGIN=false` 关闭；演示账号固定为普通用户） |
| POST | `/auth/wechat` | 微信小程序登录：`code`、可选 `nickname`/`avatarUrl`/`devId`；开发环境且未配置 `WX_APPID/WX_SECRET` 或 `WX_DEV_MODE=true` 时使用 `dev_` 前缀降级 openid（生产环境禁用） |
| GET | `/auth/me` | 当前用户信息（含统计） |
| PUT | `/profile` | 更新姓名/学校/目标院校/备考日期等 |
| POST | `/profile/password` | 修改密码（`oldPassword`/`newPassword`），旧 token 立即失效并返回新 token |

## 学习内容（经 Python 代理 Java）
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/taxonomy` | 学科、子科目与全局统计 |
| GET | `/schools` | 院校列表：`keyword/region/level/tier/sort` |
| GET | `/schools/{id}` | 院校详情（含 2024—2026 参考线、特色、简介） |
| POST | `/schools/{id}/target` | 加入/移出目标院校 |
| GET | `/routes`、`/routes/{id}` | 学习路线与阶段大纲 |
| GET | `/videos` | 视频精讲、课程章节（`chapters`）与精选课时 |
| GET | `/videos/{id}` | 视频详情（`v-ds-01` 或 `course-<courseId>-p<page>`），返回 scenes/quiz |
| POST | `/videos/{id}/quiz` | 提交课后练习，判分并将错题写入错题本 |
| GET | `/papers` | 真题列表（筛选：科目/年份/关键词） |
| GET | `/papers/{id}` | 试卷详情（题目、阅读文章） |
| GET | `/search` | 全局搜索（院校/课程/试卷/考点） |
| GET | `/glossary` | 术语词典查询 |

## 练习与错题
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/practice/start` | 开始套卷/逐题练习（`mode: paper|single`） |
| POST | `/practice/{attemptId}/submit` | 提交答案，返回判分、解析与 AI 分析 |
| GET | `/practice/attempts` | 历史记录（支持 `subject/limit`） |
| GET | `/practice/attempts/{attemptId}` | 单次报告详情 |
| GET | `/wrongs` | 错题本列表（科目/题型/难度/掌握状态/排序） |
| GET | `/wrongs/{questionId}` | 单条错题详情 |
| PATCH | `/wrongs/{questionId}` | 更新掌握状态 / 备注 |
| DELETE | `/wrongs/{questionId}` | 从错题本移除 |
| POST | `/wrongs/{questionId}/redo` | 错题独立重做（计时、判分并更新统计） |

## 笔记、生词与 AI
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET/POST | `/notes`、`/notes/{id}` PUT/DELETE | 个人笔记（Markdown） |
| GET/POST | `/vocab`、`/vocab/{word}` PATCH/DELETE、`/vocab/review` | 生词本与卡片复习 |
| POST | `/ai/word` | 查词：返回常用释义、文中释义、是否在生词本；`record:true` 时收藏 |
| GET | `/ai/status` | AI 状态与可用模型列表 |
| POST | `/ai/chat` | AI 问答（`provider: auto|doubao|qwen|kilo`） |
| GET/POST | `/ai/sessions` 等 | AI 会话与历史消息 |
| GET | `/dashboard` | 学习总览数据 |
| GET | `/export` | 导出个人学习数据 |

> 完整接口以 `backend-python/app/main.py` 中的 FastAPI 路由为准（约 49 个）；开发环境可访问 `/docs`（Swagger UI）。

## AI 问答（RAG + SSE）
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/ai/chat` | 同步问答；返回 `reply`、`sources`（RAG 来源）、`mode`、`provider`、`suggestions`、`messages`，以及合规字段 `aiGenerated`、`notice`、`promptVersion`（输出被审核拦截时含 `aiGuardBlocked`） |
| POST | `/ai/chat/stream` | SSE 流式问答；事件 `meta`（模式/来源/建议，含 `aiGenerated`/`notice`）→ `delta`（`{text}` 增量）→ 可选 `reset`（`{reason}`，上游流中断或内容命中审核时通知客户端清空）→ `done`（完整结果、会话信息、`notice`/`promptVersion`）。上游流失败后只降级本地教研引擎一次，不会二次调用大模型 |
| GET | `/ai/status` | AI 状态与可用模型，含 `notice`、`promptVersion`、`contentModeration` 开关 |
| GET | `/ai/sessions`、`/ai/sessions/{id}` | 会话历史（助手消息保留 `sources` 与 `rag` 标记） |

> `sources` 每项包含 `type`（`question|video|knowledge|note|wrong`）、`title`、`snippet`、`url`（可直接跳转到题目练习 / 视频详情 / 笔记 / 错题重做）、`score`。检索范围：2754 道真题、20 节精讲、27 条知识点，以及当前用户的笔记与错题本。
>
> 检索采用“可插拔 Embedding + 向量/词法混合检索 + 启发式重排”：未配置 `EMBEDDING_BASE_URL`/`EMBEDDING_API_KEY` 时使用本地特征哈希（512 维）；配置后调用 OpenAI 兼容 `/embeddings`，失败自动降级哈希并计入 `embedding_fallback_total`。输入命中提示词注入或违规短语返回 400。

## 管理后台（需 `role=admin`，普通用户返回 403）
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/admin/overview` | 运营概览：用户/角色、MySQL 表计数、补偿队列、RAG 索引、路由延迟、Web Vitals、最近审计 |
| GET | `/admin/users?q=&role=&limit=` | 用户列表（含笔记/生词计数） |
| PATCH | `/admin/users/{uid}` | 修改角色 `{ "role": "admin|user" }`（不能取消自己的管理员权限） |
| GET | `/admin/papers/{paper_id}` | 管理员视角试卷完整详情（含答案/解析与覆盖标记） |
| PATCH | `/admin/schools/{school_id}` | 覆盖院校字段/分数线 `{ "patch": {...}, "deleted": false }` |
| DELETE | `/admin/schools/{school_id}/override` | 恢复院校原始数据 |
| PATCH | `/admin/papers/{paper_id}/questions/{question_id}` | 覆盖题目题干/答案/解析/难度等（影响判分与 RAG） |
| DELETE | `/admin/papers/{paper_id}/questions/{question_id}/override` | 恢复题目原始内容 |
| PATCH | `/admin/videos/{video_id}` | 覆盖视频标题/讲师/简介/标签等 |
| DELETE | `/admin/videos/{video_id}/override` | 恢复视频原始内容 |
| GET | `/admin/overrides?kind=` | 当前内容覆盖列表 |
| GET | `/admin/audit-logs?limit=` | 管理操作审计日志 |
| POST | `/admin/rag/rebuild` | 重建 RAG 索引并返回耗时/文档数 |
| GET | `/admin/rag/query?q=&k=` | 检索调试：返回命中来源与分数 |
| POST | `/admin/sync/flush` | 手动触发补偿队列重放 |
| GET | `/admin/web-vitals` | 首屏 Web Vitals 分位汇总 |
| GET | `/admin/ai/observability?recent=20` | LLM 调用观测：调用次数/成功率、降级与失败、平均延迟、Token 用量（含估算标记）、按供应商/模式聚合、最近调用记录、Prompt 版本与 Embedding 配置 |
| POST | `/admin/rag/eval` | 运行 RAG 评测集，返回 Hit@5、MRR、平均延迟与逐条明细，并写入审计日志 `rag.eval` |

> 管理端运营概览 `/admin/overview` 的 `rag.embedding` 字段返回当前 Embedding 提供方（`hash`/`api`）、模型、维度、混合权重与重排开关；`ai` 字段返回最近 8 条 LLM 观测摘要。

## 可观测性与性能上报
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/metrics/web-vitals` | 前端上报 `{name: LCP|FCP|CLS|INP|TTFB, value, path}`（无需登录，按 IP 限流） |
| GET | `/metrics` | 进程内指标快照（管理员）：计数、路由 P50/P95/P99、错误率、Web Vitals、同步与 RAG 状态 |
| GET | `/metrics/prometheus` | Prometheus 文本格式（需请求头 `X-Internal-Key`） |
| GET | `/health` | 开发环境含 `mysql`（含连接池统计）、`sync`（补偿队列）、`rag`（索引与 Embedding 信息）等诊断信息；生产环境仅返回 `status`/`redis`/`redisMode`/`mysql{enabled,connected}`/`java`/`llm` 布尔状态，详细运维数据由管理员 `/admin/overview` 查看 |
