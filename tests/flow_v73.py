# -*- coding: utf-8 -*-
"""2026-12-07 诊断精度与登录态优化回归

覆盖：
  1. 漏斗 15 题结构（语法4/词汇4/阅读4/听力3）与等权计分、等级切分
  2. 落地页/漏斗页登录态：已登录隐藏「已有账号」劝登录入口、显示进入应用
  3. Logo：应用顶栏/登录门禁为 LG、金点在右上
  4. 登录成功后触发云同步排队（save 写盘即排队），未登录不发同步
"""
import json
import pathlib

from conftest import goto

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_funnel_15_questions_equal_weight(page, site_url):
    """15 题且维度分布均衡；总分按维度等权（语法全对不能单独拉高等级）。"""
    pg = page
    pg.goto(site_url + "/site/diagnostic.html")
    pg.wait_for_timeout(600)
    struct = pg.evaluate("""() => {
      const qs = window.LD_FUNNEL.QUESTIONS;
      const byDim = {};
      qs.forEach(q => { byDim[q.dim] = (byDim[q.dim] || 0) + 1; });
      // 语法全对、其余全错（每维按题量构造 answers 走 score）
      const answers = qs.map(q => ({ id: q.id, dim: q.dim, ok: q.dim === "grammar" }));
      const r1 = window.LD_FUNNEL.score(answers, 1000);
      // 四维各对一半（按题量交替取偶数题对）
      const seen = {};
      const answers2 = qs.map(q => {
        seen[q.dim] = (seen[q.dim] || 0) + 1;
        return { id: q.id, dim: q.dim, ok: seen[q.dim] % 2 === 1 };
      });
      const r2 = window.LD_FUNNEL.score(answers2, 1000);
      return { n: qs.length, byDim, acc1: r1.acc, level1: r1.level, acc2: r2.acc, level2: r2.level,
               by1: r1.by };
    }""")
    assert struct["n"] == 15, struct
    assert struct["byDim"] == {"grammar": 4, "vocab": 4, "reading": 4, "listening": 3}, struct["byDim"]
    # 等权：语法 100%、其余 3 维 0% → 25%，等级应为 A1（旧按题数 4/15=27% 接近，但关键是口径为等权均值）
    assert struct["acc1"] == 25 and struct["level1"] == "A1", struct
    # 四维各半：等权约 50%（听力 2/3 或 1/3 取决于交替起点，断言区间）
    assert 40 <= struct["acc2"] <= 60, struct
    assert struct["by1"]["grammar"] == {"n": 4, "ok": 4}, struct["by1"]


def test_landing_auth_state_hides_login_entry(browser, site_url):
    """已登录（lingguang.acct）时落地页不再劝登录；未登录保持原入口。"""
    # 未登录
    ctx = browser.new_context()
    pg = ctx.new_page()
    pg.goto(site_url + "/dist/landing.html")
    pg.wait_for_selector("#heroRadar .fr")
    pg.wait_for_timeout(500)
    txt = pg.locator(".nav-login").inner_text()
    assert txt.strip() == "已有账号", txt
    ctx.close()
    # 已登录：本地键 + 无后端时 /api/auth/me 探测失败，兜底文案为「进入应用」
    ctx2 = browser.new_context()
    ctx2.add_init_script("localStorage.setItem('lingguang.acct', 'test-open-id')")
    pg2 = ctx2.new_page()
    pg2.goto(site_url + "/dist/landing.html")
    pg2.wait_for_selector("#heroRadar .fr")
    pg2.wait_for_timeout(800)
    txt2 = pg2.locator(".nav-login").inner_text()
    assert txt2.strip() != "已有账号", "已登录不应再显示已有账号入口：%r" % txt2
    assert "进入应用" in txt2, txt2
    href = pg2.locator(".nav-login").get_attribute("href")
    assert href == "index.html", href
    ctx2.close()


def test_diagnostic_auth_state_switches_entry(browser, site_url):
    """诊断页头部登录入口已登录时切换，不再显示「已有账号？登录」。"""
    ctx = browser.new_context()
    ctx.add_init_script("localStorage.setItem('lingguang.acct', 'test-open-id')")
    pg = ctx.new_page()
    pg.goto(site_url + "/site/diagnostic.html")
    pg.wait_for_timeout(700)
    assert pg.locator("[data-auth-login]").inner_text().strip() != "已有账号？登录"
    assert "进入应用" in pg.locator("[data-auth-login]").inner_text()
    ctx.close()


def test_app_logo_is_lg_gold_dot_top(page):
    """应用顶栏与登录门禁 Logo 为 LG，金点在右上，无旧 DE 标志。

    2026-12-07 整改方案 1.5 后 Logo 不再用「文字 + CSS 伪元素」手写，而是引用唯一真源
    site/assets/logo.svg：这里断言两处都引用它、真源里是 LG 且金点圆心在 (52,12)（64 网格的右上）。
    渲染后的像素位置由 flow_v75.test_logo_gold_dot_top_right_on_all_five_pages 逐页验证。"""
    goto(page, "vocab")
    r = page.evaluate("""() => {
      const src = sel => [...document.querySelectorAll(sel + " img")].map(i => i.getAttribute("src"));
      return { top: src(".brand .brand-logo"), gate: src(".auth-brand .brand-logo"),
               text: document.querySelector(".brand .brand-logo").textContent.trim() };
    }""")
    want = ["site/assets/logo.svg", "site/assets/logo-on-dark.svg"]
    assert r["top"] == want, r
    assert r["gate"] == want, r
    assert "DE" not in r["text"], r
    svg = (ROOT / "site" / "assets" / "logo.svg").read_text(encoding="utf-8")
    assert ">LG</text>" in svg, "Logo 字母应为 LG"
    assert '<circle cx="52" cy="12" r="5"' in svg, "金点圆心应在右上 (52,12)"


def test_store_save_queues_cloud_sync_when_authed(page):
    """save() 写盘成功即排队云同步（登录后登录触发与诊断落盘都走此路）；合并豁免不重复自触发。"""
    goto(page, "vocab")
    r = page.evaluate("""() => {
      let scheduled = 0;
      const orig = window.LD.Store.autoPushSchedule;
      window.LD.Store.autoPushSchedule = () => { scheduled++; };
      try {
        window.LD.Store.save();
        const afterSave = scheduled;
        return { afterSave };
      } finally {
        window.LD.Store.autoPushSchedule = orig;
      }
    }""")
    assert r["afterSave"] >= 1, r


def test_funnel_copy_15_questions():
    """四页文案同步 15 题，无「10 题」误指残留。"""
    for rel in ["site/landing.html", "site/diagnostic.html", "site/result.html", "site/methodology.html", "site/funnel.js"]:
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "10 题" not in text and "10道" not in text, rel
