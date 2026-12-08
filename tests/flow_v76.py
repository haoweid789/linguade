# -*- coding: utf-8 -*-
"""2026-12-07 六维重构回归（SPEC 第六节；整改方案四、五）

覆盖：
  1. 六维结构与题数 3/3/3/2/2/2；第 1 题固定是「5 秒找错」（动词与时态 · A2）
  2. 按题数计分与 80/60 阈值；维度先验收缩 (对+1)/(题数+2)
  3. 同种子刷新不换题、从已答处续答；二次摸底不重复且难度分布一致
  4. 题池：每维每难度 ≥3 题、答案下标合法、选项无重复、听力录音文件存在且为 CC BY 4.0
  5. 报告页：六轴全有值 + 每轴「对/总」+ 最低两维「建议优先」；全站无「待测 / 未检测」
  6. 旧四维结果 → 升级提示，不画残缺雷达
"""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIMS = ["vocab", "kasus", "verb", "order", "reading", "listening"]


def _open(browser, url, init=None):
    ctx = browser.new_context()
    if init:
        ctx.add_init_script(init)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: %s" % e))
    pg.goto(url)
    pg.wait_for_timeout(400)
    return ctx, pg, errs


def _quiz(pg, js):
    return pg.evaluate("() => { const h = document.getElementById('quiz').__fq; %s }" % js)


def _answer_all(pg, wrong_every=0):
    """答完 15 题；wrong_every>0 时每 wrong_every 题故意答错一题。"""
    for i in range(15):
        q = _quiz(pg, "const q = h.questions[h.state.idx]; return { kind: q.kind, a: q.a, bad: q.bad || [], order: h.state.order[h.state.idx], dim: q.dim, lv: q.lv, id: q.id };")
        wrong = wrong_every and i % wrong_every == 0
        if q["kind"] == "token":
            bad = q["bad"][0]
            if wrong:
                # 连点两个非错误词会揭示答案并记错
                good = [k for k in range(len(q["bad"])) if k != bad]
                pg.evaluate("""() => {
                  const box = document.querySelector('.fq-tokens');
                  const q = document.getElementById('quiz').__fq.questions[document.getElementById('quiz').__fq.state.idx];
                  const wrongIdx = [...Array(box.children.length).keys()].filter(i => q.bad.indexOf(i) < 0).slice(0, 2);
                  wrongIdx.forEach(i => box.children[i].click());
                }""")
                pg.wait_for_timeout(1100)
            else:
                pg.locator(".fq-tok").nth(bad).click()
        else:
            order = q["order"] or list(range(q["opts"]))
            pos = order.index(q["a"])
            if wrong:
                pos = (pos + 1) % len(order)
            pg.locator(".fq-opt").nth(pos).click()
        pg.wait_for_timeout(100)
        pg.locator(".fq-next").click()
        pg.wait_for_timeout(120)


def test_structure_counts_and_first_question(browser, site_url):
    ctx, pg, errs = _open(browser, site_url + "/site/diagnostic.html")
    r = _quiz(pg, """const ids = h.state.ids; const qs = h.questions;
      const byDim = {}; const byCell = {};
      qs.forEach((q, i) => { byDim[q.dim] = (byDim[q.dim] || 0) + 1; byCell[q.dim + ':' + q.lv] = (byCell[q.dim + ':' + q.lv] || 0) + 1; });
      return { n: qs.length, ids: ids, byDim: byDim, byCell: byCell, first: { dim: qs[0].dim, lv: qs[0].lv, kind: qs[0].kind },
               dims: window.LD_FUNNEL.DIMS.map(d => d.label) };""")
    assert r["n"] == 15 and len(set(r["ids"])) == 15, r
    assert r["byDim"] == {"vocab": 3, "kasus": 3, "verb": 3, "order": 2, "reading": 2, "listening": 2}, r["byDim"]
    assert r["byCell"] == {"vocab:A1": 1, "vocab:A2": 1, "vocab:B1": 1, "kasus:A1": 1, "kasus:A2": 1, "kasus:B1": 1,
                           "verb:A1": 1, "verb:A2": 1, "verb:B1": 1, "order:A2": 1, "order:B1": 1,
                           "reading:A2": 1, "reading:B1": 1, "listening:A1": 1, "listening:A2": 1}, r["byCell"]
    assert r["first"] == {"dim": "verb", "lv": "A2", "kind": "token"}, r["first"]
    assert r["dims"] == ["词汇", "格与冠词", "动词与时态", "语序", "阅读", "听力"], r["dims"]
    assert not errs, errs[:3]
    ctx.close()


