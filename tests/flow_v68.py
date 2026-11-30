def test_sandbox_banner_show_jump_and_hide(page):
    page.evaluate("() => { LD.Store.s.visited.sandbox = 0; LD.Store.save(); LD.router.go('home'); }")
    assert page.locator("#sandboxBanner").count() == 1
    page.locator("#goSandbox").click()
    page.wait_for_function("document.body.dataset.route === 'sandbox'")
    page.evaluate("() => LD.router.go('home')")
    assert page.locator("#sandboxBanner").count() == 0
