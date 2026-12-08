# -*- coding: utf-8 -*-
"""2026-12-08 P2-9：五状态（加载 / 成功 / 失败 / 空 / 离线）专项回归。

覆盖 5 个触点里「能自动化」的部分：
  - 摸底：题库脚本没载入 → 失败态卡片；真离线 → 顶部离线提示（题目仍可答）
  - 等待名单：真离线 → 直接给「离线/纯静态不收集邮箱」文案，不做无效探测
  - 拍照批改：真离线 → 明确提示识别需要联网，并指向文本批改
  - 口语转写：真离线 → 不启动录音，切手动文本通道并说明原因
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

SEED_RESULT_JS = """() => {
  const F = window.LD_FUNNEL;
  const s = F.sessions.read();
  const qs = F.questionsByIds(s.ids);
  const answers = qs.map(q => ({ id: q.id, dim: q.dim, ok: true, picked: q.a || 0 }));
  const r = F.score(answers, 180000);
  r.ids = s.ids; r.seed = s.seed;
  return F.save(r);
}"""

OFFLINE_JS = "Object.defineProperty(navigator, 'onLine', { get: () => false, configurable: true })"


def _ctx(browser, offline=False):
    ctx = browser.new_context()
    if offline:
        ctx.add_init_script(OFFLINE_JS)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    return ctx, pg, errs


def test_quiz_pool_missing_shows_failure_state(browser, site_url):
    """失败：funnel-pool.js 没载入时给可读的失败卡片，而不是空白页"""
    ctx, pg, errs = _ctx(browser)
    pg.route("**/funnel-pool.js", lambda route: route.abort())
    pg.goto(site_url + "/site/diagnostic.html", wait_until="load")
    pg.wait_for_timeout(300)
    quiz = pg.locator("#quiz")
    assert quiz.get_attribute("data-fq-state") == "fail"
    txt = quiz.inner_text()
    assert "题库没有加载成功" in txt and "刷新重试" in txt
    ctx.close()


def test_quiz_offline_shows_notice_but_still_works(browser, site_url):
    """离线：顶部提示只影响听力录音，题目本身照常作答"""
    ctx, pg, errs = _ctx(browser, offline=True)
    pg.goto(site_url + "/site/diagnostic.html", wait_until="load")
    pg.wait_for_selector(".fq", timeout=15000)
    note = pg.locator("#fqOffline").inner_text()
    assert "当前离线" in note and "录音" in note
    body = pg.locator(".fq-body").inner_text()
    assert len(body.strip()) > 12, "离线也应渲染出可作答的题目：%s" % body[:80]
    ctx.close()


def test_waitlist_offline_shows_static_copy(browser, site_url):
    """等待名单离线：直接说明不收集邮箱，不发探测请求"""
    ctx, pg, errs = _ctx(browser, offline=True)
    pg.goto(site_url + "/site/diagnostic.html", wait_until="load")
    pg.wait_for_selector(".fq", timeout=15000)
    pg.evaluate(SEED_RESULT_JS)
    pg.goto(site_url + "/site/result.html", wait_until="load")
    pg.wait_for_selector("#waitlist", timeout=15000)
    wl = pg.locator("[data-wl]")
    assert wl.get_attribute("data-wl-state") == "off"
    assert "没有连接等待名单服务" in wl.inner_text()
    ctx.close()


def test_ocr_offline_message(page, sample_png):
    """拍照批改离线：不假装在识别，直接说需要联网并指向文本批改"""
    from conftest import goto
    goto(page, "ocrgrade")
    page.evaluate(OFFLINE_JS)
    page.set_input_files("#ocrFile", sample_png)
    page.wait_for_timeout(300)
    page.click("#ocrRun")
    page.wait_for_timeout(300)
    out = page.locator("#ocrOut").inner_text()
    assert "当前离线" in out and "联网" in out
    assert "正在识别" not in out


def test_speech_offline_switches_to_manual(page):
    """口语转写离线：云端通道一律不启动，切手动文本通道并说明原因（本地录音回放不受影响）"""
    from conftest import goto
    goto(page, "speech")
    page.evaluate(OFFLINE_JS)
    page.evaluate("() => { window.LD.ASR.canRecord = () => false; window.LD.ASR.canCapture = () => false; }")
    page.click("#micBtn")
    page.wait_for_timeout(300)
    toast = page.locator(".toast").last.inner_text()
    assert "当前离线" in toast, toast[:200]
    assert page.locator("#manualWrap").is_visible()


def test_result_page_empty_state(browser, site_url):
    """空：没有本机结果时结果页说「还没有摸底结果」，而不是误报旧版画像"""
    ctx, pg, errs = _ctx(browser)
    pg.goto(site_url + "/site/result.html", wait_until="load")
    pg.wait_for_timeout(300)
    txt = pg.locator("#report").inner_text()
    assert "还没有摸底结果" in txt, txt[:200]
    assert "开始免费 15 题摸底" in txt
    assert "画像已升级为六维" not in txt
    ctx.close()
