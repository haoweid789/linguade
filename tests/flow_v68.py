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
