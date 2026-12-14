"""数据层：SQLAlchemy async engine + ORM 模型
表结构对应前端学习档案：用户 / 词库 / 作答流水 / 错题本 / 学习会话"""
from datetime import datetime
import os
import re
import shutil

from sqlalchemy import (JSON, Boolean, DateTime, Float, ForeignKey, Integer,
                        String, Text, UniqueConstraint, func)
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from .config import settings

# 品牌改名：旧 SQLite 文件 → 新文件（复制保留旧库用于回滚；新库已存在则直接用新库）
def _migrate_sqlite_brand():
    old_name = "lingua" + "de.db"
    new_name = "lingguang.db"
    url = settings.database_url
    if "sqlite" not in url or old_name not in url:
        return
    new_url = url.replace(old_name, new_name)
    try:
        path = re.sub(r"^sqlite(?:\+\w+)?:///", "", new_url)
        old_path = path.replace(new_name, old_name)
        if not os.path.exists(path) and os.path.exists(old_path):
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            shutil.copy2(old_path, path)
        settings.database_url = new_url
    except OSError:
        # 复制失败时保留旧 URL，服务仍可用；部署清单会要求人工迁移
        pass


_migrate_sqlite_brand()

# 2026-11-18 修复 M17：连接池/回收/预 ping 显式配置。
# 旧默认（pool_size=5, max_overflow=10, 无 pre_ping/recycle）在 RDS 上会因连接被
# 中间件静默断开而 500；AuthGate 每请求还会再开一个 session，并发下连接容易耗尽。
engine = create_async_engine(
    settings.database_url, echo=False,
    pool_pre_ping=True, pool_recycle=1800, pool_timeout=10,
    **({} if settings.database_url.startswith("sqlite") else {"pool_size": 10, "max_overflow": 20}),
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    open_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)  # 前端生成的设备标识
    name: Mapped[str] = mapped_column(String(64), default="学习者")
    exam: Mapped[str] = mapped_column(String(16), default="TestDaF")
    level: Mapped[str] = mapped_column(String(8), default="B1")
    daily_min: Mapped[int] = mapped_column(Integer, default=30)
    ability: Mapped[dict] = mapped_column(JSON, default=dict)      # 六维能力画像
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class Word(Base):
    """题库：A1–B1 德语词汇（含例句），由 scripts/import_lexicon.py 从前端 JSON 导入"""
    __tablename__ = "words"
    id: Mapped[int] = mapped_column(primary_key=True)
    de: Mapped[str] = mapped_column(String(64), index=True)
    art: Mapped[str] = mapped_column(String(8), default="-")
    zh: Mapped[str] = mapped_column(String(128))
    pos: Mapped[str] = mapped_column(String(12), default="n")
    level: Mapped[str] = mapped_column(String(4), index=True)      # A1/A2/B1/B2
    example: Mapped[str] = mapped_column(Text, default="")
    example_zh: Mapped[str] = mapped_column(Text, default="")
    # 与前端 LD_LEX 字段对齐（2026-11-18）：内容审校状态 / 语体 / 词形 / 音频
    qa: Mapped[str] = mapped_column(String(8), default="human")    # human / ai / machine
    reg: Mapped[str] = mapped_column(String(16), default="")       # neutral / colloquial / vulgar
    form_of: Mapped[str] = mapped_column(String(64), default="")   # 原形（复数/分词）
    audio: Mapped[str] = mapped_column(String(255), default="")    # 音频路径或 URL


class AnswerLog(Base):
    """逐题作答流水：驱动自适应引擎与学情分析"""
    __tablename__ = "answer_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    module: Mapped[str] = mapped_column(String(24))                # vocab/grammar/chat/speech/interview...
    item: Mapped[str] = mapped_column(String(128), default="")
    ok: Mapped[bool] = mapped_column(Boolean)
    ms: Mapped[int] = mapped_column(Integer, default=0)            # 作答耗时
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    # 2026-11-18：轮次关联与能力域提到列上（原先 ability 只存在 detail 里，按能力查询要解 JSON）
    round_id: Mapped[str] = mapped_column(String(40), default="", index=True)
    ability: Mapped[str] = mapped_column(String(16), default="")
    event_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    __table_args__ = (
        UniqueConstraint("user_id", "event_id", name="uq_answer_logs_user_event"),
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)


