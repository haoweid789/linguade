# -*- coding: utf-8 -*-
"""2026-12-07 灵光整改方案落地回归（SPEC：docs/Spec/2026-12-07-灵光整改方案落地）

第一段 · 品牌与文案：
  - 五个页面标题 / og 元信息 / canonical
  - Logo 单一真源：页面只引用 assets/logo.svg，金点在右上；单文件产物内联为 data: URI
  - 定价表述清零；「Lingguang」前必有「灵光」（代码与存储键除外）
  - 登录态条件渲染：已登录看不到「登录 / 注册 / 已有账号」，会话失效时回退访客态
"""
import json
import pathlib
import re

import pytest

from conftest import goto

ROOT = pathlib.Path(__file__).resolve().parent.parent
FUNNEL_PAGES = ["landing.html", "diagnostic.html", "result.html", "methodology.html"]
AUTH_WORDS = ["登录", "注册", "已有账号"]
TEXT_SUFFIXES = {".html", ".js", ".css", ".json", ".webmanifest", ".svg", ".txt", ".xml"}


def _site_texts():
    """方案第八节「全站搜索」的范围：site/、src/、index.html、dist/ 下的文本文件。"""
    files = [ROOT / "index.html"]
    for top in ("site", "src", "dist"):
        files += [p for p in (ROOT / top).rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIXES]
    return [(p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8", errors="replace")) for p in files]


def _open(browser, url, authed=False, viewport=None, init=None):
    ctx = browser.new_context(viewport=viewport or {"width": 1280, "height": 800})
    if authed:
        ctx.add_init_script("localStorage.setItem('lingguang.acct', 'u-test-open-id')")
    if init:
        ctx.add_init_script(init)
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: %s" % e))
    pg.goto(url)
    pg.wait_for_timeout(700)
    return ctx, pg, errs


# ---------------------------------------------------------------- 品牌

def test_page_titles_and_meta_follow_brand_table():
    """方案 1.2：五个页面标题、og:title / og:site_name；落地页 canonical 指向根路径。"""
    want = {
        "site/landing.html": "灵光 Lingguang · 德语备考自适应学习系统",
        "site/diagnostic.html": "灵光 Lingguang · 4 分钟德语起点摸底",
        "site/methodology.html": "灵光 Lingguang · 方法与来源",
        "index.html": "灵光 Lingguang · 多模态双语德语备考学习系统",
    }
    for rel, title in want.items():
        html = (ROOT / rel).read_text(encoding="utf-8")
        m = re.search(r"<title[^>]*>([^<]*)</title>", html)
        assert m and m.group(1) == title, (rel, m and m.group(1))
    landing = (ROOT / "site" / "landing.html").read_text(encoding="utf-8")
    assert '<meta property="og:site_name" content="灵光 Lingguang">' in landing
    assert re.search(r'<meta property="og:title" content="灵光 Lingguang · [^"]+">', landing)
    assert '<link rel="canonical" href="https://deutschweg.asia/">' in landing
    assert (ROOT / "site" / "og-image.png").stat().st_size > 20000
    assert (ROOT / "dist" / "og-image.png").read_bytes() == (ROOT / "site" / "og-image.png").read_bytes()
    assert "陪伴" not in (ROOT / "index.html").read_text(encoding="utf-8")
    assert "陪伴" not in (ROOT / "site" / "manifest.webmanifest").read_text(encoding="utf-8")


# 「全站搜索」里属于学习内容、不是站点商业表述的两类命中（如实登记在自检记录第八节 #3）：
#   - 考试资源库里第三方教材的标价：「定价 €22,99」「定价 68 元」「定价 €未确认」
#   - 词库词条 Kreditkarte = 信用卡 及其例句
CONTENT_PRICE = re.compile(r"定价 (?:€|\d+ ?元)")
CONTENT_CARD = re.compile(r"Kreditkarte[^\n\]]{0,80}信用卡")


def test_no_pricing_copy_anywhere():
    """方案第二节 + 第八节 #3：站点自己的定价 / 信用卡表述清零。

    剔除上面两类学习内容后，site/、src/、index.html、dist/ 里不得再有这两个词；
    漏斗页与应用外壳（不含内置词库与资源库数据）必须是字面零命中。"""
    for rel, text in _site_texts():
        rest = CONTENT_CARD.sub("", CONTENT_PRICE.sub("", text))
        assert "定价" not in rest and "信用卡" not in rest, rel
        if rel.startswith("site/") or rel == "index.html" or (rel.startswith("dist/") and rel != "dist/index.html") \
                or (rel.startswith("src/") and not rel.startswith("src/data/")):
            assert "定价" not in text and "信用卡" not in text, rel


def test_visible_brand_is_always_lingguang_with_chinese_name(browser, site_url):
    """第八节 #4：页面可见文字与标题里，「Lingguang」前面必须是「灵光」。"""
    bare = re.compile(r"(?<!灵光 )(?<!灵光)Lingguang")
    for path in ["/dist/" + p for p in FUNNEL_PAGES] + ["/index.html"]:
        ctx, pg, _ = _open(browser, site_url + path)
        if path == "/index.html":
            pg.wait_for_selector(".nav-item", timeout=20000)
        text = pg.title() + "\n" + pg.evaluate("document.body.innerText")
        ctx.close()
        assert "灵光 Lingguang" in text, path
        assert bare.findall(text) == [], (path, [text[max(0, m.start() - 12):m.end() + 4] for m in bare.finditer(text)])


# ---------------------------------------------------------------- Logo

_PIXELS = """async (img) => {
  if (!img.complete || !img.naturalWidth) await new Promise(r => { img.onload = r; img.onerror = r; });
  const c = document.createElement('canvas'); c.width = 64; c.height = 64;
  const g = c.getContext('2d'); g.drawImage(img, 0, 0, 64, 64);
  const px = (x, y) => Array.from(g.getImageData(x, y, 1, 1).data).slice(0, 3);
  return { natural: img.naturalWidth, dot: px(52, 12), topLeft: px(10, 10), bottomRight: px(54, 54), bottomLeft: px(10, 54), src: img.getAttribute('src').slice(0, 40) };
}"""


def _near(rgb, want, tol=12):
    return all(abs(a - b) <= tol for a, b in zip(rgb, want))


def _assert_logo_pixels(r, where):
    gold, navy = (0xC9, 0xA0, 0x5A), (0x2C, 0x3A, 0x55)
    assert r["natural"] > 0, (where, r)
    assert _near(r["dot"], gold), "金点应在右上 (52,12)：%s %s" % (where, r)
    for corner in ("topLeft", "bottomRight", "bottomLeft"):
        assert _near(r[corner], navy), "其余三角应是深蓝底：%s %s" % (where, r)


def test_logo_gold_dot_top_right_on_all_five_pages(browser, site_url):
    """第八节 #5：五个页面渲染出来的 Logo 金点都在右上角（逐页取像素验证，不看源码）。"""
    for page_name in FUNNEL_PAGES:
        ctx, pg, errs = _open(browser, site_url + "/dist/" + page_name)
        img = pg.locator("header a[aria-label='灵光 Lingguang 首页'] img")
        assert img.count() == 1 and img.get_attribute("src") == "assets/logo.svg", page_name
        _assert_logo_pixels(img.evaluate(_PIXELS), page_name)
        assert pg.locator("link[rel='icon']").get_attribute("href") == "assets/logo.svg", page_name
        assert not errs, (page_name, errs[:3])
        ctx.close()
    ctx, pg, errs = _open(browser, site_url + "/dist/index.html")
    pg.wait_for_selector(".nav-item", timeout=20000)
    for sel in (".brand .brand-logo img.logo-light", ".auth-brand .brand-logo img.logo-light"):
        img = pg.locator(sel)
        assert img.count() == 1, sel
        r = img.evaluate(_PIXELS)
        assert r["src"].startswith("data:image/svg+xml;base64,"), "单文件版 Logo 必须内联：%s" % r
        _assert_logo_pixels(r, sel)
    ctx.close()


def test_logo_single_source_files():
    """Logo 只有一个源文件；派生图标由 build 生成并与真源一致；页面不再手写 Logo。"""
    src = (ROOT / "site" / "assets" / "logo.svg").read_text(encoding="utf-8")
    assert '<circle cx="52" cy="12" r="5" fill="#C9A05A"/>' in src and 'fill="#2C3A55"' in src
    for rel in ("site/icon.svg", "deploy/icon.svg", "dist/icon.svg", "dist/assets/logo.svg"):
        assert (ROOT / rel).read_text(encoding="utf-8") == src, rel
    dark = (ROOT / "site" / "assets" / "logo-on-dark.svg").read_text(encoding="utf-8")
    assert 'stroke="#E8ECF4"' in dark and '<circle cx="52" cy="12" r="5" fill="#C9A05A"/>' in dark
    for name in FUNNEL_PAGES:
        html = (ROOT / "site" / name).read_text(encoding="utf-8")
        assert "<i>LG</i>" not in html and "data:image/svg+xml" not in html, name
    css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8") + (ROOT / "site" / "funnel.css").read_text(encoding="utf-8")
    assert ".brand-logo::after" not in css and ".flogo i::after" not in css
    dist = (ROOT / "dist" / "index.html").read_text(encoding="utf-8")
    assert "site/assets/logo" not in dist, "单文件产物不得保留对 site/ 的外部引用"
    assert dist.count("data:image/svg+xml;base64,") >= 5   # favicon + 登录门禁与顶栏各两版


def test_app_dark_theme_uses_light_stroke_logo(page):
    """Logo 规范：深色背景用浅色描边版。"""
    goto(page, "vocab")
    r = page.evaluate("""() => {
      const vis = () => [...document.querySelectorAll('.brand .brand-logo img')]
        .filter(i => getComputedStyle(i).display !== 'none').map(i => i.className);
      document.documentElement.classList.remove('dark'); const light = vis();
      document.documentElement.classList.add('dark'); const dark = vis();
      document.documentElement.classList.remove('dark');
      return { light, dark };
    }""")
    assert r == {"light": ["logo-light"], "dark": ["logo-dark"]}, r


# ---------------------------------------------------------------- 登录态文案

def test_authed_funnel_pages_have_no_auth_words(browser, site_url):
    """第八节 #6（漏斗四页）：本机有账号标记时，可见文字里没有「登录 / 注册 / 已有账号」。"""
    for name in FUNNEL_PAGES:
        ctx, pg, errs = _open(browser, site_url + "/dist/" + name, authed=True)
        assert pg.evaluate("document.documentElement.classList.contains('is-authed')"), name
        text = pg.evaluate("document.body.innerText")
        hits = [w for w in AUTH_WORDS if w in text]
        assert hits == [], (name, [text[max(0, text.find(w) - 20):text.find(w) + 12] for w in hits])
        assert "进入应用" in text, name
        ctx.close()


def test_guest_funnel_pages_still_offer_login(browser, site_url):
    """访客态不受影响：入口仍在，data-authed 文案不出现。"""
    ctx, pg, _ = _open(browser, site_url + "/dist/diagnostic.html")
    assert not pg.evaluate("document.documentElement.classList.contains('is-authed')")
    assert pg.locator("[data-auth-login]").inner_text().strip() == "已有账号？登录"
    assert pg.locator("[data-authed]").first.is_hidden()
    assert "无需注册" in pg.evaluate("document.body.innerText")
    ctx.close()


def test_stale_account_marker_falls_back_to_guest(browser, site_url):
    """本机键还在、但服务端明确说未登录（已退出 / 会话过期）：回退访客态，不显示打不开的「进入应用」。"""
    ctx = browser.new_context()
    ctx.add_init_script("localStorage.setItem('lingguang.acct', 'u-test-open-id')")
    pg = ctx.new_page()
    pg.route("**/api/auth/me", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps({"ok": True, "authenticated": False})))
    pg.goto(site_url + "/dist/landing.html")
    pg.wait_for_selector("#heroRadar .fr")
    pg.wait_for_timeout(600)
    assert not pg.evaluate("document.documentElement.classList.contains('is-authed')")
    assert pg.locator(".nav-login").inner_text().strip() == "已有账号"
    ctx.close()
    # 服务端确认已登录：显示用户名
    ctx = browser.new_context()
    ctx.add_init_script("localStorage.setItem('lingguang.acct', 'u-test-open-id')")
    pg = ctx.new_page()
    pg.route("**/api/auth/me", lambda route: route.fulfill(
        status=200, content_type="application/json",
        body=json.dumps({"ok": True, "authenticated": True, "username": "kai", "open_id": "u-test-open-id"})))
    pg.goto(site_url + "/dist/landing.html")
    pg.wait_for_selector("#heroRadar .fr")
    pg.wait_for_timeout(600)
    assert pg.locator(".nav-login").inner_text().strip() == "kai"
    assert pg.evaluate("document.documentElement.classList.contains('is-authed')")
    ctx.close()


def test_authed_app_shell_has_no_auth_words(page):
    """第八节 #6（应用页）：登录后的外壳（顶栏 / 侧栏 / 设置里的账号区）没有三个词；门禁保持隐藏。

    学习内容里的「注册」（Immatrikulation = 注册入学）是德语教学内容，不是账号文案，不在此断言范围。"""
    goto(page, "vocab")
    r = page.evaluate("""() => {
      window.LD.Auth.syncAccountUI({ username: 'kai', is_admin: false, open_id: 'u-test-open-id' });
      const txt = sel => [...document.querySelectorAll(sel)].map(e => e.innerText || e.textContent || '').join('\\n');
      const acct = document.getElementById('acctName');
      return {
        gateHidden: document.getElementById('authGate').hidden,
        shell: txt('.topbar') + '\\n' + txt('#sidebar'),
        account: (acct.closest('.card, section, .drawer-sec, div') || acct.parentElement).textContent,
        logout: document.getElementById('logoutBtn').textContent, logoutHidden: document.getElementById('logoutBtn').hidden,
      };
    }""")
    assert r["gateHidden"] is True
    assert r["logout"] == "退出账号" and r["logoutHidden"] is False, r
    for w in AUTH_WORDS:
        assert w not in r["shell"], (w, r["shell"][:200])
        assert w not in r["account"], (w, r["account"][:200])
