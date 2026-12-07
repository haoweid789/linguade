# -*- coding: utf-8 -*-
"""flow_v53 · 搜索链路回归（2026-11-21）

覆盖此前审计暴露、本次修掉的四个问题：
  1. 模考页「官方资源库」无限重绘：/api/exam-plan 回来后整页重建 → 搜索框被清空、按钮点不中
  2. 真题库详情：加载完成后页头被正文覆盖 → 「← 返回目录」消失；且 cur 粘滞，导航回不到目录
  3. 真题库搜索框不回填：返回目录后列表仍是筛选结果，输入框却是空的
  4. 错题本搜索：命中数不刷新；无结果时误报「还没有错题记录」
  另含切题器回归：一套里多个【试卷】段要合并抽取（TestDaF 曾切出 0 条）。
"""
import json
import pathlib
import subprocess

from conftest import goto, view_html

ROOT = pathlib.Path(__file__).resolve().parent.parent

# ---------- 切题器：多个【试卷】段 ----------

MULTI_MD = """# 多段试卷

| 项目 | 内容 |
| --- | --- |
| 编号 | DE-MULTI |

## 【试卷】封面.pdf（1 页）

Anfahrtsbeschreibung
g.a.s.t. - Universitätsstraße 134, 44799 Bochum

## 【试卷】Lesen.pdf（2 页）

Aufgabe 1
Was ist das?
a) Haus
b) Baum

## 【答案】x

Aufgabe 1    b
"""


def _node_eval(body: str) -> str:
    code = ("const fs=require('fs');globalThis.window={};"
            "eval(fs.readFileSync('src/core/examparse.js','utf-8'));"
            f"console.log(JSON.stringify((function(){{ {body} }})()));")
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", cwd=".")
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def test_examparse_merges_multiple_exam_sections():
    """一套里每篇 PDF 一个【试卷】段：只取第一段会把后面的题全丢掉。"""
    code = ("var r=window.LD.ExamParse.parse(__MD__);"
            "return {sections:r.sections.length,n:r.questions.length,"
            "first:r.questions[0] ? r.questions[0].text.slice(0,20) : '',"
            "answer:r.questions[0] ? r.questions[0].answer : ''};"
            ).replace("__MD__", json.dumps(MULTI_MD))
    out = json.loads(_node_eval(code))
    assert out["sections"] == 4, out   # 文首 + 两段【试卷】+ 【答案】
    assert out["n"] == 1, "第二段【试卷】里的题必须被切出来：%s" % out
    assert out["answer"] == "b", out


# ---------- 页面：mock 后端 ----------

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

DETAIL_MD = """# 示例 · Modellsatz

| 项目 | 内容 |
| --- | --- |
| 编号 | DE-0001 |

## 【试卷】demo.pdf（1 页）

Aufgabe 1
Was ist das?
a) Haus
b) Baum

## 【答案】demo

Aufgabe 1    b
"""

DETAIL_JSON = {
    "ok": True, "id": "DE-0001", "cat": "01_歌德学院", "exam": "Goethe B1",
    "level": "B1", "title": "Modellsatz", "items": 66, "pages": 52,
    "org": "Goethe-Institut", "url": "https://www.goethe.de/x.pdf",
    "rights": "© Goethe-Institut，仅个人备考使用。", "text": DETAIL_MD,
}

PLAN_JSON = {
    "ok": True,
    "exams": [{"exam_id": "TESTDAF", "name": "TestDaF", "level_code": "B2–C1",
               "provider": "TestDaF-Institut", "official_wordlist": True}],
    "tasks": [{"exam_id": "TESTDAF", "module": "Lesen", "part": "1", "minutes": 60,
               "items": 15, "task_type": "多选", "description_zh": "阅读理解"}],
    "pass": [{"exam_id": "TESTDAF", "criteria_zh": "TDN 4"}],
}


