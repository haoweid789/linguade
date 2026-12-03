# -*- coding: utf-8 -*-
"""flow_v56 · 2026-11-22 用户反馈五项修复

  1. 作文批改：一句话（<12 词）不再被硬拦，能出分并提示「篇幅偏短」
  2. 发音专项：补 moduleTabs，可从「发音专项」回到「口语测评」
  3. 听力训练：从左侧导航移除（专项训练里仍可进，路由可达）
  4. 拍照批改：未配置通道时徽标可点，直接打开设置
  5. 对话室：离线时本地规则必须给出回复（不能只显示用户消息）
"""
import json

from conftest import goto, view_html

SEED_WRONG = [
    {"id": "w1", "module": "单词", "type": "vocab", "wrong": "Haus", "right": "das Haus",
     "why": "x", "mastered": False, "times": 0, "t": 1},
]


def test_writing_short_text_gets_scored(page):
    """一句话也能批改：不再弹「请至少写一段完整的德语」后什么都不做。"""
    goto(page, "writing")
    page.wait_for_timeout(900)
    page.fill("#wIn", "Ich lerne Deutsch.")
    page.click("#wSubmit")
    page.wait_for_timeout(2000)
    txt = page.locator("#view").inner_text()
    assert "篇幅偏短" in txt, "短作文应给出篇幅提示：%s" % txt[:200]
    assert "分 ·" in txt, "短作文也应给出分数：%s" % txt[-200:]


def test_phonetics_has_back_tab_to_speech(page):
    """发音专项页必须有「口语测评」页签，点一下能回去。"""
    goto(page, "speech")
    page.wait_for_timeout(800)
    tabs = page.evaluate("() => [...document.querySelectorAll('#view [data-tab]')].map(x => x.dataset.tab)")
    assert "phonetics" in tabs, "口语测评页应有发音专项页签：%s" % tabs
    page.locator('#view [data-tab="phonetics"]').click()
    page.wait_for_timeout(800)
    assert "发音专项" in page.locator("#view h1").first.inner_text()
    back = page.evaluate("() => [...document.querySelectorAll('#view [data-tab]')].map(x => x.dataset.tab)")
    assert "speech" in back, "发音专项页应有返回口语测评的页签：%s" % back
    page.locator('#view [data-tab="speech"]').click()
    page.wait_for_timeout(800)
    assert "口语测评" in page.locator("#view h1").first.inner_text()


def test_listening_hidden_from_nav_but_route_reachable(page):
    """听力训练从左侧任务栏移除，但路由仍可直达（专项训练里的入口不受影响）。"""
    assert page.locator('.nav-item[data-route="listening"]').count() == 0, \
        "听力训练不应再出现在左侧导航"
    goto(page, "listening")
    page.wait_for_timeout(700)
    assert page.locator("#view h1").count() >= 1, "路由直达听力训练应正常渲染"


def test_speech_and_reading_hidden_from_nav(page):
    """口语测评 / 阅读理解同样只在专项训练里出现，不再占左侧任务栏。"""
    for route in ("speech", "reading", "phonetics"):
        assert page.locator('.nav-item[data-route="%s"]' % route).count() == 0,             "%s 不应出现在左侧导航" % route
    # 路由仍可达
    for route in ("speech", "reading"):
        goto(page, route)
        page.wait_for_timeout(500)
        assert page.locator("#view h1").count() >= 1, "%s 路由应仍可直达" % route


def test_ocr_badge_clickable_when_unconfigured(page):
    """未配置识别通道时，徽标可点（role=button），点击打开设置。"""
    goto(page, "ocrgrade")
    page.wait_for_timeout(700)
    tag = page.locator("#ocrAiTag")
    assert tag.count() == 1
    assert tag.get_attribute("role") == "button", "未配置时徽标应可点"
    assert "cursor:pointer" in (tag.get_attribute("style") or "")


def test_chat_offline_still_replies(page):
    """对话室离线：发送德语后必须出现 AI 回复（本地规则），不能只有用户消息。"""
    goto(page, "chat")
    page.wait_for_timeout(900)
    before = page.locator("#log .msg").count()
    page.fill("#cIn", "Guten Tag, ich lerne Deutsch.")
    page.click("#sendBtn")
    page.wait_for_timeout(2500)
    after = page.locator("#log .msg").count()
    assert after >= before + 2, "离线也应出现 AI 回复：%d → %d" % (before, after)
    assert page.locator("#typing").count() == 0, "回复完成后不应残留「正在输入」"
    tail = page.locator("#log").inner_text()
    assert "不是大模型回答" in tail or "离线" in tail, "本地兜底回复应标注来源"