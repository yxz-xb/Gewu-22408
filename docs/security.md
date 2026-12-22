# 安全基线与检查清单

## 已落地

- **认证**：PBKDF2-HMAC-SHA256（120,000 次迭代，随机 16 字节盐）密码哈希；HS256 JWT（claim `sub/tv/exp`，默认 168 小时）；修改密码后 `tokenVersion +1` 使旧令牌立即失效；未知账号登录执行等量哈希校验避免时间侧信道。
- **权限模型**：公开注册恒为普通用户；演示账号恒为普通用户（启动时自动降级存量管理员角色）；管理员仅通过 `.env` 的 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 启动引导创建；RBAC 校验所有 `/api/admin/*`（非管理员 403）；管理员不可取消自己的管理员权限。
- **限流**：Redis 固定窗口（注册 10/分钟、登录 20/分钟、演示 30/分钟、改密 10/分钟、微信登录 20/分钟、AI 问答 30/分钟、AI 查词 120/分钟、Web Vitals 120/分钟），Redis 异常退回进程内限流；返回 429 与 `Retry-After`。
- **客户端 IP**：仅当 `TRUST_PROXY=true` 且直连对端属于 `TRUSTED_PROXIES` 时才解析 `X-Forwarded-For` / `X-Real-IP`，防止伪造请求头绕过限流。
- **输入与体积**：请求体上限 `MAX_BODY_BYTES`（默认 256KB，含 chunked 传输，超出返回 413）；所有业务字段做长度 / 枚举 / 正则校验；内容管理补丁字段白名单 + 类型 / 范围 / 长度校验（`ContentPatchValidator`）。
- **响应安全**：`X-Content-Type-Options: nosniff`、`X-Frame-Options: SAMEORIGIN`、`Referrer-Policy`、`Permissions-Policy`、CSP（限制脚本与 frame 来源）、生产启用 HSTS；`X-Request-ID` 透传与日志关联；`/api/health` 生产仅返回布尔值；生产关闭 Python 接口文档。
- **内部服务隔离**：Python AI 服务只监听容器内网 8001；`/internal/ai/*` 全部校验 `X-Internal-Key`（常量时间比较）；Java 内部接口 `/api/internal/ai/*` 与 `/api/metrics/prometheus` 同样校验；`INTERNAL_API_KEY` 生产要求 ≥ 16 位随机值。
- **AI 安全合规**：输入清洗（零宽字符 / 控制字符）、提示词注入检测与内容审核（可配置 `AI_CONTENT_MODERATION`）；输出违规词检测与安全替答；流式输出命中违规词时发送 `reset` 事件让前端清空；回复携带 AI 生成标识与 Prompt 版本；自定义模型 / 免费模型失败自动降级本地教研引擎。
- **内容变更审计**：管理员补丁、软删除、重置、角色调整、RAG 重建 / 评测、同步刷新均写入 `admin:audit` 与 MySQL `gw_docs`（kind=audit），记录操作者、目标与明细。
- **数据保护**：用户公开信息剥离 `passwordHash/salt/tokenVersion/wechatOpenid`；导出接口仅返回当前登录用户数据；学习数据按 `userId` 隔离，做题记录 / 错题 / 笔记均校验归属。
- **生产配置强校验**：`APP_ENV=production` 启动时检查 `JWT_SECRET`（≥32 位非默认）、`INTERNAL_API_KEY`（≥16 位非默认）、`ADMIN_PASSWORD`（如配置则 ≥8 位）、`WX_DEV_MODE=false`、微信 AppID/Secret 成对配置、`ALLOW_DEMO_LOGIN=false` 且 `SEED_DEMO=false`，否则拒绝启动。

## 管理员与权限模型

1. `.env` 引导：`ADMIN_USERNAME` / `ADMIN_PASSWORD` / `ADMIN_NAME` 在 Java 启动时仅当账号不存在才创建；不会覆盖已有账号密码或角色。
2. 登录页「管理员登录」使用同一 `/api/auth/login` 接口，前端校验 `role=admin` 后进入 `/admin`。
3. 管理后台可调整其他用户角色，不能取消自己的管理员权限，操作写入审计日志。
4. 演示账号（`202422408` / `22408`）恒为普通用户，无法访问管理接口。

