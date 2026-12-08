"""flow_landing · 落地页 dist/landing.html（漏斗版）

2026-12-07 落地页随 Lingguang 漏斗合并：旧版找错演示（#sent/.tok）与遗忘曲线滑杆
已不在新落地页，首屏改为六维雷达卡 + 诊断 CTA；回访用户在雷达卡看到「上次诊断」
与「查看上次报告」入口，而不是把主 CTA 改名。本文件据此更新断言口径：
- 零外部请求与零控制台错误；
- 首屏雷达渲染、新访客示例/回访上次画像；
- 主 CTA 指向诊断页（diagnostic.html），应用入口为次级链接；
- 移动端无横向溢出、吸底 CTA 滚过首屏后出现、触控目标不小于 40px；
- 页脚不再出现比赛字样。
"""
import json

import pytest

PATH = "/dist/landing.html"


@pytest.fixture
def lp(browser, site_url, errors):
    reqs = []
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    pg = ctx.new_page()
    pg.on("request", lambda r: reqs.append(r.url))
    pg.on("pageerror", lambda e: errors.append("pageerror: %s" % e))
    pg.on("console", lambda m: errors.append("console.%s: %s" % (m.type, m.text)) if m.type == "error" else None)
    pg.goto(site_url + PATH)
    pg.wait_for_selector("#heroRadar .fr")
    pg.reqs = reqs
    yield pg
    ctx.close()


def test_no_external_requests_or_errors(lp, site_url, errors):
    lp.wait_for_timeout(300)
    external = [u for u in lp.reqs if not (u.startswith(site_url) or u.startswith("data:"))]
    assert external == [], "落地页不应有外部请求：%s" % external
    assert errors == [], "控制台错误：%s" % errors


def test_hero_radar_first_visit_shows_example(lp):
    cap = lp.locator("#hrcCaption").inner_text()
    assert "示例" in cap, cap
    note = lp.locator("#hrcNote").inner_text()
    assert "答完 15 题" in note, note
    # 无上次报告链接
    assert lp.locator("a.hrc-link").count() == 0


def test_returning_learner_with_six_dim_result_sees_last_diagnosis(browser, site_url):
    """回访：六维结果直接画上次画像并链到报告；旧四维结果给升级提示（2026-12-07 六维重构）。"""
    diag = {"v": 2, "level": "A2", "acc": 66, "min": 30, "t": 1, "funnel": True, "seed": 7, "ids": [],
            "dims": {"vocab": {"n": 3, "ok": 2}, "kasus": {"n": 3, "ok": 1}, "verb": {"n": 3, "ok": 2},
                     "order": {"n": 2, "ok": 1}, "reading": {"n": 2, "ok": 2}, "listening": {"n": 2, "ok": 1}},
            "focus": ["格与冠词", "语序"], "strongest": "reading"}
    ctx = browser.new_context()
    ctx.add_init_script(
        "localStorage.setItem('lingguang.v1', JSON.stringify({diagnosed: true}));"
        "localStorage.setItem('lingguang.diag', %s)" % json.dumps(json.dumps(diag))
    )
    pg = ctx.new_page()
    pg.goto(site_url + PATH)
    pg.wait_for_selector("#heroRadar .fr")
    pg.wait_for_timeout(900)
    cap = pg.locator("#hrcCaption").inner_text()
    assert "你上次的摸底" in cap, cap
    link = pg.locator("a.hrc-link")
    assert link.count() == 1 and link.get_attribute("href") == "result.html", "回访应能直达上次报告"
    assert "华为" not in pg.inner_text("body") and "ICT" not in pg.inner_text("body")
    ctx.close()
    # 旧四维结果（没有 v2 的六维数据）：升级提示，链到摸底
    ctx = browser.new_context()
    ctx.add_init_script(
        "localStorage.setItem('lingguang.v1', JSON.stringify({diagnosed: true, ability: {vocab: 66, grammar: 55, listening: 40, speaking: 50, reading: 70, writing: 60}}))"
    )
    pg = ctx.new_page()
    pg.goto(site_url + PATH)
    pg.wait_for_selector("#heroRadar .fr")
    pg.wait_for_timeout(700)
    assert "画像已升级为六维" in pg.locator("#hrcCaption").inner_text()
    assert pg.locator("a.hrc-link").get_attribute("href") == "diagnostic.html"
    ctx.close()


def test_first_visit_sees_diagnosis_cta(lp):
    # 主 CTA 为金色诊断按钮（btn-gold），文案含「诊断」，不以「继续」冒充
    labels = lp.eval_on_selector_all("a.btn-gold", "els => els.map(e => e.textContent.trim())")
    assert labels and all("摸底" in t for t in labels), labels
    hrefs = lp.eval_on_selector_all("a.btn-gold", "els => els.map(e => e.getAttribute('href'))")
    assert set(hrefs) == {"diagnostic.html"}, hrefs
    # 次级应用入口仍在
    assert lp.locator("a[href='index.html']").count() >= 1


def test_mobile_layout_and_sticky_cta(browser, site_url):
    ctx = browser.new_context(viewport={"width": 375, "height": 740}, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.goto(site_url + PATH)
    pg.wait_for_selector("#heroRadar .fr")
    pg.wait_for_timeout(500)
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "移动端出现横向滚动"
    # 320px 同样不得横向溢出（信任条长文本回归）
    pg.set_viewport_size({"width": 320, "height": 700})
    pg.wait_for_timeout(400)
    assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "320px 出现横向滚动"
    pg.set_viewport_size({"width": 375, "height": 740})
    # 触控目标不小于 40px（按钮/选项/摘要）
    small = pg.evaluate("""() => [...document.querySelectorAll('.btn, .fq-tok, summary')]
        .filter(e => e.offsetParent && e.getBoundingClientRect().height < 40).map(e => e.className || e.tagName)""")
    assert small == [], "触控目标过小：%s" % small
    assert "on" not in pg.locator("#sticky").get_attribute("class")
    pg.evaluate("window.scrollTo(0, document.querySelector('#why').offsetTop + 100)")
    pg.wait_for_timeout(500)
    assert "on" in pg.locator("#sticky").get_attribute("class")
    hrefs = pg.eval_on_selector_all("#sticky a.btn-gold", "els => els.map(e => e.getAttribute('href'))")
    assert hrefs == ["diagnostic.html"], hrefs
    ctx.close()
