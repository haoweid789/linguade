import pytest


@pytest.fixture
def dist_page(browser, site_url):
    """Use the shipped build without the seeded storage used by the default page fixture."""
    ctx = browser.new_context()
    pg = ctx.new_page()
    pg.goto(site_url + "/dist/index.html")
    pg.wait_for_function("document.body.dataset.route === 'diagnose'", timeout=20000)
    yield pg
    ctx.close()


def _open_diagnosed_home(page):
    page.evaluate("""() => {
        LD.Store.s.diagnosed = true;
        LD.Store.s.visited.sandbox = 0;
        LD.Store.save();
        LD.router.go('home');
    }""")


def test_sandbox_banner_absent_before_diagnosis(dist_page):
    assert dist_page.evaluate("() => LD.Store.s.diagnosed") is False
    assert dist_page.locator("#sandboxBanner").count() == 0


def test_sandbox_banner_stays_hidden_after_visit_and_reload(dist_page):
    _open_diagnosed_home(dist_page)
    assert dist_page.locator("#sandboxBanner").count() == 1
    dist_page.locator("#goSandbox").click()
    dist_page.wait_for_function("document.body.dataset.route === 'sandbox'")
    assert dist_page.evaluate("""() => {
        const saved = JSON.parse(localStorage.getItem('linguade.v1') || '{}');
        return ((saved.visited || {}).sandbox || 0) > 0;
    }""")

    dist_page.evaluate("() => LD.router.go('home')")
    assert dist_page.locator("#sandboxBanner").count() == 0
    dist_page.reload()
    dist_page.wait_for_function("document.body.dataset.route === 'home'")
    assert dist_page.locator("#sandboxBanner").count() == 0


@pytest.mark.parametrize("selector,storage_key", [
    ('[data-banner-close="sandbox"]', "linguade.banner.sandbox"),
    ('[data-banner-forever="sandbox"]', "linguade.bannerforever.sandbox"),
])
def test_sandbox_banner_dismissal_controls(dist_page, selector, storage_key):
    _open_diagnosed_home(dist_page)
    assert dist_page.locator("#sandboxBanner").count() == 1
    dist_page.locator("#sandboxBanner " + selector).click()
    assert dist_page.locator("#sandboxBanner").count() == 0
    assert dist_page.evaluate("key => localStorage.getItem(key) !== null", storage_key)

    dist_page.evaluate("() => LD.router.go('home')")
    assert dist_page.locator("#sandboxBanner").count() == 0


def test_demo_is_hidden_and_read_only(page):
    before = page.evaluate("() => JSON.stringify(LD.Store.s)")
    page.evaluate("() => LD.router.go('demo')")
    page.wait_for_selector("h1:text('答辩演示模式')")
    assert page.locator("a[href='#demo'], button:text('答辩演示模式')").count() == 0
    assert page.locator("[data-demo-route]").count() == 4
    assert "离线优先" in page.locator("#view").inner_text()
    assert page.evaluate("() => JSON.stringify(LD.Store.s)") == before


def test_demo_links_route_to_sandbox(page):
    page.evaluate("() => LD.router.go('demo')")
    page.locator("[data-demo-route='sandbox']").click()
    page.wait_for_function("document.body.dataset.route === 'sandbox'")


def test_demo_repeated_entry_keeps_state(dist_page):
    dist_page.evaluate("""() => {
        LD.Store.s.diagnosed = true;
        LD.Store.save();
    }""")
    stored = dist_page.evaluate("() => localStorage.getItem('linguade.v1')")
    before = dist_page.evaluate("() => JSON.stringify(LD.Store.s)")
    dist_page.evaluate("() => { LD.router.go('demo'); LD.router.go('demo'); }")
    dist_page.wait_for_selector("h1:text('答辩演示模式')")
    assert dist_page.locator("#view .card").count() == 5
    assert dist_page.evaluate("() => localStorage.getItem('linguade.v1')") == stored
    assert dist_page.evaluate("() => JSON.stringify(LD.Store.s)") == before
    assert dist_page.evaluate("() => LD.Store.visitedCount()") == {"done": 0, "total": 19}
    assert dist_page.evaluate("() => LD.Modules.demo.trackVisit") is False