## 限流与客户端 IP

- 窗口 key：`rl:{scope}:{ip}:{windowId}`，TTL 为窗口 +1 秒。
- 默认信任代理：`127.0.0.1,::1`；仅当请求直连来源（`remoteAddr`）在可信列表内且 `TRUST_PROXY=true` 时才读取转发头。
- Redis 不可用时使用进程内滑动窗口兜底，仍可限制暴力尝试。

## 输入与内容管理校验

- 内容补丁先做字段名白名单（`school / question / video` 各自字段集合），再逐字段校验类型、长度、枚举与数值范围；例如 `difficulty` 仅允许 基础 / 中等 / 较难 / 困难，`explanation` 总大小 ≤16000 字符，`options` 不超过 12 项。
- 所有错误返回统一 `{"detail": "..."}`，不泄露堆栈与内部结构；生产环境健康检查不暴露 MySQL 主机 / 库名与队列细节。
- 静态资源托管做路径穿越防护（规范化并校验必须位于静态目录内）。

## 数据一致性与故障降级

- 写穿 MySQL 失败时进入 `sync:outbox`，后台每 10 秒重放，超 `OUTBOX_MAX_RETRIES` 进入 `sync:dead`；出队时进行乱序保护（Redis 已为更新版本时跳过旧快照）。
- MySQL 未配置或故障时自动降级为 Redis-only，服务不中断。
- Redis 缓存缺失时从 MySQL 回源并回填（带 hydrated 标记，TTL 30 分钟）。

## AI 安全合规

- 输入审核拦截提示词注入、越狱与违法违规内容；未开启审核时至少做输入清洗。
- 输出拦截违规词并替换为安全提示；流式场景通过 SSE `reset` 事件要求前端清空已输出片段。
- 所有 AI 回复附带 `aiGenerated: true` 与统一 AI 生成内容提示（`AI_GENERATED_NOTICE`）；会话消息持久化时记录 `aiGenerated`。
- LLM 调用观测记录延迟、Token、降级、错误与 Prompt 版本，管理后台可查；不记录完整密钥，不向客户端暴露系统 Prompt。

## 上线前检查

- [ ] `.env` 所有密码与密钥为随机强值，未提交到 Git
- [ ] `APP_ENV=production`、`ALLOW_DEMO_LOGIN=false`、`SEED_DEMO=false`、`WX_DEV_MODE=false`
- [ ] `ADMIN_USERNAME` / `ADMIN_PASSWORD` 已设置为强密码管理员
- [ ] 仅 Java 入口（8000）对外暴露；Python AI（8001）与 MySQL / Redis 仅内网或 127.0.0.1
- [ ] 反向代理后部署时按需设置 `TRUST_PROXY=true` 与精确的 `TRUSTED_PROXIES`、`CORS_ORIGINS`
- [ ] 已运行 `mvn test`、Python `unittest`、前端校验与 Playwright E2E
- [ ] 已配置 MySQL / Redis 备份与日志轮转（compose 已限制日志 10MB × 3）
- [ ] 按合规要求开启 `AI_CONTENT_MODERATION=true`

## 已知风险

- 免费 LLM 公共网关可能限流或返回不稳定内容，生产建议配置自有 `LLM_API_KEY` 或关闭 `FREE_LLM_ENABLED` 并使用本地教研引擎。
- 本地哈希 Embedding 仅用于离线兜底，语义召回弱于远程 Embedding；生产建议配置 `EMBEDDING_BASE_URL` / `EMBEDDING_API_KEY`。
- 单实例进程内指标与限流兜底不跨副本聚合；多副本部署请使用 Redis 限流（默认已启用）并接入 Prometheus 抓取。
- JWT 存储在浏览器 `localStorage`，存在 XSS 场景下被读取的风险；已在响应头启用 CSP 并禁止内联脚本。
