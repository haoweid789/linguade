"""把前端考试结构（src/data/exam-plan.js）导入数据库的 exam_papers / exam_tasks。

用法： python3 scripts/import_exam_plan.py [exam-plan.js 路径]
默认路径：<repo>/src/data/exam-plan.js

只导结构（12 个考试 / 48 条模块），不导题目：
题目表 exam_items 由后续原创题批次按 exam_id + task_id 灌入，页面上按 source_type 标注来源。
"""
import asyncio
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.models import ExamPaper, ExamTask, init_db  # noqa: E402


PASS: dict = {}


def load_plan(path: str) -> dict:
    src = open(path, encoding="utf-8").read()
    m = re.search(r"window\.LD_EXAM_PLAN\s*=\s*(\{.*\});", src, re.S)
    if not m:
        raise SystemExit("没找到 window.LD_EXAM_PLAN 定义：%s" % path)
    return json.loads(m.group(1))


async def main(path: str):
    plan = load_plan(path)
    exams = plan.get("exams") or []
    global PASS
    PASS = {p.get("exam_id"): {"criteria_zh": p.get("criteria_zh", ""), "note": p.get("note", "")}
            for p in (plan.get("pass") or [])}
    tasks = plan.get("tasks") or []
    print(f"解析到 {len(exams)} 个考试 / {len(tasks)} 条模块")

    from app.models import SessionLocal
    await init_db()
    async with SessionLocal() as s:
        added_e = added_t = 0
        for e in exams:
            row = ExamPaper(
                exam_id=e["exam_id"], name=e.get("name", ""), provider=e.get("provider", ""),
                level_code=e.get("level_code", ""),
                official_wordlist=bool(e.get("official_wordlist")),
                url=e.get("url", ""),
                pass_criteria=PASS.get(e["exam_id"], {}),
            )
            await s.merge(row)
            added_e += 1
        for t in tasks:
            await s.merge(ExamTask(
                task_id=int(t["task_id"]), exam_id=t["exam_id"], module=t.get("module", ""),
                part=t.get("part", ""), minutes=int(t.get("minutes", 0)),
                items=int(t.get("items", 0)), task_type=t.get("task_type", ""),
                description_zh=t.get("description_zh", ""),
            ))
            added_t += 1
        await s.commit()
    print(f"已写入 {added_e} 条考试 / {added_t} 条模块（exam_items 未改动）")


if __name__ == "__main__":
    default = os.path.join(ROOT, "src", "data", "exam-plan.js")
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else default))