# -*- coding: utf-8 -*-
"""2026-12-08 P0-2：未登录只渲染登录壳，应用主体按需挂载。

  - 门禁形态（部署版）：DOM 里没有应用内容，也没有管理员 / 华为云 OCR / 等待名单导出 / 导出 CSV 这些词
  - 登录壳本身：品牌、定位语、用户名 / 密码、登录、返回摸底、等待名单说明、邀请制注册入口
  - 离线形态不被拖累：file:// 单文件与无账号服务的纯静态托管仍然直接进应用
  - 未登录页带 noindex
"""
import json
import pathlib
from urllib.parse import urlparse

ROOT = pathlib.Path(__file__).resolve().parent.parent
FORBIDDEN = ["管理员", "华为云 OCR", "等待名单导出", "导出 CSV"]


def _app_url(site_url, path):
    """非回环主机名：门禁只在真实部署形态启用（localhost 会跳过探测）。"""
    port = urlparse(site_url).port
    return "http://app.localhost:%d%s" % (port, path)


def _gate_page(browser, site_url, register_open=False, authenticated=False):
    ctx = browser.new_context()
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    me = {"ok": True, "authenticated": False}
    if authenticated:
        me = {"ok": True, "authenticated": True, "username": "kai", "is_admin": False,
              "open_id": "u-test-open-id", "diagnosed": True}
    pg.route("**/api/auth/state", lambda r: r.fulfill(
        status=200, content_type="application/json",
        body=json.dumps({"accounts_exist": True, "register_open": register_open})))
    pg.route("**/api/auth/me", lambda r: r.fulfill(
        status=200, content_type="application/json", body=json.dumps(me)))
    pg.goto(_app_url(site_url, "/dist/index.html"), wait_until="load")
    return ctx, pg, errs


def test_gate_renders_only_login_shell(browser, site_url):
    """未登录：应用模板不挂载，DOM 里查不到应用内容与管理员相关词"""
    ctx, pg, errs = _gate_page(browser, site_url)
    pg.wait_for_selector("#authGate:not([hidden])", timeout=20000)
    pg.wait_for_timeout(300)
    r = pg.evaluate("""() => {
      const root = document.getElementById('app-root');
      const txt = document.body.innerText;
      return {
        children: root.children.length, html: root.innerHTML.length,
        hits: %s.filter(w => txt.includes(w)),
        nav: document.querySelectorAll('.nav-item').length,
        hasView: !!document.getElementById('view'),
        gate: document.getElementById('authGate').innerText,
        robots: (document.querySelector('meta[name=robots]') || {}).content || ''
      };
    }""" % json.dumps(FORBIDDEN, ensure_ascii=False))
    assert r["children"] == 0 and r["html"] == 0, "未登录时应用主体不应在 DOM 里"
    assert r["nav"] == 0 and not r["hasView"], "未登录时不应渲染导航或应用视图"
    assert r["hits"] == [], "未登录 DOM 出现应用内词：%s" % r["hits"]
    for kw in ("灵光 Lingguang", "多模态双语德语备考学习系统", "用户名", "密码", "登录",
               "做一遍起点摸底 →", "在结果页加入等待名单"):
        assert kw in r["gate"], "登录壳缺少：%s" % kw
    assert r["robots"] == "noindex,nofollow", r["robots"]
    assert not errs, errs[:3]
    ctx.close()


def test_gate_register_entry_uses_invite_wording(browser, site_url):
    """注册入口按邀请制表述：有邀请码？注册 / 激活（不是「没有账号？注册」）"""
    ctx, pg, errs = _gate_page(browser, site_url, register_open=True)
    pg.wait_for_selector("#authGate:not([hidden])", timeout=20000)
    switch = pg.locator("#authSwitch")
    assert switch.is_visible() and switch.inner_text().strip() == "有邀请码？注册 / 激活"
    switch.click()
    assert pg.locator("#authInviteRow").is_visible(), "切到注册后应显示邀请码输入框"
    assert "已有账号？登录" in switch.inner_text()
    assert not errs, errs[:3]
    ctx.close()


def test_authed_app_mounts_after_gate(browser, site_url):
    """已登录：门禁放行后应用挂载，导航与账号区就位"""
    ctx, pg, errs = _gate_page(browser, site_url, authenticated=True)
    pg.wait_for_selector(".nav-item", timeout=20000)
    pg.wait_for_timeout(400)
    r = pg.evaluate("""() => ({
      gateHidden: document.getElementById('authGate').hidden,
      nav: document.querySelectorAll('.nav-item').length,
      splash: !!document.getElementById('bootSplash'),
      acct: (document.getElementById('acctName') || {}).textContent || ''
    })""")
    assert r["gateHidden"] is True and r["nav"] >= 1 and r["splash"] is False, r
    assert not errs, errs[:3]
    ctx.close()


def test_file_single_file_still_enters_app(browser):
    """file:// 单文件版：没有后端与账号服务，直接挂载应用"""
    ctx = browser.new_context()
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto((ROOT / "dist" / "index.html").as_uri(), wait_until="load")
    pg.wait_for_selector(".nav-item", timeout=20000)
    assert pg.locator("#authGate").is_hidden()
    assert pg.locator("#bootSplash").count() == 0
    assert not errs, errs[:3]
    ctx.close()


def test_static_host_without_account_service_enters_app(browser, site_url):
    """纯静态托管没有 /api/auth：404 视为未启用门禁，直接挂载应用"""
    ctx = browser.new_context()
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/api/auth/state", lambda r: r.fulfill(status=404, body="not found"))
    pg.goto(_app_url(site_url, "/dist/index.html"), wait_until="load")
    pg.wait_for_selector(".nav-item", timeout=20000)
    assert pg.locator("#authGate").is_hidden()
    assert not errs, errs[:3]
    ctx.close()
