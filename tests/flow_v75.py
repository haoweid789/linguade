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

# 用页面自己的计分与落盘函数造一份摸底结果（每 3 题错 1 题）
SEED_RESULT_JS = """() => {
  const F = window.LD_FUNNEL;
  const session = F.sessions.read();
  const qs = F.questionsByIds(session.ids);
  const answers = qs.map((q, i) => ({ id: q.id, dim: q.dim, ok: i % 3 !== 0, picked: i % 3 !== 0 ? (q.a || 0) : -1 }));
  const r = F.score(answers, 180000);
  r.ids = session.ids; r.seed = session.seed;
  return F.save(r);
}"""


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


# ================================================================ 第二段 · 等待名单
from urllib.parse import urlparse  # noqa: E402
import urllib.request  # noqa: E402


def _seed_result(pg, site_url, base="/dist"):
    """在当前浏览器上下文里生成并保存一份摸底结果（走页面自己的计分与落盘函数）。"""
    pg.goto(site_url + base + "/diagnostic.html")
    pg.wait_for_selector(".fq")
    pg.evaluate(SEED_RESULT_JS)


def _proxy_to_mock(pg, mock_api, seen=None):
    """把同源 /api/waitlist* 与 /api/health 转给 mock 后端，等价于「站点后面接了后端」。"""
    def handler(route):
        req = route.request
        if seen is not None:
            seen.append({"url": req.url, "method": req.method, "headers": dict(req.headers), "body": req.post_data})
        path = urlparse(req.url)
        target = mock_api + path.path + ("?" + path.query if path.query else "")
        resp = route.fetch(url=target)
        route.fulfill(response=resp)
    pg.route("**/api/waitlist**", handler)
    pg.route("**/api/health", handler)


def _wl_state(pg):
    return pg.locator("[data-wl]").get_attribute("data-wl-state")


def test_waitlist_block_copy_and_privacy_rules(browser, site_url):
    """方案 3.2 / 3.3：位置在画像下方；明示用途、退出、边界；无复选框；不填邮箱结果页照常完整。"""
    ctx, pg, errs = _open(browser, site_url + "/dist/landing.html")
    _seed_result(pg, site_url)
    pg.goto(site_url + "/dist/result.html")
    pg.wait_for_selector("#waitlist")
    block = pg.locator("#waitlist")
    text = block.inner_text()
    assert "你的 7 天弱项计划已生成" in text
    assert "应用目前是邀请制。留个邮箱，开放时第一批通知你。" in text
    assert "只用于发送开放通知，不做其他用途，随时可退订。" in text
    assert "你的摸底结果仍然保存在本机，不会随邮箱一起上传。" in text
    assert "其他产品信息" not in text
    assert block.locator("input[type=checkbox]").count() == 0, "不得有任何（预勾选的）复选框"
    assert block.locator("input").count() == 1 and block.locator("button[type=submit]").inner_text() == "加入等待名单"
    # 2026-12-08 P1-4：等待名单改为结果页最后一个区块（此前在雷达下方）
    order = pg.evaluate("""() => {
      const y = sel => document.querySelector(sel).getBoundingClientRect().top;
      return { radar: y('.rp-radar'), attr: y('#attribution'), today: y('#today'), plan: y('#plan'), waitlist: y('#waitlist') };
    }""")
    assert order["radar"] < order["attr"] < order["today"] < order["plan"] < order["waitlist"], order
    # 可跳过：不填邮箱，画像 / 计划 / 错题旅程都在
    report = pg.locator("#report").inner_text()
    assert pg.locator(".rp-radar svg").count() == 1 and "第 1 天" in report and "方法与来源" in report
    assert not errs, errs[:3]
    ctx.close()


