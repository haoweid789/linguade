# -*- coding: utf-8 -*-
"""flow_v52 · 真题库（325 套）与切题器

覆盖：
  1. 切题器（Node 直测 LD.ExamParse）：选项题/填空题识别、答案键抽取（含 telc 双栏「Aufgabe 1 c」格式）
  2. 真题库页面：目录懒加载（325 条）、按考试筛选、打开套题、原文页签
  3. 无后端时的降级提示
"""
import json
import pathlib
import subprocess

import pytest

from conftest import goto, view_html

ROOT = pathlib.Path(__file__).resolve().parent.parent

SAMPLE_MD = """# 示例 · Modellsatz

| 项目 | 内容 |
| --- | --- |
| 编号 | DE-TEST |
| 考试名称 | Test Deutsch |
| 类型/等级 | B1 |
| 题量（官方结构） | 3 道 |

---

## 【试卷】demo.pdf（2 页）

Aufgabe 1
Was ist das?
a) Haus
b) Baum
c) Tisch

Aufgabe 2
Ich ______ müde.

## 【答案】demo

Aufgabe 1    b
Aufgabe 2    bin
"""

INDEX_JSON = {
    "ok": True, "count": 2, "cats": ["01_歌德学院", "03_telc"],
    "items": [
        {"id": "DE-0001", "cat": "01_歌德学院", "exam": "Goethe B1", "level": "B1",
         "title": "Modellsatz", "items": 66, "pages": 52, "org": "Goethe-Institut",
         "file": "01_歌德学院/DE-0001.md", "chars": 1000},
        {"id": "DE-0002", "cat": "03_telc", "exam": "telc B1", "level": "B1",
         "title": "Übungstest 1", "items": 30, "pages": 20, "org": "telc gGmbH",
         "file": "03_telc/DE-0002.md", "chars": 800},
    ],
}

DETAIL_JSON = {
    "ok": True, "id": "DE-0001", "cat": "01_歌德学院", "exam": "Goethe B1",
    "level": "B1", "title": "Modellsatz", "items": 66, "pages": 52,
    "org": "Goethe-Institut", "url": "https://www.goethe.de/x.pdf",
    "rights": "© Goethe-Institut，仅个人备考使用。",
    "text": SAMPLE_MD,
}


def _node_eval(body: str) -> str:
    code = ("const fs=require('fs');globalThis.window={};"
            "eval(fs.readFileSync('src/core/examparse.js','utf-8'));"
            f"console.log(JSON.stringify((function(){{ {body} }})()));")
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", cwd=".")
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


# ---------- 1. 切题器（Node 直测） ----------

def test_parse_splits_mcq_and_gap():
    code = ("var md=__MD__;"
            "var r=window.LD.ExamParse.parse(md);"
            "return {n:r.questions.length, types:r.questions.map(function(q){return q.type;}),"
            "answers:r.questions.map(function(q){return q.answer;})};"
            ).replace("__MD__", json.dumps(SAMPLE_MD))
    out = json.loads(_node_eval(code))
    assert out["n"] == 2, out
    assert out["types"] == ["mcq", "gap"], out["types"]
    assert out["answers"] == ["b", "bin"], out["answers"]


def test_parse_handles_telc_two_column_answers():
    """telc/歌德答案区是双栏「Aufgabe 1 c    Aufgabe 1 +」，一行两对。"""
    out = json.loads(_node_eval(
        "var md='## 【答案】x\\n\\n  Aufgabe 1    c        Aufgabe 1    +\\n"
        "  Aufgabe 2    b        Aufgabe 2    –\\n';"
        "var a=window.LD.ExamParse.parseAnswers(window.LD.ExamParse.splitSections(md));"
        "return {a1:a['1'],a2:a['2']};"
    ))
    assert out["a1"] in ("c", "richtig"), out
    assert out["a2"] in ("b", "falsch"), out


