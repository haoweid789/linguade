"""flow_v69 · dist 320px 首屏任务回归。

覆盖：标准诊断完成种子加载 dist/index.html 时，首页横幅保持稳定 DOM 顺序；
沙盘横幅位于今日任务之后，内容包控件保留，且 320px 页面无横向溢出。
"""
import json

import pytest

from conftest import SEED


@pytest.fixture
def dist_page(browser, site_url):
    ctx = browser.new_context(viewport={"width": 320, "height": 720})
    ctx.add_init_script("localStorage.setItem('lingguang.v1', %s)" % json.dumps(json.dumps(SEED, ensure_ascii=False)))
    pg = ctx.new_page()
    pg.goto(site_url + "/dist/index.html")
    pg.wait_for_function(
        "document.body.dataset.route === 'home' && document.querySelector('#homeFirstWeek .fw-task')",
        timeout=20000,
    )
    yield pg
    ctx.close()


def test_dist_320_pack_controls_and_stable_banner_order(dist_page):
    assert dist_page.locator("#packBanner").count() == 1
    assert dist_page.locator("#packBanner #importPacks").is_visible()
    assert dist_page.locator('#packBanner [data-banner-close="pack"]').is_visible()
    assert dist_page.locator('#packBanner [data-banner-forever="pack"]').is_visible()

    layout = dist_page.evaluate("""() => {
        const firstWeek = document.querySelector('#homeFirstWeek');
        const sandbox = document.querySelector('#sandboxBanner');
        return {
            sandboxAfterFirstWeek: !!(firstWeek.compareDocumentPosition(sandbox) & Node.DOCUMENT_POSITION_FOLLOWING),
            packOrder: getComputedStyle(document.querySelector('#packBanner')).order,
            overflow: document.documentElement.scrollWidth - window.innerWidth
        };
    }""")
    assert layout["sandboxAfterFirstWeek"] is True, layout
    assert layout["packOrder"] == "0", layout
    assert layout["overflow"] <= 1, layout


def _dom_banner_order(page):
    return page.evaluate("""() => [
        'dueBanner', 'packBanner', 'backupBanner', 'homeFirstWeek', 'sandboxBanner', 'dailySentCard'
    ].map(id => document.getElementById(id)).sort((a, b) =>
        a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1
    ).map(el => el.id)""")


def test_dist_desktop_to_320_resize_keeps_banner_dom_order_without_rerender(dist_page):
    dist_page.set_viewport_size({"width": 1440, "height": 900})
    dist_page.evaluate("""() => {
        const S = LD.Store, s = S.s;
        s.diagnosed = true;
        s.visited = Object.assign({}, s.visited, { reading: 0, notebook: 0, chat: 0, sandbox: 0 });
        s.daily = {};
        s.cards = {};
        s.updatedAt = Date.now();
        s.lastExportAt = 0;
        s.contentPack = null;
        s.contentPacksImported = {};
        for (const k of [2, 3, 4]) s.daily[S.dayKey(new Date(Date.now() - k * 86400000))] = 10;
        for (const w of ['Zeit', 'Jahr', 'Tag', 'Woche'])
            s.cards[w] = { ef: 2.0, iv: 1, due: Date.now() - 1000, reps: 2, lapses: 1, ok: 1, bad: 1, history: [] };
        S.save();
        ['due', 'pack', 'backup', 'sandbox'].forEach(k => {
            localStorage.removeItem('lingguang.banner.' + k);
            localStorage.removeItem('lingguang.bannerforever.' + k);
        });
        localStorage.removeItem('lingguang.lastSyncAt');
        LD.router.go('home');
    }""")
    dist_page.wait_for_selector("#homeFirstWeek")
    for banner in ("#dueBanner", "#packBanner", "#backupBanner", "#homeFirstWeek", "#sandboxBanner", "#dailySentCard"):
        assert dist_page.locator(banner).count() == 1, banner
    assert _dom_banner_order(dist_page) == [
        "dueBanner", "packBanner", "backupBanner", "homeFirstWeek", "sandboxBanner", "dailySentCard"
    ]

    dist_page.evaluate("""() => {
        window.__homeBannerNodes = Object.fromEntries(
            ['dueBanner', 'packBanner', 'backupBanner', 'homeFirstWeek', 'sandboxBanner', 'dailySentCard']
                .map(id => [id, document.getElementById(id)]));
    }""")
    dist_page.set_viewport_size({"width": 320, "height": 720})
    dist_page.wait_for_timeout(100)

    assert dist_page.evaluate("""() => Object.entries(window.__homeBannerNodes)
        .every(([id, el]) => document.getElementById(id) === el)""")
    assert _dom_banner_order(dist_page) == [
        "dueBanner", "packBanner", "backupBanner", "homeFirstWeek", "sandboxBanner", "dailySentCard"
    ]
    assert dist_page.evaluate(
        "() => document.documentElement.scrollWidth - window.innerWidth") <= 1
    assert dist_page.locator("#sandboxBanner .banner-body").evaluate(
        "el => getComputedStyle(el).display") == "none"
    assert dist_page.locator("#packBanner #importPacks").is_visible()
    assert dist_page.locator('#packBanner [data-banner-close="pack"]').is_visible()
    assert dist_page.locator('#packBanner [data-banner-forever="pack"]').is_visible()

    dist_page.evaluate("""() => {
        window.__packImports = 0;
        LD.ContentPacks.importAll = done => {
            window.__packImports++;
            if (done) done(1, 1);
            return Promise.resolve({ imported: 1 });
        };
    }""")
    dist_page.locator("#packBanner #importPacks").click()
    dist_page.wait_for_function("() => window.__packImports === 1")
    dist_page.wait_for_selector("#packBanner")
    dist_page.locator('#packBanner [data-banner-close="pack"]').click()
    assert dist_page.locator("#packBanner").count() == 0


