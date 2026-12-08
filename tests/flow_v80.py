# -*- coding: utf-8 -*-
"""2026-12-08 P2：首屏示例卡、完成度证明条、方法页系统实现层。

  - 首屏雷达卡明确标「示例结果」，题数取自 tools/stats.json 的 quiz_questions
  - 移动端（≤940px）首屏顺序：H1 → 副标题 → CTA → 示例卡 → 隐私小字
  - 完成度条五个数字与 tools/stats.json 一致，位置在 FAQ 之后、最终 CTA 之前
  - 方法页「六、系统实现」按能力列主路径 / 降级路径 / 代码位置，且是最后一节
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
LANDING = ROOT / "site" / "landing.html"
MTH = ROOT / "site" / "methodology.html"
STATS = ROOT / "tools" / "stats.json"


def _read(p):
    return p.read_text(encoding="utf-8")


def _stats():
    return json.loads(_read(STATS))


def test_hero_card_is_labeled_example_with_stats_question_count():
    """首屏雷达卡不得冒充真实结果：必须有「示例结果」标注，题数与 stats 一致"""
    html = _read(LANDING)
    st = _stats()
    assert 'class="hrc-badge" id="hrcCaption">示例结果<' in html, "首屏卡缺少「示例结果」标注"
    assert 'id="quizQuestions">%d<' % st["quiz_questions"] in html, "首屏题数与 stats.quiz_questions 不一致"
    assert "示例数据" in html, "首屏卡必须写明是示例数据"
    blk = html[html.index('id="heroRadarCard"'):html.index('id="trust"') if 'id="trust"' in html else len(html)]
    assert "你的德语能力画像" in blk


def test_hero_mobile_order_h1_sub_cta_card(page, site_url):
    """390px 下首屏阅读顺序：H1 → 副标题 → CTA → 示例卡 → 隐私小字"""
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(site_url + "/site/landing.html", wait_until="load")
    page.wait_for_timeout(200)
    tops = page.evaluate("""() => {
        const y = s => Math.round(document.querySelector(s).getBoundingClientRect().top);
        return { h1: y(".hero h1"), sub: y(".hero-sub"), cta: y(".hero-ctas"),
                 line: y(".hero .mainline"), card: y("#heroRadarCard"), micro: y(".hero-micro") };
    }""")
    assert tops["h1"] < tops["sub"] < tops["cta"] < tops["line"] < tops["card"] < tops["micro"], tops
    w = page.evaluate("""() => Math.round(document.querySelector('#heroRadarCard').getBoundingClientRect().width)""")
    assert 0 < w <= 390, w


def test_proof_bar_numbers_match_stats_and_position():
    """完成度条：五项数字来自 stats.json，位置在 FAQ 之后、最终 CTA 之前"""
    html = _read(LANDING)
    st = _stats()
    assert 'id="proofVersion">%s<' % st["version"] in html
    assert 'id="proofTests">%d<' % st["tests"] in html
    assert 'id="proofPool">%d<' % st["pool"] in html
    assert 'id="proofTracking">%d<' % st["tracking"] in html
    assert 'id="proofUpdated">%s<' % st["updated"] in html
    i_faq = html.index('id="faq"')
    i_proof = html.index('class="proof"')
    i_start = html.index('id="start"')
    assert i_faq < i_proof < i_start, (i_faq, i_proof, i_start)


def test_methodology_system_layer_is_last_section():
    """方法页「六、系统实现」：五项能力都写了主路径、降级路径与代码位置，且排在最后"""
    html = _read(MTH)
    assert "六、系统实现" in html
    assert html.index("六、系统实现") > html.index("五、数据归属与边界")
    blk = html[html.index("六、系统实现"):]
    for cap in ("图像识别", "语音输入", "文本批改", "本地存储", "复习调度"):
        assert "<b>%s</b>" % cap in blk, "系统实现缺少能力：%s" % cap
    assert blk.count("<tr><td><b>") == 5, blk.count("<tr><td><b>")
    for kw in ("华为云 OCR", "Whisper", "localStorage", "FSRS-5", "src/llm.js", "src/store.js", "src/core/srs.js"):
        assert kw in blk, "系统实现缺少细节：%s" % kw
    assert "降级" in blk
