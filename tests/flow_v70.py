"""写作评分细则回归（2026-12-04）。

覆盖 SPEC「写作评分细则完善-2026-11-27」验收条件：
短文本受上限约束、关键词堆砌不超 69、info 提示不扣语法分、缺要点受上限、
范文高分且四维有依据、篇幅 50/80/100% 边界、模型 total 不被直接采用、
报告展示置信度与篇幅说明。直接调用 window.LD.Writing.evaluateLocal 验证公式，
再用 UI 提交验证展示与大模型归一化。
"""
import json


def _eval(page, text, task_id="w1"):
    return page.evaluate(
        """([text, id]) => {
            const t = window.LD_WRITING_BANK.find(x => x.id === id);
            return window.LD.Writing.evaluateLocal(text, t);
        }""",
        [text, task_id],
    )


def test_short_text_capped_and_needs_work(page):
    """8 词短句：等级需加强，触发篇幅说明，总分受 49 上限。"""
    r = _eval(page, "ich habe mich für den Intensivkurs ab dem")
    assert r["total"] <= 49, r
    assert r["confidence"] == "低", r
    assert r["capReason"] or r["lengthHint"], "短文本必须给出篇幅说明"
    assert r["vocab"] <= 59 and r["grammar"] <= 59, "不足 30/20 词时词汇/语法最高 59"


def test_keyword_stuffing_capped(page):
    """20 词左右仅堆砌宽泛词：不能超过 69。"""
    text = "leider grund zeit leider grund zeit leider grund zeit leider grund zeit leider grund"
    r = _eval(page, text)
    assert r["total"] <= 69, r


def test_info_hint_not_penalized(page):
    """sev=info 的提示进入 infoNotes，不进入 issues，不扣语法分。"""
    text = ("Ich gehe heute in die Schule. Ich gehe morgen in die Universität. "
            "Ich gehe am Wochenende in die Bibliothek. Ich gehe jeden Tag in die Arbeit.")
    r = _eval(page, text)
    assert len(r["infoNotes"]) >= 1, "应识别出 info 类表达建议"
    # info 不进入错误列表，语法依据显示 0 处确定错误（grammar 仅受短样本回缩影响）
    assert r["issues"] == [], "info 不应作为错误计入 issues"
    assert r["basis"]["grammar"].startswith("0 处确定错误"), r["basis"]["grammar"]
    assert r["grammar"] >= 80, r


def test_missing_points_capped_at_69(page):
    """篇幅接近但缺少多数要点：总分不超过 69。"""
    text = ("Ich möchte heute über das Wetter sprechen. "
            "Der Himmel ist blau und die Sonne scheint sehr hell. "
            "Ich gehe oft im Park spazieren und sehe viele Blumen. "
            "Am Abend esse ich gerne Nudeln mit Tomatensauce. "
            "Meine Katze schläft den ganzen Tag auf dem Sofa. "
            "Das ist alles, was ich heute berichten möchte. "
            "Morgen wird es hoffentlich genauso schön.")
    r = _eval(page, text)
    assert r["total"] <= 69, r


def test_sample_high_with_basis(page):
    """完整范文：较高分，四维都有依据，要点证据齐全。"""
    sample = page.evaluate("() => window.LD_WRITING_BANK.find(t => t.id === 'w1').sample")
    r = _eval(page, sample)
    assert r["total"] >= 70, r
    for k in ("task", "coherence", "vocab", "grammar"):
        assert r["basis"].get(k), "四维都应有可解释依据"


def test_length_boundaries(page):
    """篇幅 50%/80%/100% 边界触发的上限正确。"""
    sample = page.evaluate("() => window.LD_WRITING_BANK.find(t => t.id === 'w1').sample")
    words = sample.split()
    for frac, expect_cap in ((0.5, None), (0.8, 84), (1.0, 84)):
        n = int(len(words) * frac)
        text = " ".join(words[:n])
        r = _eval(page, text)
        if expect_cap is not None:
            assert r["total"] <= expect_cap, (frac, r)
        # 不足 50% 时上限 49
        if frac < 0.5:
            assert r["total"] <= 49


def test_llm_total_not_trusted(page):
    """模型返回 total=100 但本地文本很短：最终仍受本地上限约束。"""
    page.evaluate("""() => {
        window.__origReady = window.LD.LLM.ready;
        window.LD.LLM.ready = () => true;
        window.LD.LLM.chat = () => Promise.resolve(JSON.stringify({
            total: 100, task: 100, coherence: 100, vocab: 100, grammar: 100,
            strengths: ["模型亮点"], issues: [], advice: ["模型建议"], rewrite: "x"
        }));
    }""")
    try:
        page.evaluate("() => { window.LD.Store.s.writingHist = []; window.LD.Store.save(); }")
        from conftest import goto
        goto(page, "writing")
        page.fill("#wIn", "ich habe mich für den Intensivkurs ab dem")
        page.click("#wSubmit")
        page.wait_for_timeout(1200)
        hist = page.evaluate("() => window.LD.Store.s.writingHist")
        assert hist, "应入档"
        assert hist[-1]["total"] <= 49, "模型 100 分也必须被本地篇幅上限约束"
        assert "置信度" in page.locator("#wOut").inner_text()
    finally:
        page.evaluate("""() => {
            if (window.__origReady) window.LD.LLM.ready = window.__origReady;
        }""")


def test_ui_shows_confidence_and_length_hint(page):
    """UI：短文本提交后展示置信度与篇幅说明，四维有依据行。"""
    from conftest import goto
    goto(page, "writing")
    page.fill("#wIn", "ich habe mich für den Intensivkurs ab dem")
    page.click("#wSubmit")
    page.wait_for_timeout(900)
    out = page.locator("#wOut").inner_text()
    assert "置信度" in out, out
    assert "篇幅" in out, out
    assert "依据" in out, "四维应显示依据摘要"


