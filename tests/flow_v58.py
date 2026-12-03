# -*- coding: utf-8 -*-
"""flow_v58 · 管理端「视觉模型」独立配置（3.33.0）

用户要求：给后端配置一个视觉模型的接入 api key 的地方，不然无法使用视觉识别功能。
背景：3.32.0 之前拍照批改复用通用 LLM 通道，配纯文本模型（deepseek-chat 等）必然失败，
      且错误只提示「未配置视觉大模型」，用户无法分辨是没配还是模型不支持图片。

覆盖：
  1. 管理端出现独立的「视觉模型」分组，5 个字段齐备
  2. 视觉接口类型的 Azure 版本行显隐独立生效（与文本大模型互不干扰）
  3. 保存时把 5 个字段与 Key 一并提交到 PUT /api/admin/settings
  4. Key 只以掩码回显；留空不覆盖已存 Key
  5. 「检测连接（含图片）」打 /api/admin/vision-test，成功/失败都能正确显示
  6. 拍照批改的无通道提示指向管理端视觉模型（含 LINGUADE_VISION_*）
  7. 健康检查带 vision 时，拍照批改页徽标显示「后端视觉大模型已就绪」
"""
import json

from conftest import goto


def _open_admin(page):
    """管理端在 index.html 里默认 hidden，只有登录的管理员才显示；
    这里直接放开做界面断言——权限本身由 tests/test_auth_api.py 覆盖。"""
    page.click("#settingsBtn")
    page.wait_for_timeout(250)
    page.evaluate("() => { document.getElementById('adminBox').hidden = false; }")
    page.wait_for_timeout(100)


def test_admin_has_vision_group(page):
    """1. 视觉模型分组与字段齐备"""
    _open_admin(page)
    for sel in ("#cfgVisionStyle", "#cfgVisionBase", "#cfgVisionKey", "#cfgVisionModel",
                "#cfgVisionVersion", "#visionTest", "#visionTestOut", "#visionStyleHint"):
        assert page.locator(sel).count() == 1, "缺少视觉配置项 %s" % sel

    # 文本大模型分组标题不再声称包含拍照批改
    txt = page.evaluate("() => document.querySelector('#adminBox').innerText")
    assert "文本大模型" in txt, "通用 LLM 分组应明确只管文本任务"
    assert "视觉模型（拍照批改 / 图片识别）" in txt, "缺少独立的视觉模型分组标题"


def test_vision_style_row_independent_of_text(page):
    """2. 两个分组各自控制 Azure 版本行，互不牵连"""
    _open_admin(page)
    assert page.locator("#rowVisionVersion").is_hidden()
    assert page.locator("#rowApiVersion").is_hidden()

    page.select_option("#cfgVisionStyle", "azure")
    page.wait_for_timeout(120)
    assert page.locator("#rowVisionVersion").is_visible(), "视觉选 Azure 应显示其版本行"
    assert page.locator("#rowApiVersion").is_hidden(), "文本大模型不应跟着显示版本行"
    assert "deployment" in page.locator("#visionStyleHint").inner_text()

    page.select_option("#cfgVisionStyle", "custom")
    page.wait_for_timeout(120)
    assert page.locator("#rowVisionVersion").is_hidden()
    assert "原样请求" in page.locator("#visionStyleHint").inner_text()

    # 反向：文本切 Azure 不影响视觉
    page.select_option("#cfgApiStyle", "azure")
    page.wait_for_timeout(120)
    assert page.locator("#rowApiVersion").is_visible()
    assert page.locator("#rowVisionVersion").is_hidden()


