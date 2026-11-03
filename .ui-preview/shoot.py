"""本地 UI 预览截图（仅开发用）
用法: python .ui-preview/shoot.py 标签 '路由[+选择器&选择器|js:代码],...' [light|dark] [宽x高]
"""
import functools, http.server, json, pathlib, socket, sys, threading
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(__file__).resolve().parent / "shots"
OUT.mkdir(exist_ok=True)
tag = sys.argv[1] if len(sys.argv) > 1 else "x"
routes = (sys.argv[2] if len(sys.argv) > 2 else "home").split(",")
theme = sys.argv[3] if len(sys.argv) > 3 else "light"
size = sys.argv[4] if len(sys.argv) > 4 else "1440x900"
w, h = [int(v) for v in size.split("x")]
SEED = {
    "diagnosed": True,
    "profile": {"name": "测试学习者", "exam": "TestDaF", "level": "B1", "dailyMin": 30, "lang": "bilingual", "examDate": ""},
    "cfg": {"apiBase": "", "apiKey": "", "model": "", "backend": "", "theme": theme, "llmOn": False},
    "ability": {"vocab": 60, "grammar": 55, "listening": 50, "speaking": 50, "reading": 55, "writing": 50},
}
s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Quiet, directory=str(ROOT)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    ctx = b.new_context(viewport={"width": w, "height": h})
    ctx.add_init_script("localStorage.setItem('linguade.v1', %s)" % json.dumps(json.dumps(SEED, ensure_ascii=False)))
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append("pageerror: %s" % e))
    pg.goto("http://127.0.0.1:%d/index.html" % port)
    pg.wait_for_selector(".nav-item", timeout=15000)
    pg.wait_for_timeout(500)
    for spec in routes:
        r, _, act = spec.partition("+")
        if r != "home":
            if w <= 680:
                pg.locator("#menuBtn").click(); pg.wait_for_timeout(350)
            pg.locator('.nav-item[data-route="%s"]' % r).click()
            pg.wait_for_timeout(600)
        if act:
            for a in act.split("&"):
                if a.startswith("js:"):
                    pg.evaluate(a[3:])
                else:
                    pg.locator(a).first.click()
                pg.wait_for_timeout(350)
        pg.screenshot(path=str(OUT / ("%s_%s_%s_%s.png" % (tag, r, theme, size))), full_page=False)
        print("shot", spec)
    print("errors:", [e for e in errs if "404" not in e][:6])
    b.close()
srv.shutdown()