def test_seed_survives_reload_and_resumes(browser, site_url):
    ctx, pg, errs = _open(browser, site_url + "/site/diagnostic.html")
    first = _quiz(pg, "return { ids: h.state.ids, seed: h.state.seed };")
    q = _quiz(pg, "const q = h.questions[0]; return { kind: q.kind, bad: q.bad || [], a: q.a, order: h.state.order[0] };")
    if q["kind"] == "token":
        pg.locator(".fq-tok").nth(q["bad"][0]).click()
    else:
        pg.locator(".fq-opt").nth(q["order"].index(q["a"])).click()
    pg.wait_for_timeout(120)
    pg.locator(".fq-next").click()   # 进到第 2 题但先不答
    pg.wait_for_timeout(120)
    pg.reload()
    pg.wait_for_selector(".fq")
    after = _quiz(pg, "return { ids: h.state.ids, seed: h.state.seed, idx: h.state.idx, answered: h.state.answers.length, step: document.querySelector('.fq-step').textContent };")
    assert after["ids"] == first["ids"] and after["seed"] == first["seed"], "刷新后题目必须不变"
    assert after["idx"] == 1 and after["answered"] == 1 and "2/15" in after["step"], after
    assert not errs, errs[:3]
    ctx.close()


def test_second_attempt_excludes_previous_and_keeps_difficulty_shape(browser, site_url):
    ctx, pg, errs = _open(browser, site_url + "/site/diagnostic.html")
    first = _quiz(pg, "return { ids: h.state.ids, seed: h.state.seed, cells: h.questions.map(q => q.dim + ':' + q.lv).sort() };")
    _answer_all(pg, wrong_every=3)
    assert "摸底完成" in pg.locator("#quiz").inner_text()
    saved = pg.evaluate("() => JSON.parse(localStorage.getItem('lingguang.diag'))")
    assert saved["v"] == 2 and saved["ids"] == first["ids"] and saved["seed"]
    pg.locator("[data-fq-redo]").click()
    pg.wait_for_selector(".fq")
    second = _quiz(pg, "return { ids: h.state.ids, seed: h.state.seed, cells: h.questions.map(q => q.dim + ':' + q.lv).sort() };")
    assert set(second["ids"]).isdisjoint(first["ids"]), "二次摸底不得重复上次题目"
    assert second["seed"] != first["seed"], "二次摸底必须换种子"
    assert second["cells"] == first["cells"], "难度分布必须一致"
    assert not errs, errs[:3]
    ctx.close()


