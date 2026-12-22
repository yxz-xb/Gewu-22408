# -*- coding: utf-8 -*-
import asyncio
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, Header, HTTPException

from . import db, persistence
from .config import settings
from .store import store
from .utils import now_iso

PBKDF2_ROUNDS = 120_000


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ROUNDS)
    return digest.hex(), salt


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    actual, _ = hash_password(password, salt)
    return hmac.compare_digest(actual, expected_hash)


# 账号不存在时也走一次相同的哈希计算，避免用响应时间探测学号是否已注册
_DUMMY_HASH, _DUMMY_SALT = hash_password(secrets.token_urlsafe(24))


async def hash_password_async(password: str) -> tuple[str, str]:
    return await asyncio.to_thread(hash_password, password)


async def verify_password_async(password: str, salt: str, expected_hash: str) -> bool:
    """PBKDF2 约耗时几十毫秒，放到线程里执行以免阻塞事件循环。"""
    if not salt or not expected_hash:
        # 账号不存在：做一次等量计算，保持响应时间一致
        await asyncio.to_thread(verify_password, password, _DUMMY_SALT, _DUMMY_HASH)
        return False
    return await asyncio.to_thread(verify_password, password, salt, expected_hash)


def create_token(uid: str, token_version: int = 0) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=settings.jwt_expire_hours)
    payload = {"sub": uid, "tv": int(token_version or 0), "exp": exp, "iat": datetime.now(timezone.utc)}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except Exception:
        return None


# 不应下发给客户端的内部字段
PRIVATE_FIELDS = {"passwordHash", "salt", "tokenVersion", "wechatOpenid"}


def public_user(user: dict) -> dict:
    out = {k: v for k, v in user.items() if k not in PRIVATE_FIELDS}
    out["role"] = out.get("role") or "user"
    out["initial"] = (out.get("name") or "同学")[:1]
    out["wechatBound"] = bool(user.get("wechatOpenid"))
    return out


def is_admin(user: dict | None) -> bool:
    return bool(user and user.get("role") == "admin")


async def load_user(uid: str) -> dict | None:
    cached = await store.get_json(f"user:{uid}")
    if cached:
        if not cached.get("role"):
            cached["role"] = "user"
        return cached
    user = await db.user_get(uid)
    if user:
        user.setdefault("role", "user")
        await store.set_json(f"user:{uid}", user)
        await store.r.set(f"student:{user.get('studentId', '')}", uid)
        await store.r.sadd("users:index", uid)
        if user.get("wechatOpenid"):
            await store.r.set(f"wechat:{user['wechatOpenid']}", uid)
    return user


async def find_user_by_student_id(student_id: str) -> tuple[str, dict] | tuple[None, None]:
    uid = await store.r.get(f"student:{student_id}")
    if uid:
        user = await load_user(uid)
        if user:
            return uid, user
    user = await db.user_get_by_student(student_id)
    if user:
        await store.set_json(f"user:{user['id']}", user)
        await store.r.set(f"student:{student_id}", user["id"])
        return user["id"], user
    return None, None


async def save_user(user: dict) -> None:
    user.setdefault("role", "user")
    await store.set_json(f"user:{user['id']}", user)
    await store.r.set(f"student:{user.get('studentId', '')}", user["id"])
    await store.r.sadd("users:index", user["id"])
    if user.get("wechatOpenid"):
        await store.r.set(f"wechat:{user['wechatOpenid']}", user["id"])
    await persistence.persist_user(user)


async def bump_token_version(uid: str) -> int:
    """令牌版本 +1，该用户所有已签发的 token 立即失效。"""
    user = await load_user(uid)
    if not user:
        return 0
    user["tokenVersion"] = int(user.get("tokenVersion") or 0) + 1
    user["updatedAt"] = now_iso()
    await save_user(user)
    return user["tokenVersion"]


async def set_user_password(user: dict, new_password: str) -> dict:
    """修改密码并吊销旧 token。"""
    user["passwordHash"], user["salt"] = await hash_password_async(new_password)
    user["tokenVersion"] = int(user.get("tokenVersion") or 0) + 1
    user["updatedAt"] = now_iso()
    await save_user(user)
    return user


async def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="请先登录")
    token = authorization.split(" ", 1)[1].strip()
    claims = decode_token(token)
    uid = claims.get("sub") if claims else None
    if not uid:
        raise HTTPException(status_code=401, detail="登录状态已失效，请重新登录")
    user = await load_user(uid)
    if not user:
        raise HTTPException(status_code=401, detail="用户不存在，请重新登录")
    if int(claims.get("tv") or 0) != int(user.get("tokenVersion") or 0):
        raise HTTPException(status_code=401, detail="登录状态已失效，请重新登录")
    if user.get("disabled"):
        raise HTTPException(status_code=403, detail="账号已被停用，如有疑问请联系管理员")
    return user


async def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if not is_admin(user):
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user


def new_user_document(
    uid: str,
    name: str,
    student_id: str,
    school: str,
    password: str,
    *,
    email: str = "",
    is_demo: bool = False,
) -> dict:
    pwd_hash, salt = hash_password(password)
    return {
        "id": uid,
        "name": name,
        "studentId": student_id,
        "school": school,
        "email": email.lower(),
        "passwordHash": pwd_hash,
        "salt": salt,
        "avatarColor": "#C9502C",
        "bio": "正在备考 22408，一步一个脚印。",
        "targetSchoolId": "",
        "targetSchoolName": "",
        "targetMajor": "计算机技术（085404）",
        "examYear": 2028,
        "examDate": "2027-12-25",
        "dailyGoalMinutes": 300,
        "weeklyGoalQuestions": 120,
        "preferences": {"emailReminder": True, "sound": False, "showTimer": True},
        # 公开注册一律是普通用户；管理员只能经 .env 引导账号或 CLI 创建
        "role": "user",
        "tokenVersion": 0,
        "isDemo": is_demo,
        "createdAt": now_iso(),
        "updatedAt": now_iso(),
    }
