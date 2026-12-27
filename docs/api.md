# API 文档

所有对公接口统一由 Java 核心服务提供，基础路径 `/api`，响应为 JSON（SSE 除外）。除标注「公开」的接口外均需请求头 `Authorization: Bearer <token>`；管理员接口需要 `role=admin`。错误响应统一为 `{"detail": "错误信息"}`。

## 1. 认证与个人

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/auth/register` | 公开 | `{school, studentId, password, name?}`；学号 4–20 位字母数字 `_-`；密码 ≥ 6 位；恒为普通用户 |
| POST | `/api/auth/login` | 公开 | `{studentId, password}`；返回 `{token, user}`；含演示账号分支 |
| POST | `/api/auth/demo` | 公开 | 演示账号登录（受 `ALLOW_DEMO_LOGIN` / `SEED_DEMO` 控制） |
| POST | `/api/auth/wechat` | 公开 | `{code, nickname?, avatarUrl?, devId?}`；jscode2session 登录 / 自动建档 |
| GET | `/api/auth/me` | 登录 | 当前用户（含 `initial`、`wechatBound`）与 `stats` |
| PUT | `/api/profile` | 登录 | 更新 `name/school/bio/avatarColor/targetMajor/targetSchoolId/examYear/examDate/dailyGoalMinutes/weeklyGoalQuestions/preferences` |
| POST | `/api/profile/password` | 登录 | `{oldPassword, newPassword}`；改密后令牌版本 +1，返回新 `token` |
| GET | `/api/profile/export` | 登录 | 导出用户、做题、笔记、生词、路线 / 视频进度、活动、错题 |
| GET | `/api/health` | 公开 | 生产：`status/redis/redisMode/mysql{enabled,connected}/java/llm`；开发额外含 `mysql/sync/rag/freeLlm/aiProvider` |

## 2. 内容目录

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/taxonomy` | 学科、408 子科目与目录统计 |
| GET | `/api/schools` | 查询参数 `keyword/region/level/tier/exam/featured/sort`；返回 `items/total/facets/stats/targetIds/targetSchoolId`，每条含 `isTarget/isPrimaryTarget` |
| GET | `/api/schools/{id}` | 院校详情（含历史趋势 `trend`、收藏标记） |
| POST | `/api/schools/{id}/target` | `{action: "toggle"|"add"|"remove"}`；返回目标院校列表与主目标 |
| GET | `/api/routes` / `/api/routes/{trackId}` | 学习路线及个人 `progress`（`doneNodeIds/doneCount/totalNodes/percent`） |
| POST | `/api/progress/routes/toggle` | `{nodeId, done}`；返回该路线最新进度 |
| GET | `/api/videos` | 查询参数 `subject/difficulty/keyword`；返回 `items/total/stats/courses/meta/completedIds`，每条含 `progress` |
| GET | `/api/videos/{id}` | 视频详情（含图文脚本 `scenes`、课程元数据、课后题（不含答案）与 `progress`）；支持 `course-{courseId}-p{page}` 原课讲次 |
| POST | `/api/videos/{id}/quiz` | `{answers: {qid: 答案}, minutes?}`；返回判分结果、逐题分析、进度与错题收录 |
| GET | `/api/papers` | 查询参数 `subject/year/keyword`；返回 `items/total/facets/stats`，每条含 `attemptsCount/lastAttempt/bestScore/bestScoreRate` |
| GET | `/api/papers/{paperId}` | 试卷详情（不含答案与解析）与个人作答统计 |
| GET | `/api/search?q=` | 全局搜索：院校 / 路线 / 视频 / 试卷 / 笔记 |
| GET | `/api/glossary?word=` | 英语词表查询 |

