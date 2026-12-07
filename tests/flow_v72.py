# -*- coding: utf-8 -*-
"""2026-12-07 Lingguang 改名 + 漏斗合并回归

覆盖：
  1. 旧 localStorage 键（linguade.*）在应用启动时复制到 lingguang.*，老数据不丢
  2. 诊断漏斗：旧键迁移、老用户每日目标不被覆盖、保存成功提示、结果页文案
  3. 句法透视：主语不再标成宾语，介词短语正确归组
  4. 漏斗/落地页不再出现「注册可选」的误导文案
"""
import json

from conftest import goto

OLD_KEY = "lingua" + "de.v1"
OLD_ACCT = "lingua" + "de.acct"


def _new_context(browser, seed_key, seed_value):
    ctx = browser.new_context()
    ctx.add_init_script(
        "localStorage.setItem(%s, %s)" % (json.dumps(seed_key), json.dumps(json.dumps(seed_value, ensure_ascii=False)))
    )
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e)))
    pg.on("console", lambda m: errs.append("CONSOLE " + m.text) if m.type == "error" else None)
    return ctx, pg, errs


def test_app_migrates_old_storage_key(browser, site_url):
    """旧 linguade.v1 在应用启动后应复制到 lingguang.v1，xp/每日目标保留。"""
    old_state = {
        "version": 4, "diagnosed": True, "xp": 321,
        "profile": {"name": "老用户", "exam": "TestDaF", "level": "B1", "dailyMin": 60,
                    "lang": "bilingual", "examDate": ""},
        "cfg": {"theme": "light"},
        "ability": {"vocab": 70, "grammar": 65, "listening": 60, "speaking": 55, "reading": 65, "writing": 60},
        "wrong": [{"id": "w1", "module": "单词", "type": "vocab", "wrong": "der Zug", "right": "火车", "why": "火车", "t": 1759800000000}],
    }
    ctx, pg, errs = _new_context(browser, OLD_KEY, old_state)
    pg.goto(site_url + "/index.html")
    pg.wait_for_selector(".nav-item", timeout=20000)
    pg.wait_for_timeout(500)
    state = pg.evaluate("() => JSON.parse(localStorage.getItem('lingguang.v1') || 'null')")
    assert state, "新键 lingguang.v1 应已生成"
    assert state.get("xp") == 321, state.get("xp")
    assert state.get("profile", {}).get("dailyMin") == 60, state.get("profile")
    assert pg.evaluate("k => localStorage.getItem(k) !== null", OLD_KEY), "旧键应保留用于回滚"
    assert not errs, errs[:3]
    ctx.close()


def test_funnel_migrates_and_keeps_daily_goal(browser, site_url):
    """漏斗：旧键迁移、老用户每日 60 分钟不被覆盖、保存成功、结果页要求账号。"""
    old_state = {
        "version": 4, "diagnosed": True, "xp": 99,
        "profile": {"name": "老用户", "exam": "TestDaF", "level": "B1", "dailyMin": 60,
                    "lang": "bilingual", "examDate": ""},
        "ability": {"vocab": 70, "grammar": 65, "listening": 60, "speaking": 55, "reading": 65, "writing": 60},
    }
    ctx, pg, errs = _new_context(browser, OLD_KEY, old_state)
    pg.goto(site_url + "/site/diagnostic.html")
    pg.wait_for_timeout(500)

    # 六维改造后题目按种子分层抽取、选项顺序也由种子打乱：
    # 逐题从测验句柄读当前题的正确答案，位置随题目变化，不能写死下标。
    for step in range(15):
        q = pg.evaluate("""() => {
          const h = document.getElementById('quiz').__fq;
          const q = h.questions[h.state.idx];
          return { kind: q.kind, a: q.a, bad: q.bad || [], opts: (q.opts || []).length, order: h.state.order[h.state.idx] };
        }""")
        if q["kind"] == "token":
            pg.locator(".fq-tok").nth(q["bad"][0]).click()
        else:
            order = q["order"] or list(range(q["opts"]))
            pg.locator(".fq-opt").nth(order.index(q["a"])).click()
        pg.wait_for_timeout(120)
        pg.locator(".fq-next").click()
        pg.wait_for_timeout(150)

    summary = pg.locator("#quiz").inner_text()
    assert "摸底完成" in summary, summary[:200]
    assert "结果已保存在本机" in summary, summary[:200]

    state = pg.evaluate("() => JSON.parse(localStorage.getItem('lingguang.v1') || 'null')")
    assert state and state.get("profile", {}).get("dailyMin") == 60, state.get("profile")
    assert pg.evaluate("k => localStorage.getItem(k) !== null", OLD_KEY), "旧键应保留"

    pg.goto(site_url + "/site/result.html")
    pg.wait_for_timeout(500)
    report = pg.locator("#report").inner_text()
    assert "建议优先" in report or "最强项" in report, report[:300]
    assert "需账号" in report, "结果页应明确进入应用需要账号"
    assert not errs, errs[:3]
    ctx.close()


def test_syntax_roles_fixed(page):
    """句法透视：Ich 为主语；mit dem Bus / zur Universität 为介词短语。"""
    goto(page, "syntax")
    r = page.evaluate("""() => {
      const a = window.LD.Syntax.analyze("Ich bin gestern mit dem Bus zur Universität gefahren.");
      const b = window.LD.Syntax.analyze("Der Student schreibt seiner Professorin eine lange E-Mail.");
      return { a: a.tokens.map(x => [x.clean, x.role]), b: b.tokens.map(x => [x.clean, x.role]) };
    }""")
    a = dict(r["a"])
    assert a["Ich"] == "主语", r["a"]
    assert a["bin"] == "谓语" and a["gefahren"] == "谓语", r["a"]
    assert a["Bus"] == "介词短语" and a["Universität"] == "介词短语", r["a"]
    b = dict(r["b"])
    assert b["Der"] == "主语" and b["Student"] == "主语", r["b"]
    assert b["Professorin"] == "宾语" and b["E-Mail"] == "宾语", r["b"]


def test_funnel_copy_requires_account():
    """漏斗/落地页不再宣称注册可选；进入应用明确需要账号。"""
    import pathlib
    root = pathlib.Path(__file__).resolve().parent.parent
    diag = (root / "site" / "diagnostic.html").read_text(encoding="utf-8")
    landing = (root / "site" / "landing.html").read_text(encoding="utf-8")
    result = (root / "site" / "result.html").read_text(encoding="utf-8")
    methodology = (root / "site" / "methodology.html").read_text(encoding="utf-8")
    for name, text in [("diagnostic", diag), ("landing", landing), ("result", result), ("methodology", methodology)]:
        assert "注册是可选的" not in text, name
        assert "登录 / 注册可选" not in text, name
    assert "进入应用需要账号" in diag or "进入应用需账号" in diag
    assert "进入应用需要账号" in landing or "进入应用需账号" in landing
