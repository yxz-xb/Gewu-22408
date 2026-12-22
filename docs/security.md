# 安全基线与检查清单

## 已落地
- `.env` 保存强随机密钥，`.gitignore`/`.dockerignore` 排除 `.env`。
- Redis 启用 `requirepass`；MySQL、Redis、Java 仅监听 `127.0.0.1`。
- CORS 由 `CORS_ORIGINS` 白名单控制；Java 内容服务仅内部调用并校验 `INTERNAL_API_KEY`。
- 注册/登录/演示登录/查词/AI 问答均有限流（429）。
- 密码使用 PBKDF2 加盐哈希；JWT HS256；前端 Markdown 使用 DOMPurify 清理。
- 安全响应头：`X-Content-Type-Options`、`X-Frame-Options`、`Referrer-Policy`、`Permissions-Policy`。
- API 输入校验（Pydantic 模型）、参数化 SQL（pymysql 占位符）、统一错误处理。

## 上线前检查
- [ ] `.env` 替换全部默认/示例密码，`JWT_SECRET`/`INTERNAL_API_KEY` 为 32+ 随机字符；
- [ ] 生产设置 `ALLOW_DEMO_LOGIN=false`、`SEED_DEMO=false`，并清理演示账号（或仅保留内部测试环境）；
- [ ] 配置 Nginx HTTPS，开启 HSTS；限制 8000 仅本机访问；
- [ ] 配置官方 AI Key（`DASHSCOPE_API_KEY` 或 `ARK_API_KEY`），关闭不必要的第三方免费通道；
- [ ] 确认院校照片/题库版权或取得授权；
- [ ] 配置每日备份与异地保存，并演练一次恢复；
- [ ] 接入日志采集、错误告警、磁盘与容器监控；
- [ ] 检查依赖漏洞（`pip-audit`、`npm audit`、`mvn dependency-check`）。

## 已知风险
- 公开免费 AI 网关不受控，可能返回异常内容；已加黑名单过滤与本地兜底，但正式环境应优先使用官方 Key。
- 用户令牌保存在浏览器 `localStorage`；如需更高安全等级可改为 HttpOnly Cookie + CSRF 防护。
- MySQL 故障降级为 Redis-only 时不会自动回写 MySQL，恢复后需检查/补偿。
