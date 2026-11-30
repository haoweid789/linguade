"""flow_v69 · dist 320px 首屏任务回归。

覆盖：标准诊断完成种子加载 dist/index.html 时，第一项今日任务不被固定底栏遮挡；
内容包横幅在移动端后移但保留导入与两种关闭控件，且页面无横向溢出。
"""
import json

import pytest

from conftest import SEED


@pytest.fixture
def dist_page(browser, site_url):
    ctx = browser.new_context(viewport={"width": 320, "height": 720})
    ctx.add_init_script("localStorage.setItem('linguade.v1', %s)" % json.dumps(json.dumps(SEED, ensure_ascii=False)))
    pg = ctx.new_page()
    pg.goto(site_url + "/dist/index.html")
    pg.wait_for_function(
        "document.body.dataset.route === 'home' && document.querySelector('#homeFirstWeek .fw-task')",
        timeout=20000,
    )
    yield pg
    ctx.close()


def test_dist_320_first_task_above_bottom_nav_with_pack_controls_preserved(dist_page):
    assert dist_page.locator("#packBanner").count() == 1
    assert dist_page.locator("#packBanner #importPacks").is_visible()
    assert dist_page.locator('#packBanner [data-banner-close="pack"]').is_visible()
    assert dist_page.locator('#packBanner [data-banner-forever="pack"]').is_visible()

    layout = dist_page.evaluate("""() => {
        const firstWeek = document.querySelector('#homeFirstWeek');
        const firstWeekBox = firstWeek.getBoundingClientRect();
        const task = firstWeek.querySelector('.fw-task').getBoundingClientRect();
        const nav = document.querySelector('#mobileTabs').getBoundingClientRect();
        const packBox = document.querySelector('#packBanner').getBoundingClientRect();
        return {
            taskBottom: Math.round(task.bottom),
            navTop: Math.round(nav.top),
            packAfterFirstWeek: packBox.top >= firstWeekBox.bottom,
            overflow: document.documentElement.scrollWidth - window.innerWidth
        };
    }""")
    assert layout["taskBottom"] <= layout["navTop"], layout
    assert layout["packAfterFirstWeek"] is True, layout
    assert layout["overflow"] <= 1, layout


def _visual_banner_order(page):
    return page.evaluate("""() => ['dueBanner', 'packBanner', 'backupBanner', 'homeFirstWeek', 'sandboxBanner']
        .map(id => {
            const el = document.getElementById(id);
            return { id, top: el.getBoundingClientRect().top };
        })
        .sort((a, b) => a.top - b.top)
        .map(x => x.id)""")


def test_dist_desktop_to_320_resize_reorders_banners_without_rerender(dist_page):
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
            localStorage.removeItem('linguade.banner.' + k);
            localStorage.removeItem('linguade.bannerforever.' + k);
        });
        localStorage.removeItem('linguade.lastSyncAt');
        LD.router.go('home');
    }""")
    dist_page.wait_for_selector("#homeFirstWeek")
    for banner in ("#dueBanner", "#packBanner", "#backupBanner", "#homeFirstWeek", "#sandboxBanner"):
        assert dist_page.locator(banner).count() == 1, banner
    assert _visual_banner_order(dist_page) == [
        "dueBanner", "packBanner", "backupBanner", "homeFirstWeek", "sandboxBanner"
    ]

    dist_page.evaluate("""() => {
        window.__homeBannerNodes = Object.fromEntries(
            ['dueBanner', 'packBanner', 'backupBanner', 'homeFirstWeek', 'sandboxBanner']
                .map(id => [id, document.getElementById(id)]));
    }""")
    dist_page.set_viewport_size({"width": 320, "height": 720})
    dist_page.wait_for_timeout(100)

    assert dist_page.evaluate("""() => Object.entries(window.__homeBannerNodes)
        .every(([id, el]) => document.getElementById(id) === el)""")
    assert _visual_banner_order(dist_page) == [
        "dueBanner", "backupBanner", "homeFirstWeek", "packBanner", "sandboxBanner"
    ]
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