def test_scoring_by_question_count_and_thresholds(browser, site_url):
    ctx, pg, _ = _open(browser, site_url + "/site/diagnostic.html")
    r = pg.evaluate("""() => {
      const F = window.LD_FUNNEL;
      const qs = F.questionsByIds(F.sessions.read().ids);
      const build = okList => qs.map((q, i) => ({ id: q.id, dim: q.dim, ok: okList(q, i), picked: 0 }));
      const all = build(() => true);
      const s100 = F.score(all, 1000);
      const s80 = F.score(build((q, i) => i < 12), 1000);     // 12/15 = 80%
      const s60 = F.score(build((q, i) => i < 9), 1000);      // 9/15 = 60%
      const s53 = F.score(build((q, i) => i < 8), 1000);      // 8/15 = 53%
      const s1 = F.score(build((q, i) => i === 0), 1000);
      return { a100: [s100.acc, s100.level], a80: [s80.acc, s80.level], a60: [s60.acc, s60.level],
               a53: [s53.acc, s53.level], a1: [s1.acc, s1.level],
               two: s1.by.listening, twoAbility: s1.ability.listening,
               zero: F.score(build((q, i) => i === 0).filter(a => a.dim !== "order"), 1000).ability.order };
    }""")
    assert r["a100"] == [100, "B1"], r
    assert r["a80"] == [80, "B1"], r
    assert r["a60"] == [60, "A2"], r
    assert r["a53"] == [53, "A1"], r
    assert r["a1"] == [7, "A1"], r
    # 2 题维度全错：(0+1)/(2+2)=25，不会变成 0；未答维度取先验 50
    assert r["two"] == {"n": 2, "ok": 0} and r["twoAbility"] == 25, r
    assert r["zero"] == 50, r
    ctx.close()


def test_pool_minimums_and_question_integrity(browser, site_url):
    ctx, pg, _ = _open(browser, site_url + "/site/diagnostic.html")
    r = pg.evaluate("""() => {
      const P = window.LD_FUNNEL_POOL; const cells = {}; const bad = [];
      P.forEach(q => {
        const k = q.dim + ':' + q.lv;
        cells[k] = (cells[k] || 0) + 1;
        if (q.kind === 'mcq' && !(q.a >= 0 && q.a < q.opts.length)) bad.push(q.id + ':a');
        if (q.kind === 'mcq' && new Set(q.opts).size !== q.opts.length) bad.push(q.id + ':dupopt');
        if (q.kind === 'token' && (q.dim !== 'verb' || q.lv !== 'A2' || q.bad.length !== 1)) bad.push(q.id + ':token');
        if (!q.why || !q.src) bad.push(q.id + ':meta');
      });
      return { total: P.length, cells: cells, bad: bad,
               listening: P.filter(q => q.kind === 'audio').map(q => ({ id: q.id, audio: q.audio, attrib: q.attrib })) };
    }""")
    assert 50 <= r["total"] <= 60, r["total"]
    need = {"vocab:A1": 3, "vocab:A2": 3, "vocab:B1": 3, "kasus:A1": 3, "kasus:A2": 3, "kasus:B1": 3,
            "verb:A1": 3, "verb:A2": 6, "verb:B1": 3, "order:A2": 3, "order:B1": 3,
            "reading:A2": 3, "reading:B1": 3, "listening:A1": 3, "listening:A2": 3}
    for cell, minimum in need.items():
        assert r["cells"].get(cell, 0) >= minimum, (cell, r["cells"])
    assert r["bad"] == [], r["bad"]
    assert len(r["listening"]) >= 6
    for item in r["listening"]:
        assert "CC BY 4.0" in item["attrib"] and "NC" not in item["attrib"], item
        assert (ROOT / "site" / item["audio"]).exists(), item
    # 80 段录音包本身不在本任务范围；至少确认题池没有引用 NC 录音（gretelen/driini/moskytoo 的编号）
    nc_ids = {"795008", "798519", "926069", "1071753", "1239805"}
    assert nc_ids.isdisjoint({i["id"] for i in r["listening"]})
    ctx.close()


