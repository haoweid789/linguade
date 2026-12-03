# -*- coding: utf-8 -*-
"""flow_v54 · 切题器能力扩展回归（2026-11-21）

覆盖 3.29.6 后续增强：
  1. 双栏拆列：pdftotext -layout 的 3+ 空格分栏要拆开处理，右栏题号不能丢
  2. 纯题号格子合并：「1.⎵⎵⎵⎵题干」拆列后题号要与题干合并（DSH 式）
  3. 裸题号：歌德「20 Ich könnte…」无标点题号
  4. □ 行全局匹配：「□ Richtig □ Falsch」一行两个选项（telc）
  5. ECL 行内空位 + 词库：...[1]... 配 A–M 词库
  6. 答题卡行去垃圾：「1. B  2. C」不再生成垃圾题
  7. keyed 字段：无答案键的题不再计入「可自动判分」
  8. 文字层损坏检测：+29 位移乱码要标 broken
"""
import json
import pathlib
import subprocess

from conftest import goto, view_html

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _node_eval(body: str) -> str:
    code = ("const fs=require('fs');globalThis.window={};"
            "eval(fs.readFileSync('src/core/examparse.js','utf-8'));"
            f"console.log(JSON.stringify((function(){{ {body} }})()));")
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", cwd=".")
    assert r.returncode == 0, r.stderr
    return r.stdout.strip()


def _parse(md: str):
    body = ("var md=__MD__;var r=window.LD.ExamParse.parse(md);"
            "return {n:r.questions.length,"
            "types:r.questions.map(function(q){return q.type;}),"
            "nums:r.questions.map(function(q){return q.n;}),"
            "opts:r.questions.map(function(q){return q.options.length;}),"
            "keyed:r.questions.map(function(q){return !!q.keyed;})};"
            ).replace("__MD__", json.dumps(md))
    return json.loads(_node_eval(body))


def test_dsh_number_and_text_merge_after_column_split():
    """「1.⎵⎵⎵⎵题干」拆列后题号与题干要合并，不能丢题。"""
    md = "## 【试卷】x.pdf\n\n1.    Der Anfang 2005 geprägte Begriff steht aber weniger im Fokus.\n\n2.    Doch durch die verschärften Bedingungen bleibt für viele nichts übrig.\n"
    out = _parse(md)
    assert out["n"] == 2, out
    assert out["nums"] == ["1", "2"], out


def test_two_column_right_side_question_is_extracted():
    """右栏题号（同一行 3+ 空格之后）也要被切出来。"""
    md = "## 【试卷】x.pdf\n\n11. Vögel, die in der Stadt leben,           17. In Wien beobachteten Forscher, dass\n12. Wissenschaftler haben das gezeigt.         18. Ein negativer Effekt ist bekannt.\n"
    out = _parse(md)
    assert "17" in out["nums"] and "18" in out["nums"], out


def test_goethe_bare_number_start():
    """歌德式裸题号「20 Ich könnte…」没有标点，也要切出来。"""
    md = "## 【试卷】x.pdf\n\nBeispiel      0 Niko      Ja      Nein\n\n20 Ich könnte mir vorstellen, dass ein Verbot die gegenteilige Wirkung hätte.\n\n21 Dagmar lehnt das Verbot ab, weil es zu weit geht.\n"
    out = _parse(md)
    assert out["n"] == 2, "Beispiel 行不算题，20/21 算：%s" % out
    assert out["nums"] == ["20", "21"], out


def test_checkbox_line_yields_two_options():
    """「□ Richtig □ Falsch」一行两个框 → 一道可判分 mcq。"""
    md = "## 【试卷】x.pdf\n\n## 【答案】a\n\nAufgabe 1    +\n"
    body = ("var md=__MD__;var r=window.LD.ExamParse.parse(md);"
            "var q=r.questions[0];"
            "return {n:r.questions.length,type:q?q.type:'',opts:q?q.options:[],ans:q?q.answer:''};"
            ).replace("__MD__", json.dumps(
                "## 【试卷】x.pdf\n\n1. Das Hotel liegt direkt am Strand.\n  □ Richtig □ Falsch\n\n## 【答案】a\n\nAufgabe 1    +\n"))
    out = json.loads(_node_eval(body))
    assert out["type"] == "mcq", out
    assert len(out["opts"]) == 2, out
    assert out["ans"] == "richtig", out


def test_ecl_slots_with_word_bank():
    """ECL ...[N]... 空位 + A–M 词库 → 空位题带词库选项；[0] Beispiel 跳过。"""
    md = ("## 【试卷】x.pdf\n\n"
          "ich war lange nicht mehr ...[0]..., weil mich die Filme nicht interessierten. Gestern habe ich aber zusammen ...[1]... einen schönen Film gesehen. Sie fährt in ...[2]... nach Rom.\n"
          "\n"
          "A   interessante Tage\n"
          "\n"
          "B   Brad Pitt\n"
          "\n"
          "C   die Schauspieler\n"
          "\n"
          "D   ihr Abitur\n")
    out = _parse(md)
    assert out["n"] == 2, "只有 [1]/[2] 算题（[0] 是 Beispiel）：%s" % out
    assert out["nums"] == ["1", "2"], out
    assert all(o == 4 for o in out["opts"]), "每题挂词库 4 项：%s" % out


