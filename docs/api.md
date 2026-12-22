# API 说明

- 主服务 Base URL：`/api`（默认 `http://127.0.0.1:8000/api`）
- 鉴权：除 `/api/auth/register`、`/api/auth/login`、`/api/auth/demo`、`/api/health`、`/api/taxonomy`（401 探测）、静态站点外，均需 `Authorization: Bearer <JWT>`。
- 响应格式：JSON；出错时 `{ "detail": "..." }`；429 表示触发频率限制。
- Java 内容服务仅供 Python 内部调用，需 `X-Internal-Key`/`INTERNAL_API_KEY`，不直接对公网开放。

## 认证与用户
| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/auth/register` | 注册：`school`、`studentId`、`password`、可选 `name` |
| POST | `/auth/login` | 学号 + 密码登录 |
| POST | `/auth/demo` | 演示账号登录（可用 `ALLOW_DEMO_LOGIN=false` 关闭） |
| GET | `/auth/me` | 当前用户信息（含统计） |
| PATCH | `/profile` | 更新姓名/学校/目标院校/备考日期等 |
| POST | `/profile/password` | 修改密码 |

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