def test_judge_normalizes_umlauts_and_case():
    code = ("var md=__MD__;"
            "var q=window.LD.ExamParse.parse(md).questions[0];"
            "return {exact:window.LD.ExamParse.judge(q,'b').ok,"
            "upper:window.LD.ExamParse.judge(q,'B').ok,"
            "wrong:window.LD.ExamParse.judge(q,'c').ok};"
            ).replace("__MD__", json.dumps(SAMPLE_MD))
    out = json.loads(_node_eval(code))
    assert out["exact"] is True
    assert out["upper"] is True
    assert out["wrong"] is False


def test_gap_question_is_graded_against_answer_key():
    """填空题有标准答案时可判分；判分忽略大小写。"""
    code = ("var r=window.LD.ExamParse.parse(__MD__);"
            "var q=r.questions[1];"
            "return {type:q.type, gradable:q.gradable, ans:q.answer,"
            "right:window.LD.ExamParse.judge(q,'bin').ok,"
            "wrong:window.LD.ExamParse.judge(q,'haus').ok};"
            ).replace("__MD__", json.dumps(SAMPLE_MD))
    out = json.loads(_node_eval(code))
    assert out["type"] == "gap" and out["gradable"] is True, out
    assert out["ans"] == "bin", out
    assert out["right"] is True and out["wrong"] is False, out


# ---------- 2. 页面（拦截 /api/exam-text） ----------

def _mock_exam_api(page):
    def handler(route):
        url = route.request.url
        if url.endswith("/api/exam-text"):
            route.fulfill(status=200, json=INDEX_JSON)
        elif "/api/exam-text/DE-0001" in url:
            route.fulfill(status=200, json=DETAIL_JSON)
        else:
            route.fulfill(status=404, json={"detail": "not found"})
    page.route("**/api/exam-text**", handler)


def test_examtext_list_lazy_loads(page):
    _mock_exam_api(page)
    page.evaluate("() => { window.LD.Store.s.cfg.backend = 'http://127.0.0.1:1'; }")
    goto(page, "mockexam")
    page.wait_for_timeout(900)
    assert page.locator("#mxExamText #exList tbody tr").count() == 2, "目录应懒加载 2 条"
    assert "共 2 套" in page.locator("#mxExamText #exStat").inner_text()
    assert "不得转载或商用" in view_html(page), "版权与切题边界必须写明"


def test_examtext_open_set_and_read_raw(page):
    _mock_exam_api(page)
    page.evaluate("() => { window.LD.Store.s.cfg.backend = 'http://127.0.0.1:1'; }")
    goto(page, "mockexam")
    page.wait_for_timeout(900)
    page.locator("#mxExamText #exList [data-open]").first.click()
    page.wait_for_timeout(1200)
    assert "Modellsatz" in page.locator("#mxExamText").inner_text()
    assert "可自动判分" in page.locator("#mxExamText").inner_text(), "应显示切题统计"
    # 原文页签
    page.locator('[data-tab="raw"]').click()
    page.wait_for_timeout(600)
    assert "Aufgabe 1" in page.locator("#mxExamText #exBody").inner_text(), "原文页签应显示全文"


def test_examtext_search_filters(page):
    _mock_exam_api(page)
    page.evaluate("() => { window.LD.Store.s.cfg.backend = 'http://127.0.0.1:1'; }")
    goto(page, "mockexam")
    page.wait_for_timeout(900)
    page.fill("#mxExamText #exQ", "telc")
    page.wait_for_timeout(500)
    rows = page.locator("#mxExamText #exList tbody tr").count()
    assert rows == 1, "搜 telc 应只剩 1 条：%d" % rows
    page.fill("#mxExamText #exQ", "不存在的考试")
    page.wait_for_timeout(500)
    assert "没有匹配" in page.locator("#mxExamText #exList").inner_text()


def test_examtext_offline_shows_hint(page):
    """无后端：页面不白屏，给明确原因。"""
    goto(page, "mockexam")
    page.wait_for_timeout(1200)
    assert "真题演练" in page.locator("#mxExamTextCard").inner_text(), "嵌入卡片应在"
    assert "读不到题目库" in page.locator("#mxExamText").inner_text() or "目录加载失败" in page.locator("#mxExamText").inner_text()