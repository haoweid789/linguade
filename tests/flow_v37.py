# -*- coding: utf-8 -*-
"""2026-11-18 专项训练合并 + 德语特色拆散后的落点回归

覆盖：
  1. /drill、/german 旧路由重定向，不白屏
  2. special 恰好四个技能页签；翻译页签含三个子块
  3. 语法专项（原 drill 三块）可练，学情分析直达能预选到「冠词性别」
  4. 性别反应（原 german 性别训练器）落进单词练习；答错进错题本（module=单词, type=性别）
  5. 易混字符（原 german chars）落进发音专项
  6. 阴阳中性速查（原 german table）落进句法纠错的语法速查卡
"""
from conftest import goto, view_html


def test_legacy_routes_redirect(page):
    """/drill 与 /german 不再存在，但必须重定向到新落点而不是白屏。"""
    page.evaluate("() => window.LD.router.go('drill')")
    page.wait_for_timeout(400)
    assert page.evaluate("() => window.LD.router.current()") == "special"
    assert "专项训练" in view_html(page)

    page.evaluate("() => window.LD.router.go('german')")
    page.wait_for_timeout(400)
    assert page.evaluate("() => window.LD.router.current()") == "vocab"
    assert "单词练习" in view_html(page)


def test_special_has_exactly_four_tabs(page):
    goto(page, "special")
    tabs = page.locator("#view .scenes .scene-chip[data-tab]")
    assert tabs.count() == 4, "专项训练必须恰好四个技能页签"
    names = [tabs.nth(i).inner_text().strip() for i in range(4)]
    assert names == ["听力训练", "口语测评", "阅读理解", "翻译"], names


def test_translate_tab_has_three_subs(page):
    goto(page, "special")
    page.locator('#view .scene-chip[data-tab="translate"]').click()
    page.wait_for_timeout(300)
    subs = page.locator("#spBody [data-sub]")
    assert subs.count() == 3, "翻译页签应含 德→中 / 中→德 / 语法专项"
    labels = [subs.nth(i).inner_text().strip().split("\n")[0] for i in range(3)]
    assert labels[0].startswith("德→中")
    assert labels[1].startswith("中→德")
    assert labels[2].startswith("语法专项")


def test_grammar_sub_block_runs(page):
    """语法专项（原 drill）：三个题型块，能答题并出结果。"""
    goto(page, "special")
    page.locator('#view .scene-chip[data-tab="translate"]').click()
    page.wait_for_timeout(250)
    page.locator("#spBody [data-sub]").nth(2).click()
    page.wait_for_timeout(350)
    assert page.locator("#gquiz").count() == 1, "语法专项未渲染"
    assert page.locator("[data-g]").count() == 3, "应有冠词性别 / 动词变位 / 介词支配格三块"
    assert "冠词性别 · 规则要点" in view_html(page)
    page.locator("#gopts .list-item").first.click()
    page.wait_for_timeout(200)
    assert "下一题" in view_html(page) or "查看结果" in view_html(page)


def test_analytics_drill_link_presets_art(page):
    """学情分析「专项训练 · 冠词性别」直达后，专项页应预选冠词性别。"""
    page.evaluate("""() => {
      const S = window.LD.Store.s;
      S.log = [];
      S.bkt = { "art:Hund": 0.30 };
      S.bktN = { "art:Hund": 2 };
      window.LD.Store.save();
    }""")
    goto(page, "analytics")
    btn = page.locator("#weakMerged [data-drill]")
    assert btn.count() == 1, "art: 知识点应给出专项训练按钮"
    btn.first.click()
    page.wait_for_timeout(500)
    assert page.evaluate("() => window.LD.router.current()") == "special"
    assert "冠词性别 · 规则要点" in view_html(page), "应预选到冠词性别"


def test_gender_mode_in_vocab(page):
    """性别反应（原 german 性别训练器）：单词练习里能答题，答错进错题本。"""
    goto(page, "vocab")
    page.locator("#genderMode").click()
    page.wait_for_timeout(350)
    assert page.locator("#gopts [data-g]").count() == 3, "性别反应应给出 der/die/das 三个选项"

    wrong = page.evaluate("""() => {
      const w = document.querySelector('#stage .vocab-word');
      if (!w) return null;
      const de = w.textContent.trim();
      const lex = (window.LD_LEX || []).find(x => x[0] === de);
      if (!lex) return null;
      return ['der','die','das'].find(g => g !== lex[1]);
    }""")
    if wrong:
        page.locator('#gopts [data-g="%s"]' % wrong).click()
        page.wait_for_timeout(250)
        n = page.evaluate(
            "() => window.LD.Store.s.wrong.filter(x => x.module === '单词' && x.type === '性别').length"
        )
        assert n >= 1, "答错应记入错题本（module=单词, type=性别）"
    else:
        assert "跳过" in view_html(page) or "性别反应" in view_html(page)


def test_chars_mode_in_phonetics(page):
    """易混字符（原 german chars）落进发音专项。"""
    goto(page, "phonetics")
    page.locator('[data-mode="chars"]').click()
    page.wait_for_timeout(300)
    html = view_html(page)
    assert "对立对小测" in html
    assert "ß" in html and "ss" in html
    btns = page.locator("#mp button")
    assert btns.count() >= 6
    btns.first.click()
    page.wait_for_timeout(100)


def test_gender_table_in_grammar_ref(page):
    """阴阳中性速查（原 german table）落进句法纠错的语法速查卡。"""
    goto(page, "grammar")
    html = view_html(page)
    assert "阴阳中性速查" in html
    assert "后缀规律" in html
    assert "易错例外" in html
    assert "-chen" in html


def test_no_console_errors_on_special(page, errors):
    goto(page, "special")
    page.locator('#view .scene-chip[data-tab="speech"]').click()
    page.wait_for_timeout(400)
    page.locator('#view .scene-chip[data-tab="reading"]').click()
    page.wait_for_timeout(400)
    page.locator('#view .scene-chip[data-tab="listening"]').click()
    page.wait_for_timeout(400)
    real = [e for e in errors if "favicon" not in e and "/api/health" not in e]
    assert real == [], real