def _mock_backend(page, plan_hits=None):
    def handler(route):
        url = route.request.url
        if url.endswith("/api/exam-text"):
            route.fulfill(status=200, json=INDEX_JSON)
        elif "/api/exam-text/DE-0001" in url:
            route.fulfill(status=200, json=DETAIL_JSON)
        elif "/api/exam-plan" in url:
            if plan_hits is not None:
                plan_hits.append(url)
            route.fulfill(status=200, json=PLAN_JSON)
        else:
            route.fulfill(status=404, json={"detail": "not found"})
    page.route("**/api/**", handler)


def _use_mock_backend(page):
    page.evaluate("() => { window.LD.Store.s.cfg.backend = 'http://127.0.0.1:1'; }")


# ---------- 真题库：详情返回与搜索回填 ----------

def test_examtext_detail_back_button_survives_load(page):
    """详情加载完成后，「← 返回目录」必须还在（曾被正文整段覆盖掉）。"""
    _mock_backend(page)
    _use_mock_backend(page)
    goto(page, "mockexam")
    page.wait_for_timeout(900)
    page.locator("#mxExamText #exList [data-open]").first.click()
    page.wait_for_timeout(1500)
    assert page.locator("#exBack").count() == 1, "加载完成后返回按钮不见了"
    assert "Modellsatz" in view_html(page)
    page.locator('[data-tab="raw"]').click()
    page.wait_for_timeout(600)
    assert page.locator("#exBack").count() == 1, "切页签后返回按钮不能丢"
    page.click("#exBack")
    page.wait_for_timeout(800)
    assert page.locator("#mxExamText #exQ").count() == 1, "返回目录后应回到列表"
    assert page.locator("#mxExamText #exList tbody tr").count() == 2


def test_mockexam_exam_list_no_desktop_overflow(page):
    """真题演练表格在桌面不能把页面横向撑破（#exList 网格子项 min-width:auto）。"""
    _mock_backend(page)
    _use_mock_backend(page)
    page.set_viewport_size({"width": 1280, "height": 900})
    goto(page, "mockexam")
    page.wait_for_timeout(1200)
    overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    assert overflow <= 1, "桌面宽度下横向溢出 %spx" % overflow


def test_examtext_legacy_route_redirects_to_mockexam(page):
    """旧 #examtext 路由（书签/旧链接）重定向到全真模考的真题演练，不白屏。"""
    _mock_backend(page)
    _use_mock_backend(page)
    goto(page, "home")
    page.evaluate("() => { location.hash = '#examtext'; }")
    page.wait_for_timeout(1200)
    assert page.evaluate("() => window.LD.router.current()") == "mockexam"
    assert page.locator("#mxExamTextCard").count() == 1, "重定向后应落在真题演练卡片"


def test_examtext_query_roundtrip_keeps_value(page):
    """搜完打开某套再返回：输入框要回填关键词，列表也还是筛选后的结果。"""
    _mock_backend(page)
    _use_mock_backend(page)
    goto(page, "mockexam")
    page.wait_for_timeout(900)
    page.fill("#mxExamText #exQ", "telc")
    page.wait_for_timeout(400)
    assert page.locator("#mxExamText #exList tbody tr").count() == 1
    page.locator("#mxExamText #exList [data-open]").first.click()
    page.wait_for_timeout(1500)
    page.click("#exBack")
    page.wait_for_timeout(800)
    assert page.locator("#mxExamText #exQ").input_value() == "telc", "返回后搜索框应回填关键词"
    assert page.locator("#mxExamText #exList tbody tr").count() == 1, "筛选结果应保留"


# ---------- 模考页：资源库搜索与重绘 ----------