## 3. 做题与错题本

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/practice/start` | `{paperId, mode: "paper"|"single", questionId?}`；复用 5 分钟内有效进行中记录（`resumed: true`） |
| POST | `/api/practice/{attemptId}/submit` | `{answers, elapsedSec?}`；服务端判分并返回 `attempt/result/passages/resumed` |
| GET | `/api/practice/attempts` | 查询参数 `subject/limit`；返回做题摘要列表（单题包含 `isCorrect`） |
| GET | `/api/practice/attempts/{attemptId}` | 作答详情、结果、文章与试卷元信息 |
| GET | `/api/wrongs` | 查询参数 `subject/q/type/difficulty/mastered/sort`；返回 `items/total/stats/typeNames/sortedBy/source` |
| GET | `/api/wrongs/{questionId}` | 错题详情 `{item}` |
| POST | `/api/wrongs/{questionId}/redo` | `{answer, elapsedSec?}`；即时判分并更新掌握度 |
| PATCH | `/api/wrongs/{questionId}` | `{mastered?, note?}` |
| DELETE | `/api/wrongs/{questionId}` | 删除错题 |

## 4. 笔记、生词本与仪表盘

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/notes` | 查询参数 `subject/q/sourceType`；返回 `items/total/allTotal/bySubject` |
| POST | `/api/notes` | `{title, subject, content, tags?, source?}` |
| GET/PUT/DELETE | `/api/notes/{id}` | 笔记详情 / 更新 / 删除 |
| GET | `/api/vocab` | 查询参数 `status/q`；返回 `items/stats` |
| POST | `/api/vocab` | `{word, meaning?, phonetic?, pos?, example?, source?}`；缺释义时查词表 / Python 兜底 |
| POST | `/api/vocab/review` | `{word, known}`；三档掌握度推进 |
| PATCH | `/api/vocab/{word}` | 修改 `status/meaning/phonetic/example` |
| DELETE | `/api/vocab/{word}` | 删除生词 |
| GET | `/api/dashboard` | 用户信息、`daysToExam`、`stats`、`today`、`plan`、`weekly`、`subjects`、`recentAttempts`、`recommendedVideos`、`weakPoints/weakDirections`、`aiTip` |
| POST | `/api/dashboard/plan/toggle` | `{taskId}` |

## 5. AI 接口（Java 网关 → Python 内部 AI 服务）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/ai/status` | AI 模式、Provider 摘要、内容标识、Prompt 版本、RAG 索引统计 |
| GET | `/api/ai/sessions` | 当前用户会话列表（含 `messageCount`） |
| GET | `/api/ai/sessions/{sid}` | 会话与消息列表 |
| DELETE | `/api/ai/sessions/{sid}` | 删除会话与消息 |
| POST | `/api/ai/chat` | `{message, sessionId?, provider?}`；返回 `sessionId/reply/suggestions/mode/provider/sources/messages/notice/promptVersion` |
| POST | `/api/ai/chat/stream` | 同上，返回 `text/event-stream`；事件 `meta` / `delta` / `reset` / `done` |
| POST | `/api/ai/micro-lesson` | `{paperId, questionId}`；返回微课脚本（Java 本地生成） |
| POST | `/api/ai/word` | `{word, paperId?, passageId?, record?}`；返回释义、常用释义、来源、生词本状态 |

AI 问答限流 30 次/分钟，AI 查词 120 次/分钟；输入超长或命中护栏返回 400。

