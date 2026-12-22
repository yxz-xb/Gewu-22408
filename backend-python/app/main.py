# -*- coding: utf-8 -*-
"""格物 22408 · FastAPI 学习与 AI 服务入口。

- 对外统一提供 /api/* 接口，并托管前端构建产物
- 个人学习数据全部经本服务写入 Redis
- 内容目录（院校 / 路线 / 视频 / 真题）由 Java 服务提供，本服务负责代理与聚合
"""
import asyncio
import hmac
import json
import logging
import mimetypes
import re
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import date, timedelta
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import ai_engine
from . import ai_guard
from . import ai_observability
from . import content_admin
from . import metrics
from . import persistence
from . import rag
from . import rag_eval
from . import practice as pg
from .auth import (
    create_token, find_user_by_student_id, get_current_user, is_admin, load_user,
    new_user_document, public_user, require_admin, save_user, verify_password_async,
)
from . import db
from .catalog import catalog
from .config import settings
from .knowledge import SUB_SHORT, SUBJECT_NAMES
from .seed import ensure_demo
from .services import (
    VOCAB_STATUSES,
    add_or_update_vocab,
    apply_result_effects,
    attempt_summary,
    build_ai_context,
    ensure_plan,
    flatten_track_nodes,
    get_attempt,
    get_dashboard,
    get_note,
    get_wrong,
    grade_attempt,
    k_activity,
    k_ai_messages,
    k_ai_sessions,
    k_attempt,
    k_attempts,
    k_notes,
    k_plan,
    k_route_progress,
    k_video_progress,
    k_vocab,
    k_wrongs,
    list_attempts,
    list_notes,
    list_vocab,
    list_wrongs,
    paper_q,
    patch_wrong,
    record_activity,
    redo_wrong,
    remove_wrong,
    vocab_stats,
)
from .store import store
from .utils import avatar_color, clamp, dt_iso, new_id, now, now_iso, parse_iso, today_str

mimetypes.add_type("image/webp", ".webp")

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "for", "with", "is", "are", "was", "were",
    "be", "been", "have", "has", "do", "not", "that", "this", "it", "they", "we", "you", "he", "she", "as",
    "by", "from", "at", "which", "who", "more", "may", "can", "will", "would", "their", "its", "our", "your",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 生产模式：不安全配置直接拒绝启动（弱密钥 / 默认密钥 / 演示降级）
    if settings.is_production:
        problems = settings.production_problems()
        if problems:
            for p in problems:
                logger.error("生产配置不允许：%s", p)
            raise RuntimeError("APP_ENV=production 但配置不安全：" + "；".join(problems))
    ok = await store.ping()
    db_ok = False
    if settings.mysql_enabled:
        db_ok = await asyncio.to_thread(db.ensure_schema_sync)
    # 启动时：引导管理员账号 + 修复存量 demo 账号权限（永不允许 demo 成为 admin）
    try:
        from .admin_bootstrap import ensure_admin_account
        await ensure_admin_account()
    except Exception as exc:  # noqa: BLE001
        logger.warning("管理员引导跳过：%s", exc)
    try:
        from .seed import demote_demo_on_startup
        await demote_demo_on_startup()
    except Exception as exc:  # noqa: BLE001
        logger.warning("demo 权限降级跳过：%s", exc)
    print(f"[yantu22408] redis={'ok' if ok else 'unreachable'} mode={'memory' if store.is_memory else 'redis'} mysql={'ok' if db_ok else 'off'} java={settings.java_base_url} static={settings.static_dir}")
    sync_task = asyncio.create_task(persistence.sync_loop())
    yield
    sync_task.cancel()
    try:
        await sync_task
    except (asyncio.CancelledError, Exception):
        pass
    await catalog.aclose()
    await store.close()


app = FastAPI(
    title="格物 22408 · 学习与 AI 服务",
    version="1.0.0",
    lifespan=lifespan,
    # 生产环境关闭 Swagger / ReDoc / OpenAPI 文档，避免暴露内部接口结构
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)
logging.basicConfig(level=getattr(logging, settings.log_level, logging.INFO), format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("yantu.api")

_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{4,64}$")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins or ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_guard(request: Request, call_next):
    started = time.time()
    incoming_id = (request.headers.get("X-Request-ID") or "").strip()
    request_id = incoming_id if _REQUEST_ID_RE.match(incoming_id) else new_id("req", 10)
    # 请求体大小上限：防止登录用户写入超大笔记/超长 prompt 打满 Redis 与 LLM 费用
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > settings.max_body_bytes:
                return JSONResponse({"detail": "请求体过大，请缩短内容后重试"}, status_code=413)
        except ValueError:
            return JSONResponse({"detail": "无效的 Content-Length 请求头"}, status_code=400)
    elif request.method in {"POST", "PUT", "PATCH"} and request.url.path.startswith("/api/"):
        # 缺失 Content-Length（如 chunked 传输）时主动读取并限制大小，防止绕过体积上限
        try:
            raw_body = await request.body()
        except Exception:
            raw_body = b""
        if len(raw_body) > settings.max_body_bytes:
            return JSONResponse({"detail": "请求体过大，请缩短内容后重试"}, status_code=413)
    try:
        response = await call_next(request)
    except Exception:
        if request.url.path.startswith("/api/"):
            metrics.observe_request(f"{request.method} {request.url.path}", 500, (time.time() - started) * 1000)
        raise
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https:; font-src 'self' data:; connect-src 'self'; "
        "media-src 'self' https: blob:; frame-src 'self' https://player.bilibili.com https://*.bilibili.com; "
        "object-src 'none'; base-uri 'self'; frame-ancestors 'self'",
    )
    if settings.is_production:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    response.headers.setdefault("X-Request-ID", request_id)
    elapsed = time.time() - started
    if request.url.path.startswith("/api/"):
        route = request.scope.get("route")
        route_path = getattr(route, "path", request.url.path)
        metrics.observe_request(f"{request.method} {route_path}", response.status_code, elapsed * 1000)
        if request.url.path != "/api/health":
            log = logger.warning if elapsed > 1.0 else logger.info
            log("[%s] %s %s -> %s %.0fms", request_id, request.method, request.url.path, response.status_code, elapsed * 1000)
    return response


# ================================================================== rate limit

import threading as _threading

_RL_LOCK = _threading.Lock()
_RL_HITS: dict[str, list[float]] = {}


def _client_ip(request: Request) -> str:
    """取真实客户端 IP。只有直连对端是可信代理且显式开启 TRUST_PROXY 时，才解析 X-Forwarded-For，
    否则攻击者可伪造该头绕过登录/注册/AI 问答的 Redis 限流。"""
    peer = request.client.host if request.client else ""
    if settings.trust_proxy and peer in settings.trusted_proxies:
        forwarded = (request.headers.get("x-forwarded-for") or "").split(",")
        # XFF 最右是可信代理链最后一跳之外的真实客户端；这里取最右侧非私有可信跳的左侧值
        for candidate in reversed(forwarded):
            ip = candidate.strip()
            if ip and ip not in settings.trusted_proxies:
                return ip
        real_ip = (request.headers.get("x-real-ip") or "").strip()
        if real_ip:
            return real_ip
    return peer or "unknown"


async def _rate_limit(request: Request, scope: str, limit: int, window: float = 60.0) -> None:
    """Redis 固定窗口分布式限流；Redis 异常时退回进程内限流。"""
    ip = _client_ip(request)
    now_ts = time.time()
    window_id = int(now_ts // window)
    rl_key = f"rl:{scope}:{ip}:{window_id}"
    try:
        count = int(await store.r.incr(rl_key))
        if count == 1:
            await store.r.expire(rl_key, int(window) + 1)
        if count > limit:
            retry_after = max(1, int(window - (now_ts % window)))
            metrics.inc("rate_limited_total")
            raise HTTPException(status_code=429, detail="操作过于频繁，请稍后再试", headers={"Retry-After": str(retry_after)})
        return
    except HTTPException:
        raise
    except Exception:
        pass
    key = f"{scope}:{ip}"
    with _RL_LOCK:
        hits = [t for t in _RL_HITS.get(key, []) if now_ts - t < window]
        if len(hits) >= limit:
            metrics.inc("rate_limited_total")
            raise HTTPException(status_code=429, detail="操作过于频繁，请稍后再试")
        hits.append(now_ts)
        _RL_HITS[key] = hits
        if len(_RL_HITS) > 5000:
            stale = [k for k, v in _RL_HITS.items() if not v or now_ts - v[-1] > window]
            for k in stale:
                _RL_HITS.pop(k, None)


# ================================================================== models

class RegisterIn(BaseModel):
    school: str = Field(max_length=60)
    studentId: str = Field(max_length=20)
    password: str = Field(max_length=128)
    name: str | None = Field(default=None, max_length=20)


class LoginIn(BaseModel):
    studentId: str = Field(max_length=64)
    password: str = Field(max_length=128)


class ProfileIn(BaseModel):
    name: str | None = None
    school: str | None = None
    bio: str | None = None
    avatarColor: str | None = None
    targetSchoolId: str | None = None
    targetMajor: str | None = None
    examYear: int | None = None
    examDate: str | None = None
    dailyGoalMinutes: int | None = None
    weeklyGoalQuestions: int | None = None
    preferences: dict | None = None


class TargetIn(BaseModel):
    action: str = "toggle"


class StartIn(BaseModel):
    paperId: str
    mode: str = "paper"
    questionId: str | None = None


class SubmitIn(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)
    elapsedSec: int | None = None


class QuizSubmitIn(BaseModel):
    answers: dict[str, Any] = Field(default_factory=dict)
    minutes: int | None = None


class MicroLessonIn(BaseModel):
    paperId: str
    questionId: str


class WordIn(BaseModel):
    word: str = Field(max_length=64)
    context: str | None = Field(default=None, max_length=2000)
    paperId: str | None = Field(default=None, max_length=64)
    passageId: str | None = Field(default=None, max_length=64)
    record: bool = True


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    sessionId: str | None = Field(default=None, max_length=64)
    provider: str | None = Field(default="auto", max_length=32)


class NoteIn(BaseModel):
    title: str = Field(max_length=80)
    subject: str = Field(default="408", max_length=32)
    content: str = Field(default="", max_length=20000)
    tags: list[str] = Field(default_factory=list, max_length=12)
    source: dict | None = None


class NoteUpdateIn(BaseModel):
    title: str | None = Field(default=None, max_length=80)
    subject: str | None = Field(default=None, max_length=32)
    content: str | None = Field(default=None, max_length=20000)
    tags: list[str] | None = Field(default=None, max_length=12)
    source: dict | None = None


class VocabIn(BaseModel):
    word: str = Field(max_length=64)
    meaning: str | None = Field(default=None, max_length=500)
    phonetic: str | None = Field(default=None, max_length=100)
    pos: str | None = Field(default=None, max_length=64)
    example: str | None = Field(default=None, max_length=1000)
    source: dict | None = None


class VocabPatchIn(BaseModel):
    status: str | None = None
    meaning: str | None = None
    phonetic: str | None = None
    example: str | None = None


class ReviewIn(BaseModel):
    word: str
    known: bool


class RouteToggleIn(BaseModel):
    nodeId: str
    done: bool = True


class PlanToggleIn(BaseModel):
    taskId: str


class WrongPatchIn(BaseModel):
    mastered: bool | None = None
    note: str | None = None


class WrongRedoIn(BaseModel):
    answer: Any = None
    elapsedSec: int | None = None


class AdminPatchIn(BaseModel):
    patch: dict[str, Any] = Field(default_factory=dict, max_length=40)
    deleted: bool = False


class AdminRoleIn(BaseModel):
    role: str = Field(max_length=16)


class PasswordChangeIn(BaseModel):
    oldPassword: str = Field(max_length=128)
    newPassword: str = Field(min_length=6, max_length=128)


class WebVitalIn(BaseModel):
    name: str
    value: float
    rating: str | None = None
    path: str | None = None
    id: str | None = None


# ================================================================== health & auth

@app.get("/api/health")
async def health() -> dict:
    """探活接口。

    生产环境只返回状态布尔值（不暴露 MySQL 主机/库名、队列与索引内部细节，管理员可在
    /api/admin/overview 查看）；开发环境保留完整诊断信息便于本地排障。
    """
    redis_ok = await store.ping()
    java_ok = False
    try:
        await catalog.health()
        java_ok = True
    except Exception:
        java_ok = False
    status = db.mysql_status()
    payload = {
        "status": "UP" if redis_ok and java_ok else "DEGRADED",
        "redis": redis_ok,
        "redisMode": "memory" if store.is_memory else "redis",
        "mysql": {"enabled": bool(status.get("enabled")), "connected": bool(status.get("connected"))},
        "java": java_ok,
        "llm": bool(settings.llm_api_key),
    }
    if settings.is_production:
        return payload
    payload.update({
        "mysql": status,
        "sync": await persistence.outbox_stats(),
        "rag": rag.index_stats(),
        "freeLlm": settings.free_llm_enabled,
        "aiProvider": ai_engine.provider_summary(),
    })
    return payload


def _auth_payload(user: dict) -> dict:
    return {"token": create_token(user["id"]), "user": public_user(user)}


STUDENT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,20}$")