class WrongItem(Base):
    __tablename__ = "wrong_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    module: Mapped[str] = mapped_column(String(24))
    type: Mapped[str] = mapped_column(String(24), default="综合")
    wrong: Mapped[str] = mapped_column(Text)
    right: Mapped[str] = mapped_column(Text, default="")
    why: Mapped[str] = mapped_column(Text, default="")
    times: Mapped[int] = mapped_column(Integer, default=0)
    mastered: Mapped[bool] = mapped_column(Boolean, default=False)
    # 2026-11-18：题源与轮次，用于区分「原创题 / 真题结构题 / 拍照批改 / 听写」
    source_exam: Mapped[str] = mapped_column(String(24), default="")
    round_id: Mapped[str] = mapped_column(String(40), default="", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class StudySession(Base):
    __tablename__ = "study_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    module: Mapped[str] = mapped_column(String(24))
    ms: Mapped[int] = mapped_column(Integer, default=0)
    count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class SyncSnapshot(Base):
    """云端学习快照：每设备一份，POST /api/sync upsert，GET /api/sync 拉取恢复"""
    __tablename__ = "sync_snapshots"
    id: Mapped[int] = mapped_column(primary_key=True)
    open_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class Account(Base):
    """站点账号：登录凭证 + 稳定的 open_id（换设备也能接回原学习数据）"""
    __tablename__ = "accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    open_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    # 入学诊断是否已完成：以服务端为准，避免换浏览器/换账号跳过测试
    diagnosed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AuthSession(Base):
    """登录会话：随机 token 存库，通过 HttpOnly Cookie 下发，过期自动失效"""
    __tablename__ = "sessions"
    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class WaitlistEntry(Base):
    """等待名单（2026-12-07）：结果页留下的邮箱，应用开放时发一次通知。

    只有邮箱、退订凭证、登记时间三项。**不要**往这张表加 open_id / 账号外键 / IP / 学习数据：
    站点承诺等待名单不与学习数据关联（方法页第五节）。退订即删除整行。
    """
    __tablename__ = "waitlist"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)   # 退订凭证
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AppSetting(Base):
    """站点级配置（管理员面板写入），启动时覆盖 config.settings 单例"""
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(48), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class RoundProgress(Base):
    """单词练习「本轮进度」（2026-11-18）：中途退出可续、主动放弃可回滚。

    以前轮次只存在前端 localStorage 里，换设备就没了；现在按 (open_id, module, round_id)
    存一份云端副本，走 /api/sync/round 读写，不混进全量快照（那是低频大对象）。
    payload 里带 snapshot：本轮开始前的 cards/fsrs/notes 增量，回滚时按词还原。
    """
    __tablename__ = "round_progress"
    id: Mapped[int] = mapped_column(primary_key=True)
    open_id: Mapped[str] = mapped_column(String(64), index=True)
    round_id: Mapped[str] = mapped_column(String(40))
    module: Mapped[str] = mapped_column(String(24), default="vocab")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class ExamPaper(Base):
    """考试结构：对应前端 LD_EXAM_PLAN.exams（12 个考试）"""
    __tablename__ = "exam_papers"
    exam_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    provider: Mapped[str] = mapped_column(String(64), default="")
    level_code: Mapped[str] = mapped_column(String(8), default="")
    official_wordlist: Mapped[bool] = mapped_column(Boolean, default=False)
    url: Mapped[str] = mapped_column(String(255), default="")
    # 通过标准（对应 LD_EXAM_PLAN.pass）：{criteria_zh, note}
    pass_criteria: Mapped[dict] = mapped_column(JSON, default=dict)


