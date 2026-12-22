# -*- coding: utf-8 -*-
"""创建管理员账号。

用法（在 backend-python 目录下执行，需要 Redis 可用）：
    python -m app.create_admin <登录名> [--name 显示名] [--password 密码]
不传 --password 时交互式输入，避免密码留在命令历史里。
"""
import argparse
import asyncio
import getpass
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="创建格物 22408 管理员账号")
    parser.add_argument("username", help="管理员登录名（4—20 位字母、数字、连字符或下划线）")
    parser.add_argument("--name", default="管理员", help="显示名称")
    parser.add_argument("--password", default=None, help="密码（缺省交互输入）")
    args = parser.parse_args()

    password = args.password
    if password is None:
        password = getpass.getpass("设置管理员密码：")
        if password != getpass.getpass("再输入一次密码："):
            print("两次输入的密码不一致")
            return 1

    from .admin_bootstrap import create_admin

    try:
        user = asyncio.run(create_admin(args.username, password, args.name))
    except (ValueError, FileExistsError) as exc:
        print(f"创建失败：{exc}")
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"创建失败：无法连接数据存储（{exc}）")
        return 1
    print(f"管理员已创建：{user['studentId']}（{user['name']}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
