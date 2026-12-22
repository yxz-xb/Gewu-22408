# 架构说明

## 总览

```text
浏览器 (Vue 3 SPA)
        │  HTTPS / JSON (Bearer JWT)
        ▼
Python FastAPI 主应用 `22408` (端口 8000)
  ├─ /auth  /dashboard  /notes  /wrongs  /papers  /practice
  ├─ /videos /schools  /rubrics  /ai   /vocab
  ├─ MySQL：users、wrong_questions、schema_migrations
  ├─ Redis：会话/验证、学习进度、笔记、生词、做题历史、缓存
  └─ Java Spring Boot 内容目录 `22408-java` (内部 8080)
         └─ 只读 JSON：schools / routes / videos / papers
```

## 组件职责

| 组件 | 技术栈 | 职责 |
| --- | --- | --- |
| `frontend/` | Vue 3 + Vite + Pinia + Vue Router + marked/DOMPurify/KaTeX | 全部页面与交互、路由懒加载、Markdown 渲染 |
| `backend-python/` | Python 3.11 + FastAPI + httpx + pymysql + redis-py | 鉴权、业务聚合、AI 助教、MySQL/Redis 读写、静态资源托管 |
| `backend-java/` | Java 21 + Spring Boot 3.3 + Jackson | 内容目录服务（院校/路线/视频/真题），由 `INTERNAL_API_KEY` 保护 |
| `22408-mysql` | MySQL 8.0 | 用户账号、错题本、迁移记录 |
| `22408-redis` | Redis 7（AOF 持久化） | 登录态与验证码/限流会话、学习进度、笔记、生词、做题记录、词库缓存 |

## 关键流程

- **鉴权**：`POST /api/auth/register|login|demo` 签发 JWT（HS256，`JWT_SECRET`），前端保存并在 `Authorization: Bearer` 中回传；`/api/auth/me` 刷新用户信息（Redis 会话 + MySQL 用户表）。
- **判题**：`practice.grade_question()` 对单选/多选/填空/论述题判分；成绩汇总后由 `services.apply_result_effects()` 同步更新做题记录、错题本（MySQL + Redis）、学习进度。
- **视频课程**：`/api/videos` 汇总 11 门 B 站课程完整章节；章节首讲与精选精讲均通过 `/api/videos/{id}` 拉取；图文场景由 `scenes` 提供。
- **生词本**：阅读中点击单词只查释义（`/api/ai/word` `record:false`），点击「收藏到生词本」才 `record:true` 写入 Redis，并用 SM-2 风格（1—2—4—7 天）复习状态管理。
- **AI 问答**：本地教研知识/算术/规划/诊断直接即时响应；未命中时并发竞争免费模型通道（Kilo、OVHcloud 千问、官方 Ark/DashScope Key），校验后返回；异常回答被过滤；`ALLOW_DEMO_LOGIN` 控制演示账号入口。

## 前端结构

- `frontend/src/views/`：DashboardView、SchoolsView、RoutesView、RouteDetailView、VideosView、VideoDetailView、PapersView、PracticeView、AttemptView、NotesView、WrongsView、WrongRedoView、AiTutorView、ProfileView、LoginView。
- `frontend/src/components/`：LecturePlayer、QuestionCard、ReadingPassage、ExplanationPanel、WrongBook、MarkdownView、BrandMark 等。
- `frontend/src/utils/subjects.js` 与 `format.js`：学科元数据与格式化工具。