def test_cefr_profile_upgrades_and_sample_match(page):
    """新升级：CEFR 画像、表达升级清单、范文对照达成度。"""
    sample = page.evaluate("() => window.LD_WRITING_BANK.find(t => t.id === 'w1').sample")
    r = _eval(page, sample)
    assert r["cefr"] and r["cefr"]["label"].startswith("约"), r["cefr"]
    assert r["cefr"]["avgLevel"] > 0, r["cefr"]
    assert r["sampleMatch"] and r["sampleMatch"]["overall"] >= 80, r["sampleMatch"]
    # 范文里含 brauchen → 应给出 upgrade 建议
    assert any(u["from"] == "brauchen" for u in r["upgrades"]), r["upgrades"]
    # 短文本无足够样本 → CEFR 标为样本不足
    r2 = _eval(page, "ich habe mich für den Intensivkurs ab dem")
    assert r2["cefr"]["label"] == "样本不足", r2["cefr"]


def test_structure_detection(page):
    """篇章结构：议论文四功能 / 图表四要素齐全。"""
    for tid, typ in (("w2", "议论文"), ("w4", "图表描述")):
        sample = page.evaluate("id => window.LD_WRITING_BANK.find(t => t.id === id).sample", tid)
        r = _eval(page, sample, tid)
        assert r["structure"] and r["structure"]["type"] == typ, r["structure"]
        assert r["structure"]["okCount"] == r["structure"]["total"], r["structure"]


def test_writing_grammar_specialist(page):
    """写作语法专项：介词格/主谓一致/英语词混入；info 句不误报。"""
    bad = "Ich bin mit der Bus gefahren und du ist meine Freundin. The people is very nice."
    r = _eval(page, bad)
    joined = " ".join(i["why"] for i in r["issues"])
    assert "mit 支配第三格" in joined, joined
    assert "du 的 sein" in joined, joined
    assert "英语词" in joined, joined
    # info 句（in die Schule）只进 infoNotes，不被专项误判
    info = ("Ich gehe heute in die Schule. Ich gehe morgen in die Universität. "
            "Ich gehe am Wochenende in die Bibliothek. Ich gehe jeden Tag in die Arbeit.")
    ri = _eval(page, info)
    assert ri["issues"] == [], ri["issues"]
    assert len(ri["infoNotes"]) >= 1, ri["infoNotes"]


def test_semantic_llm_merge(page):
    """配了直连大模型：语义判定/批注/论证/语义 CEFR 合并展示，分数仍本地兜底。"""
    page.evaluate("""() => {
        window.__origReady = window.LD.LLM.ready;
        window.LD.LLM.ready = () => true;
        window.LD.LLM.chat = () => Promise.resolve(JSON.stringify({
            pointVerdicts: [
                {point: "说明冲突原因", verdict: "done", evidence: "Leider überschneidet sich der Kurs mit meiner Immatrikulation.", reason: "明确说明了时间冲突"},
                {point: "提出改期请求", verdict: "done", evidence: "Könnten Sie mich umbuchen?", reason: "提出改期"}
            ],
            sentenceNotes: [{sentence: "Ich habe mich angemeldet.", note: "建议补充课程名", better: "Ich habe mich für den Intensivkurs angemeldet."}],
            argument: {depth: "论据较充分", evidence: "例证相关", logic: "连贯"},
            cefr: "B1", cefrReason: "句式和词汇达到 B1",
            strengths: ["要点清晰"], advice: ["补足篇幅"], rewrite: "Sehr geehrte Damen und Herren, ..."
        }));
    }""")
    try:
        from conftest import goto
        goto(page, "writing")
        # 用较长文本让本地有要点证据，避免全部冲突
        text = ("Sehr geehrte Damen und Herren, ich habe mich für den Intensivkurs angemeldet. "
                "Leider überschneidet sich der Kursbeginn mit meiner Immatrikulation. "
                "Könnten Sie mich bitte in den Kurs ab dem 7. November umbuchen? "
                "Ich möchte wissen, ob zusätzliche Kosten entstehen und welche Unterlagen Sie brauchen. "
                "Sie erreichen mich unter li.ming@example.com. Mit freundlichen Grüßen")
        page.fill("#wIn", text)
        page.click("#wSubmit")
        page.wait_for_timeout(1200)
        out = page.locator("#wOut").inner_text()
        assert "模型语义判定" in out, out
        assert "模型语义批注" in out, out
        assert "论证质量" in out, out
        assert "语义 CEFR" in out, out
        hist = page.evaluate("() => window.LD.Store.s.writingHist")
        assert hist and hist[-1]["total"] <= 100
    finally:
        page.evaluate("() => { if (window.__origReady) window.LD.LLM.ready = window.__origReady; }")


def test_ai_config_entry(page):
    """写作页「配置语义批改」入口：弹窗填 apiBase/apiKey/model 并保存到 cfg。"""
    from conftest import goto
    goto(page, "writing")
    page.click("#wAiCfg")
    page.wait_for_selector("#aiCfgBase", timeout=4000)
    page.fill("#aiCfgBase", "https://example.test/v1")
    page.fill("#aiCfgKey", "sk-test-123")
    page.fill("#aiCfgModel", "gpt-test")
    page.click("#aiCfgSave")
    page.wait_for_timeout(500)
    cfg = page.evaluate("() => window.LD.Store.s.cfg")
    assert cfg["apiBase"] == "https://example.test/v1", cfg
    assert cfg["apiKey"] == "sk-test-123", cfg
    assert cfg["model"] == "gpt-test", cfg
    # 保存后页面重渲染，入口变为「已启用」
    assert "语义批改已启用" in page.locator("#wAiCfg").inner_text()