def _clean_school(value: str) -> str:
    school = value.strip()
    if not school:
        raise HTTPException(status_code=400, detail="请填写所在学校")
    if len(school) > 30:
        raise HTTPException(status_code=400, detail="学校名称不能超过 30 个字符")
    return school


@app.post("/api/auth/register")
async def register(body: RegisterIn, request: Request) -> dict:
    await _rate_limit(request, "register", 10)
    school = _clean_school(body.school)
    student_id = body.studentId.strip()
    if not STUDENT_ID_RE.match(student_id):
        raise HTTPException(status_code=400, detail="学号需为 4—20 位字母、数字、连字符或下划线")
    if len(body.password) < 6:
        raise HTTPException(status_code=400, detail="密码至少需要 6 位")
    _, existing = await find_user_by_student_id(student_id)
    if existing:
        raise HTTPException(status_code=409, detail="该学号已注册，可直接登录")
    uid = new_id("u", 12)
    nickname = (body.name or "").strip() or student_id
    if len(nickname) > 20:
        raise HTTPException(status_code=400, detail="姓名/昵称不能超过 20 个字符")
    user = new_user_document(uid, nickname, student_id, school, body.password)
    user["avatarColor"] = avatar_color(nickname)
    await save_user(user)
    return _auth_payload(user)


@app.post("/api/auth/login")
async def login(body: LoginIn, request: Request) -> dict:
    await _rate_limit(request, "login", 20)
    student_id = body.studentId.strip()
    _, user = await find_user_by_student_id(student_id)
    # 演示账号分支：必须同时允许演示登录且种子开启，避免攻击者用 demo 学号直接进管理后台
    if (
        not user
        and student_id == settings.demo_student_id
        and body.password == settings.demo_password
        and settings.allow_demo_login
        and settings.seed_demo
    ):
        user = await ensure_demo()
    if not user:
        # 账号不存在也执行一次等量哈希校验，避免通过响应时间探测学号是否已注册
        await verify_password_async(body.password, "", "")
        raise HTTPException(status_code=401, detail="学号或密码不正确")
    if not await verify_password_async(body.password, user.get("salt", ""), user.get("passwordHash", "")):
        raise HTTPException(status_code=401, detail="学号或密码不正确")
    return _auth_payload(user)


@app.post("/api/auth/demo")
async def demo_login(request: Request) -> dict:
    if not settings.allow_demo_login:
        raise HTTPException(status_code=403, detail="演示账号登录已关闭")
    if not settings.seed_demo:
        raise HTTPException(status_code=403, detail="演示账号已被禁用")
    await _rate_limit(request, "demo", 30)
    user = await ensure_demo()
    return _auth_payload(user)


@app.get("/api/auth/me")
async def me(user: dict = Depends(get_current_user)) -> dict:
    stats = await _quick_stats(user["id"])
    out = public_user(user)
    out["stats"] = stats
    return out


@app.post("/api/profile/password")
async def change_password(body: PasswordChangeIn, request: Request, user: dict = Depends(get_current_user)) -> dict:
    """修改密码并吊销旧 token：改密后所有已签发的 JWT 立即失效。"""
    await _rate_limit(request, "password", 10)
    from .auth import set_user_password
    if not await verify_password_async(body.oldPassword, user.get("salt", ""), user.get("passwordHash", "")):
        raise HTTPException(status_code=400, detail="原密码不正确")
    if body.newPassword == body.oldPassword:
        raise HTTPException(status_code=400, detail="新密码不能与原密码相同")
    await set_user_password(user, body.newPassword)
    return {"ok": True, "token": create_token(user["id"], user.get("tokenVersion") or 0)}


class WxLoginIn(BaseModel):
    code: str = Field(max_length=128)
    nickname: str | None = Field(default=None, max_length=40)
    avatarUrl: str | None = Field(default=None, max_length=600)
    devId: str | None = Field(default=None, max_length=64)


@app.post("/api/auth/wechat")
async def wechat_login(body: WxLoginIn, request: Request) -> dict:
    """微信小程序授权登录：jscode2session 换 openid，首次登录自动建档为普通用户。"""
    await _rate_limit(request, "wxlogin", 20)
    code = body.code.strip()
    if not code:
        raise HTTPException(status_code=400, detail="缺少微信授权 code")
    openid = await _wechat_openid(code, body.devId)
    uid = await store.r.get(f"wechat:{openid}")
    user = None
    if uid:
        user = await load_user(uid)
    avatar_url = (body.avatarUrl or "").strip()
    if avatar_url and not re.match(r"^https?://", avatar_url, re.I):
        avatar_url = ""
    nickname = (body.nickname or "").strip()
    if not user:
        # 首次微信登录：自动建档为普通用户（无学号），昵称可后续在小程序端修改
        uid = new_id("u", 12)
        display_name = nickname or "微信同学"
        # 微信用户无密码，用随机一次性密码占位（不可用于密码登录）
        import secrets as _secrets
        user = new_user_document(uid, display_name, f"wx_{openid[:12]}", "微信用户", _secrets.token_urlsafe(32))
        user["wechatOpenid"] = openid
        user["avatarColor"] = avatar_color(display_name)
        if avatar_url:
            user["avatarUrl"] = avatar_url
        await save_user(user)
    else:
        # 再次登录时同步微信头像；默认昵称可被微信昵称覆盖
        changed = False
        if avatar_url and user.get("avatarUrl") != avatar_url:
            user["avatarUrl"] = avatar_url
            changed = True
        if nickname and user.get("name") in ("", None, "微信同学"):
            user["name"] = nickname
            user["avatarColor"] = avatar_color(nickname)
            changed = True
        if changed:
            await save_user(user)
    return _auth_payload(user)


async def _wechat_openid(code: str, dev_id: str | None = None) -> str:
    """jscode2session 换 openid。

    开发环境（非 production）且未配置 WX_APPID/WX_SECRET，或显式开启 WX_DEV_MODE 时，
    使用稳定的 devId（没有则回退 code）生成 dev_openid，便于本地开发者工具联调；
    生产环境一律调用微信接口校验。
    """
    dev_fallback = settings.wx_dev_mode or not (settings.wx_appid and settings.wx_secret)
    if dev_fallback and not settings.is_production:
        return f"dev_{(dev_id or code).strip()}"
    if not (settings.wx_appid and settings.wx_secret):
        raise HTTPException(status_code=503, detail="微信登录尚未配置")
    import httpx
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                "https://api.weixin.qq.com/sns/jscode2session",
                params={
                    "appid": settings.wx_appid,
                    "secret": settings.wx_secret,
                    "js_code": code,
                    "grant_type": "authorization_code",
                },
            )
            data = resp.json()
    except Exception:
        raise HTTPException(status_code=502, detail="微信服务暂不可用，请稍后重试")
    openid = data.get("openid")
    if not openid:
        raise HTTPException(status_code=400, detail=f"微信授权失败：{data.get('errmsg') or '无效 code'}")
    return openid


async def _quick_stats(uid: str) -> dict:
    attempts = await list_attempts(uid, limit=80, completed_only=True)
    items = [i for a in attempts for i in (a.get("result") or {}).get("items", [])]
    correct = sum(1 for i in items if i.get("isCorrect"))
    return {
        "questionsDone": len(items),
        "accuracy": round(correct / len(items), 3) if items else 0.0,
        "completedPapers": sum(1 for a in attempts if a.get("mode") == "paper"),
        "notesCount": await store.r.hlen(k_notes(uid)),
        "vocabCount": await store.r.hlen(k_vocab(uid)),
    }


# ================================================================== profile

@app.put("/api/profile")
async def update_profile(body: ProfileIn, user: dict = Depends(get_current_user)) -> dict:
    if body.name is not None:
        name = body.name.strip()
        if not (1 <= len(name) <= 20):
            raise HTTPException(status_code=400, detail="昵称长度需在 1—20 个字符之间")
        user["name"] = name
    if body.school is not None:
        user["school"] = _clean_school(body.school)
    if body.bio is not None:
        user["bio"] = body.bio.strip()[:200]
    if body.avatarColor is not None and re.match(r"^#[0-9a-fA-F]{6}$", body.avatarColor):
        user["avatarColor"] = body.avatarColor
    if body.targetMajor is not None:
        user["targetMajor"] = body.targetMajor.strip()[:60]
    if body.targetSchoolId is not None:
        if body.targetSchoolId:
            school = await catalog.school(body.targetSchoolId)
            user["targetSchoolId"] = school["id"]
            user["targetSchoolName"] = school["name"]
        else:
            user["targetSchoolId"] = ""
            user["targetSchoolName"] = ""
    if body.examYear is not None:
        if not (2026 <= body.examYear <= 2035):
            raise HTTPException(status_code=400, detail="目标年份需在 2026—2035 之间")
        user["examYear"] = body.examYear
    if body.examDate is not None:
        try:
            date.fromisoformat(body.examDate)
        except Exception:
            raise HTTPException(status_code=400, detail="目标日期格式应为 YYYY-MM-DD")
        user["examDate"] = body.examDate
    if body.dailyGoalMinutes is not None:
        user["dailyGoalMinutes"] = int(clamp(body.dailyGoalMinutes, 30, 900))
    if body.weeklyGoalQuestions is not None:
        user["weeklyGoalQuestions"] = int(clamp(body.weeklyGoalQuestions, 10, 1000))
    if body.preferences is not None:
        prefs = user.get("preferences") or {}
        for k in ("emailReminder", "sound", "showTimer"):
            if k in body.preferences:
                prefs[k] = bool(body.preferences[k])
        user["preferences"] = prefs
    user["updatedAt"] = now_iso()
    await save_user(user)
    out = public_user(user)
    out["stats"] = await _quick_stats(user["id"])
    return out


