"""flow_v46 · 图片识别通道状态（visionState）与徽标不谎报

覆盖：
  1. LD.Backend.visionState / visionLabel 存在，无通道时返回 off + 未配置识别通道
  2. 无通道时拍照批改页徽标不得出现「已就绪」字样
  3. 无通道时点识别直接给出配置指引（AI 通道 / LINGUANG_OCR_*），不发请求
  4. 配了后端后（mock 报 ocr=true）徽标转为已就绪，并允许发起识别
"""
from conftest import goto


def _point_backend(page, url):
    page.evaluate("(url) => { window.LD.Store.s.cfg.backend = url; window.LD.Store.save(); }", url)


def test_vision_state_api_exists(page):
    r = page.evaluate("""() => ({
      vs: typeof window.LD.Backend.visionState,
      vl: typeof window.LD.Backend.visionLabel,
      st: window.LD.Backend.visionState(),
      label: window.LD.Backend.visionLabel()
    })""")
    assert r["vs"] == "function" and r["vl"] == "function"
    assert r["st"] == "off", "本地静态托管 + 无直连 key，应判定为无通道"
    assert r["label"] == "未配置识别通道"


def test_badge_does_not_claim_ready_without_channel(page):
    goto(page, "ocrgrade")
    badge = page.locator("#ocrAiTag")
    assert badge.count() == 1
    text = badge.inner_text()
    assert "已就绪" not in text, "没有通道时不得显示「已就绪」（旧实现只看后端可达就误报）"
    assert "未配置识别通道" in text
    assert "tag-warn" in (badge.get_attribute("class") or "")


def test_run_without_channel_shows_setup_guide(page, sample_png):
    goto(page, "ocrgrade")
    page.set_input_files("#ocrFile", sample_png)
    page.wait_for_timeout(300)
    page.click("#ocrRun")
    page.wait_for_timeout(800)
    out = page.locator("#ocrOut").inner_text()
    assert "AI 通道" in out
    assert "LINGUANG_OCR_BASE_URL" in out, "应给出具体要配的环境变量"
    assert "批改失败" not in out, "无通道时不应发出注定失败的请求"


def test_backend_with_ocr_channel_flips_badge(page, mock_api):
    _point_backend(page, mock_api)
    goto(page, "ocrgrade")
    page.wait_for_timeout(600)
    assert page.evaluate("() => window.LD.Backend.visionState()") == "llm"
    badge = page.locator("#ocrAiTag")
    assert "已就绪" in badge.inner_text()
    assert "tag-ok" in (badge.get_attribute("class") or "")

def test_ocr_result_can_jump_to_grammar_and_writing(page, mock_api, sample_png):
    """拍照批改结果页的两个跳转：转录送进句法纠错 / 写作批改，且不丢结果。"""
    page.evaluate("(url) => { window.LD.Store.s.cfg.backend = url; window.LD.Store.save(); }", mock_api)
    goto(page, "ocrgrade")
    page.set_input_files("#ocrFile", sample_png)
    page.wait_for_timeout(500)
    page.click("#ocrRun")
    page.wait_for_timeout(1800)
    assert page.locator("#ocrToGrammar").count() == 1
    assert page.locator("#ocrToWriting").count() == 1

    page.locator("#ocrToGrammar").click()
    page.wait_for_timeout(1200)
    assert page.evaluate("() => window.LD.router.current()") == "grammar"
    assert "gegangen" in page.input_value("#gIn"), "转录文本应带入句法纠错输入框"
    assert len(page.locator("#gOut").inner_text()) > 20, "应自动触发诊断"

    goto(page, "ocrgrade")
    page.set_input_files("#ocrFile", sample_png)
    page.wait_for_timeout(500)
    page.click("#ocrRun")
    page.wait_for_timeout(1800)
    page.locator("#ocrToWriting").click()
    page.wait_for_timeout(900)
    assert page.evaluate("() => window.LD.router.current()") == "writing"
    assert "gegangen" in page.input_value("#wIn"), "转录文本应带入写作批改正文"