def test_mockexam_resource_search_survives_repaint(page):
    """资源库搜索：逐字输入不被重绘打断，筛选生效，重置恢复全量。"""
    _mock_backend(page)
    _use_mock_backend(page)
    goto(page, "mockexam")
    page.wait_for_timeout(1200)
    if not page.locator("#mxResDetails[open]").count():
        page.locator("#mxResDetails summary").click()
        page.wait_for_timeout(400)
    # 默认按当前组卷考试定位到 TestDaF 类；先点「全部」拿全量
    page.locator('#mxResCat [data-cat=""]').click()
    page.wait_for_timeout(400)
    total = page.locator("#mxResTable tbody tr").count()
    assert total > 100, "应挂载 465 条官方资源：%d" % total
    box = page.locator("#mxResQ")
    box.click()
    typed = ""
    for ch in "ÖSD":
        page.keyboard.type(ch, delay=80)
        typed += ch
        page.wait_for_timeout(120)
        assert box.input_value() == typed, "输入被重绘打断：%r" % box.input_value()
    page.wait_for_timeout(400)
    rows = page.locator("#mxResTable tbody tr").count()
    assert 0 < rows < total, "搜 ÖSD 应收窄结果：%d / %d" % (rows, total)
    page.click("#mxResReset")
    page.wait_for_timeout(400)
    assert page.locator("#mxResTable tbody tr").count() == total, "重置应恢复全量"
    page.fill("#mxResQ", "zzzz-no-such-exam")
    page.wait_for_timeout(500)
    assert "没有匹配" in page.locator("#mxResTable").inner_text()


def test_mockexam_plan_fetched_once(page):
    """/api/exam-plan 只取一次：旧实现「接口回来 → 整页重绘 → 再请求」会死循环。"""
    hits = []
    _mock_backend(page, plan_hits=hits)
    _use_mock_backend(page)
    goto(page, "mockexam")
    page.wait_for_timeout(2500)
    assert len(hits) <= 2, "考试结构接口被反复请求 %d 次" % len(hits)
    assert page.locator("#mxExamPlan table").count() == 1, "考试结构表应渲染一次"


# ---------- 错题本：命中数与空态 ----------

WRONG_SEED = [
    {"id": "w1", "module": "单词", "type": "vocab", "wrong": "Haus", "right": "das Haus",
     "why": "Artikel falsch", "mastered": False, "times": 0, "t": 1},
    {"id": "w2", "module": "句法纠错", "type": "语序", "wrong": "Ich habe gegangen",
     "right": "Ich bin gegangen", "why": "Bewegung", "mastered": False, "times": 0, "t": 2},
]


def _seed_wrong(page, items):
    page.evaluate("(items) => { const S = window.LD.Store.s; S.wrong = items; window.LD.Store.save(); }", items)


def test_notebook_search_live_count_and_focus(page):
    _seed_wrong(page, WRONG_SEED)
    goto(page, "notebook")
    page.wait_for_timeout(600)
    assert page.locator("#list .list-item").count() == 2
    box = page.locator("#nbSearch")
    box.click()
    box.type("Haus", delay=60)
    page.wait_for_timeout(400)
    assert page.locator("#list .list-item").count() == 1, "搜 Haus 应只剩 1 条"
    assert "搜索到 1 条" in page.locator("#nbHit").inner_text(), "命中数要实时更新"
    assert page.evaluate("() => document.activeElement && document.activeElement.id") == "nbSearch", \
        "搜索时输入框必须保持焦点"
    assert box.input_value() == "Haus"


def test_notebook_search_empty_state(page):
    _seed_wrong(page, WRONG_SEED)
    goto(page, "notebook")
    page.wait_for_timeout(600)
    page.fill("#nbSearch", "zzzz")
    page.wait_for_timeout(400)
    txt = page.locator("#list").inner_text()
    assert "没有匹配的错题" in txt, "有错题但搜不到时应给「没有匹配」，而不是「还没有错题记录」：%s" % txt
    assert "还没有错题记录" not in txt
    page.fill("#nbSearch", "")
    page.wait_for_timeout(400)
    assert page.locator("#list .list-item").count() == 2, "清空搜索应恢复全部"