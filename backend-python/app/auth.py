# -*- coding: utf-8 -*-
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Header, HTTPException

from . import db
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


def create_token(uid: str) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=settings.jwt_expire_hours)
    payload = {"sub": uid, "exp": exp, "iat": datetime.now(timezone.utc)}
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str) -> str | None:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        return payload.get("sub")
    except Exception:
        return None


def public_user(user: dict) -> dict:
    out = {k: v for k, v in user.items() if k not in {"passwordHash", "salt"}}
    out["initial"] = (out.get("name") or "同学")[:1]
    return out


async def load_user(uid: str) -> dict | None:
    cached = await store.get_json(f"user:{uid}")
    if cached:
        return cached
    user = await db.user_get(uid)
    if user:
        await store.set_json(f"user:{uid}", user)
        await store.r.set(f"student:{user.get('studentId', '')}", uid)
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
    await store.set_json(f"user:{user['id']}", user)
    await store.r.set(f"student:{user.get('studentId', '')}", user["id"])
    await db.user_save(user)


async def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="请先登录")
    token = authorization.split(" ", 1)[1].strip()
    uid = decode_token(token)
    if not uid:
        raise HTTPException(status_code=401, detail="登录状态已失效，请重新登录")
    user = await load_user(uid)
    if not user:
        raise HTTPException(status_code=401, detail="用户不存在，请重新登录")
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
        "isDemo": is_demo,
        "createdAt": now_iso(),
        "updatedAt": now_iso(),
    }
