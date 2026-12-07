"""业务路由：同步 / 队列 / 作答 / 错题 / 统计"""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from . import cache
from .models import (Account, AnswerLog, ExamPaper, ExamTask, RoundProgress, StudySession,
                     SyncSnapshot, User, WrongItem)
from .schemas import AnswerIn, RoundSyncIn, SyncPayload
from .security import account_from_request

router = APIRouter(prefix="/api", tags=["core"])


def _legacy_event_key(rec: dict) -> str:
    raw = "|".join(str(rec.get(k, "")) for k in ("t", "type", "item", "roundId", "ms", "ok"))
    return "legacy:" + hashlib.sha256(raw.encode()).hexdigest()


def _snapshot_revision(snap: SyncSnapshot) -> str:
    if isinstance(snap.data, dict) and snap.data.get("_cloudRev"):
        return str(snap.data["_cloudRev"])
    return "legacy:" + snap.updated_at.isoformat() if snap.updated_at else ""


async def get_db():
    from .models import SessionLocal
    async with SessionLocal() as s:
        yield s


def _safe_ms(v) -> int:
    """作答耗时转 int（2026-11-18 修复 M11）：脏数据不再 500，按 0 处理并截断。"""
    try:
        return max(0, min(int(v), 3_600_000))
    except (TypeError, ValueError):
        return 0


async def owner_open_id(request: Request, claimed: str, db: AsyncSession) -> str:
    """已登录时以账号的 open_id 为准，避免客户端传别人的 id 越权读写"""
    acc = await account_from_request(request, db)
    return acc.open_id if acc else claimed


async def get_or_create_user(db: AsyncSession, open_id: str, profile: dict | None = None) -> User:
    u = (await db.execute(select(User).where(User.open_id == open_id))).scalar_one_or_none()
    if not u:
        u = User(open_id=open_id)
        db.add(u)
    if profile:
        for k in ("name", "exam", "level", "daily_min"):
            if k in profile:
                setattr(u, k, profile[k])
        if profile.get("ability"):
            u.ability = profile["ability"]
    # 2026-11-18 修复 M10：不再中途 commit —— 调用方在全部写入完成后统一 commit，
    # 否则 POST /api/sync 的"拒绝空快照"分支之前就留下了半成品。
    await db.flush()
    return u


# ---------- 数据同步（前端「同步到学习云」） ----------
@router.post("/sync")
async def sync(payload: SyncPayload, request: Request, db: AsyncSession = Depends(get_db)):
    open_id = await owner_open_id(request, payload.open_id, db)
    user = await get_or_create_user(db, open_id, payload.profile)
    insert = sqlite_insert if db.bind.dialect.name == "sqlite" else pg_insert
    n = 0
    for rec in payload.log[-500:]:
        event_id = str(rec.get("eventId") or _legacy_event_key(rec))[:80]
        stmt = insert(AnswerLog).values(
            user_id=user.id, event_id=event_id,
            module=str(rec.get("type", "unknown"))[:24],
            item=str(rec.get("item", ""))[:120], ok=bool(rec.get("ok")),
            ms=_safe_ms(rec.get("ms")), detail=rec,
            round_id=str(rec.get("roundId", ""))[:40],
            ability=str(rec.get("ability", ""))[:16],
        ).on_conflict_do_nothing()
        result = await db.execute(stmt)
        if result.rowcount:
            n += 1
    revision = ""
    if payload.snapshot:
        snap = (await db.execute(
            select(SyncSnapshot).where(SyncSnapshot.open_id == open_id))).scalar_one_or_none()
        if snap:
            expected = payload.base_revision.strip()
            current = _snapshot_revision(snap)
            if expected and current and expected != current:
                await db.rollback()
                raise HTTPException(409, "云端快照已更新，请重新合并后同步")
            incoming = dict(payload.snapshot)
            existing = snap.data if isinstance(snap.data, dict) else {}

            def _has_progress(data: dict) -> bool:
                if not data:
                    return False
                if data.get("diagnosed") or int(data.get("xp") or 0) > 0:
                    return True
                if isinstance(data.get("cards"), dict) and data["cards"]:
                    return True
                if isinstance(data.get("log"), list) and data["log"]:
                    return True
                if isinstance(data.get("wordbank"), list) and data["wordbank"]:
                    return True
                if isinstance(data.get("wrong"), list) and data["wrong"]:
                    return True
                return False

            if _has_progress(existing) and not _has_progress(incoming):
                await db.commit()
                return {
                    "ok": False,
                    "detail": "已拒绝空快照覆盖云端学习进度：请先在新设备上用「从云端恢复」拉取，再同步。",
                    "open_id": open_id,
                }
            revision = secrets.token_hex(16)
            incoming["_cloudRev"] = revision
            snap.data = incoming
        else:
            revision = secrets.token_hex(16)
            incoming = dict(payload.snapshot)
            incoming["_cloudRev"] = revision
            db.add(SyncSnapshot(open_id=open_id, data=incoming))
    await db.commit()
    await cache.set(f"profile:{open_id}",
                    {"ability": payload.ability, "profile": payload.profile}, 86400)
    return {"ok": True, "user_id": user.id, "imported": n, "open_id": open_id,
            "revision": revision}


