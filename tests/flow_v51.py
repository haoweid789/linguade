"""flow_v51 · 模块互通与考试资源库（2026-11-20）

覆盖：
  1. 句法纠错 ↔ 句法透视 互为页签（不用靠侧栏返回）
  2. 写作批改 ↔ 拍照批改 互为页签
  3. 口语测评 / 听力训练 / 阅读理解 都有「去对话室」入口
  4. 对话室的 AI 回复带「跟读评分」，点它带句子进口语测评
  5. 全真模考的资源库：465 条 / 19 类 / 表格渲染 / 搜索可筛
"""
from conftest import goto, view_html


def test_syntax_has_module_tabs(page):
    """句法透视页必须能切回句法纠错。"""
    goto(page, "syntax")
    tabs = page.locator("#view .module-tab")
    assert tabs.count() == 2, "句法透视应有 2 个模块页签"
    labels = [tabs.nth(i).inner_text() for i in range(2)]
    assert labels[0] == "句法纠错" and labels[1].startswith("句法透视"), labels
    tabs.nth(0).click()
    page.wait_for_timeout(350)
    assert page.evaluate("() => window.LD.router.current()") == "grammar"


def test_ocrgrade_has_module_tabs(page):
    """拍照批改页必须能切回写作批改。"""
    goto(page, "ocrgrade")
    tabs = page.locator("#view .module-tab")
    assert tabs.count() == 2, "拍照批改应有 2 个模块页签"
    labels = [tabs.nth(i).inner_text() for i in range(2)]
    assert labels[0] == "写作批改" and labels[1].startswith("拍照批改"), labels


def test_skill_modules_have_chat_entry(page):
    """口语/听力/阅读三页都要有「去对话室」入口。"""
    for route in ("speech", "listening", "reading"):
        goto(page, route)
        btn = page.locator("#view [data-chat-preset]")
        assert btn.count() >= 1, "%s 缺少「去对话室」入口" % route


def test_chat_message_has_drill_button(page):
    """对话室 AI 回复带「跟读评分」，点击带句子进口语测评。"""
    page.evaluate("""() => {
      const S = window.LD.Store.s;
      S.chats = S.chats || {};
      S.chats['aps'] = [
        { sid: 's1', role: 'user', content: 'Ich möchte ein Zimmer reservieren.', t: 1 },
        { sid: 's1', role: 'assistant', content: 'Guten Tag, ich helfe Ihnen gern.', t: 2 }
      ];
      window.LD.Store.save();
    }""")
    goto(page, "chat")
    btn = page.locator("#view [data-drill]")
    assert btn.count() == 1, "AI 回复应有「跟读评分」按钮"
    text = btn.first.get_attribute("data-drill")
    assert "Guten Tag" in text
    btn.first.click()
    page.wait_for_timeout(500)
    assert page.evaluate("() => window.LD.router.current()") == "speech"


def test_exam_resource_library_shape(page):
    """资源库：465 条 / 19 类 / 表格渲染 / 统计行口径。"""
    r = page.evaluate("""() => {
      const d = window.LD_EXAM_RESOURCES || {};
      return { count: d.count, cats: (d.cats || []).length, items: (d.items || []).length,
               first: (d.items || [])[0] || null, updated: d.updated };
    }""")
    assert r["count"] == 465 and r["items"] == 465, r["count"]
    assert r["cats"] == 19, r["cats"]
    assert r["first"] and r["first"]["url"].startswith("http"), r["first"]
    assert r["first"]["reliability"] in ("A", "B", "C")

    goto(page, "mockexam")
    page.wait_for_timeout(800)
    assert "官方真题与练习资源库" in view_html(page)
    # 默认按当前考试（TestDaF）定位
    rows = page.locator("#mxResTable tbody tr").count()
    assert rows == 13, "TestDaF 应有 13 条：%d" % rows
    stats = page.locator("#mxResStats").inner_text()
    assert "免费" in stats and "官方 A 级来源" in stats, stats


def test_exam_resource_search(page):
    """资源库搜索能按类别/国家/编号筛。"""
    goto(page, "mockexam")
    page.wait_for_timeout(700)
    page.locator('#mxResCat .er-chip[data-cat=""]').click()
    page.wait_for_timeout(500)
    assert page.locator("#mxResTable tbody tr").count() == 465, "全部应显示 465 条"
    page.fill("#mxResQ", "ÖSD")
    page.wait_for_timeout(700)
    rows = page.locator("#mxResTable tbody tr").count()
    assert 0 < rows < 465, "搜索 ÖSD 应筛出子集：%d" % rows


def test_no_console_errors_on_new_entries(page, errors):
    goto(page, "speech")
    page.locator("#view [data-chat-preset]").first.click()
    page.wait_for_timeout(500)
    goto(page, "chat")
    page.wait_for_timeout(400)
    goto(page, "syntax")
    page.wait_for_timeout(300)
    goto(page, "mockexam")
    page.wait_for_timeout(700)
    real = [e for e in errors if "favicon" not in e and "/api/health" not in e]
    assert real == [], real