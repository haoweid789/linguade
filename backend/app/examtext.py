"""考试题目文本库（2026-11-20）：懒加载读取 backend/data/exam-text/**.md

设计：
  - 首屏只取 index.json（约 260 KB），正文按 id 单篇拉取（最大单篇约 1.4 MB）；
  - id 只允许命中 index.json 里已登记的值，杜绝路径穿越；
  - 文件缺失/读取失败返回 404/503，不返回部分内容。

版权：文本来自各机构官方公开发布的样卷，版权归原机构；接口原样返回文件内容，
文件本身在入库时保留了「版权」字段，前端必须展示。
"""
import json
import pathlib
from functools import lru_cache

from fastapi import APIRouter, HTTPException

from .config import settings

router = APIRouter(prefix="/api/exam-text", tags=["exam text"])

_DEFAULT_DIR = pathlib.Path(__file__).resolve().parents[1] / "data" / "exam-text"


def _root() -> pathlib.Path:
    """题目文本根目录；可用 LINGUANG_EXAM_TEXT_DIR 覆盖（挂卷时用）。"""
    override = getattr(settings, "exam_text_dir", "") or ""
    return pathlib.Path(override) if override else _DEFAULT_DIR


@lru_cache(maxsize=1)
def _index() -> dict:
    path = _root() / "index.json"
    if not path.is_file():
        return {"count": 0, "cats": [], "items": []}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"count": 0, "cats": [], "items": []}


def _known_ids() -> set:
    return {str(it.get("id") or "") for it in _index().get("items", []) if it.get("id")}


@router.get("")
async def list_exams(cat: str = "", limit: int = 400):
    """目录：默认返回全部 325 条的元数据（不含正文）。"""
    data = _index()
    items = data.get("items", [])
    if cat:
        items = [it for it in items if it.get("cat") == cat]
    return {
        "ok": True,
        "count": len(items),
        "total": data.get("count", 0),
        "cats": data.get("cats", []),
        "items": items[: max(1, min(int(limit or 400), 400))],
        "source": data.get("source", ""),
    }


@router.get("/{exam_id}")
async def get_exam(exam_id: str):
    """单套正文（全文 markdown）。id 必须已登记，否则 404。"""
    if exam_id not in _known_ids():
        raise HTTPException(404, "题目编号不存在：%s" % exam_id)
    # 真实文件名从索引里取，绝不用用户输入拼路径
    item = next(it for it in _index().get("items", []) if it.get("id") == exam_id)
    rel = str(item.get("file") or "")
    if not rel or ".." in rel or rel.startswith("/"):
        raise HTTPException(404, "题目文件路径异常")
    path = (_root() / rel).resolve()
    try:
        path.relative_to(_root().resolve())
    except ValueError:
        raise HTTPException(404, "题目文件路径越界")
    if not path.is_file():
        raise HTTPException(404, "题目文件缺失")
    text = path.read_text(encoding="utf-8", errors="replace")
    return {
        "ok": True,
        "id": item.get("id"),
        "cat": item.get("cat"),
        "exam": item.get("exam"),
        "level": item.get("level"),
        "title": item.get("title"),
        "items": item.get("items"),
        "pages": item.get("pages"),
        "org": item.get("org"),
        "url": item.get("url"),
        "rights": item.get("rights"),
        "text": text,
    }