def test_waitlist_three_states_and_unsubscribe(browser, site_url, mock_api):
    """提交成功 / 失败 / 重复提交三态 + 真能退订；只发邮箱一个字段、不带 Cookie；本机不存邮箱。"""
    mail = "kai+%s@example.com" % __import__("secrets").token_hex(4)
    ctx, pg, errs = _open(browser, site_url + "/dist/landing.html")
    ctx.add_cookies([{"name": "lingguang_session", "value": "should-not-be-sent", "url": site_url}])
    _seed_result(pg, site_url)
    seen = []
    _proxy_to_mock(pg, mock_api, seen)
    pg.goto(site_url + "/dist/result.html")
    pg.wait_for_selector("[data-wl] form")
    assert _wl_state(pg) == "form"

    # 失败态①：格式不对，不发请求
    pg.fill("#wlEmail", "not-an-email")
    pg.click("[data-wl] button[type=submit]")
    pg.wait_for_timeout(200)
    assert _wl_state(pg) == "bad" and "邮箱没有被保存" in pg.locator(".wl-msg").inner_text()
    assert not [s for s in seen if s["method"] == "POST"]

    # 成功态
    pg.fill("#wlEmail", "  " + mail.upper() + " ")
    pg.click("[data-wl] button[type=submit]")
    pg.wait_for_selector("[data-wl-leave]")
    assert _wl_state(pg) == "joined" and "已加入等待名单" in pg.locator("[data-wl]").inner_text()
    post = [s for s in seen if s["method"] == "POST" and s["url"].endswith("/api/waitlist")][-1]
    assert json.loads(post["body"]) == {"email": mail}, "只提交邮箱一个字段（已规范化），不带任何摸底数据"
    assert "cookie" not in {k.lower() for k in post["headers"]}, "登记请求不得携带会话 Cookie"
    saved = pg.evaluate("localStorage.getItem('lingguang.waitlist')")
    assert set(json.loads(saved)) == {"token", "at"} and "@" not in saved, "本机只存退订凭证，不存邮箱"
    diag_before = pg.evaluate("localStorage.getItem('lingguang.diag')")

    # 回访：同一浏览器仍显示已加入 + 退出入口
    pg.reload()
    pg.wait_for_selector("[data-wl-leave]")
    assert _wl_state(pg) == "joined"

    # 重复态：换一个没有本机凭证的浏览器状态，再提交同一个邮箱
    token = json.loads(saved)["token"]
    pg.evaluate("localStorage.removeItem('lingguang.waitlist')")
    pg.reload()
    pg.wait_for_selector("[data-wl] form")
    pg.fill("#wlEmail", mail)
    pg.click("[data-wl] button[type=submit]")
    pg.wait_for_function("document.querySelector('[data-wl]').dataset.wlState === 'dup'")
    assert "已经在等待名单里了" in pg.locator(".wl-msg").inner_text()
    assert pg.evaluate("localStorage.getItem('lingguang.waitlist')") is None, "重复提交不下发凭证"

    # 退订：恢复凭证 → 点「退出等待名单」→ 名单里真的没有了
    pg.evaluate("t => localStorage.setItem('lingguang.waitlist', JSON.stringify({token: t, at: Date.now()}))", token)
    pg.reload()
    pg.wait_for_selector("[data-wl-leave]")
    pg.click("[data-wl-leave]")
    pg.wait_for_selector("[data-wl] form")
    assert "已退出等待名单" in pg.locator(".wl-msg").inner_text()
    assert pg.evaluate("localStorage.getItem('lingguang.waitlist')") is None
    listed = json.loads(urllib.request.urlopen(mock_api + "/api/admin/waitlist").read().decode("utf-8"))
    assert mail not in [it["email"] for it in listed["items"]], "退订后名单里不应再有这个邮箱"
    assert pg.evaluate("localStorage.getItem('lingguang.diag')") == diag_before, "等待名单操作不得改动摸底结果"

    # 失败态②：服务端限速 / 故障
    def fail_with(status):
        def handler(route, request):
            route.fulfill(status=status, content_type="application/json", body=json.dumps({"detail": "x"}))
        return handler

    for status, needle in ((429, "提交太频繁"), (500, "提交失败，邮箱没有被保存")):
        pg.unroute("**/api/waitlist**")
        pg.route("**/api/waitlist**", fail_with(status))
        pg.fill("#wlEmail", mail)
        pg.click("[data-wl] button[type=submit]")
        pg.wait_for_function("document.querySelector('[data-wl]').dataset.wlState === 'bad'")
        assert needle in pg.locator(".wl-msg").inner_text(), (status, pg.locator(".wl-msg").inner_text())
        assert pg.input_value("#wlEmail") == mail, "失败后保留输入"
        assert pg.locator("[data-wl] button[type=submit]").is_enabled()
        pg.evaluate("document.querySelector('[data-wl]').dataset.wlState = 'form'")
    assert not errs, errs[:3]
    ctx.close()


