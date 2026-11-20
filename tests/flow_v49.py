"""flow_v49 · P0 转义回归（2026-11-18 安全修复）

覆盖：
  1. LD.UI.safeUrl 协议白名单（javascript: / data:text / 相对路径）
  2. 错题本渲染不可信 module/type（二阶 XSS 的落点之一）
  3. 学情分析渲染不可信知识点名（模型返回的 type 回流）
  4. 学习计划渲染不可信任务文案
  5. 单词卡 / 语法速查 不再有内联 onclick 拼词
"""
from conftest import goto

XSS = '<img src=x onerror="window.__xss=1">'


def _seed(page, patch):
    page.evaluate("""(p) => {
      const S = window.LD.Store.s;
      Object.assign(S, p);
      window.LD.Store.save();
    }""", patch)


def _xss_fired(page):
    return page.evaluate("() => window.__xss === 1")


def test_safe_url_blocks_non_http_schemes(page):
    r = page.evaluate("""() => {
      const f = window.LD.UI.safeUrl;
      return {
        js: f("javascript:alert(1)"),
        dataHtml: f("data:text/html,<script>alert(1)</script>"),
        vbs: f("vbscript:msgbox"),
        rel: f("/api/content/audio?asset_id=1"),
        https: f("https://example.com/a?b=1"),
        img: f("data:image/png;base64,AAAA"),
        empty: f(""),
        nul: f(null),
      };
    }""")
    assert r["js"] == "about:blank"
    assert r["dataHtml"] == "about:blank"
    assert r["vbs"] == "about:blank"
    assert r["rel"] == "about:blank", "相对路径不是允许协议，应拒绝"
    assert r["https"] == "https://example.com/a?b=1"
    assert r["img"].startswith("data:image/")
    assert r["empty"] == "about:blank"
    assert r["nul"] == "about:blank"


def test_notebook_escapes_untrusted_module(page):
    _seed(page, {"wrong": [{
        "id": "w1", "module": XSS, "type": "综合", "wrong": "Haus", "right": "das Haus",
        "why": "", "mastered": False, "times": 0, "t": 1,
    }]})
    goto(page, "notebook")
    assert page.locator("#view img").count() == 0, "错题本渲染了未转义的 module"
    assert not _xss_fired(page)
    assert "Haus" in page.locator("#view").inner_text()


def test_analytics_escapes_untrusted_skill_name(page):
    _seed(page, {
        "log": [{"t": 1, "type": "vocab", "ability": "vocab", "ok": True, "ms": 1000, "item": "x"}],
        "bkt": {XSS: 0.2},
        "bktN": {XSS: 2},
    })
    goto(page, "analytics")
    assert page.locator("#view img").count() == 0, "学情分析渲染了未转义的知识点名"
    assert not _xss_fired(page)


def test_plan_escapes_untrusted_task_text(page):
    _seed(page, {"firstWeek": {
        "version": 1,
        "generatedAt": 1,
        "daily": [{"date": "2026-01-01", "tasks": [
            {"id": "t1", "text": XSS, "nm": "任务", "ic": "▤", "target": 1, "mod": "vocab", "xp": 10}
        ]}],
    }})
    goto(page, "plan")
    assert page.locator("#view img").count() == 0, "计划页渲染了未转义的任务文案"
    assert not _xss_fired(page)


def test_vocab_card_has_no_inline_onclick(page):
    """回顾卡的朗读按钮改成了事件委托 + data-*，不再把词拼进内联 onclick。"""
    goto(page, "vocab")
    for _ in range(2):
        page.locator("#flipBtn").click()
        page.locator('.rate-btn[data-v="2"]').click()
        page.wait_for_timeout(60)
    html = page.locator("#recap").inner_html()
    assert "onclick=" not in html, "回顾卡不应再有内联 onclick：%r" % html[:200]
    assert "data-say=" in html