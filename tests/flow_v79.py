# -*- coding: utf-8 -*-
"""2026-12-08 P1-4：结果页做成转化终点（A 总结 / B 雷达 / C 错题归因 / D 今日 3 件事 / E 等待名单最后）。

  - 区块顺序：总结 → 雷达 → 归因 → 今日 → 7 天计划 → 等待名单（最后一个 section）
  - 错题归因按题池的 rule 标签聚合，数字与本次作答一致
  - 今日 3 件事：正好 3 条，第一条对着错误最多的规则；每题都有 rule 标签
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

SEED_WRONG_VERB = """() => {
  const F = window.LD_FUNNEL;
  const s = F.sessions.read();
  const qs = F.questionsByIds(s.ids);
  const answers = qs.map(q => ({ id: q.id, dim: q.dim, ok: q.dim !== "verb", picked: q.dim !== "verb" ? (q.a || 0) : -1 }));
  const r = F.score(answers, 180000);
  r.ids = s.ids; r.seed = s.seed;
  return F.save(r);
}"""


def _open_result(browser, site_url):
    ctx = browser.new_context()
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(site_url + "/dist/diagnostic.html", wait_until="load")
    pg.wait_for_selector(".fq", timeout=20000)
    pg.evaluate(SEED_WRONG_VERB)
    pg.goto(site_url + "/dist/result.html", wait_until="load")
    pg.wait_for_selector("#report .rp-radar", timeout=20000)
    pg.wait_for_timeout(300)
    return ctx, pg, errs


def test_result_page_blocks_order_and_waitlist_last(browser, site_url):
    """五区块顺序：总结在前，雷达其次，归因、今日、计划，等待名单是最后一个 section"""
    ctx, pg, errs = _open_result(browser, site_url)
    r = pg.evaluate("""() => {
      const y = sel => { const el = document.querySelector(sel); return el ? el.getBoundingClientRect().top : null; };
      const secs = [...document.querySelectorAll('#report .rp-sec')].map(s => s.id || '(none)');
      return {
        summary: y('.rp-summary'), radar: y('.rp-radar'), attr: y('#attribution'), today: y('#today'),
        plan: y('#plan'), waitlist: y('#waitlist'), secs,
        lastSec: secs[secs.length - 1],
        cards: document.querySelectorAll('#today .rp-today-card').length
      };
    }""")
    assert r["summary"] < r["radar"], r
    assert r["radar"] < r["attr"] < r["today"] < r["plan"] < r["waitlist"], r
    assert r["lastSec"] == "waitlist", "等待名单应是最后一个区块：%s" % r["secs"]
    assert r["cards"] == 3, "今日 3 件事应正好 3 条：%d" % r["cards"]
    assert not errs, errs[:3]
    ctx.close()


def test_attribution_groups_wrong_answers_by_rule(browser, site_url):
    """归因数字必须等于本次作答按 rule 聚合的真实结果，不能写死"""
    ctx, pg, errs = _open_result(browser, site_url)
    expected = pg.evaluate("""() => {
      const F = window.LD_FUNNEL, r = F.load();
      const byId = {}; F.POOL.forEach(q => byId[q.id] = q);
      const map = {};
      (r.answers || []).forEach(a => {
        const q = byId[a.id]; if (!q || !q.rule) return;
        const k = q.dim + '|' + q.rule;
        map[k] = map[k] || { rule: q.rule, dim: q.dim, wrong: 0, total: 0 };
        map[k].total += 1; if (!a.ok) map[k].wrong += 1;
      });
      return Object.keys(map).map(k => map[k]).filter(x => x.wrong > 0)
        .sort((a, b) => (b.wrong - a.wrong) || (b.total - a.total) || (a.rule < b.rule ? -1 : 1));
    }""")
    assert expected, "种子结果应当有错题"
    rows = pg.evaluate("""() => [...document.querySelectorAll('#attribution .rp-rules .row')].map(r => ({
        rule: r.querySelector('b').textContent.trim(),
        cnt: r.querySelector('.cnt').textContent.trim()
    }))""")
    assert rows, "应渲染错题归因行"
    for i, exp in enumerate(expected[:4]):
        assert rows[i]["rule"] == exp["rule"], (i, rows[i], exp)
        assert rows[i]["cnt"].startswith("%d / %d 题错" % (exp["wrong"], exp["total"])), (rows[i], exp)


def test_today_first_item_matches_top_rule(browser, site_url):
    """今日 3 件事的第一条对着错误最多的规则（同一套聚合）"""
    ctx, pg, errs = _open_result(browser, site_url)
    top = pg.evaluate("""() => {
      const F = window.LD_FUNNEL, r = F.load();
      const byId = {}; F.POOL.forEach(q => byId[q.id] = q);
      const m = {};
      (r.answers || []).forEach(a => { const q = byId[a.id]; if (!q || !q.rule || a.ok) return;
        const k = q.rule; m[k] = (m[k] || 0) + 1; });
      return Object.keys(m).sort((a, b) => m[b] - m[a] || (a < b ? -1 : 1))[0] || '';
    }""")
    first = pg.locator("#today .rp-today-card").first.inner_text()
    assert top and top in first, "第一条今日任务应提到错误最多的规则 %r，实际：%r" % (top, first)


def test_every_pool_item_has_rule_tag():
    """题池 56 题每题都要有 rule 标签（结果页聚合依赖它）"""
    import json
    import subprocess

    code = ('globalThis.window=globalThis;window.LD_FUNNEL_POOL=[];'
            'new Function(require("fs").readFileSync("site/funnel-pool.js","utf-8"))();'
            'console.log(JSON.stringify(window.LD_FUNNEL_POOL.map(q=>({id:q.id,rule:q.rule||""}))));')
    r = subprocess.run(["node", "-e", code], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    items = json.loads(r.stdout)
    missing = [x["id"] for x in items if not x["rule"].strip()]
    assert not missing, "缺 rule 标签：%s" % missing
