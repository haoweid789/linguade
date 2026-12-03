# -*- coding: utf-8 -*-
"""flow_v57 · 语音转写 / 视觉模型「本机直连」配置（2026-11-22；2026-11-25 改为管理员专属）

管理员要能给本站直连填 API Key；普通学习者只看到「联系管理员」提示。
覆盖：
  1. 本机直连字段对非管理员隐藏、对管理员可见并可回显
  2. 填写后写进 cfg，重开设置能回显
  3. 导出 JSON 不含 asrKey / apiKey（只留非敏感的服务地址）
  4. LD.ASR.transcribeDirect：multipart POST {asrBase}/audio/transcriptions
  5. 配了直连 Key 后 canRecord() 为真（不必等后端）
  6. 口语测评页显示「本机直连转写已就绪」
  7. 拍照批改的无通道提示指向新的设置入口
"""
import json

from conftest import goto, view_html


def test_direct_fields_are_admin_only(page):
    """本机直连属于管理员配置：普通学习者不可见，管理员可见可填。"""
    page.click("#settingsBtn")
    page.wait_for_timeout(500)
    for sel in ("#cfgAsrApiBase", "#cfgAsrApiKey", "#cfgAsrApiModel",
                "#cfgDirectBase", "#cfgDirectKey", "#cfgDirectModel"):
        assert page.locator(sel).count() == 1, "缺少设置项 %s" % sel
    assert page.locator("#adminBox").is_hidden(), "非管理员不应看到管理员区"
    assert not page.locator("#cfgAsrApiBase").is_visible(), "非管理员不应看到本机直连字段"
    assert page.evaluate(
        "() => document.getElementById('adminBox').contains(document.getElementById('cfgAsrApiBase'))")

    # 模拟管理员登录态（syncAccountUI 支持显式传 me）
    page.evaluate("() => LD.Auth.syncAccountUI({ username: 'admin', is_admin: true })")
    page.wait_for_timeout(200)
    assert page.locator("#cfgAsrApiBase").is_visible(), "管理员应能看到本机直连字段"
    # 填写并触发 change（失焦）
    page.fill("#cfgAsrApiBase", "https://asr.example.com/v1")
    page.locator("#cfgAsrApiKey").fill("sk-asr-test")
    page.locator("#cfgAsrApiKey").press("Tab")
    page.wait_for_timeout(400)
    cfg = page.evaluate("() => JSON.stringify(LD.Store.s.cfg)")
    assert "asr.example.com" in cfg and "sk-asr-test" in cfg, cfg
    # 重开设置应回显
    page.click("#closeDrawer")
    page.wait_for_timeout(300)
    page.click("#settingsBtn")
    page.wait_for_timeout(500)
    assert page.locator("#cfgAsrApiBase").input_value() == "https://asr.example.com/v1"
    assert page.locator("#cfgAsrApiKey").input_value() == "sk-asr-test"
    # 换回普通学习者：管理员区再次隐藏
    page.evaluate("() => LD.Auth.syncAccountUI(null)")
    page.wait_for_timeout(150)
    assert page.locator("#adminBox").is_hidden()


def test_export_excludes_asr_key(page):
    page.evaluate("""() => {
      LD.Store.s.cfg.asrKey = 'sk-asr-secret';
      LD.Store.s.cfg.apiKey = 'sk-llm-secret';
      LD.Store.s.cfg.asrBase = 'https://asr.example.com/v1';
    }""")
    out = page.evaluate("() => LD.Store.exportData()")
    assert "sk-asr-secret" not in out, "导出文件不得包含语音 Key"
    assert "sk-llm-secret" not in out, "导出文件不得包含大模型 Key"
    assert "asr.example.com" not in out, "本机服务地址与设备配置不随导出分享"


def test_asr_direct_transcribe_posts_multipart(page):
    """直连转写：POST {asrBase}/audio/transcriptions，返回 {text}。用同源地址避免 CORS。"""
    def handler(route):
        assert "/audio/transcriptions" in route.request.url
        route.fulfill(status=200, json={"text": "Ich lerne Deutsch."})
    page.route("**/v1/audio/transcriptions", handler)
    page.evaluate("""() => {
      LD.Store.s.cfg.asrBase = location.origin + '/v1';
      LD.Store.s.cfg.asrKey = 'sk-x';
      LD.Store.s.cfg.asrModel = 'whisper-1';
    }""")
    out = page.evaluate("""async () => {
      const blob = new Blob([new Uint8Array([1,2,3,4])], { type: 'audio/webm' });
      const r = await LD.ASR.transcribeDirect(blob, 'speech.webm');
      return JSON.stringify(r);
    }""")
    assert "Ich lerne Deutsch." in out and "asr-direct" in out, out


def test_asr_can_record_with_direct_key(page):
    page.evaluate("""() => {
      LD.Store.s.cfg.asrBase = 'https://asr.example.com/v1';
      LD.Store.s.cfg.asrKey = 'sk-x';
      LD.Store.s.cfg.backend = '';
    }""")
    assert page.evaluate("() => LD.ASR.directReady()") is True
    assert page.evaluate("() => LD.ASR.canRecord()") is True, "配了直连 Key 就应能录音转写"


def test_speech_page_shows_direct_channel(page):
    page.evaluate("""() => {
      LD.Store.s.cfg.asrBase = 'https://asr.example.com/v1';
      LD.Store.s.cfg.asrKey = 'sk-x';
      LD.Store.s.cfg.backend = '';
    }""")
    goto(page, "speech")
    page.wait_for_timeout(900)
    txt = page.locator("#view").inner_text()
    assert "本机直连转写已就绪" in txt, txt[:300]


def test_ocr_no_channel_points_to_settings(page):
    goto(page, "ocrgrade")
    page.wait_for_timeout(700)
    html = view_html(page)
    assert "由管理员配置" in html, "无通道提示应说明需管理员配置"
    assert "视觉模型（拍照批改 / 图片识别，本机直连）" in html
    assert "普通学习者请联系管理员" in html