@router.get("/sync")
async def pull_sync(request: Request, open_id: str = Query(min_length=6, max_length=64),
                    db: AsyncSession = Depends(get_db)):
    """拉取最近一次同步快照（前端「从云端恢复」）"""
    open_id = await owner_open_id(request, open_id, db)
    snap = (await db.execute(
        select(SyncSnapshot).where(SyncSnapshot.open_id == open_id))).scalar_one_or_none()
    if not snap:
        raise HTTPException(404, "云端暂无该设备的学习快照，请先在其他设备执行同步")
    revision = _snapshot_revision(snap)
    data = dict(snap.data) if isinstance(snap.data, dict) else {}
    data["_cloudRev"] = revision
    return {"ok": True, "open_id": open_id, "snapshot": data, "revision": revision,
            "updated_at": snap.updated_at.isoformat() if snap.updated_at else None}


# ---------- 考试结构（2026-11-18）：12 个考试 / 48 条模块，前端离线回退到 exam-plan.js ----------
@router.get("/exam-plan")
async def exam_plan(db: AsyncSession = Depends(get_db)):
    """考试结构 + 各模块时长题量 + 通过标准。

    只给结构，不给题目：题目在 exam_items（按 source_type 标原创/授权真题）。
    库里没数据时返回空数组，前端会回退到内置的 src/data/exam-plan.js。
    """
    papers = (await db.execute(select(ExamPaper).order_by(ExamPaper.exam_id))).scalars().all()
    tasks = (await db.execute(select(ExamTask).order_by(ExamTask.task_id))).scalars().all()
    by_exam: dict[str, list] = {}
    for t in tasks:
        by_exam.setdefault(t.exam_id, []).append({
            "task_id": t.task_id, "module": t.module, "part": t.part,
            "minutes": t.minutes, "items": t.items,
            "task_type": t.task_type, "description_zh": t.description_zh,
        })
    return {
        "ok": True,
        "exams": [{
            "exam_id": p.exam_id, "name": p.name, "provider": p.provider,
            "level_code": p.level_code, "official_wordlist": p.official_wordlist,
            "url": p.url, "pass": p.pass_criteria or {},
            "tasks": by_exam.get(p.exam_id, []),
        } for p in papers],
        "task_count": len(tasks),
    }


# ---------- 单词轮次进度（2026-11-18） ----------
@router.post("/sync/round")
async def push_round(payload: RoundSyncIn, request: Request, db: AsyncSession = Depends(get_db)):
    """upsert 本轮进度（含回滚快照）。按 (open_id, module, round_id) 唯一。"""
    open_id = await owner_open_id(request, payload.open_id, db)
    row = (await db.execute(select(RoundProgress).where(
        RoundProgress.open_id == open_id,
        RoundProgress.module == payload.module,
        RoundProgress.round_id == payload.round_id))).scalar_one_or_none()
    if row:
        row.payload = payload.payload
    else:
        db.add(RoundProgress(open_id=open_id, module=payload.module,
                             round_id=payload.round_id, payload=payload.payload))
    await db.commit()
    return {"ok": True, "open_id": open_id, "round_id": payload.round_id}


