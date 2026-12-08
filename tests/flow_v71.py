# -*- coding: utf-8 -*-
"""2026-12-07 专项听力/翻译与写作识图修复回归

覆盖：
  1. 专项训练内嵌听力：题型可切换、复述可评分、听音选义可判分（ROUTE 收口不再作废 token）
  2. 翻译页签：单词 / 句子两种范围；单词德→中键入判分；句子德→中 / 中→德可提交并显示参考译文
  3. 错题本：旧「专项训练」来源迁移为「翻译」「语法专项」，筛选 chip 不再笼统
  4. 写作识图：醒目上传区；已有正文时替换/追加/取消；识别侧评分按篇幅封顶；可跳转拍照批改结果
"""
import json
import re

from conftest import goto, view_html


def test_embedded_listening_mode_and_scoring(page):
    """专项训练里的听力必须能切题型、能判分 —— 之前 ROUTE 事件会立刻作废本轮 token。"""
    goto(page, "special")
    page.locator('#view .scene-chip[data-tab="listening"]').click()
    page.wait_for_timeout(400)

    # 切到句子复述
    page.locator('[data-m="repeat"]').click()
    page.wait_for_timeout(400)
    assert "句子复述" in page.locator(".scene-chip.active[data-m]").inner_text()
    assert page.locator("#rOk").count() == 1, "复述模式应有评分按钮"

    # 手动输入后评分必须出反馈
    page.fill("#rIn", "Das ist ein Test.")
    page.locator("#rOk").click()
    page.wait_for_timeout(400)
    fb = page.locator("#fb").inner_text()
    assert "评分" in fb and "原句" in fb, fb
    assert page.locator("#next").count() == 1
    page.locator("#next").click()
    page.wait_for_timeout(300)

    # 听音选义点选项也必须判分
    page.locator('[data-m="choice"]').click()
    page.wait_for_timeout(400)
    assert page.locator("#opts .list-item").count() == 4
    page.locator("#opts .list-item").first.click()
    page.wait_for_timeout(300)
    assert "原文" in page.locator("#fb").inner_text()


def test_translate_word_typed(page):
    """单词德→中改为键入翻译：按词库释义比对，不再四选一。"""
    goto(page, "special")
    page.locator('#view .scene-chip[data-tab="translate"]').click()
    page.wait_for_timeout(300)
    assert page.locator("[data-scope]").count() == 2, "翻译应有单词/句子范围切换"
    assert page.locator("#opts").count() == 0, "单词德→中不应再出四选一"

    word = page.evaluate("() => document.querySelector('#subBody .vocab-word').innerText.trim()")
    zh = page.evaluate("""w => {
      const hit = (window.LD_LEX || []).find(x => x[0] === w);
      return hit ? hit[2] : '';
    }""", word)
    assert zh, "题面单词应在词库中"
    sense = re.split(r"[；;，,、/]", zh)[0]
    page.fill("#typed", sense)
    page.locator("#checkTyped").click()
    page.wait_for_timeout(250)
    assert "✓" in page.locator("#fb").inner_text(), page.locator("#fb").inner_text()


def test_translate_sentence_both_directions(page):
    """句子翻译：德→中 / 中→德都能提交并给出参考译文，且不是选择题。"""
    goto(page, "special")
    page.locator('#view .scene-chip[data-tab="translate"]').click()
    page.wait_for_timeout(250)
    page.locator('[data-scope="sentence"]').click()
    page.wait_for_timeout(350)

    # 德→中
    de = page.evaluate("() => document.querySelector('#subBody .de').innerText.trim()")
    zh = page.evaluate("""de => {
      const hit = (window.LD_LEX || []).find(x => x[5] === de);
      return hit ? hit[6] : '';
    }""", de)
    assert zh, "德→中题面应能在词库找到参考译文"
    page.fill("#tIn", zh)
    page.locator("#tCheck").click()
    page.wait_for_timeout(300)
    fb = page.locator("#fb").inner_text()
    assert "参考译文" in fb and "字面接近度" in fb, fb
    assert "下一题" in fb

    # 中→德
    page.locator('[data-sub="zh_de"]').click()
    page.wait_for_timeout(350)
    # 题面是从词库里随机取的：直接把卡片文字与词库做「包含」匹配，
    # 不再依赖按换行切出的那一行（空白/换行在不同环境下不稳定，曾导致偶发失败）
    hit2 = page.evaluate("""() => {
      const card = document.querySelector('#subBody .card');
      const text = (card ? card.innerText : '').replace(/\\s+/g, '');
      const lex = window.LD_LEX || [];
      const h = lex.find(x => x[6] && text.includes(String(x[6]).replace(/\\s+/g, '')));
      return h ? [h[5], h[6]] : null;
    }""")
    assert hit2, "中→德题面应能在词库找到参考译文"
    de2, zh2 = hit2[0], hit2[1]
    page.fill("#tIn", de2)
    page.locator("#tCheck").click()
    page.wait_for_timeout(300)
    fb2 = page.locator("#fb").inner_text()
    assert "参考译文" in fb2 and "词面命中率" in fb2, fb2