@app.get("/api/profile/export")
async def export_profile(user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    attempts = await list_attempts(uid, limit=200)
    notes = await list_notes(uid)
    vocab = await list_vocab(uid)
    return {
        "exportedAt": now_iso(),
        "user": public_user(user),
        "attempts": attempts,
        "notes": notes,
        "vocab": vocab["items"],
        "routeProgress": await store.hgetall_json(k_route_progress(uid)),
        "videoProgress": await store.hgetall_json(k_video_progress(uid)),
        "activity": await store.hgetall_json(k_activity(uid)),
        "wrongQuestions": await store.hgetall_json(k_wrongs(uid)),
    }


# ================================================================== catalog proxy

@app.get("/api/taxonomy")
async def taxonomy(user: dict = Depends(get_current_user)) -> dict:
    return await catalog.taxonomy()


@app.get("/api/schools")
async def schools(
    keyword: str | None = None, region: str | None = None, level: str | None = None,
    tier: str | None = None, exam: str | None = None, featured: bool | None = None, sort: str = "default",
    user: dict = Depends(get_current_user),
) -> dict:
    data = await catalog.schools(keyword=keyword, region=region, level=level, tier=tier, exam=exam, featured=featured, sort=sort)
    targets = set(await store.r.smembers(f"u:{user['id']}:targets"))
    data["targetIds"] = sorted(targets)
    data["targetSchoolId"] = user.get("targetSchoolId", "")
    for item in data.get("items", []):
        item["isTarget"] = item["id"] in targets
        item["isPrimaryTarget"] = item["id"] == user.get("targetSchoolId")
    return data


@app.get("/api/schools/{school_id}")
async def school_detail(school_id: str, user: dict = Depends(get_current_user)) -> dict:
    data = await catalog.school(school_id)
    targets = set(await store.r.smembers(f"u:{user['id']}:targets"))
    data["isTarget"] = school_id in targets
    data["isPrimaryTarget"] = school_id == user.get("targetSchoolId")
    data["targetIds"] = sorted(targets)
    return data


@app.post("/api/schools/{school_id}/target")
async def toggle_target(school_id: str, body: TargetIn, user: dict = Depends(get_current_user)) -> dict:
    school = await catalog.school(school_id)
    uid = user["id"]
    key = f"u:{uid}:targets"
    is_member = await store.r.sismember(key, school_id)
    action = body.action
    if action == "toggle":
        action = "remove" if is_member else "add"
    if action == "add":
        await store.r.sadd(key, school_id)
        user["targetSchoolId"] = school_id
        user["targetSchoolName"] = school["name"]
        await save_user(user)
    elif action == "remove":
        await store.r.srem(key, school_id)
        if user.get("targetSchoolId") == school_id:
            remaining = sorted(await store.r.smembers(key))
            if remaining:
                nxt = await catalog.school(remaining[0])
                user["targetSchoolId"] = nxt["id"]
                user["targetSchoolName"] = nxt["name"]
            else:
                user["targetSchoolId"] = ""
                user["targetSchoolName"] = ""
            await save_user(user)
    else:
        raise HTTPException(status_code=400, detail="action 仅支持 add / remove / toggle")
    targets = sorted(await store.r.smembers(key))
    return {"targetIds": targets, "isTarget": action == "add", "targetSchoolId": user.get("targetSchoolId", ""), "targetSchoolName": user.get("targetSchoolName", "")}


def _attach_route_progress(track: dict, done_ids: set[str]) -> dict:
    nodes = flatten_track_nodes(track)
    done = [n["id"] for n in nodes if n["id"] in done_ids]
    total = len(nodes)
    track["progress"] = {
        "doneNodeIds": done,
        "doneCount": len(done),
        "totalNodes": total,
        "percent": round(len(done) / total * 100) if total else 0,
    }
    return track


@app.get("/api/routes")
async def routes(user: dict = Depends(get_current_user)) -> dict:
    data = await catalog.routes()
    data = json.loads(json.dumps(data, ensure_ascii=False))
    progress = await store.hgetall_json(k_route_progress(user["id"]))
    done_ids = set(progress.keys())
    for track in data.get("tracks", []):
        _attach_route_progress(track, done_ids)
    return data


@app.get("/api/routes/{track_id}")
async def route_detail(track_id: str, user: dict = Depends(get_current_user)) -> dict:
    track = json.loads(json.dumps(await catalog.route(track_id), ensure_ascii=False))
    progress = await store.hgetall_json(k_route_progress(user["id"]))
    return _attach_route_progress(track, set(progress.keys()))


@app.post("/api/progress/routes/toggle")
async def toggle_route_node(body: RouteToggleIn, user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    routes_data = (await catalog.routes()).get("tracks", [])
    found_track, found_node = None, None
    for track in routes_data:
        for node in flatten_track_nodes(track):
            if node["id"] == body.nodeId:
                found_track, found_node = track, node
                break
        if found_node:
            break
    if not found_node:
        raise HTTPException(status_code=404, detail="学习路线节点不存在")
    key = k_route_progress(uid)
    existed = await store.r.hexists(key, body.nodeId)
    if body.done:
        await store.r.hset(key, body.nodeId, now_iso())
        if not existed:
            await record_activity(uid, minutes=min(30, int(found_node.get("hours", 1)) * 10))
    else:
        await store.r.hdel(key, body.nodeId)
    progress = await store.hgetall_json(key)
    done_ids = set(progress.keys())
    nodes = flatten_track_nodes(found_track)
    done = [n["id"] for n in nodes if n["id"] in done_ids]
    return {
        "nodeId": body.nodeId, "done": body.done, "trackId": found_track["id"],
        "doneNodeIds": done, "doneCount": len(done), "totalNodes": len(nodes),
        "percent": round(len(done) / len(nodes) * 100) if nodes else 0,
    }


@app.get("/api/videos")
async def videos(subject: str | None = None, difficulty: str | None = None, keyword: str | None = None, user: dict = Depends(get_current_user)) -> dict:
    data = await catalog._request("/api/videos", params={k: v for k, v in {"subject": subject, "difficulty": difficulty, "keyword": keyword}.items() if v})
    data["items"] = await content_admin.apply_video_list(data.get("items", []))
    progress = await store.hgetall_json(k_video_progress(user["id"]))
    for item in data.get("items", []):
        item["progress"] = progress.get(item["id"])
    data["completedIds"] = [vid for vid, p in progress.items() if p.get("completed")]
    return data


@app.get("/api/videos/{video_id}")
async def video_detail(video_id: str, user: dict = Depends(get_current_user)) -> dict:
    try:
        data = await catalog.video(video_id)
    except HTTPException as exc:
        if exc.status_code == 404 and video_id.startswith("course-"):
            data = await _build_course_lecture(video_id)
        else:
            raise
    if data.get("isCourseLecture"):
        # 原课分P：公开返回剥离习题答案与解析，仅保留题干与选项
        for q in data.get("quiz", []):
            for k in ("answer", "acceptedAnswers", "explanation", "scorePoints", "answerText", "errorType"):
                q.pop(k, None)
    progress = await store.hgetall_json(k_video_progress(user["id"]))
    data["progress"] = progress.get(video_id)
    return data


def _clean_lesson_title(raw: str) -> str:
    text = re.sub(r"^\d+(?:[._]\d+)*[._]\s*", "", raw or "").replace("_", " · ").strip()
    return text or (raw or "")


async def _build_course_lecture(video_id: str) -> dict:
    """把任意课程的某个 B 站分 P 包装成一节「原课课堂」，用于章节首讲访问。"""
    m = re.match(r"^course-(.+)-p(\d+)$", video_id)
    if not m:
        raise HTTPException(status_code=404, detail="课程讲次不存在")
    course_id, page_no = m.group(1), int(m.group(2))
    courses = await catalog.courses_meta()
    course = next((c for c in courses if c.get("id") == course_id), None)
    if not course:
        raise HTTPException(status_code=404, detail="课程不存在")
    pages = course.get("pages", [])
    idx = next((i for i, p in enumerate(pages) if int(p.get("page", -1)) == page_no), None)
    if idx is None:
        raise HTTPException(status_code=404, detail="该讲次不存在")
    page = pages[idx]
    chapter = page.get("chapter") or "课程章节"
    chapter_pages = [p for p in pages if (p.get("chapter") or "课程章节") == chapter]
    first_page = chapter_pages[0].get("page") if chapter_pages else page_no
    prev_page = pages[idx - 1] if idx > 0 else None
    next_page = pages[idx + 1] if idx + 1 < len(pages) else None
    raw_part = page.get("part") or f"第 {page_no} 讲"
    title = _clean_lesson_title(raw_part)
    owner = course.get("owner", "")
    course_title = course.get("title", "")
    subject = course.get("subject") or "408"
    sub_subject = course.get("subSubject") or ""
    subject_name = SUBJECT_NAMES.get(subject, subject)
    sub_name = SUB_SHORT.get(sub_subject, "")
    dur_min = max(1, round((page.get("duration") or 0) / 60)) if page.get("duration") else 25
    chapter_parts = [
        f"第 {p.get('page')} 讲 {_clean_lesson_title(p.get('part') or '')}"
        for p in chapter_pages[:8]
    ]
    scenes = [
        {
            "kicker": "01 / 本节定位",
            "title": f"{chapter} · 第 {page_no} 讲",
            "narration": f"本节是《{course_title}》{chapter} 的第 {int(page_no) - int(first_page or page_no) + 1} 讲，来自 {owner} 原课第 {page_no} 个分 P：{raw_part}。",
            "bullets": [
                f"所属章节：{chapter}（本章共 {len(chapter_pages)} 讲）",
                f"原课分 P：第 {page_no} 讲 · {raw_part}",
                f"课程版本：{course.get('edition', '')}",
            ],
            "tip": "先完整观看本节原课，再结合章节目录把前后小节串起来。",
            "duration": 120,
        },
        {
            "kicker": "02 / 前后讲衔接",
            "title": f"第 {page_no} 讲在{chapter}中的位置",
            "narration": (
                f"本讲「{title}」位于《{course_title}》第 {page_no} 个分 P，"
                f"是{chapter}的第 {idx - (next(i for i, p in enumerate(pages) if (p.get('chapter') or '课程章节') == chapter)) + 1} 讲。"
                + (f"上一讲是第 {prev_page.get('page')} 讲「{_clean_lesson_title(prev_page.get('part') or '')}」；" if prev_page else "这是课程的第一讲；")
                + (f"下一讲是第 {next_page.get('page')} 讲「{_clean_lesson_title(next_page.get('part') or '')}」。" if next_page else "这是课程的最后一讲。")
            ),
            "bullets": [
                (f"上一讲：第 {prev_page.get('page')} 讲 {_clean_lesson_title(prev_page.get('part') or '')}" if prev_page else "上一讲：无（本节为第一讲）"),
                f"本讲：第 {page_no} 讲 {raw_part}",
                (f"下一讲：第 {next_page.get('page')} 讲 {_clean_lesson_title(next_page.get('part') or '')}" if next_page else "下一讲：无（本节为最后一讲）"),
                f"本章共 {len(chapter_pages)} 讲：第 {chapter_pages[0].get('page')} 讲 — 第 {chapter_pages[-1].get('page')} 讲",
            ],
            "tip": "遇到听不懂的推导先记下时间点，看完本节后回看右侧目录定位到对应小节。",
            "duration": 150,
        },
        {
            "kicker": "03 / 本节学习任务",
            "title": f"学完「{title}」要掌握什么",
            "narration": f"观看 {owner} 原课本节后，用 3 句话写下「{title}」的核心结论；完成后从右侧目录进入下一讲。",
            "bullets": [
                f"第一遍：1.0—1.25 倍速完整观看第 {page_no} 讲原课，标记卡点",
                f"第二遍：只看卡点片段，结合本页图文精讲梳理「{title}」的结构",
                "收尾：写下核心结论与易错点，完成页面下方配套练习检验掌握度",
            ],
            "tip": "本节为原课分 P 导学，配套练习选自本课程精选精讲的同类课后题，可随时反复练习。",
            "duration": 90,
        },
    ]
    # 配套练习：取同课程最接近的精选精讲课后题（保证每节原课也有练习题可做）
    quiz: list[dict] = []
    quiz_from = None
    try:
        vids = await catalog.videos()
        same = [v for v in vids if v.get("biliCourseId") == course_id]
        if not same:
            same = [v for v in vids if v.get("subject") == subject]
        if same:
            nearest = min(same, key=lambda v: abs(int(v.get("biliStart", 0) or 0) - idx))
            full = await catalog.video_full(nearest["id"])
            quiz = json.loads(json.dumps(full.get("quiz") or [], ensure_ascii=False))
            quiz_from = {"videoId": nearest.get("id"), "title": nearest.get("title", "")}
    except Exception:
        quiz = []
    return {
        "id": video_id,
        "isCourseLecture": True,
        "subject": subject,
        "subjectName": subject_name,
        "subSubject": sub_subject,
        "subSubjectName": sub_name or subject_name,
        "title": title,
        "instructor": owner,
        "instructorTag": course.get("qualityTag", "原课精讲"),
        "durationMin": dur_min,
        "durationLabel": f"{dur_min} 分钟",
        "difficulty": "基础",
        "rating": 9.5,
        "learners": int((course.get("stats") or {}).get("views") or 0),
        "tags": [chapter, course_title[:20], subject_name],
        "description": f"《{course_title}》{chapter} 第 {page_no} 讲：{raw_part}。来自 {owner} 原课，对应 B 站第 {page_no} 个分 P。",
        "summary": f"本节是《{course_title}》{chapter} 的第 {page_no} 讲「{title}」，主要围绕该小节的讲义内容展开。学习时先观看原课理解概念与例题，再用图文精讲梳理本节脉络，最后对照章节目录把前后讲次串联起来。",
        "highlights": [chapter, f"原课第 {page_no} 讲", raw_part],
        "scenes": scenes,
        "quiz": quiz,
        "quizFromVideo": quiz_from,
        "bilibiliUrl": f"https://www.bilibili.com/video/{course.get('bvid', '')}?p={page_no}",
        "order": 999,
        "lessonCount": 3,
        "biliCourseId": course_id,
        "biliStart": idx,
        "biliPage": page_no,
        "biliPagePart": raw_part,
        "courseTitle": course_title,
        "courseOwner": owner,
        "courseEdition": course.get("edition", ""),
        "coursePageCount": course.get("pageCount", len(pages)),
        "lectureLabel": f"第 {page_no} 讲",
        "lessonNo": page_no,
        "chapterTitle": chapter,
        "chapterRange": chapter,
        "chapterNo": idx + 1,
        "lessonRangeLabel": f"课程第 {page_no} 讲",
        "chapterFirstPage": first_page,
        "biliCourse": course,
    }


@app.post("/api/videos/{video_id}/quiz")
async def submit_video_quiz(video_id: str, body: QuizSubmitIn, user: dict = Depends(get_current_user)) -> dict:
    try:
        video = await catalog.video_full(video_id)
    except HTTPException as exc:
        if exc.status_code == 404 and video_id.startswith("course-"):
            video = await _build_course_lecture(video_id)
        else:
            raise
    uid = user["id"]
    results = []
    correct_count = 0
    effect_items = []
    for q in video.get("quiz", []):
        raw = body.answers.get(q["id"], "")
        grade = pg.grade_question(q, raw)
        analysis = pg.analyze_error(q, raw, grade)
        if grade["isCorrect"]:
            correct_count += 1
        user_display = pg.format_user_answer(q, raw)
        results.append({
            "id": q["id"], "stem": q.get("stem"), "options": q.get("options", []),
            "userAnswer": user_display, "correctAnswer": q.get("answer"),
            "isCorrect": grade["isCorrect"], "coverage": grade["coverage"],
            "explanation": q.get("explanation", {}), "aiAnalysis": analysis,
        })
        effect_items.append({
            "questionId": q["id"], "isCorrect": grade["isCorrect"], "type": q.get("type", "single"),
            "difficulty": q.get("difficulty") or "基础", "subSubject": video.get("subSubject", ""),
            "subSubjectName": video.get("subSubjectName", ""), "module": video.get("subSubjectName", ""),
            "knowledgePoints": q.get("knowledgePoints") or (video.get("tags") or [])[:2],
            "stem": q.get("stem", ""), "options": q.get("options", []), "userAnswer": user_display,
            "correctAnswer": str(q.get("answer", "")), "explanation": q.get("explanation", {}),
            "errorType": analysis.get("errorType", "概念不清"),
        })
    if effect_items:
        await apply_result_effects(uid, {
            "paperId": f"video:{video_id}", "paperTitle": f"{video.get('title', '视频精讲')} · 课后练习",
            "subject": video.get("subject"), "subjectName": video.get("subjectName"),
            "submittedAt": now_iso(),
        }, {"items": effect_items}, add_activity=False)
    total = len(video.get("quiz", [])) or 1
    score = round(correct_count / total * 100)
    key = k_video_progress(uid)
    prev = await store.hget_json(key, video_id) or {}
    was_completed = bool(prev.get("completed"))
    doc = {
        "videoId": video_id, "title": video["title"], "subject": video["subject"],
        "completed": True, "quizScore": score, "correctCount": correct_count, "totalCount": total,
        "completedAt": prev.get("completedAt") or now_iso(), "watchedAt": now_iso(),
    }
    await store.hset_json(key, video_id, doc)
    minutes = body.minutes if body.minutes is not None else (15 if not was_completed else 5)
    await record_activity(uid, minutes=int(clamp(minutes, 1, 120)), videos=0 if was_completed else 1)
    return {
        "videoId": video_id, "score": score, "correctCount": correct_count, "totalCount": total,
        "results": results, "progress": doc,
        "message": "全部答对，太棒了！" if correct_count == total else "已完成课后练习，错题建议回看对应精讲片段。",
    }


@app.get("/api/papers")
async def papers(subject: str | None = None, year: int | None = None, keyword: str | None = None, user: dict = Depends(get_current_user)) -> dict:
    data = await catalog.papers(subject=subject, year=year, keyword=keyword)
    attempts = await list_attempts(user["id"], limit=100, completed_only=True)
    by_paper: dict[str, list[dict]] = defaultdict(list)
    for a in attempts:
        by_paper[a.get("paperId")].append(a)
    for item in data.get("items", []):
        atts = by_paper.get(item["id"], [])
        item["attemptsCount"] = len(atts)
        item["lastAttempt"] = attempt_summary(atts[0]) if atts else None
        scored = [a for a in atts if (a.get("result") or {}).get("score") is not None]
        if scored:
            best = max(scored, key=lambda a: (a["result"].get("scoreRate") or 0, a["result"].get("score") or 0))
            item["bestScore"] = best["result"].get("score")
            item["bestScoreRate"] = best["result"].get("scoreRate")
    return data


@app.get("/api/papers/{paper_id}")
async def paper_detail(paper_id: str, user: dict = Depends(get_current_user)) -> dict:
    data = await catalog.paper(paper_id)
    attempts = await list_attempts(user["id"], limit=100, completed_only=True)
    atts = [a for a in attempts if a.get("paperId") == paper_id]
    data["attemptsCount"] = len(atts)
    data["lastAttempt"] = attempt_summary(atts[0]) if atts else None
    scored = [a for a in atts if (a.get("result") or {}).get("score") is not None]
    if scored:
        best = max(scored, key=lambda a: (a["result"].get("scoreRate") or 0, a["result"].get("score") or 0))
        data["bestScore"] = best["result"].get("score")
        data["bestScoreRate"] = best["result"].get("scoreRate")
    return data


# ================================================================== practice

@app.post("/api/practice/start")
async def practice_start(body: StartIn, user: dict = Depends(get_current_user)) -> dict:
    if body.mode not in {"paper", "single"}:
        raise HTTPException(status_code=400, detail="mode 仅支持 paper 或 single")
    paper = await catalog.paper_full(body.paperId)
    question = None
    if body.mode == "single":
        if not body.questionId:
            raise HTTPException(status_code=400, detail="逐题练习需要提供 questionId")
        question = paper_q(paper, body.questionId)
    uid = user["id"]
    # 复用未过期的进行中记录，避免刷新页面导致重复计时
    recent_ids = await store.r.lrange(k_attempts(uid), 0, 9)
    for aid in recent_ids:
        att = await store.get_json(k_attempt(aid))
        if not att or att.get("status") != "in_progress":
            continue
        if att.get("paperId") != body.paperId or att.get("mode") != body.mode or att.get("questionId") != body.questionId:
            continue
        started = parse_iso(att.get("startedAt", ""))
        limit_sec = (att.get("durationSec") or 7200) + 300
        if (now() - started).total_seconds() <= limit_sec:
            return {
                "attemptId": att["id"], "mode": att["mode"], "paperId": att["paperId"], "paperTitle": att["paperTitle"],
                "questionId": att.get("questionId"), "questionNumber": att.get("questionNumber"),
                "startedAt": att["startedAt"], "durationSec": att.get("durationSec"), "serverNow": now_iso(), "resumed": True,
            }
    aid = new_id("att", 12)
    started = now()
    duration_sec = paper.get("durationMin", 180) * 60 if body.mode == "paper" else None
    att = {
        "id": aid, "userId": uid, "paperId": paper["id"], "paperTitle": paper["title"],
        "subject": paper["subject"], "subjectName": paper["subjectName"], "mode": body.mode,
        "questionId": body.questionId if body.mode == "single" else None,
        "questionNumber": question.get("number") if question else None,
        "startedAt": dt_iso(started), "submittedAt": None, "durationSec": duration_sec,
        "elapsedSec": 0, "status": "in_progress", "answers": {}, "result": None,
    }
    await store.set_json(k_attempt(aid), att)
    await store.r.lpush(k_attempts(uid), aid)
    await persistence.persist_attempt(att)
    return {
        "attemptId": aid, "mode": att["mode"], "paperId": att["paperId"], "paperTitle": att["paperTitle"],
        "questionId": att["questionId"], "questionNumber": att["questionNumber"],
        "startedAt": att["startedAt"], "durationSec": duration_sec, "serverNow": now_iso(), "resumed": False,
    }


@app.post("/api/practice/{attempt_id}/submit")
async def practice_submit(attempt_id: str, body: SubmitIn, user: dict = Depends(get_current_user)) -> dict:
    att = await get_attempt(user["id"], attempt_id)
    if att.get("status") == "completed":
        paper = await catalog.paper_full(att["paperId"])
        return {"attempt": attempt_summary(att), "result": att.get("result"), "passages": paper.get("passages", []), "resumed": True}
    paper = await catalog.paper_full(att["paperId"])
    video_titles = await catalog.video_titles()
    started = parse_iso(att.get("startedAt", ""))
    server_elapsed = max(0.0, (now() - started).total_seconds())
    client_elapsed = float(body.elapsedSec) if body.elapsedSec is not None else server_elapsed
    elapsed = int(max(0, min(client_elapsed, server_elapsed + 15)))
    if att.get("durationSec"):
        elapsed = min(elapsed, int(att["durationSec"]) + 60)
    result = grade_attempt(paper, att, body.answers, elapsed, video_titles)
    att["answers"] = body.answers
    att["result"] = result
    att["status"] = "completed"
    att["submittedAt"] = now_iso()
    att["elapsedSec"] = elapsed
    await store.set_json(k_attempt(attempt_id), att)
    await persistence.persist_attempt(att)
    await apply_result_effects(user["id"], att, result)
    return {"attempt": attempt_summary(att), "result": result, "passages": paper.get("passages", []), "resumed": False}


@app.get("/api/practice/attempts")
async def practice_attempts(subject: str | None = None, limit: int = 30, user: dict = Depends(get_current_user)) -> dict:
    attempts = await list_attempts(user["id"], limit=max(1, min(limit, 100)))
    if subject:
        attempts = [a for a in attempts if a.get("subject") == subject]
    items = []
    for a in attempts:
        s = attempt_summary(a)
        if a.get("mode") == "single":
            ritems = (a.get("result") or {}).get("items") or []
            s["isCorrect"] = bool(ritems[0].get("isCorrect")) if ritems else None
        items.append(s)
    return {"items": items, "total": len(items)}


@app.get("/api/practice/attempts/{attempt_id}")
async def practice_attempt_detail(attempt_id: str, user: dict = Depends(get_current_user)) -> dict:
    att = await get_attempt(user["id"], attempt_id)
    passages: list[dict] = []
    paper_meta = {"id": att.get("paperId"), "title": att.get("paperTitle"), "subject": att.get("subject"), "subjectName": att.get("subjectName")}
    if att.get("status") == "completed":
        try:
            paper = await catalog.paper_full(att["paperId"])
            passages = paper.get("passages", [])
            paper_meta.update({"year": paper.get("year"), "difficulty": paper.get("difficulty")})
        except HTTPException:
            pass
    return {"attempt": attempt_summary(att), "result": att.get("result"), "passages": passages, "paper": paper_meta, "startedAt": att.get("startedAt"), "submittedAt": att.get("submittedAt")}


@app.post("/api/ai/micro-lesson")
async def ai_micro_lesson(body: MicroLessonIn, user: dict = Depends(get_current_user)) -> dict:
    paper = await catalog.paper_full(body.paperId)
    q = paper_q(paper, body.questionId)
    lesson = pg.build_micro_lesson(q)
    lesson["videoId"] = q.get("videoId")
    return lesson


# ================================================================== wrong book

@app.get("/api/wrongs")
async def wrongs(
    subject: str | None = None,
    q: str | None = None,
    type: str | None = None,
    difficulty: str | None = None,
    mastered: str | None = None,
    sort: str = "default",
    user: dict = Depends(get_current_user),
) -> dict:
    return await list_wrongs(
        user["id"], subject=subject, q=q, qtype=type, difficulty=difficulty, mastered=mastered, sort=sort,
    )


@app.get("/api/wrongs/{question_id}")
async def wrong_detail(question_id: str, user: dict = Depends(get_current_user)) -> dict:
    item = await get_wrong(user["id"], question_id)
    return {"item": item}


@app.post("/api/wrongs/{question_id}/redo")
async def wrong_redo(question_id: str, body: WrongRedoIn, user: dict = Depends(get_current_user)) -> dict:
    return await redo_wrong(user["id"], question_id, body.answer, body.elapsedSec)


@app.patch("/api/wrongs/{question_id}")
async def wrong_patch(question_id: str, body: WrongPatchIn, user: dict = Depends(get_current_user)) -> dict:
    item = await patch_wrong(user["id"], question_id, mastered=body.mastered, note=body.note)
    return {"item": item, "updated": True}


@app.delete("/api/wrongs/{question_id}")
async def wrong_delete(question_id: str, user: dict = Depends(get_current_user)) -> dict:
    await remove_wrong(user["id"], question_id)
    return {"deleted": True, "questionId": question_id}


# ================================================================== AI word / chat

@app.get("/api/ai/status")
async def ai_status(user: dict = Depends(get_current_user)) -> dict:
    return {
        "provider": ai_engine.provider_summary(),
        "configured": bool(settings.llm_api_key),
        "freeEnabled": settings.free_llm_enabled,
        "mode": "llm" if settings.llm_api_key else ("free-llm" if settings.free_llm_enabled else "local"),
        "notice": ai_guard.AI_GENERATED_NOTICE,
        "promptVersion": ai_engine.PROMPT_VERSION,
        "contentModeration": settings.ai_content_moderation,
    }

@app.post("/api/ai/word")
async def ai_word(body: WordIn, request: Request, user: dict = Depends(get_current_user)) -> dict:
    await _rate_limit(request, "ai_word", 120)
    uid = user["id"]
    raw_word = body.word.strip()
    low = raw_word.lower()
    info: dict[str, Any] = {}
    source: dict[str, Any] = {"type": "ai", "title": "AI 查词"}
    context_meaning = ""
    if body.paperId:
        try:
            paper = await catalog.paper_full(body.paperId)
            for passage in paper.get("passages", []):
                if body.passageId and passage["id"] != body.passageId:
                    continue
                vocab = passage.get("vocab") or {}
                match = next((k for k in vocab if k.lower() == low), None)
                if match:
                    info = dict(vocab[match])
                    context_meaning = info.get("meaning", "")
                    source = {"type": "paper", "id": paper["id"], "title": paper["title"], "passageId": passage["id"]}
                    break
        except HTTPException:
            pass
    if not info:
        try:
            g = await catalog.glossary(low)
            if g.get("found"):
                info = {k: g.get(k, "") for k in ("phonetic", "pos", "meaning", "example")}
                context_meaning = info.get("meaning", "")
                source = {"type": "paper", "id": g.get("sourcePaperId"), "title": g.get("sourcePaperTitle"), "passageId": None}
        except HTTPException:
            pass

    # 在线词典：常用意思（对所有单词都查询，保证文章里任意单词都能查）
    dict_res = await ai_engine.lookup_common_meaning(raw_word)
    common_meanings = dict_res.get("senses") or []
    common_raw = dict_res.get("raw", "")
    if dict_res.get("found"):
        if not info:
            first = common_meanings[0] if common_meanings else {"pos": "", "text": common_raw}
            info = {
                "phonetic": dict_res.get("phonetic", ""), "pos": first.get("pos", ""),
                "meaning": first.get("text", ""), "example": "", "fallback": False,
            }
            source = {"type": "dictionary", "title": "常用词典"}
        elif not info.get("phonetic"):
            info["phonetic"] = dict_res.get("phonetic", "")

    found = bool(info) or dict_res.get("found")
    if not info:
        fb = ai_engine.lookup_word_fallback(raw_word)
        info = {k: fb.get(k, "") for k in ("phonetic", "pos", "meaning", "example")}
        info["fallback"] = True
        found = bool(fb.get("found"))

    meaning_main = context_meaning or info.get("meaning", "") or (common_meanings[0]["text"] if common_meanings else "")
    existing = await store.hget_json(k_vocab(uid), low)
    recorded = False
    if body.record and low not in STOPWORDS and (found or low.isalpha()):
        before = existing is not None
        item = await add_or_update_vocab(uid, low, {
            **info, "displayWord": raw_word, "meaning": meaning_main,
            "common": common_raw, "commonMeanings": common_meanings, "contextMeaning": context_meaning,
        }, source if (found or len(low) > 2) else None)
        existing = item
        recorded = not before
    vocab_all = await store.hgetall_json(k_vocab(uid))
    return {
        "word": low, "displayWord": raw_word, "phonetic": info.get("phonetic", ""), "pos": info.get("pos", ""),
        "meaning": meaning_main, "contextMeaning": context_meaning,
        "common": common_raw, "commonMeanings": common_meanings,
        "example": info.get("example", ""), "found": found,
        "fallback": info.get("fallback", False), "source": source, "recorded": recorded,
        "inVocab": existing is not None, "vocabItem": existing, "vocabStats": vocab_stats(vocab_all),
    }


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _chunk_text(text: str, size: int = 48) -> list[str]:
    return [text[i:i + size] for i in range(0, len(text), size)] or [""]


async def _ai_chat_impl(body: ChatIn, request: Request, user: dict, stream: bool = False):
    await _rate_limit(request, "ai_chat", 30)
    if settings.ai_content_moderation:
        message, guard_error = ai_guard.check_user_message(body.message)
        if guard_error:
            raise HTTPException(status_code=400, detail=guard_error)
    else:
        message = ai_guard.sanitize_input(body.message)
    if not message:
        raise HTTPException(status_code=400, detail="请输入你的问题")
    if len(message) > 2000:
        raise HTTPException(status_code=400, detail="问题过长，请精简到 2000 字以内")
    uid = user["id"]
    ctx = await build_ai_context(uid, user)
    if any(k in message for k in ["择校", "院校", "学校", "报考", "复试线", "大学", "985", "211", "双非"]):
        hits: list[dict] = []
        if "985" in message:
            hits = (await catalog.schools(level="985", sort="score_desc")).get("items", [])[:5]
        elif "211" in message:
            hits = (await catalog.schools(level="211", sort="score_desc")).get("items", [])[:5]
        elif "双非" in message:
            hits = (await catalog.schools(level="双非", sort="score_desc")).get("items", [])[:5]
        else:
            try:
                hits = (await catalog.search(message)).get("schools", [])
                if not hits:
                    for token in re.findall(r"[\u4e00-\u9fff]{2,8}", message):
                        res = await catalog.schools(keyword=token)
                        if res.get("items"):
                            hits = res["items"][:5]
                            break
            except HTTPException:
                hits = []
        ctx["schoolHits"] = [
            {k: s.get(k) for k in ("id", "name", "province", "level", "tier", "program", "score2026", "csRating")}
            for s in hits
        ]

    # RAG：检索历年真题、精讲视频、教研知识点，以及当前用户的笔记与错题本
    rag_started = time.time()
    try:
        user_docs: list[dict] = []
        try:
            user_notes = await list_notes(uid)
            user_wrongs = (await list_wrongs(uid)).get("items", [])
            # 用户文档按当前 Embedding 提供方异步向量化（远程失败自动退回本地哈希）
            user_docs = await rag.prepare_user_docs(user_notes[:80], user_wrongs[:120])
        except Exception:
            user_docs = []
        rag_docs = await rag.retrieve(message, k=5, user_docs=user_docs)
    except Exception:
        rag_docs = []
    metrics.inc("rag_queries_total")
    metrics.inc("rag_latency_ms_total", round((time.time() - rag_started) * 1000, 1))
    if rag_docs:
        metrics.inc("rag_hits_total")

    session_id = body.sessionId
    sessions_key = k_ai_sessions(uid)
    session = await store.hget_json(sessions_key, session_id) if session_id else None
    if not session:
        session_id = new_id("ai", 10)
        session = {
            "id": session_id, "title": message[:22] + ("…" if len(message) > 22 else ""),
            "createdAt": now_iso(), "updatedAt": now_iso(), "preview": "",
        }
        await store.hset_json(sessions_key, session_id, session)
    msg_key = k_ai_messages(uid, session_id)
    history = await store.lrange_json(msg_key, -12, -1)

    async def persist(reply_text: str, result_meta: dict) -> tuple[dict, dict, dict]:
        ts = now_iso()
        user_msg = {"role": "user", "content": message, "createdAt": ts}
        assistant_msg = {
            "role": "assistant", "content": reply_text, "createdAt": ts,
            "mode": result_meta.get("mode", "local"),
            "provider": result_meta.get("provider", "内置教研知识引擎"),
            "suggestions": result_meta.get("suggestions", []),
            "sources": result_meta.get("sources", []),
            "rag": bool(rag_docs),
            "aiGenerated": True,
        }
        await store.r.rpush(msg_key, json.dumps(user_msg, ensure_ascii=False), json.dumps(assistant_msg, ensure_ascii=False))
        session["updatedAt"] = ts
        session["preview"] = reply_text.replace("\n", " ")[:80]
        await store.hset_json(sessions_key, session_id, session)
        return user_msg, assistant_msg, session

    if not stream:
        result = await ai_engine.tutor_answer(message, ctx, history, provider=body.provider or "auto", rag_docs=rag_docs)
        reply_text, guard_blocked = ai_guard.guard_model_output(result["reply"])
        user_msg, assistant_msg, session2 = await persist(reply_text, result)
        return {
            "sessionId": session_id, "session": session2, "reply": reply_text,
            "suggestions": result.get("suggestions", []), "mode": result.get("mode", "local"),
            "provider": result.get("provider", "内置教研知识引擎"),
            "sources": result.get("sources", []), "messages": [user_msg, assistant_msg],
            "aiGenerated": True, "aiGuardBlocked": guard_blocked,
            "notice": ai_guard.AI_GENERATED_NOTICE, "promptVersion": ai_engine.PROMPT_VERSION,
        }

    async def event_gen():
        local_reply, suggestions = ai_engine.generate_local_reply(message, ctx)
        rag_sources = ai_engine.format_sources(rag_docs)
        full_text = ""
        meta = {"sessionId": session_id, "mode": "local", "provider": "内置教研知识引擎",
                "suggestions": suggestions, "sources": rag_sources,
                "aiGenerated": True, "notice": ai_guard.AI_GENERATED_NOTICE}
        if ai_engine.local_reply_ready(local_reply):
            started = time.perf_counter()
            full_text, _ = ai_guard.guard_model_output(local_reply)
            ai_observability.record_call(
                provider="内置教研知识引擎", mode="local", stream=True, ok=True,
                latency_ms=(time.perf_counter() - started) * 1000,
                prompt_text=message, completion_text=full_text,
                prompt_version=ai_engine.PROMPT_VERSION,
            )
            yield _sse("meta", meta)
            for piece in _chunk_text(full_text):
                yield _sse("delta", {"text": piece})
                await asyncio.sleep(0)
        else:
            streamed = False
            stream_attempted = False
            partial = False
            if settings.llm_api_key:
                stream_attempted = True
                meta.update(mode="custom-llm", provider=f"自定义大模型（{settings.llm_model}）")
                yield _sse("meta", meta)
                buf: list[str] = []
                messages = ai_engine._build_messages(message, ctx, history, rag_docs)
                prompt_text = ai_engine.messages_text(messages)
                started = time.perf_counter()
                stream_error = ""
                try:
                    async for delta in ai_engine.llm_stream(messages, timeout=60.0):
                        partial = True
                        buf.append(delta)
                        yield _sse("delta", {"text": delta})
                    candidate = "".join(buf).strip()
                    if ai_engine._valid_reply(candidate):
                        guarded, flagged = ai_guard.guard_model_output(candidate)
                        if flagged:
                            # 已流式输出的内容命中违规词：通知前端清空并改发安全提示
                            yield _sse("reset", {"reason": "content_guard"})
                            full_text = guarded
                            meta["aiGuardBlocked"] = True
                            yield _sse("meta", meta)
                        else:
                            full_text = candidate
                        streamed = True
                    else:
                        stream_error = "empty or invalid reply"
                        streamed = False
                except Exception as exc:  # noqa: BLE001
                    stream_error = str(exc)[:120] or "stream interrupted"
                    streamed = False
                ai_observability.record_call(
                    provider=f"自定义大模型（{settings.llm_model}）", mode="custom-llm",
                    model=settings.llm_model, stream=True, ok=streamed,
                    latency_ms=(time.perf_counter() - started) * 1000,
                    prompt_text=prompt_text, completion_text="".join(buf),
                    error=stream_error, prompt_version=ai_engine.PROMPT_VERSION,
                )
            if not streamed:
                if stream_attempted:
                    # 已请求过模型后流式中断或校验失败：不再二次调用模型，直接回退内置教研知识引擎；
                    # 若已向客户端输出过残缺增量，先发 reset 事件让前端清空再输出完整兜底回答。
                    fb_reply, fb_suggestions = ai_engine.generate_local_reply(message, ctx)
                    if not ai_engine.local_reply_ready(fb_reply):
                        fb_reply = "AI 服务暂时不稳定，请稍后重试；你也可以先查看错题本和视频精讲。"
                    fb_reply, _ = ai_guard.guard_model_output(fb_reply)
                    meta = {
                        "sessionId": session_id, "mode": "local", "provider": "内置教研知识引擎",
                        "suggestions": fb_suggestions, "sources": rag_sources,
                        "aiGenerated": True, "notice": ai_guard.AI_GENERATED_NOTICE,
                    }
                    if partial:
                        yield _sse("reset", {"reason": "stream_interrupted"})
                    yield _sse("meta", meta)
                    full_text = fb_reply
                    started = time.perf_counter()
                    ai_observability.record_call(
                        provider="内置教研知识引擎", mode="local", stream=True, ok=True,
                        fallback=True, latency_ms=(time.perf_counter() - started) * 1000,
                        prompt_text=message, completion_text=full_text,
                        prompt_version=ai_engine.PROMPT_VERSION,
                    )
                    for piece in _chunk_text(full_text):
                        yield _sse("delta", {"text": piece})
                        await asyncio.sleep(0)
                else:
                    result = await ai_engine.tutor_answer(message, ctx, history, provider=body.provider or "auto", rag_docs=rag_docs)
                    full_text, _ = ai_guard.guard_model_output(result["reply"])
                    meta = {"sessionId": session_id, "mode": result.get("mode", "local"),
                            "provider": result.get("provider", "内置教研知识引擎"),
                            "suggestions": result.get("suggestions", []), "sources": result.get("sources", rag_sources),
                            "aiGenerated": True, "notice": ai_guard.AI_GENERATED_NOTICE}
                    yield _sse("meta", meta)
                    for piece in _chunk_text(full_text):
                        yield _sse("delta", {"text": piece})
                        await asyncio.sleep(0)
        user_msg, assistant_msg, session2 = await persist(full_text, meta)
        done = {
            "sessionId": session_id, "session": session2, "reply": full_text,
            "suggestions": meta.get("suggestions", []), "mode": meta.get("mode", "local"),
            "provider": meta.get("provider", "内置教研知识引擎"), "sources": meta.get("sources", []),
            "messages": [user_msg, assistant_msg],
            "aiGenerated": True, "notice": ai_guard.AI_GENERATED_NOTICE,
            "promptVersion": ai_engine.PROMPT_VERSION,
        }
        yield _sse("done", done)

    return StreamingResponse(
        event_gen(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@app.post("/api/ai/chat")
async def ai_chat(body: ChatIn, request: Request, user: dict = Depends(get_current_user)) -> dict:
    return await _ai_chat_impl(body, request, user, stream=False)


@app.post("/api/ai/chat/stream")
async def ai_chat_stream(body: ChatIn, request: Request, user: dict = Depends(get_current_user)):
    return await _ai_chat_impl(body, request, user, stream=True)


@app.get("/api/ai/sessions")
async def ai_sessions(user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    raw = await store.hgetall_json(k_ai_sessions(uid))
    items = []
    for sid, s in raw.items():
        s = dict(s)
        s["messageCount"] = await store.r.llen(k_ai_messages(uid, sid))
        items.append(s)
    items.sort(key=lambda x: x.get("updatedAt", ""), reverse=True)
    return {"items": items, "total": len(items)}


@app.get("/api/ai/sessions/{session_id}")
async def ai_session_detail(session_id: str, user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    session = await store.hget_json(k_ai_sessions(uid), session_id)
    if not session:
        raise HTTPException(status_code=404, detail="会话不存在")
    messages = await store.lrange_json(k_ai_messages(uid, session_id))
    return {"session": session, "messages": messages}


@app.delete("/api/ai/sessions/{session_id}")
async def ai_session_delete(session_id: str, user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    await store.r.hdel(k_ai_sessions(uid), session_id)
    await store.delete(k_ai_messages(uid, session_id))
    return {"deleted": True, "sessionId": session_id}


# ================================================================== notes

@app.get("/api/notes")
async def notes_list(subject: str | None = None, q: str | None = None, sourceType: str | None = None, user: dict = Depends(get_current_user)) -> dict:
    items = await list_notes(user["id"], subject=subject, q=q, source_type=sourceType)
    raw = await store.hgetall_json(k_notes(user["id"]))
    by_subject = defaultdict(int)
    for n in raw.values():
        by_subject[n.get("subject", "其他")] += 1
    return {"items": items, "total": len(items), "allTotal": len(raw), "bySubject": dict(by_subject)}


@app.post("/api/notes")
async def notes_create(body: NoteIn, user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    title = body.title.strip()
    if not title:
        raise HTTPException(status_code=400, detail="笔记标题不能为空")
    if len(title) > 80:
        raise HTTPException(status_code=400, detail="笔记标题不能超过 80 个字符")
    if body.subject not in SUBJECT_NAMES:
        raise HTTPException(status_code=400, detail="学科参数不合法")
    ts = now_iso()
    doc = {
        "id": new_id("note", 12), "userId": uid, "title": title, "subject": body.subject,
        "content": body.content.strip(), "tags": [t.strip() for t in body.tags if t.strip()][:8],
        "source": body.source, "createdAt": ts, "updatedAt": ts,
    }
    await store.hset_json(k_notes(uid), doc["id"], doc)
    await persistence.persist_note(uid, doc)
    await record_activity(uid, notes=1)
    return doc


@app.get("/api/notes/{note_id}")
async def notes_get(note_id: str, user: dict = Depends(get_current_user)) -> dict:
    return await get_note(user["id"], note_id)


@app.put("/api/notes/{note_id}")
async def notes_update(note_id: str, body: NoteUpdateIn, user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    note = await get_note(uid, note_id)
    if body.title is not None:
        title = body.title.strip()
        if not title:
            raise HTTPException(status_code=400, detail="笔记标题不能为空")
        note["title"] = title[:80]
    if body.subject is not None:
        if body.subject not in SUBJECT_NAMES:
            raise HTTPException(status_code=400, detail="学科参数不合法")
        note["subject"] = body.subject
    if body.content is not None:
        note["content"] = body.content.strip()
    if body.tags is not None:
        note["tags"] = [t.strip() for t in body.tags if t.strip()][:8]
    if body.source is not None:
        note["source"] = body.source
    note["updatedAt"] = now_iso()
    await store.hset_json(k_notes(uid), note_id, note)
    await persistence.persist_note(uid, note)
    return note


@app.delete("/api/notes/{note_id}")
async def notes_delete(note_id: str, user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    await get_note(uid, note_id)
    await store.r.hdel(k_notes(uid), note_id)
    await persistence.delete_note(uid, note_id)
    return {"deleted": True, "id": note_id}


# ================================================================== vocab

@app.get("/api/vocab")
async def vocab_list(status: str | None = None, q: str | None = None, user: dict = Depends(get_current_user)) -> dict:
    return await list_vocab(user["id"], status=status, q=q)


@app.post("/api/vocab")
async def vocab_add(body: VocabIn, user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    word = body.word.strip()
    if not word:
        raise HTTPException(status_code=400, detail="单词不能为空")
    info: dict[str, Any] = {
        "phonetic": body.phonetic or "", "pos": body.pos or "", "meaning": body.meaning or "",
        "example": body.example or "", "displayWord": word,
    }
    if not info["meaning"]:
        try:
            g = await catalog.glossary(word)
            if g.get("found"):
                info.update({k: g.get(k, "") for k in ("phonetic", "pos", "meaning", "example")})
        except HTTPException:
            pass
    if not info["meaning"]:
        fb = ai_engine.lookup_word_fallback(word)
        info.update({k: fb.get(k, "") for k in ("phonetic", "pos", "meaning", "example")})
    item = await add_or_update_vocab(uid, word, info, source=body.source or {"type": "manual", "title": "手动添加"})
    raw = await store.hgetall_json(k_vocab(uid))
    return {"item": item, "stats": vocab_stats(raw)}


@app.post("/api/vocab/review")
async def vocab_review(body: ReviewIn, user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    key = k_vocab(uid)
    w = body.word.strip().lower()
    item = await store.hget_json(key, w)
    if not item:
        raise HTTPException(status_code=404, detail="生词不存在")
    status = item.get("status", "生疏")
    if body.known:
        status = {"生疏": "熟悉", "熟悉": "掌握", "掌握": "掌握"}.get(status, "熟悉")
    else:
        status = {"生疏": "生疏", "熟悉": "生疏", "掌握": "熟悉"}.get(status, "生疏")
    item["status"] = status
    item["reviewCount"] = int(item.get("reviewCount", 0)) + 1
    item["lastReviewedAt"] = now_iso()
    await store.hset_json(key, w, item)
    await persistence.persist_vocab(uid, item)
    raw = await store.hgetall_json(key)
    return {"item": item, "stats": vocab_stats(raw)}


@app.patch("/api/vocab/{word}")
async def vocab_patch(word: str, body: VocabPatchIn, user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    key = k_vocab(uid)
    w = word.strip().lower()
    item = await store.hget_json(key, w)
    if not item:
        raise HTTPException(status_code=404, detail="生词不存在")
    if body.status is not None:
        if body.status not in VOCAB_STATUSES:
            raise HTTPException(status_code=400, detail="状态仅支持 生疏 / 熟悉 / 掌握")
        item["status"] = body.status
    for f in ("meaning", "phonetic", "example"):
        val = getattr(body, f)
        if val is not None:
            item[f] = val
    await store.hset_json(key, w, item)
    await persistence.persist_vocab(uid, item)
    raw = await store.hgetall_json(key)
    return {"item": item, "stats": vocab_stats(raw)}


@app.delete("/api/vocab/{word}")
async def vocab_delete(word: str, user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    key = k_vocab(uid)
    w = word.strip().lower()
    if not await store.r.hexists(key, w):
        raise HTTPException(status_code=404, detail="生词不存在")
    await store.r.hdel(key, w)
    await persistence.delete_vocab(uid, w)
    raw = await store.hgetall_json(key)
    return {"deleted": True, "word": w, "stats": vocab_stats(raw)}


# ================================================================== dashboard / plan

@app.get("/api/dashboard")
async def dashboard(user: dict = Depends(get_current_user)) -> dict:
    return await get_dashboard(user["id"], user)


@app.post("/api/dashboard/plan/toggle")
async def plan_toggle(body: PlanToggleIn, user: dict = Depends(get_current_user)) -> dict:
    uid = user["id"]
    plan = await store.get_json(k_plan(uid)) or []
    found = False
    for task in plan:
        if task.get("id") == body.taskId:
            task["done"] = not task.get("done")
            found = True
            break
    if not found:
        raise HTTPException(status_code=404, detail="计划任务不存在")
    await store.set_json(k_plan(uid), plan)
    return {"plan": plan}


# ================================================================== search

@app.get("/api/search")
async def global_search(q: str = Query(default=""), user: dict = Depends(get_current_user)) -> dict:
    query = q.strip()
    if not query:
        return {"query": "", "schools": [], "tracks": [], "videos": [], "papers": [], "notes": []}
    data = await catalog.search(query)
    notes = await list_notes(user["id"], q=query)
    subject_names = {"politics": "政治", "english": "英语二", "math": "数学二", "408": "408"}
    data["notes"] = [
        {"type": "note", "id": n["id"], "title": n["title"], "subtitle": f"笔记 · {subject_names.get(n.get('subject'), '其他')} · {n.get('updatedAt', '')[:10]}", "url": f"/notes?open={n['id']}"}
        for n in notes[:6]
    ]
    return data



# ================================================================== observability

WEB_VITAL_NAMES = {"LCP", "FCP", "CLS", "INP", "TTFB"}
_WEB_VITALS_KEY = "metrics:web_vitals"


async def _web_vitals_summary() -> list[dict]:
    out: list[dict] = []
    counts = await store.r.hgetall(f"{_WEB_VITALS_KEY}:count")
    for name in sorted(WEB_VITAL_NAMES):
        raw = await store.r.lrange(f"{_WEB_VITALS_KEY}:{name}", 0, 499)
        values = []
        for v in raw:
            try:
                values.append(float(v))
            except Exception:
                continue
        values.sort()
        if not values:
            continue

        def pct(p: float) -> float:
            idx = min(len(values) - 1, max(0, int(round((len(values) - 1) * p))))
            return round(values[idx], 3)

        out.append({
            "name": name, "count": int(counts.get(name, len(values))),
            "p50": pct(0.50), "p75": pct(0.75), "p95": pct(0.95),
            "samples": len(values),
        })
    return out


@app.post("/api/metrics/web-vitals")
async def ingest_web_vitals(body: WebVitalIn, request: Request) -> dict:
    """接收前端上报的 Web Vitals（LCP/FCP/CLS/INP/TTFB），用于首屏性能观测。"""
    await _rate_limit(request, "web_vitals", 120)
    name = body.name.strip().upper()
    if name not in WEB_VITAL_NAMES:
        raise HTTPException(status_code=400, detail="不支持的指标名称")
    value = max(0.0, min(float(body.value), 600000.0))
    pipe = store.r.pipeline()
    pipe.rpush(f"{_WEB_VITALS_KEY}:{name}", f"{value:.3f}")
    pipe.ltrim(f"{_WEB_VITALS_KEY}:{name}", -500, -1)
    pipe.hincrby(f"{_WEB_VITALS_KEY}:count", name, 1)
    await pipe.execute()
    metrics.inc(f"web_vitals_{name}_total")
    return {"accepted": True, "name": name}


@app.get("/api/metrics")
async def metrics_json(admin: dict = Depends(require_admin)) -> dict:
    snap = metrics.snapshot()
    snap["webVitals"] = await _web_vitals_summary()
    snap["sync"] = await persistence.outbox_stats()
    snap["rag"] = rag.index_stats()
    snap["ai"] = ai_observability.snapshot()
    return snap


@app.get("/api/metrics/prometheus")
async def metrics_prometheus(request: Request):
    key = request.headers.get("X-Internal-Key", "")
    if not settings.internal_key or not hmac.compare_digest(key, settings.internal_key):
        raise HTTPException(status_code=403, detail="需要内部采集密钥")
    return PlainTextResponse(metrics.prometheus_text(), media_type="text/plain; version=0.0.4")


# ================================================================== admin & RBAC

def _admin_user_brief(user: dict) -> dict:
    return {
        "id": user.get("id", ""), "studentId": user.get("studentId", ""), "name": user.get("name", ""),
        "school": user.get("school", ""), "email": user.get("email", ""),
        "role": user.get("role") or "user", "isDemo": bool(user.get("isDemo")),
        "createdAt": user.get("createdAt", ""), "updatedAt": user.get("updatedAt", ""),
        "targetSchoolName": user.get("targetSchoolName", ""),
    }


@app.get("/api/admin/overview")
async def admin_overview(admin: dict = Depends(require_admin)) -> dict:
    index_ids = [str(x) for x in await store.r.smembers("users:index")]
    admin_count = 0
    for uid in index_ids:
        u = await store.get_json(f"user:{uid}") or {}
        if (u.get("role") or "user") == "admin":
            admin_count += 1
    counts = await db.table_counts() if db.mysql_status().get("connected") else {}
    overrides = await content_admin.list_overrides()
    by_kind: dict[str, int] = defaultdict(int)
    for o in overrides:
        by_kind[o["kind"]] += 1
    snap = metrics.snapshot()
    return {
        "users": {"total": counts.get("users") or len(index_ids), "admins": admin_count},
        "data": {
            "mysql": counts,
            "redis": {
                "notes": sum([await store.r.hlen(k_notes(uid)) for uid in index_ids[:200]]),
                "vocab": sum([await store.r.hlen(k_vocab(uid)) for uid in index_ids[:200]]),
            },
            "sync": await persistence.outbox_stats(),
        },
        "content": {"overrides": len(overrides), "byKind": dict(by_kind)},
        "rag": rag.index_stats(),
        "ai": ai_observability.snapshot(recent_limit=8),
        "mysql": db.mysql_status(),
        "metrics": {"counters": snap["counters"], "routes": snap["routes"][:12], "uptimeSec": snap["uptimeSec"]},
        "webVitals": await _web_vitals_summary(),
        "recentAudit": await content_admin.list_audit(8),
    }


@app.get("/api/admin/users")
async def admin_users(q: str = "", role: str = "", limit: int = 100, admin: dict = Depends(require_admin)) -> dict:
    limit = max(1, min(limit, 200))
    rows: list[dict] = []
    if db.mysql_status().get("connected"):
        rows = await db.user_list(q.strip(), role.strip(), limit)
    if not rows:
        ids = sorted([str(x) for x in await store.r.smembers("users:index")])
        kw = q.strip().lower()
        for uid in ids:
            u = await load_user(uid)
            if not u:
                continue
            if kw and kw not in " ".join([u.get("studentId", ""), u.get("name", ""), u.get("school", "")]).lower():
                continue
            if role and (u.get("role") or "user") != role:
                continue
            rows.append(_admin_user_brief(u))
            if len(rows) >= limit:
                break
    for r in rows[:limit]:
        r["stats"] = {
            "notes": await store.r.hlen(k_notes(r["id"])),
            "vocab": await store.r.hlen(k_vocab(r["id"])),
        }
    return {"items": rows[:limit], "total": len(rows)}


@app.patch("/api/admin/users/{uid}")
async def admin_set_role(uid: str, body: AdminRoleIn, admin: dict = Depends(require_admin)) -> dict:
    role = body.role.strip()
    if role not in {"admin", "user"}:
        raise HTTPException(status_code=400, detail="role 仅支持 admin / user")
    if uid == admin.get("id") and role != "admin":
        raise HTTPException(status_code=400, detail="不能取消自己的管理员权限")
    target = await load_user(uid)
    if not target:
        raise HTTPException(status_code=404, detail="用户不存在")
    before = target.get("role") or "user"
    if before == role:
        return {"user": public_user(target), "changed": False}
    target["role"] = role
    target["updatedAt"] = now_iso()
    await save_user(target)
    await content_admin.record_audit(admin, "user.role.update", "user", uid, {"before": before, "after": role})
    return {"user": public_user(target), "changed": True}


@app.get("/api/admin/papers/{paper_id}")
async def admin_paper_detail(paper_id: str, admin: dict = Depends(require_admin)) -> dict:
    """管理员视角的试卷完整详情（含答案/解析与题目覆盖信息）。"""
    raw = await catalog._request(f"/api/papers/{paper_id}/full", internal=True)
    merged = await content_admin.apply_paper(raw) or {}
    overrides = await content_admin.list_overrides("question")
    prefix = f"{paper_id}:"
    q_ov = {o["targetId"][len(prefix):]: o for o in overrides if o["targetId"].startswith(prefix)}
    for q in merged.get("questions") or []:
        q["hasOverride"] = q["id"] in q_ov
        q["override"] = q_ov.get(q["id"])
    return merged


@app.get("/api/admin/overrides")
async def admin_overrides(kind: str | None = None, admin: dict = Depends(require_admin)) -> dict:
    if kind and kind not in content_admin.KINDS:
        raise HTTPException(status_code=400, detail="kind 仅支持 school / question / video")
    items = await content_admin.list_overrides(kind)
    return {"items": items, "total": len(items)}


@app.get("/api/admin/audit-logs")
async def admin_audit_logs(limit: int = 100, admin: dict = Depends(require_admin)) -> dict:
    items = await content_admin.list_audit(limit)
    return {"items": items, "total": len(items)}


async def _raw_school(school_id: str) -> dict:
    return await catalog._request(f"/api/schools/{school_id}")


@app.patch("/api/admin/schools/{school_id}")
async def admin_patch_school(school_id: str, body: AdminPatchIn, admin: dict = Depends(require_admin)) -> dict:
    try:
        patch = content_admin.validate_patch("school", body.patch, allow_empty=body.deleted)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    raw = await _raw_school(school_id)
    rec = await content_admin.save_override("school", school_id, patch, deleted=body.deleted, actor=admin)
    merged = await content_admin.apply_school(raw)
    await content_admin.record_audit(
        admin, "content.delete" if body.deleted else "content.update", "school", school_id,
        {"patch": patch, "deleted": body.deleted},
    )
    return {"school": merged, "override": rec}


@app.delete("/api/admin/schools/{school_id}/override")
async def admin_reset_school(school_id: str, admin: dict = Depends(require_admin)) -> dict:
    await content_admin.reset_override("school", school_id)
    await content_admin.record_audit(admin, "content.reset", "school", school_id, {})
    return {"reset": True, "schoolId": school_id}


@app.patch("/api/admin/papers/{paper_id}/questions/{question_id}")
async def admin_patch_question(paper_id: str, question_id: str, body: AdminPatchIn, admin: dict = Depends(require_admin)) -> dict:
    try:
        patch = content_admin.validate_patch("question", body.patch, allow_empty=body.deleted)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    raw = await catalog._request(f"/api/papers/{paper_id}/full", internal=True)
    if not any(q.get("id") == question_id for q in raw.get("questions") or []):
        raise HTTPException(status_code=404, detail="题目不存在")
    target_id = f"{paper_id}:{question_id}"
    rec = await content_admin.save_override("question", target_id, patch, deleted=body.deleted, actor=admin)
    merged_paper = await content_admin.apply_paper(raw) or {}
    merged_q = next((q for q in merged_paper.get("questions") or [] if q.get("id") == question_id), None)
    await content_admin.record_audit(
        admin, "content.delete" if body.deleted else "content.update", "question", target_id,
        {"patch": patch, "deleted": body.deleted},
    )
    return {"question": merged_q, "override": rec, "paperId": paper_id}


@app.delete("/api/admin/papers/{paper_id}/questions/{question_id}/override")
async def admin_reset_question(paper_id: str, question_id: str, admin: dict = Depends(require_admin)) -> dict:
    target_id = f"{paper_id}:{question_id}"
    await content_admin.reset_override("question", target_id)
    await content_admin.record_audit(admin, "content.reset", "question", target_id, {})
    return {"reset": True, "targetId": target_id}


@app.patch("/api/admin/videos/{video_id}")
async def admin_patch_video(video_id: str, body: AdminPatchIn, admin: dict = Depends(require_admin)) -> dict:
    try:
        patch = content_admin.validate_patch("video", body.patch, allow_empty=body.deleted)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    raw = await catalog._request(f"/api/videos/{video_id}")
    rec = await content_admin.save_override("video", video_id, patch, deleted=body.deleted, actor=admin)
    merged = await content_admin.apply_video(raw)
    await content_admin.record_audit(
        admin, "content.delete" if body.deleted else "content.update", "video", video_id,
        {"patch": patch, "deleted": body.deleted},
    )
    return {"video": merged, "override": rec}


@app.delete("/api/admin/videos/{video_id}/override")
async def admin_reset_video(video_id: str, admin: dict = Depends(require_admin)) -> dict:
    await content_admin.reset_override("video", video_id)
    await content_admin.record_audit(admin, "content.reset", "video", video_id, {})
    return {"reset": True, "videoId": video_id}


@app.post("/api/admin/rag/rebuild")
async def admin_rag_rebuild(admin: dict = Depends(require_admin)) -> dict:
    rag.invalidate()
    stats = await rag.warm(force=True)
    await content_admin.record_audit(admin, "rag.rebuild", "rag", "index", {"docs": stats.get("docs", 0)})
    return {"stats": stats}


@app.get("/api/admin/rag/query")
async def admin_rag_query(q: str, k: int = 5, admin: dict = Depends(require_admin)) -> dict:
    k = max(1, min(k, 10))
    docs = await rag.retrieve(q, k=k)
    return {"query": q, "items": docs, "stats": rag.index_stats()}


@app.post("/api/admin/sync/flush")
async def admin_sync_flush(admin: dict = Depends(require_admin)) -> dict:
    result = await persistence.flush_outbox()
    await content_admin.record_audit(admin, "sync.flush", "sync", "outbox", result)
    return {"result": result, "stats": await persistence.outbox_stats()}


@app.get("/api/admin/web-vitals")
async def admin_web_vitals(admin: dict = Depends(require_admin)) -> dict:
    return {"items": await _web_vitals_summary()}


@app.get("/api/admin/ai/observability")
async def admin_ai_observability(recent: int = 20, admin: dict = Depends(require_admin)) -> dict:
    """LLM 调用观测：成功率、降级、延迟、Token 用量、Prompt 版本与最近调用。"""
    limit = max(1, min(recent, 60))
    out = ai_observability.snapshot(recent_limit=limit)
    out["promptVersion"] = ai_engine.PROMPT_VERSION
    out["embedding"] = rag.embedding_summary()
    return out


@app.post("/api/admin/rag/eval")
async def admin_rag_eval(admin: dict = Depends(require_admin)) -> dict:
    """运行 RAG 检索评测集（Hit@k / MRR / 平均延迟），结果写入审计日志。"""
    report = await rag_eval.evaluate(k=5)
    summary = {k: v for k, v in report.items() if k != "rows"}
    await content_admin.record_audit(admin, "rag.eval", "rag", "default", summary)
    return report


# ================================================================== static SPA

if settings.static_dir.exists() and (settings.static_dir / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(settings.static_dir / "assets")), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_spa(full_path: str):
    if full_path.startswith("api/") or full_path == "api":
        return JSONResponse({"detail": "接口不存在"}, status_code=404)
    base = settings.static_dir.resolve()
    index_file = base / "index.html"
    if full_path:
        candidate = (base / full_path).resolve()
        try:
            candidate.relative_to(base)
            if candidate.is_file():
                return FileResponse(candidate)
        except ValueError:
            pass
    if index_file.exists():
        # index.html 不缓存，确保每次都加载最新的 chunk hash
        return FileResponse(index_file, headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
    return JSONResponse({
        "message": "前端尚未构建。请在 frontend 目录执行 npm install && npm run build，或将 STATIC_DIR 指向构建产物目录。",
        "api": "/docs",
    })