@router.get("/sync/round")
async def pull_round(request: Request, open_id: str = Query(min_length=6, max_length=64),
                     module: str = Query(default="vocab", max_length=24),
                     db: AsyncSession = Depends(get_db)):
    """拉取某模块当前未完成的轮次；没有则 404（前端从第 1 张开始）。"""
    open_id = await owner_open_id(request, open_id, db)
    stmt = (select(RoundProgress)
            .where(RoundProgress.open_id == open_id, RoundProgress.module == module)
            .order_by(RoundProgress.updated_at.desc()))
    row = (await db.execute(stmt)).scalars().first()
    if not row:
        raise HTTPException(404, "该模块暂无进行中的轮次")
    return {"ok": True, "open_id": open_id, "round_id": row.round_id,
            "module": row.module, "payload": row.payload,
            "updated_at": row.updated_at.isoformat() if row.updated_at else None}


@router.delete("/sync/round")
async def drop_round(request: Request, open_id: str = Query(min_length=6, max_length=64),
                     module: str = Query(default="vocab", max_length=24),
                     round_id: str = Query(default="", max_length=40),
                     db: AsyncSession = Depends(get_db)):
    """清空轮次：放弃回滚成功后调用；round_id 为空则清掉该模块全部轮次。"""
    open_id = await owner_open_id(request, open_id, db)
    stmt = select(RoundProgress).where(RoundProgress.open_id == open_id,
                                       RoundProgress.module == module)
    if round_id:
        stmt = stmt.where(RoundProgress.round_id == round_id)
    rows = (await db.execute(stmt)).scalars().all()
    for r in rows:
        await db.delete(r)
    await db.commit()
    return {"ok": True, "removed": len(rows)}


@router.delete("/sync")
async def drop_sync(request: Request, open_id: str = Query(min_length=6, max_length=64),
                    db: AsyncSession = Depends(get_db)):
    """清空该账号的云端档案（前端「清空重置」调用），使入学诊断可以重新进行"""
    open_id = await owner_open_id(request, open_id, db)
    account = (await db.execute(select(Account).where(Account.open_id == open_id))).scalar_one_or_none()
    if account:
        account.diagnosed = False
    user = (await db.execute(select(User).where(User.open_id == open_id))).scalar_one_or_none()
    if user:
        for model in (AnswerLog, WrongItem, StudySession):
            await db.execute(model.__table__.delete().where(model.user_id == user.id))
        await db.delete(user)
    await db.execute(SyncSnapshot.__table__.delete().where(SyncSnapshot.open_id == open_id))
    # 2026-11-18 修复 M2：轮次进度（含词卡快照）同属该账号的云端档案，必须一起清，
    # 否则"清空重置"后换设备登录仍能拉回旧轮次。
    await db.execute(RoundProgress.__table__.delete().where(RoundProgress.open_id == open_id))
    await cache.delete("profile:" + open_id)
    await db.commit()
    return {"ok": True, "cleared": open_id}


# ---------- 题库 / 自适应队列 ----------
@router.get("/queue")
async def queue(request: Request, open_id: str = Query(...),
                size: int = Query(20, ge=1, le=100),
                db: AsyncSession = Depends(get_db)):
    from .models import Word
    open_id = await owner_open_id(request, open_id, db)
    user = await get_or_create_user(db, open_id)
    # 简化版调度：优先返回低等级高频词，真实 SM-2 调度在前端引擎完成（离线优先架构）
    rows = (await db.execute(select(Word).order_by(Word.level, Word.id).limit(size))).scalars().all()
    return {"user_id": user.id, "items": [
        {"de": w.de, "art": w.art, "zh": w.zh, "pos": w.pos, "lv": w.level,
         "ex": w.example, "exzh": w.example_zh} for w in rows]}