def test_answer_sheet_row_is_not_a_question():
    """答题卡行「1. B   2. C   3. A」拆列后逐个是短 body，全部丢弃。"""
    md = "## 【试卷】x.pdf\n\n1. Feste Wendung: einen Ausnahmezustand ausrufen bedeutet ______.\n\n1. B          2. C        3. A       4.               5.\n6.            7.          8.         9.               10.\n"
    out = _parse(md)
    assert out["n"] == 1, "答题卡行不产生题：%s" % out


def test_keyed_flags_answer_availability():
    """keyed 标记答案键是否存在——页面「可自动判分」按 keyed 计数，不再虚高。"""
    md = "## 【试卷】x.pdf\n\n1. Was ist das? \n a) Haus \n b) Baum\n\n2. Wo wohnst du? \n a) Berlin \n b) Bonn\n\n## 【答案】a\n\n1. b\n"
    out = _parse(md)
    assert out["n"] == 2 and out["keyed"] == [True, False], out


def test_broken_text_layer_detection():
    """+29 位移乱码判损坏，正常德语不误报。"""
    md = "## 【试卷】x.pdf\n\n%HVFKUHLEHQ6LH]XVDPPHQIDVVHQGZRQLQGHU8QWHUVFKLHG]ZLVFKHQGHP6WXGLHQ\n" * 40
    clean = ("## 【试卷】x.pdf\n\nLesen Sie den Text und die Aufgaben 1 bis 6 dazu. Wählen Sie bei jeder Aufgabe "
             "die richtige Lösung a, b oder c. In Deutschland besuchen die Kinder meistens ab der fünften Klasse "
             "eine Ganztagsschule.\n" * 20)
    body = ("var src=require('fs').readFileSync('src/core/examtext.js','utf-8');"
            "var i=src.indexOf('const _DE_ROOTS');var k=src.indexOf('\\n  }',src.indexOf('function textBroken',i));"
            "eval(src.slice(i,k+4).replace(/const _DE_ROOTS/,'var _DE_ROOTS'));"
            "return {broken:textBroken(__MD__),clean:textBroken(__CLEAN__)};"
            ).replace("__MD__", json.dumps(md)).replace("__CLEAN__", json.dumps(clean))
    broken = json.loads(_node_eval(body))
    assert broken["broken"] is True and broken["clean"] is False, broken


# ---------- 页面：损坏标记与诚实统计 ----------

INDEX_JSON = {
    "ok": True, "count": 1, "cats": ["01_歌德学院"],
    "items": [{"id": "DE-0001", "cat": "01_歌德学院", "exam": "Goethe B1", "level": "B1",
               "title": "Modellsatz", "items": 66, "pages": 52, "org": "Goethe-Institut",
               "file": "01_歌德学院/DE-0001.md", "chars": 1000}],
}

DETAIL_MD = """## 【试卷】x.pdf

1. Das Hotel liegt direkt am Strand.
  □ Richtig □ Falsch

2. Ich ______ müde.

## 【答案】a

Aufgabe 1    +
"""

DETAIL_JSON = {"ok": True, "id": "DE-0001", "cat": "01_歌德学院", "exam": "Goethe B1", "level": "B1",
               "title": "Modellsatz", "items": 66, "pages": 52, "org": "Goethe-Institut",
               "url": "https://www.goethe.de/x.pdf", "rights": "© Goethe-Institut", "text": DETAIL_MD}


def _mock_backend(page):
    def handler(route):
        url = route.request.url
        if url.endswith("/api/exam-text"):
            route.fulfill(status=200, json=INDEX_JSON)
        elif "/api/exam-text/DE-0001" in url:
            route.fulfill(status=200, json=DETAIL_JSON)
        else:
            route.fulfill(status=404, json={"detail": "not found"})
    page.route("**/api/**", handler)


def test_index_html_includes_examparse_outside_module_block():
    """构建器会重写 index.html 的 modules:start/end 块：examparse.js 必须在块外，
    否则任何一次 build 都会把它抹掉（3.30.0 曾因这个把切题器从页面里抹掉）。"""
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    tag = "src/core/examparse.js"
    assert tag in html, "index.html 缺少 examparse.js"
    end = html.index("<!--modules:end-->")
    assert html.index(tag) > end, "examparse.js 必须在 modules:end 之后（块外），否则会被构建器抹掉"


def test_examtext_honest_gradable_stat(page):
    """「可自动判分」只数有答案键的题：2 题里只有 1 题有键。"""
    _mock_backend(page)
    page.evaluate("() => { window.LD.Store.s.cfg.backend = 'http://127.0.0.1:1'; }")
    goto(page, "mockexam")
    page.wait_for_timeout(800)
    page.locator("#mxExamText #exList [data-open]").first.click()
    page.wait_for_timeout(1200)
    txt = view_html(page)
    assert "可自动判分 1" in txt, "只有 Aufgabe 1 有答案键：%s" % txt[:400]
    assert "无答案键 1" in txt, "结构题没有键要单独标出"
