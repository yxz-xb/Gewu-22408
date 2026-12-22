# -*- coding: utf-8 -*-
"""管理员账号引导。

管理员只有两个来源：.env 的 ADMIN_USERNAME / ADMIN_PASSWORD（启动时仅当账号不存在才创建），
以及命令行 `python -m app.create_admin <登录名>`。公开注册一律是普通用户。
"""
import hashlib
import logging
import re

from .auth import find_user_by_student_id, new_user_document, save_user
from .config import settings

logger = logging.getLogger("yantu.admin")

LOGIN_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{4,20}$")


def admin_uid(username: str) -> str:
    """同一登录名对应固定 id，数据丢失后重建仍能追溯审计记录。"""
    return "u_a" + hashlib.sha1(f"admin:{username}".encode("utf-8")).hexdigest()[:12]


async def create_admin(username: str, password: str, name: str = "") -> dict:
    username = (username or "").strip()
    if not LOGIN_NAME_RE.match(username):
        raise ValueError("管理员登录名需为 4—20 位字母、数字、连字符或下划线")
    if len(password or "") < 6:
        raise ValueError("密码至少 6 位")
    _, existing = await find_user_by_student_id(username)
    if existing:
        raise FileExistsError("该登录名已被占用")
    user = new_user_document(admin_uid(username), (name or "").strip() or settings.admin_name, username, "", password)
    user.update({"role": "admin", "bio": "", "isAdminAccount": True})
    await save_user(user)
    return user


async def ensure_admin_account() -> dict | None:
    """按 .env 引导管理员：仅当账号不存在时创建，不覆盖已有密码或角色。"""
    username, password = settings.admin_username, settings.admin_password
    if not username or not password:
        return None
    try:
        _, existing = await find_user_by_student_id(username)
        if existing:
            return existing
        user = await create_admin(username, password, settings.admin_name)
        logger.warning("已按 ADMIN_USERNAME 创建管理员账号：%s", username)
        return user
    except Exception as exc:  # noqa: BLE001
        logger.error("管理员引导账号创建失败：%s", exc)
        return None