# ---------- 作答上报 ----------
@router.post("/answer")
async def answer(rec: AnswerIn, request: Request, db: AsyncSession = Depends(get_db)):
    open_id = await owner_open_id(request, rec.open_id, db)
    user = await get_or_create_user(db, open_id)
    db.add(AnswerLog(user_id=user.id, module=rec.module, item=rec.item[:120],
                     ok=rec.ok, ms=rec.ms, detail=rec.detail))
    await db.commit()
    return {"ok": True}


# ---------- 错题 ----------
@router.post("/wrong")
async def add_wrong(request: Request, open_id: str = Query(...), item: dict = {}, db: AsyncSession = Depends(get_db)):
    open_id = await owner_open_id(request, open_id, db)
    user = await get_or_create_user(db, open_id)
    module = item.get("module", "unknown")
    type_ = item.get("type", "综合")
    wrong = item.get("wrong", "")
    # 同源错题合并计数:已有未掌握记录则 times+1,避免重复堆积
    exist = (await db.execute(
        select(WrongItem).where(WrongItem.user_id == user.id,
                                WrongItem.module == module,
                                WrongItem.type == type_,
                                WrongItem.wrong == wrong,
                                WrongItem.mastered.is_(False))
        .order_by(WrongItem.id.desc()).limit(1))).scalar_one_or_none()
    if exist:
        exist.times += 1
        if item.get("right"):
            exist.right = item["right"]
        if item.get("why"):
            exist.why = item["why"]
        w = exist
    else:
        w = WrongItem(user_id=user.id, module=module, type=type_, wrong=wrong,
                      right=item.get("right", ""), why=item.get("why", ""))
        db.add(w)
    await db.commit()
    return {"ok": True, "id": w.id}


@router.get("/wrong")
async def list_wrong(request: Request, open_id: str = Query(...), mastered: Optional[bool] = None,
                     db: AsyncSession = Depends(get_db)):
    open_id = await owner_open_id(request, open_id, db)
    user = (await db.execute(select(User).where(User.open_id == open_id))).scalar_one_or_none()
    if not user:
        return {"items": []}
    q = select(WrongItem).where(WrongItem.user_id == user.id)
    if mastered is not None:
        q = q.where(WrongItem.mastered == mastered)
    rows = (await db.execute(q.order_by(WrongItem.id.desc()).limit(200))).scalars().all()
    return {"items": [{"id": r.id, "module": r.module, "type": r.type, "wrong": r.wrong,
                       "right": r.right, "why": r.why, "times": r.times,
                       "mastered": r.mastered} for r in rows]}


# ---------- 学情统计 ----------
@router.get("/stats/{open_id}")
async def stats(request: Request, open_id: str, days: int = 14, db: AsyncSession = Depends(get_db)):
    open_id = await owner_open_id(request, open_id, db)
    user = (await db.execute(select(User).where(User.open_id == open_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(404, "用户不存在，请先同步")
    since = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)
    total = (await db.execute(select(func.count()).select_from(AnswerLog)
                              .where(AnswerLog.user_id == user.id,
                                     AnswerLog.created_at >= since))).scalar() or 0
    ok = (await db.execute(select(func.count()).select_from(AnswerLog)
                           .where(AnswerLog.user_id == user.id,
                                  AnswerLog.created_at >= since,
                                  AnswerLog.ok == True))).scalar() or 0  # noqa: E712
    sessions = (await db.execute(select(func.coalesce(func.sum(StudySession.ms), 0))
                                 .where(StudySession.user_id == user.id,
                                        StudySession.created_at >= since))).scalar() or 0
    return {
        "user": {"name": user.name, "level": user.level, "exam": user.exam},
        "ability": user.ability or {},
        "days": days, "answers": total,
        "accuracy": round(ok / total * 100, 1) if total else 0,
        "total_ms": sessions,
    }