def test_notebook_legacy_special_source_migrated(browser, site_url):
    """旧错题的 module=专项训练 应在加载时迁移成具体模块，筛选 chip 不再笼统。"""
    seed = {
        "diagnosed": True,
        "profile": {"name": "迁移测试", "exam": "TestDaF", "level": "B1", "dailyMin": 30, "lang": "bilingual", "examDate": ""},
        "cfg": {"apiBase": "", "apiKey": "", "model": "", "backend": "", "theme": "light", "llmOn": False},
        "ability": {"vocab": 60, "grammar": 55, "listening": 50, "speaking": 50, "reading": 55, "writing": 50},
        "wrong": [
            {"id": "l1", "module": "专项训练", "type": "翻译", "wrong": "der Zug", "right": "火车", "why": "翻译题作答错误", "t": 1759800000000},
            {"id": "l2", "module": "专项训练", "type": "冠词性别", "wrong": "Tisch", "right": "der", "source": "桌子", "why": "「Tisch」= der Tisch", "t": 1759800001000},
            {"id": "l3", "module": "专项训练", "type": "介词支配格", "wrong": "für dem", "right": "für den", "why": "für 支配第四格", "t": 1759800002000},
        ],
    }
    ctx = browser.new_context()
    ctx.add_init_script("localStorage.setItem('lingguang.v1', %s)" % json.dumps(json.dumps(seed, ensure_ascii=False)))
    pg = ctx.new_page()
    pg.goto(site_url + "/index.html")
    pg.wait_for_selector(".nav-item", timeout=20000)
    pg.evaluate("() => window.LD.router.go('notebook')")
    pg.wait_for_timeout(400)
    chips = pg.locator(".scene-chip").all_inner_texts()
    assert "专项训练" not in chips, chips
    assert "翻译" in chips and "语法专项" in chips, chips
    modules = pg.evaluate("() => window.LD.Store.s.wrong.map(w => w.module)")
    assert modules == ["翻译", "语法专项", "语法专项"], modules
    ctx.close()


def test_writing_ocr_entry_choice_and_cap(page, sample_png):
    """写作识图：上传区可读；正文已有文字时替换/追加；识别分按篇幅封顶；可跳拍照批改。"""
    transcript = ("Sehr geehrte Damen und Herren, ich habe mich fuer den Kurs angemeldet. "
                  "Leider gibt es einen Termin. Bitte buchen Sie mich um. Danke.")
    page.evaluate("""(transcript) => {
      window.LD.Backend.visionState = () => 'direct';
      window.LD.Backend.visionLabel = () => '直连视觉模型已就绪';
      const payload = {
        transcript, confidence: 0.9, comments: '总体不错',
        score: { overall: 95, task: 92, coherence: 90, vocab: 88, grammar: 90 }
      };
      window.fetch = () => Promise.resolve({ ok: true, json: () => Promise.resolve({
        choices: [{ message: { content: JSON.stringify(payload) } }]
      }) });
    }""", transcript)
    # 让 LLM.ready() 为真（直连通道）
    page.evaluate("""() => {
      const c = window.LD.Store.s.cfg;
      c.apiBase = 'https://example.test/v1'; c.apiKey = 'k'; c.model = 'm';
      window.LD.Store.save();
    }""")
    goto(page, "writing")
    page.wait_for_timeout(300)

    zone = page.locator("#wImgZone")
    assert zone.count() == 1, "写作页应有醒目的识图上传区"
    assert "手写作文" in zone.inner_text()
    assert page.evaluate("() => parseFloat(getComputedStyle(document.querySelector('#wImgZone div div')).fontSize) >= 13")

    # 空正文：识别后直接填入
    with page.expect_file_chooser() as fc:
        page.locator("#wImg").click()
    fc.value.set_files(sample_png)
    page.wait_for_timeout(800)
    assert len(page.input_value("#wIn")) > 100
    out = page.locator("#wOut").inner_text()
    assert "图片识别参考分" in out
    assert "49 / 100" in out, "不足 40 词的转录，识别侧总分应封顶 49：" + out
    assert "查看完整识别与批改" in out

    # 已有正文：先给替换/追加/取消，追加保留原文
    page.fill("#wIn", "Ich habe schon einen Text.")
    with page.expect_file_chooser() as fc2:
        page.locator("#wImg").click()
    fc2.value.set_files(sample_png)
    page.wait_for_timeout(800)
    assert page.locator("#wImgChoice").is_visible()
    page.locator('[data-img-act="append"]').click()
    page.wait_for_timeout(250)
    val = page.input_value("#wIn")
    assert val.startswith("Ich habe schon einen Text.") and len(val) > 120, val

    # 跳转拍照批改并直接显示识别结果
    page.locator("#wOcrDetail").click()
    page.wait_for_timeout(500)
    assert page.evaluate("() => window.LD.router.current()") == "ocrgrade"
    assert "识别与批改结果" in view_html(page)
    assert page.evaluate("() => (document.querySelector('#ocrTranscript')||{}).value.length") > 100