def test_waitlist_degrades_without_backend(browser, site_url):
    """没有后端的形态不报错：纯静态托管在聚焦输入框时换成说明；file:// 直接不渲染表单。"""
    # 纯静态（测试站点没有 /api）
    ctx, pg, errs = _open(browser, site_url + "/dist/landing.html")
    _seed_result(pg, site_url)
    pg.goto(site_url + "/dist/result.html")
    pg.wait_for_selector("[data-wl] form")
    pg.focus("#wlEmail")
    pg.wait_for_function("document.querySelector('[data-wl]').dataset.wlState === 'off'")
    assert pg.locator("[data-wl] form").count() == 0
    assert "不收集邮箱" in pg.locator("[data-wl]").inner_text()
    assert pg.locator(".rp-radar svg").count() == 1, "降级不影响结果页其它内容"
    assert not errs, errs[:3]
    ctx.close()

    # 老后端（有 /api/health 但没有等待名单接口）：提交时降级，而不是报错
    ctx, pg, errs = _open(browser, site_url + "/dist/landing.html")
    _seed_result(pg, site_url)
    pg.route("**/api/health", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps({"ok": True})))
    pg.goto(site_url + "/dist/result.html")
    pg.wait_for_selector("[data-wl] form")
    pg.fill("#wlEmail", "kai@example.com")
    pg.click("[data-wl] button[type=submit]")
    pg.wait_for_function("document.querySelector('[data-wl]').dataset.wlState === 'off'")
    assert not errs, errs[:3]
    ctx.close()

    # file:// 单文件形态
    ctx = browser.new_context()
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    reqs = []
    pg.on("request", lambda r: reqs.append(r.url))
    base = (ROOT / "dist").as_uri()
    pg.goto(base + "/diagnostic.html")
    pg.wait_for_selector(".fq")
    pg.evaluate(SEED_RESULT_JS)
    pg.goto(base + "/result.html")
    pg.wait_for_selector("#waitlist")
    assert _wl_state(pg) == "off" and pg.locator("[data-wl] form").count() == 0
    assert "不收集邮箱" in pg.locator("[data-wl]").inner_text()
    assert not [u for u in reqs if "/api/" in u], "file:// 下不应尝试任何接口请求"
    assert not errs, errs[:3]
    ctx.close()


def test_authed_result_page_shows_plan_entry_not_waitlist(browser, site_url):
    """有账号时显示「进入 7 天计划」，不再展示等待名单与任何登录字样。"""
    ctx, pg, errs = _open(browser, site_url + "/dist/landing.html", authed=True)
    _seed_result(pg, site_url)
    pg.goto(site_url + "/dist/result.html")
    pg.wait_for_selector("#waitlist")
    block = pg.locator("#waitlist")
    assert block.get_by_text("进入 7 天计划 →").is_visible()
    assert block.locator("a[href='index.html']").first.is_visible()
    assert pg.locator("[data-wl]").is_hidden() and pg.locator(".wl-privacy").is_hidden()
    text = pg.evaluate("document.body.innerText")
    assert [w for w in AUTH_WORDS + ["等待名单"] if w in text] == [], text[:200]
    ctx.close()


def _gate_page(browser, site_url, path, authenticated):
    """用 app.localhost 访问（Chromium 把 *.localhost 解析到回环地址），让应用真的走一遍账号门禁；
    /api/auth/* 的回答与真实后端 backend/app/auth.py 的字段一致。"""
    port = urlparse(site_url).port
    ctx = browser.new_context()
    pg = ctx.new_page()
    me = {"ok": True, "authenticated": False}
    if authenticated:
        me = {"ok": True, "authenticated": True, "username": "kai", "is_admin": False,
              "open_id": "u-test-open-id", "diagnosed": True}
    pg.route("**/api/auth/state", lambda route: route.fulfill(
        status=200, content_type="application/json",
        body=json.dumps({"accounts_exist": True, "register_open": False})))
    pg.route("**/api/auth/me", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps(me)))
    pg.goto("http://app.localhost:%d%s" % (port, path))
    return ctx, pg


@pytest.mark.parametrize("path,href", [("/dist/index.html", "diagnostic.html"), ("/index.html", "site/diagnostic.html")])
def test_login_gate_offers_way_back_to_quiz(browser, site_url, path, href):
    """第八节 #12：未登录直接访问 /index.html，有产品说明和返回摸底的链接，点了能到摸底页。"""
    ctx, pg = _gate_page(browser, site_url, path, authenticated=False)
    pg.wait_for_selector("#authGate:not([hidden])", timeout=20000)
    gate = pg.locator("#authGate")
    text = gate.inner_text()
    assert "灵光 Lingguang" in text and "多模态双语德语备考学习系统" in text
    assert "还没有邀请？" in text and "应用当前为邀请制" in text and "在结果页加入等待名单" in text
    link = gate.locator("#authBackToQuiz")
    assert link.inner_text().strip() == "做一遍起点摸底 →" and link.get_attribute("href") == href
    assert pg.locator("#authSwitch").is_hidden(), "注册关闭时不显示注册入口"
    link.click()
    pg.wait_for_selector("#quiz .fq", timeout=10000)
    assert pg.url.endswith("/diagnostic.html")
    ctx.close()