def test_report_six_axes_counts_and_priority_tags(browser, site_url):
    ctx, pg, errs = _open(browser, site_url + "/site/diagnostic.html")
    _answer_all(pg, wrong_every=3)
    pg.goto(site_url + "/site/result.html")
    pg.wait_for_selector(".rp-radar svg")
    pg.wait_for_timeout(400)
    r = pg.evaluate("""() => {
      const labels = [...document.querySelectorAll('.rp-radar .fr-label')].map(t => t.textContent.trim());
      const counts = [...document.querySelectorAll('.rp-radar .fr-val')].map(t => t.textContent.trim());
      const weak = [...document.querySelectorAll('.rp-radar .fr-weak')].map(t => t.textContent.trim());
      const dims = [...document.querySelectorAll('.rp-dims .rp-dim')].map(e => e.innerText.replace(/[ \\n]+/g, ' ').trim());
      const body = document.getElementById('report').innerText;
      return { labels, counts, weak, dims, body: body };
    }""")
    assert r["labels"] == ["词汇", "格与冠词", "动词与时态", "语序", "阅读", "听力"], r["labels"]
    assert all("/" in c for c in r["counts"]), r["counts"]
    dens = sorted(c.split("/")[1] for c in r["counts"])
    nums = [int(c.split("/")[0]) for c in r["counts"]]
    assert dens == ["2", "2", "2", "3", "3", "3"], r["counts"]   # 每轴分母必须等于该维题数
    assert sum(nums) == 10, r["counts"]                          # 15 题里故意错 5 题
    assert len(r["weak"]) == 2 and set(r["weak"]) <= {"建议优先", "建议巩固"}, r["weak"]
    assert len(r["dims"]) == 6 and all("题 · 约" in d for d in r["dims"]), r["dims"]
    assert "你的德语能力画像" in r["body"]
    for word in ("待测", "未检测", "暂无数据"):
        assert word not in r["body"], word
    assert "口语和写作需要开口和动笔，摸底里不测" in r["body"]
    assert not errs, errs[:3]
    ctx.close()


def test_legacy_four_dimension_result_shows_upgrade_notice(browser, site_url):
    seed = {"diagnosed": True, "profile": {"level": "B1", "dailyMin": 30},
            "ability": {"vocab": 60, "grammar": 55, "listening": 50, "speaking": 50, "reading": 55, "writing": 50}}
    diag = {"level": "B1", "acc": 66, "min": 30, "focus": ["听力"], "t": 1, "funnel": True,
            "dims": {"vocab": {"n": 4, "ok": 3}, "grammar": {"n": 4, "ok": 2}, "reading": {"n": 4, "ok": 3}, "listening": {"n": 3, "ok": 1}}}
    ctx, pg, errs = _open(browser, site_url + "/site/result.html",
                          init="localStorage.setItem('lingguang.v1', %s); localStorage.setItem('lingguang.diag', %s)"
                               % (json.dumps(json.dumps(seed)), json.dumps(json.dumps(diag))))
    text = pg.locator("#report").inner_text()
    assert "画像已升级为六维" in text and "重新做 15 题摸底" in text
    assert "旧结果：起点估计 B1" in text
    assert pg.locator(".rp-radar").count() == 0, "旧数据不应画残缺雷达"
    ctx.close()
    # 落地页首屏：旧结果 → 示例画像 + 升级提示
    ctx, pg, errs2 = _open(browser, site_url + "/dist/landing.html",
                           init="localStorage.setItem('lingguang.v1', %s); localStorage.setItem('lingguang.diag', %s)"
                                % (json.dumps(json.dumps(seed)), json.dumps(json.dumps(diag))))
    pg.wait_for_selector("#heroRadar .fr")
    pg.wait_for_timeout(700)
    assert "画像已升级为六维" in pg.locator("#hrcCaption").inner_text()
    assert pg.locator("#heroRadar .fr-label").count() == 6
    ctx.close()


def test_landing_hero_uses_new_dimension_names(browser, site_url):
    ctx, pg, errs = _open(browser, site_url + "/dist/landing.html")
    pg.wait_for_selector("#heroRadar .fr")
    pg.wait_for_timeout(700)
    labels = pg.eval_on_selector_all("#heroRadar .fr-label", "els => els.map(e => e.textContent.trim())")
    assert labels == ["词汇", "格与冠词", "动词与时态", "语序", "阅读", "听力"], labels
    assert "动词与时态" in pg.locator("#hrcChips").inner_text()
    assert not errs, errs[:3]
    ctx.close()
