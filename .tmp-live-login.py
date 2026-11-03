import pathlib, re
from playwright.sync_api import sync_playwright
txt = pathlib.Path(".demo-account.txt").read_text(encoding="utf-8")
u = re.search(r"username\D*(\S+)", txt).group(1)
p = re.search(r"password\D*(\S+)", txt).group(1)
errs = []
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_context().new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)[:100]))
    pg.set_default_timeout(120000)
    pg.goto("http://YOUR_SERVER_IP/", wait_until="domcontentloaded", timeout=120000); pg.wait_for_timeout(3000)
    pg.evaluate("""() => { window.__heard = []; window.Audio = function (x) { window.__heard.push(x.slice(0,24)); return { onerror: null, play: () => Promise.resolve() }; }; }""")
    ins = pg.locator("input")
    for i in range(ins.count()):
        if ins.nth(i).get_attribute("type") == "password":
            ins.nth(i).fill(p)
        elif "user" in ((ins.nth(i).get_attribute("id") or "") + (ins.nth(i).get_attribute("placeholder") or "")).lower():
            ins.nth(i).fill(u)
    pg.locator("button:has-text('登录')").first.click(); pg.wait_for_timeout(4000)
    print("已登录:", not pg.evaluate("() => document.body.innerText.includes('请登录后继续')"))
    for r in ["home", "vocab", "notebook", "speech", "reading"]:
        pg.evaluate("(x) => window.LD.router.go(x)", r); pg.wait_for_timeout(1000)
        print("  ", r, "→", pg.evaluate("() => ((document.querySelector('#view h1')||{}).textContent)||'(无 h1)'"))
    print("录音包导入:", pg.evaluate("() => window.LD.Store.importData(JSON.stringify(window.LD_CONTENT_PACKS_INLINE['content-pack-audio.json']), 'json')"))
    pg.evaluate("() => window.LD.router.go('speech')"); pg.wait_for_timeout(1500)
    idx = pg.evaluate("() => (window.LD.Store.s.contentPack.speech || []).findIndex(x => x.audioB64)")
    print("句单:", pg.locator("#lineList .list-item").count(), "录音句 index:", idx)
    pg.locator("#lineList .list-item").nth(idx).click(); pg.wait_for_timeout(400)
    pg.locator("#sayRef").click(); pg.wait_for_timeout(800)
    print("线上播放通道:", pg.evaluate("() => window.__heard"), "|", pg.locator("#refSrc").inner_text())
    print("页面错误:", len(errs), errs[:3])
    b.close()
