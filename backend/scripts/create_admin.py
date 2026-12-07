"""创建或提升站点管理员（2026-11-18 修复 S1 后的唯一管理员入口）。

背景：注册接口不再因为"用户名等于 LINGUANG_ADMIN_USER"就授予管理员 ——
那会让默认部署下第一个访客直接拿到站点密钥的读写权。管理员必须显式创建。

用法（在仓库根执行，数据库地址沿用 LINGUANG_DATABASE_URL，默认 ./lingguang.db）：
  python backend/scripts/create_admin.py --username owner --password '至少8位'
  python backend/scripts/create_admin.py --username owner --password '新密码' --reset-password
  python backend/scripts/create_admin.py --username owner --password '...' --demote

--reset-password 会同时把该账号的 is_admin 置为 True；--demote 只撤销管理员，不改密码。
"""
import argparse
import asyncio
import os
import secrets
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sqlalchemy import select  # noqa: E402

from app.models import Account, SessionLocal, init_db  # noqa: E402
from app.security import hash_password  # noqa: E402


async def main(username: str, password: str, reset_password: bool, demote: bool) -> int:
    """返回码：0 成功 / 1 账号不存在 / 2 参数不合法。"""
    await init_db()
    async with SessionLocal() as db:
        acc = (await db.execute(
            select(Account).where(Account.username == username))).scalar_one_or_none()

        if demote:
            if not acc:
                print("账号不存在：%s" % username, file=sys.stderr)
                return 1
            acc.is_admin = False
            await db.commit()
            print("已撤销管理员：%s（open_id=%s）" % (username, acc.open_id))
            return 0

        if acc:
            # 已存在的账号：默认不改密码，只有 --reset-password 才需要新密码
            if reset_password:
                if len(password) < 8:
                    print("密码至少 8 位", file=sys.stderr)
                    return 2
                acc.password_hash = hash_password(password)
            acc.is_admin = True
            await db.commit()
            print("已提升为管理员：%s（open_id=%s，密码%s）"
                  % (username, acc.open_id, "已重置" if reset_password else "未改动"))
            return 0

        # 新账号：必须有密码
        if len(password) < 8:
            print("创建管理员必须提供至少 8 位的 --password", file=sys.stderr)
            return 2
        acc = Account(username=username, password_hash=hash_password(password),
                      is_admin=True, open_id="u" + secrets.token_hex(8))
        db.add(acc)
        await db.commit()
        print("已创建管理员：%s（open_id=%s）" % (username, acc.open_id))
        return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="创建 / 提升 / 撤销 Lingguang 管理员")
    p.add_argument("--username", required=True)
    p.add_argument("--password", default="")
    p.add_argument("--reset-password", action="store_true", help="同时把该账号密码改成 --password")
    p.add_argument("--demote", action="store_true", help="撤销管理员（不需要 --password）")
    a = p.parse_args()
    raise SystemExit(asyncio.run(main(a.username, a.password, a.reset_password, a.demote)))