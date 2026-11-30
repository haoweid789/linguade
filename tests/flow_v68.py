import json
import random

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


def test_random_click_stress_keeps_state_valid(page, errors):
    rng = random.Random(20261130)
    routes = ["home", "vocab", "grammar", "notebook", "analytics", "plan",
              "sandbox", "placement", "mockexam", "reading", "writing", "demo"]
    for _ in range(48):
        route = rng.choice(routes)
        page.evaluate("(r) => LD.router.go(r)", route)
        if route == "notebook":
            search = page.locator("#nbSearch")
            if search.count():
                search.fill(rng.choice(["a", "ab", "haus", ""]))
        if route == "demo":
            links = page.locator("[data-demo-route]")
            if links.count():
                links.nth(rng.randrange(links.count())).click()
    page.evaluate("() => LD.router.go('home')")
    assert errors == []
    exported = page.evaluate("() => LD.Store.exportData()")
    state = json.loads(exported)
    assert isinstance(state.get("log", []), list)
    assert isinstance(state.get("wrong", []), list)
    assert isinstance(state.get("sessions", []), list)


def test_listening_double_click_scores_once(page):
    page.evaluate("() => LD.router.go('listening')")
    page.wait_for_selector("#opts .list-item")
    before = page.evaluate("() => LD.Store.s.log.length")
    page.locator("#opts .list-item").first.evaluate("el => { el.click(); el.click(); }")
    assert page.evaluate("() => LD.Store.s.log.length") == before + 1
    assert "1 /" in page.locator("#board").inner_text()


def test_mockexam_double_click_controls_do_not_duplicate_records(page):
    page.evaluate("() => LD.router.go('mockexam')")
    page.wait_for_selector("#mxStart")
    logs_before = page.evaluate("() => LD.Store.s.log.length")
    sessions_before = page.evaluate("() => LD.Store.s.sessions.length")
    page.locator("#mxStart").click()
    page.wait_for_selector("#mxSkip")
    page.locator("#mxSkip").evaluate("el => { el.click(); el.click(); }")
    page.wait_for_timeout(100)
    assert "第 2/4 节" in page.locator("#view").inner_text()
    assert page.evaluate("() => LD.Store.s.log.length") == logs_before + 1
    assert page.evaluate("() => LD.Store.s.sessions.length") == sessions_before + 1

    page.locator("#mxOpts .list-item").first.click()
    page.locator("#mxNext").evaluate("el => { el.click(); el.click(); }")
    page.wait_for_timeout(100)
    assert "第 2 /" in page.locator("#view").inner_text()


def test_mockexam_double_click_last_next_does_not_throw(page, errors):
    page.evaluate("() => LD.router.go('mockexam')")
    page.wait_for_selector("#mxStart")
    page.locator("#mxStart").click()
    page.wait_for_selector("#mxNext")
    total = int(page.locator("#view .tag-blue").first.inner_text().split("/")[1].split()[0])
    for _ in range(total - 1):
        page.locator("#mxOpts .list-item").first.click()
        page.locator("#mxNext").click()
    page.locator("#mxOpts .list-item").first.click()
    page.locator("#mxNext").evaluate("el => { el.click(); el.click(); }")
    page.wait_for_selector("h1:text('第 2/4 节')")
    assert errors == []


def test_writing_stale_llm_response_does_not_append_history(page):
    page.evaluate("""() => {
        LD.Store.s.writingHist = [];
        LD.Store.save();
        LD.LLM.ready = () => true;
        window.__writingResolvers = [];
        LD.LLM.chat = () => new Promise(resolve => window.__writingResolvers.push(resolve));
        LD.router.go('writing');
    }""")
    page.wait_for_selector("#wSubmit")
    page.fill("#wIn", "Ich lerne Deutsch, weil ich in Deutschland studieren möchte.")
    page.locator("#wSubmit").click()
    page.wait_for_function("() => window.__writingResolvers.length === 1")
    assert page.locator("#wSubmit").is_disabled()

    page.locator("#taskList .list-item").nth(1).click()
    page.wait_for_function("() => window.__writingResolvers.length === 1")
    page.fill("#wIn", "Das ist mein zweiter Aufsatz über das Studium in Deutschland.")
    page.locator("#wSubmit").click()
    page.wait_for_function("() => window.__writingResolvers.length === 2")
    assert page.locator("#wSubmit").is_disabled()

    report = json.dumps({
        "total": 88, "task": 90, "coherence": 88, "vocab": 86, "grammar": 88,
        "strengths": ["gut"], "issues": [], "advice": ["weiter üben"], "rewrite": ""
    })
    page.evaluate("(report) => window.__writingResolvers[0](report)", report)
    page.wait_for_timeout(100)
    assert page.evaluate("() => LD.Store.s.writingHist.length") == 0
    assert page.locator("#wSubmit").is_disabled()

    page.evaluate("(report) => window.__writingResolvers[1](report)", report)
    page.wait_for_function("() => LD.Store.s.writingHist.length === 1")
    assert page.locator("#wSubmit").is_enabled()