def test_save_submits_vision_fields(page):
    """3. 保存载荷含 5 个 vision_* 字段 + Key"""
    sent = {}

    def handler(route):
        sent.update(json.loads(route.request.post_data or "{}"))
        route.fulfill(status=200, content_type="application/json",
                      body=json.dumps({"ok": True, "saved": sorted(sent.keys()),
                                       "active": {"llm": True, "llm_style": "openai", "vision": True,
                                                  "asr": False, "ocr_hw": False}}))

    page.route("**/api/admin/settings", handler)
    _open_admin(page)
    page.fill("#cfgVisionBase", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    page.fill("#cfgVisionKey", "sk-vision-e2e")
    page.fill("#cfgVisionModel", "qwen-vl-max")
    page.click("#admSave")
    page.wait_for_timeout(600)

    for k, v in (("vision_base_url", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
                 ("vision_api_key", "sk-vision-e2e"),
                 ("vision_model", "qwen-vl-max"),
                 ("vision_api_style", "openai"),
                 ("vision_api_version", "2024-02-15-preview")):
        assert sent.get(k) == v, "保存载荷缺少 %s（实际 %r）" % (k, sent.get(k))


def test_key_field_never_holds_secret_and_blank_omits_key(page):
    """4. Key 字段：不回显原文；留空保存时载荷里没有 vision_api_key

    说明：loadAdminSettings 的掩码回填只对已登录管理员执行，而 e2e 的静态站
    （127.0.0.1）在 LD.Auth.guard 里直接放行、不建立登录态，这条分支在 e2e 下不可达。
    因此这里断言两件事：① 字段初始恒为空（永不承载原文）；② 留空保存不提交 Key
    ——后端据此保留已存密钥（该后端行为由 tests/test_vision_channel.py 覆盖）。
    """
    sent = {}

    def put_handler(route):
        sent.update(json.loads(route.request.post_data or "{}"))
        route.fulfill(status=200, content_type="application/json",
                      body=json.dumps({"ok": True, "saved": sorted(sent.keys()),
                                       "active": {"llm": False, "vision": True}}))

    page.route("**/api/admin/settings", put_handler)
    _open_admin(page)

    assert page.locator("#cfgVisionKey").input_value() == "", "Key 输入框不得预置任何值"

    page.fill("#cfgVisionBase", "https://vision.example.com/v1")
    page.fill("#cfgVisionModel", "qwen-vl-max")
    page.click("#admSave")
    page.wait_for_timeout(600)

    assert "vision_api_key" not in sent, "留空 Key 不应出现在保存载荷里：%r" % sent
    assert sent.get("vision_base_url") == "https://vision.example.com/v1"
    assert sent.get("vision_model") == "qwen-vl-max"

    # 填了 Key 则必须提交
    sent.clear()
    page.fill("#cfgVisionKey", "sk-vision-typed")
    page.click("#admSave")
    page.wait_for_timeout(600)
    assert sent.get("vision_api_key") == "sk-vision-typed", sent


def test_vision_detect_button(page):
    """5. 「检测连接（含图片）」走 /api/admin/vision-test 并如实展示结果"""
    state = {"mode": "ok"}

    def handler(route):
        if state["mode"] == "ok":
            body = {"ok": True, "stage": "ok", "style": "openai", "model": "qwen-vl-max",
                    "latency_ms": 318, "reply": "OK", "hint": "OpenAI 兼容：地址填到 /v1 即可"}
        else:
            body = {"ok": False, "stage": "request", "style": "openai", "model": "deepseek-chat",
                    "http_status": 400, "message": "HTTP 400 · invalid image", "hint": ""}
        route.fulfill(status=200, content_type="application/json",
                      body=json.dumps(body, ensure_ascii=False))

    page.route("**/api/admin/vision-test", handler)
    _open_admin(page)

    page.click("#visionTest")
    page.wait_for_function("() => document.querySelector('#visionTestOut').textContent.includes('图片识别可用')")
    out = page.locator("#visionTestOut").inner_text()
    assert "qwen-vl-max" in out and "318 ms" in out, out

    state["mode"] = "bad"
    page.click("#visionTest")
    page.wait_for_function("() => document.querySelector('#visionTestOut').textContent.includes('请求失败')")
    out = page.locator("#visionTestOut").inner_text()
    assert "HTTP 400" in out and "invalid image" in out, out


def test_detect_button_does_not_touch_text_channel(page):
    """5b. 两个检测按钮互不串线（视觉按钮不能打 llm-test）"""
    calls = []

    def vhandler(route):
        calls.append("vision")
        route.fulfill(status=200, content_type="application/json",
                      body=json.dumps({"ok": True, "stage": "ok", "style": "openai",
                                       "model": "qwen-vl-max", "latency_ms": 100,
                                       "reply": "OK", "hint": ""}))

    def lhandler(route):
        calls.append("llm")
        route.fulfill(status=200, content_type="application/json",
                      body=json.dumps({"ok": True, "stage": "ok", "style": "openai",
                                       "model": "deepseek-chat", "latency_ms": 90,
                                       "reply": "OK", "hint": ""}))

    page.route("**/api/admin/vision-test", vhandler)
    page.route("**/api/admin/llm-test", lhandler)
    _open_admin(page)

    page.click("#llmTest")
    page.wait_for_timeout(400)
    assert calls == ["llm"], calls
    page.click("#visionTest")
    page.wait_for_timeout(400)
    assert calls == ["llm", "vision"], calls


def test_no_channel_hint_points_to_admin_vision(page):
    """6. 无通道提示指向管理端视觉模型 + LINGUADE_VISION_*"""
    page.evaluate("""() => {
      const B = window.LD.Backend;
      B.visionState = () => 'off';
      B.visionLabel = () => '未配置识别通道';
    }""")
    goto(page, "ocrgrade", wait=400)
    txt = page.evaluate("() => document.getElementById('view').innerText")
    assert "视觉模型" in txt and "LINGUADE_VISION_BASE_URL" in txt, txt[:400]
    assert "文本模型（deepseek-chat 等）不能看图" in txt, "应明确说明纯文本模型无法承担图片识别"


def test_vision_ready_badge_when_backend_reports_vision(page, mock_api):
    """7. 健康检查带 vision → 拍照批改徽标显示后端视觉已就绪"""
    page.evaluate("""url => {
      const s = window.LD.Store.s;
      s.cfg.backend = url;
      window.LD.Store.save();
    }""", mock_api)
    # 让后端探测重新跑一次（换地址会失效缓存）
    page.evaluate("() => window.LD.Backend.probeHealth && window.LD.Backend.probeHealth()")
    page.wait_for_timeout(1200)
    goto(page, "ocrgrade", wait=500)
    txt = page.evaluate("() => document.getElementById('view').innerText")
    assert "后端视觉大模型已就绪" in txt, txt[:400]
    assert "当前没有可用的 AI 通道" not in txt, "有视觉通道时不应再显示无通道提示"