## 6. 管理后台（`role=admin`）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/admin/overview` | `users/data/content/rag/ai/mysql/metrics/webVitals/recentAudit` |
| GET | `/api/admin/users` | 查询参数 `q/role/limit`；含笔记 / 生词统计 |
| PATCH | `/api/admin/users/{uid}` | `{role: "admin"|"user"}`；不可取消自己；写入审计 |
| GET | `/api/admin/papers/{paperId}` | 管理员试卷完整详情（含答案、题目覆盖标记） |
| GET | `/api/admin/overrides` | 内容覆盖列表（可按 `kind` 过滤） |
| GET | `/api/admin/audit-logs` | 审计日志（最新在前） |
| PATCH | `/api/admin/schools/{id}` | `{patch, deleted?}`；字段白名单与类型校验；返回合并后的院校与覆盖记录 |
| DELETE | `/api/admin/schools/{id}/override` | 重置院校覆盖 |
| PATCH | `/api/admin/papers/{paperId}/questions/{qid}` | 题目补丁（支持软删除） |
| DELETE | `/api/admin/papers/{paperId}/questions/{qid}/override` | 重置题目覆盖 |
| PATCH | `/api/admin/videos/{id}` / DELETE `/api/admin/videos/{id}/override` | 视频补丁 / 重置 |
| GET | `/api/admin/catalog/sync/status` | 四类内容库（schools / routes / videos / papers）当前版本、来源、最近检查时间与结果 |
| POST | `/api/admin/catalog/sync?kind=` | 立即检查全部或指定内容库，版本更新时自动切换并写审计 |
| GET | `/api/admin/videos/sync/status` | 视频库当前版本、来源、最近检查时间与结果 |
| POST | `/api/admin/videos/sync` | 立即检查远端视频清单，版本更新时自动切换并写审计 |
| POST | `/api/admin/rag/rebuild` | 重建 RAG 索引并写审计 |
| POST | `/api/admin/rag/eval` | 运行 RAG 评测集（Hit@k / MRR）并写审计 |
| GET | `/api/admin/rag/query?q=&k=` | RAG 检索调试 |
| POST | `/api/admin/sync/flush` | 手动重放 outbox |
| GET | `/api/admin/web-vitals` | Web Vitals 汇总 |
| GET | `/api/admin/ai/observability?recent=` | LLM 调用观测 |
| GET | `/api/metrics` | 进程内指标 + Web Vitals + 同步 + RAG + AI 观测 |
| GET | `/api/metrics/prometheus` | Prometheus 文本（需 `X-Internal-Key`） |

### 内容补丁白名单

- **school**：`name/province/city/level/tier/program/college/score2026/scoreLines/singleLine2026/enrollCount/ratio/tags/description/features/website/isFeatured/exam/code`
- **question**：`stem/options/answer/explanation/difficulty/knowledgePoints/module/section/score/videoId/type/acceptedAnswers/scorePoints`
- **video**：`title/instructor/instructorTag/difficulty/durationMin/durationLabel/summary/description/tags/highlights/rating/learners`

## 7. 内部接口

### Python AI 服务（仅容器内网 8001，需 `X-Internal-Key`）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/healthz` | 容器健康检查（无鉴权，无敏感信息） |
| GET | `/internal/ai/status` | AI 状态与 RAG 统计 |
| POST | `/internal/ai/chat`、`/internal/ai/chat/stream` | 内部聊天入口（`{userId, message, sessionId?, provider?}`） |
| GET/DELETE | `/internal/ai/sessions`、`/internal/ai/sessions/{sid}?userId=` | 会话读写（Redis） |
| GET | `/internal/ai/word-lookup?word=` | 在线词典 + 本地兜底释义 |
| POST | `/internal/ai/rag/rebuild`、`/internal/ai/rag/invalidate` | 重建 / 清理 RAG 索引 |
| GET | `/internal/ai/rag/query?q=&k=` | RAG 检索调试 |
| POST | `/internal/ai/rag/eval` | 运行评测集 |
| GET | `/internal/ai/observability`、`/internal/ai/overview` | LLM 观测 / 概览 |

### Java 内部接口（供 Python 调用，需 `X-Internal-Key`）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/internal/ai/context/{uid}` | 学习上下文（仪表盘、薄弱点、错题、统计、水平） |
| GET | `/api/internal/ai/corpus/{uid}` | 用户笔记（最多 80）与错题（最多 120） |
| GET | `/api/internal/ai/papers`、`/api/internal/ai/papers/{id}` | 试卷列表 / 完整试卷（含覆盖层） |
| GET | `/api/internal/ai/videos` | 视频摘要列表（含覆盖层） |
| GET | `/api/internal/ai/schools`、`/api/internal/ai/search` | 院校筛选 / 全局搜索 |