class ExamTask(Base):
    """考试模块：对应 LD_EXAM_PLAN.tasks（48 条）"""
    __tablename__ = "exam_tasks"
    task_id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[str] = mapped_column(String(32), index=True)
    module: Mapped[str] = mapped_column(String(24))       # Lesen / Hören / Schreiben / Sprechen
    part: Mapped[str] = mapped_column(String(32), default="")
    minutes: Mapped[int] = mapped_column(Integer, default=0)
    items: Mapped[int] = mapped_column(Integer, default=0)
    task_type: Mapped[str] = mapped_column(String(64), default="")
    description_zh: Mapped[str] = mapped_column(Text, default="")


class ExamItem(Base):
    """原创题（2026-11-18）：按 exam_id + task_id + module 组织。

    source_type 明确区分 original（原创）/ past-paper（有授权真题）/ photo（拍照识别），
    页面上必须按这个字段显示来源，不得把原创题写成真题。
    """
    __tablename__ = "exam_items"
    item_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    exam_id: Mapped[str] = mapped_column(String(32), index=True)
    task_id: Mapped[int] = mapped_column(Integer, index=True)
    module: Mapped[str] = mapped_column(String(24), index=True)
    type: Mapped[str] = mapped_column(String(32))          # B3 题型 id
    stem: Mapped[str] = mapped_column(Text, default="")
    options: Mapped[dict] = mapped_column(JSON, default=dict)
    answer: Mapped[str] = mapped_column(Text, default="")
    why_zh: Mapped[str] = mapped_column(Text, default="")
    source_type: Mapped[str] = mapped_column(String(16), default="original")
    level: Mapped[str] = mapped_column(String(8), default="")


# 轻量迁移清单：create_all 只建新表，不会给已存在的表补列。
# (表名, [(列名, 列定义)])；缺列才 ALTER，幂等。
_ADD_COLUMNS = [
    ("accounts", [("diagnosed", "BOOLEAN DEFAULT 0")]),
    ("words", [("qa", "VARCHAR(8) DEFAULT 'human'"), ("reg", "VARCHAR(16) DEFAULT ''"),
               ("form_of", "VARCHAR(64) DEFAULT ''"), ("audio", "VARCHAR(255) DEFAULT ''")]),
    ("answer_logs", [("round_id", "VARCHAR(40) DEFAULT ''"), ("ability", "VARCHAR(16) DEFAULT ''"),
                     ("event_id", "VARCHAR(80)")]),
    ("wrong_items", [("source_exam", "VARCHAR(24) DEFAULT ''"), ("round_id", "VARCHAR(40) DEFAULT ''")]),
]


def _migrate(conn):
    """轻量迁移：给已存在的表补列。SQLite 用 PRAGMA 探列；其它后端用 ADD COLUMN IF NOT EXISTS。"""
    is_sqlite = conn.dialect.name == "sqlite"
    for table, cols in _ADD_COLUMNS:
        if is_sqlite:
            try:
                rows = conn.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()
            except Exception:
                rows = []
            if rows:
                existing = {r[1] for r in rows}
                for name, decl in cols:
                    if name in existing:
                        continue
                    try:
                        conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")
                    except Exception:
                        pass
                continue
        # 非 SQLite（或 SQLite 无表信息）：使用 PostgreSQL 支持的幂等写法
        for name, decl in cols:
            try:
                conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {name} {decl}")
            except Exception:
                pass
    try:
        conn.exec_driver_sql(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_answer_logs_user_event "
            "ON answer_logs(user_id, event_id) WHERE event_id IS NOT NULL"
        )
    except Exception:
        pass


async def init_db():
    # 建表与轻量迁移分开事务：PostgreSQL 上迁移语句失败不会回滚已建的表。
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with engine.begin() as conn:
        await conn.run_sync(_migrate)