def test_dist_first_week_both_week_views_follow_viewport_without_rerender(dist_page):
    """两套周视图始终在 DOM 中，视口切换只由 CSS 决定显隐，节点身份不变。"""
    dist_page.set_viewport_size({"width": 1440, "height": 900})
    dist_page.evaluate("() => LD.router.go('home')")
    dist_page.wait_for_selector("#homeFirstWeek .fw-days-desktop")
    assert dist_page.locator("#homeFirstWeek .fw-week-mobile").count() == 1
    desktop = dist_page.evaluate("""() => ({
        d: getComputedStyle(document.querySelector('#homeFirstWeek .fw-days-desktop')).display,
        m: getComputedStyle(document.querySelector('#homeFirstWeek .fw-week-mobile')).display
    })""")
    assert desktop["d"] != "none" and desktop["m"] == "none", desktop

    dist_page.evaluate("""() => {
        window.__fwNode = document.querySelector('#homeFirstWeek');
        window.__fwDesktopNode = document.querySelector('#homeFirstWeek .fw-days-desktop');
        window.__fwMobileNode = document.querySelector('#homeFirstWeek .fw-week-mobile');
    }""")
    dist_page.set_viewport_size({"width": 320, "height": 720})
    dist_page.wait_for_timeout(120)
    mobile = dist_page.evaluate("""() => ({
        d: getComputedStyle(document.querySelector('#homeFirstWeek .fw-days-desktop')).display,
        m: getComputedStyle(document.querySelector('#homeFirstWeek .fw-week-mobile')).display,
        same: document.querySelector('#homeFirstWeek') === window.__fwNode &&
              document.querySelector('#homeFirstWeek .fw-days-desktop') === window.__fwDesktopNode &&
              document.querySelector('#homeFirstWeek .fw-week-mobile') === window.__fwMobileNode,
        dCount: document.querySelectorAll('#homeFirstWeek .fw-days-desktop .fw-day').length,
        mCount: document.querySelectorAll('#homeFirstWeek .fw-week-mobile .fw-day').length
    })""")
    assert mobile["d"] == "none" and mobile["m"] != "none", mobile
    assert mobile["same"] is True, mobile
    assert mobile["dCount"] == 7 and mobile["mCount"] == 7, mobile

    dist_page.set_viewport_size({"width": 1440, "height": 900})
    dist_page.wait_for_timeout(120)
    assert dist_page.evaluate("""() =>
        getComputedStyle(document.querySelector('#homeFirstWeek .fw-days-desktop')).display !== 'none' &&
        getComputedStyle(document.querySelector('#homeFirstWeek .fw-week-mobile')).display === 'none' &&
        document.querySelector('#homeFirstWeek') === window.__fwNode""")
