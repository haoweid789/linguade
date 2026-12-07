# -*- coding: utf-8 -*-
"""2026-12-07 线上全量检查后硬伤修复回归

覆盖：
  1. 句法纠错页渲染不再因 LD_RULES 缺失崩溃（checks 读取加防御）
  2. 本地规则纠错 LD_RULES 缺失时安全返回空结果，不抛错
  3. 句法纠错页在正常数据下可打开并完成一次诊断
"""
from conftest import goto


def test_grammar_page_opens(page):
    """句法纠错路由正常渲染（线上旧包曾因 reading 'checks' 崩溃）。"""
    goto(page, "grammar")
    assert "德语句法纠错" in page.locator("#view").inner_text()
    assert page.locator("#gCheck").count() == 1


def test_grammar_diagnose_works(page):
    """输入错误句并检查，得到诊断输出（本地规则通道）。"""
    goto(page, "grammar")
    page.locator("#gIn").fill("Ich habe gestern ins Kino gegangen.")
    page.locator("#gCheck").click()
    page.wait_for_timeout(800)
    out = page.locator("#gOut").inner_text()
    assert out.strip(), "应有诊断输出"
    assert "bin" in out or "sein" in out, out[:300]


def test_localcheck_survives_missing_rules(page):
    """LD_RULES 缺失时 localCheck 安全返回，不抛 TypeError。"""
    goto(page, "grammar")
    r = page.evaluate("""() => {
      const saved = window.LD_RULES;
      const out = {};
      try {
        window.LD_RULES = undefined;
        out.missing = window.LD.LLM.localCheck("Ich habe gestern ins Kino gegangen.");
      } catch (e) { out.missingErr = String(e); }
      try {
        window.LD_RULES = {};
        out.empty = window.LD.LLM.localCheck("Ich habe gestern ins Kino gegangen.");
      } catch (e) { out.emptyErr = String(e); }
      window.LD_RULES = saved;
      out.restored = window.LD.LLM.localCheck("Ich habe gestern ins Kino gegangen.").length;
      return out;
    }""")
    assert r.get("missingErr") is None, r
    assert r.get("emptyErr") is None, r
    assert r["missing"] == [] and r["empty"] == [], r
    assert r["restored"] >= 1, r
