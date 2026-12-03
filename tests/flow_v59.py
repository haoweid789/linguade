"""flow_v59 · 损坏轮次队列的自愈（2026-11-24）

现象（用户录屏）：单词页打开即报「这个页面没能打开」（Cannot read properties of
null (reading 'isDue')），重试后某张卡显示「undefined · 新词」。
原因：旧版本/云端留下的 vocabRound.queue 里有 null 或缺少 de 的条目，
续做时被原样当作词卡使用。
"""
from conftest import goto

VALID = {
    "de": "Haus", "art": "das", "zh": "房子", "pos": "noun", "lv": "A1",
    "ex": "Das Haus ist groß.", "exzh": "这房子很大。", "formOf": "", "formKind": "",
    "reg": "", "qa": "human", "isDue": False, "reps": 0, "ok": 0, "bad": 0, "ef": 2.5,
}


def _seed_round(page, queue):
    page.evaluate(
        """(queue) => {
          const S = window.LD.Store.s;
          S.vocabRound = { roundId: "r-bad", module: "vocab", at: Date.now(),
                           idx: 0, done: [], finished: false, queue };
          window.LD.Store.save();
        }""",
        queue,
    )


def test_corrupt_round_entries_are_dropped(page):
    _seed_round(page, [None, {"de": "", "zh": ""}, VALID])
    goto(page, "vocab")
    page.wait_for_timeout(600)
    body = page.locator("#view").inner_text()
    assert "这个页面没能打开" not in body, "坏条目不应再触发整页错误"
    assert "undefined" not in body, "不该渲染出 undefined 词卡"
    assert "Haus" in body, "有效词条应保留并继续"
    saved = page.evaluate("() => window.LD.Store.s.vocabRound")
    assert saved and len(saved["queue"]) == 1
    first = saved["queue"][0]
    assert (first["de"] if isinstance(first, dict) else first) == "Haus"


def test_speech_does_not_claim_ready_when_backend_asr_is_off(page):
    page.evaluate("() => { window.LD.Store.s.cfg.backend = 'http://mock.local'; window.LD.Store.save(); }")
    page.route("**/api/health", lambda r: r.fulfill(
        status=200, json={"ok": True, "llm": True, "asr": False, "vision": False,
                          "tts": {"channel": "off", "ready": False}, "ocr": False}))
    goto(page, "speech")
    page.wait_for_timeout(1200)
    body = page.locator("#view").inner_text()
    assert "Whisper 转写已就绪" not in body, "后端未配置 ASR 时不能报就绪"
    assert "本机直连转写已就绪" not in body


def test_all_invalid_round_falls_back_to_fresh_queue(page):
    _seed_round(page, [None, {}])
    goto(page, "vocab")
    page.wait_for_timeout(800)
    body = page.locator("#view").inner_text()
    assert "这个页面没能打开" not in body
    assert "undefined" not in body
    assert page.evaluate("() => window.LD.Store.s.vocabRound") is None, "无效轮次应被清掉"
    assert page.locator(".vocab-word").count() == 1, "应回退到正常的新队列"