def test_logged_in_app_has_no_login_prompts(browser, site_url):
    """第八节 #6：真实走完门禁后的已登录应用——门禁隐藏、账号区显示用户名、外壳里没有三个词。"""
    ctx, pg = _gate_page(browser, site_url, "/dist/index.html", authenticated=True)
    pg.wait_for_selector(".nav-item", timeout=20000)
    pg.wait_for_timeout(600)
    r = pg.evaluate("""() => {
      const vis = el => !!(el && el.offsetParent !== null);
      const all = [...document.querySelectorAll('body *')].filter(el => vis(el) && el.children.length === 0);
      const hits = all.map(el => (el.innerText || '').trim()).filter(t => /登录|已有账号|没有账号/.test(t));
      return { gateHidden: document.getElementById('authGate').hidden,
               acct: document.getElementById('acctName').textContent,
               logout: document.getElementById('logoutBtn').textContent, hits };
    }""")
    assert r["gateHidden"] is True and r["acct"] == "kai" and r["logout"] == "退出账号", r
    assert r["hits"] == [], r["hits"]
    ctx.close()


def test_mock_backend_waitlist_matches_real_contract(mock_api):
    """mock 与真实后端同字段同状态码（真实后端由 tests/test_waitlist_api.py 断言同一组形状）。"""
    def call(method, path, body=None):
        req = urllib.request.Request(mock_api + path, method=method,
                                     data=json.dumps(body).encode("utf-8") if body is not None else None,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as resp:
                raw = resp.read().decode("utf-8")
                return resp.status, resp.headers.get("Content-Type", ""), raw
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type", ""), e.read().decode("utf-8")

    mail = "mock.%s@example.com" % __import__("secrets").token_hex(4)
    status, _, raw = call("POST", "/api/waitlist", {"email": mail.upper()})
    joined = json.loads(raw)
    assert status == 200 and set(joined) == {"ok", "status", "token"} and joined["status"] == "joined"
    status, _, raw = call("POST", "/api/waitlist", {"email": mail})
    assert status == 200 and json.loads(raw) == {"ok": True, "status": "exists"}
    for bad in ("abc", "+a@x.com", "", 123):
        status, _, raw = call("POST", "/api/waitlist", {"email": bad})
        assert status == 400 and "detail" in json.loads(raw), bad
    status, ctype, raw = call("GET", "/api/waitlist/unsubscribe?token=" + joined["token"])
    assert status == 200 and "text/html" in ctype and "确认退出" in raw
    status, _, raw = call("GET", "/api/admin/waitlist")
    row = [it for it in json.loads(raw)["items"] if it["email"] == mail][0]
    assert set(row) == {"id", "email", "created_at", "unsubscribe_path"} and joined["token"] in row["unsubscribe_path"]
    status, ctype, raw = call("GET", "/api/admin/waitlist?format=csv")
    assert status == 200 and ctype.startswith("text/csv") and raw.lstrip("\ufeff").splitlines()[0] == "id,email,created_at,unsubscribe_path"
    assert call("POST", "/api/waitlist/unsubscribe", {"token": "short"})[0] == 400
    assert json.loads(call("POST", "/api/waitlist/unsubscribe", {"token": "x" * 43})[2]) == {"ok": True, "removed": False}
    assert json.loads(call("POST", "/api/waitlist/unsubscribe", {"token": joined["token"]})[2]) == {"ok": True, "removed": True}
    status, _, raw = call("POST", "/api/waitlist", {"email": mail})
    again = json.loads(raw)
    assert again["status"] == "joined"
    status, _, raw = call("GET", "/api/admin/waitlist")
    rid = [it for it in json.loads(raw)["items"] if it["email"] == mail][0]["id"]
    assert json.loads(call("DELETE", "/api/admin/waitlist/%d" % rid)[2]) == {"ok": True, "removed": True}
    assert call("DELETE", "/api/admin/waitlist/%d" % rid)[0] == 404
