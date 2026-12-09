import json
import pathlib
import random
import re

import pytest


# ---- 边界兜底文案：技术错误改为「发生了什么 + 下一步」的可执行提示 ----

_ROOT = pathlib.Path(__file__).resolve().parent.parent

IMPORT_FAILED_PREFIX = "导入没有完成："
IMPORT_ACTION_HINT = "请确认文件是本站导出的 JSON、Anki TSV 或 LibreLingo YAML；原学习记录未被删除。可先导出学习数据备份后重试。"
IMPORT_FAILED = IMPORT_FAILED_PREFIX + IMPORT_ACTION_HINT
SAFE_CHECKSUM_REASON = "校验和不匹配：导出文件可能被修改或截断，已拒绝导入"
SAFE_LICENCE_REASON = "合成音源包授权含 NC/ND，已拒绝导入"
CLOUD_RESTORE_FAILED = "云端恢复没有完成：请检查网络和后端配置，或改用「恢复本地快照」。本机学习记录未被删除。"
EXAM_TEXT_FAILED = "读不到真题正文。请确认题目库已随部署安装，并联系管理员检查题目库目录；你仍可使用内置练习与模考。"


def _src_text(rel):
    return (_ROOT / rel).read_text(encoding="utf-8")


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


def test_sandbox_banner_follows_first_week_and_precedes_daily_cards(dist_page):
    _open_diagnosed_home(dist_page)
    order = dist_page.evaluate("""() => {
        const view = document.getElementById('view');
        const firstWeek = view.querySelector('#homeFirstWeek');
        const sandbox = view.querySelector('#sandboxBanner');
        const daily = view.querySelector('#dailySentCard');
        const legacyBanners = ['dueBanner', 'packBanner', 'backupBanner']
            .map(id => view.querySelector('#' + id)).filter(Boolean);
        return {
            firstWeek: !!firstWeek,
            sandbox: !!sandbox,
            daily: !!daily,
            legacyBefore: legacyBanners.every(el =>
                !!(el.compareDocumentPosition(firstWeek) & Node.DOCUMENT_POSITION_FOLLOWING)),
            sandboxAfter: !!(firstWeek.compareDocumentPosition(sandbox) & Node.DOCUMENT_POSITION_FOLLOWING),
            sandboxBeforeDaily: !!(sandbox.compareDocumentPosition(daily) & Node.DOCUMENT_POSITION_FOLLOWING)
        };
    }""")
    assert order == {
        "firstWeek": True,
        "sandbox": True,
        "daily": True,
        "legacyBefore": True,
        "sandboxAfter": True,
        "sandboxBeforeDaily": True,
    }


def test_sandbox_banner_stays_hidden_after_visit_and_reload(dist_page):
    _open_diagnosed_home(dist_page)
    assert dist_page.locator("#sandboxBanner").count() == 1
    dist_page.locator("#goSandbox").click()
    dist_page.wait_for_function("document.body.dataset.route === 'sandbox'")
    assert dist_page.evaluate("""() => {
        const saved = JSON.parse(localStorage.getItem('lingguang.v1') || '{}');
        return ((saved.visited || {}).sandbox || 0) > 0;
    }""")

    dist_page.evaluate("() => LD.router.go('home')")
    assert dist_page.locator("#sandboxBanner").count() == 0
    dist_page.reload()
    dist_page.wait_for_function("document.body.dataset.route === 'home'")
    assert dist_page.locator("#sandboxBanner").count() == 0


@pytest.mark.parametrize("selector,storage_key", [
    ('[data-banner-close="sandbox"]', "lingguang.banner.sandbox"),
    ('[data-banner-forever="sandbox"]', "lingguang.bannerforever.sandbox"),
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
    stored = dist_page.evaluate("() => localStorage.getItem('lingguang.v1')")
    before = dist_page.evaluate("() => JSON.stringify(LD.Store.s)")
    dist_page.evaluate("() => { LD.router.go('demo'); LD.router.go('demo'); }")
    dist_page.wait_for_selector("h1:text('答辩演示模式')")
    assert dist_page.locator("#view .card").count() == 5
    assert dist_page.evaluate("() => localStorage.getItem('lingguang.v1')") == stored
    assert dist_page.evaluate("() => JSON.stringify(LD.Store.s)") == before
    assert dist_page.evaluate("() => LD.Store.visitedCount()") == {"done": 0, "total": 19}
    assert dist_page.evaluate("() => LD.Modules.demo.trackVisit") is False


def test_notebook_route_visit_counted_once(page):
    """路由是 visit 的唯一归属：进入错题本一次只计一次访问，模块不得重复计数。"""
    assert page.evaluate("() => (LD.Store.s.visited || {}).notebook || 0") == 0
    page.evaluate("() => LD.router.go('notebook')")
    page.wait_for_function("document.body.dataset.route === 'notebook'")
    assert page.evaluate("() => LD.Store.s.visited.notebook") == 1


def test_notebook_search_debounced(page):
    """三次快速输入只重绘一次列表（#list 变更 <=2），且搜索框始终保持焦点。"""
    page.evaluate("""() => {
        LD.Store.s.wrong = [
            {id: 'w1', wrong: 'der Hund', right: '狗', why: '名词', module: '单词', type: 'vocab', t: Date.now(), times: 0, mastered: false},
            {id: 'w2', wrong: 'gehen', right: '走', why: '动词', module: '单词', type: 'vocab', t: Date.now(), times: 0, mastered: false}
        ];
        LD.Store.save();
        LD.router.go('notebook');
    }""")
    page.wait_for_selector("#nbSearch")
    page.evaluate("""() => {
        window.__nbMutations = 0;
        window.__nbObserver = new MutationObserver(records => { window.__nbMutations += records.length; });
        window.__nbObserver.observe(document.getElementById('list'), {childList: true, subtree: true, characterData: true});
    }""")
    search = page.locator("#nbSearch")
    for text in ["Hund", "Hund ge", "gehen"]:
        search.fill(text)
    page.wait_for_timeout(400)
    assert page.evaluate("() => window.__nbMutations") <= 2
    assert search.evaluate("(el) => document.activeElement === el") is True
    page.evaluate("() => window.__nbObserver.disconnect()")


@pytest.mark.parametrize("viewport", [
    {"width": 1440, "height": 900},
    {"width": 320, "height": 720},
], ids=["desktop", "mobile-320"])
def test_random_click_stress_keeps_state_valid(page, errors, viewport):
    page.set_viewport_size(viewport)
    rng = random.Random(20261130)
    routes = ["home", "vocab", "grammar", "notebook", "analytics", "plan",
              "sandbox", "placement", "mockexam", "reading", "writing", "demo",
              "chat", "interview", "listening"]
    # Prepare safe repeated-action targets once; the random phase replays stale handlers.
    page.evaluate("""() => {
        LD.router.go('reading');
        document.querySelector('[data-p]').click();
        document.querySelector('[data-h]').value = '0';
        document.querySelector('[data-h]').dispatchEvent(new Event('change'));
        window.__stressActions = { reading: document.querySelector('#submitBtn') };
        window.__stressActions.reading.click();
        LD.router.go('writing');
        document.querySelector('#wIn').value = 'Ich lerne Deutsch weil ich in Deutschland studieren möchte.';
        document.querySelector('#wIn').dispatchEvent(new Event('input'));
        window.__stressActions.writing = document.querySelector('#wSubmit');
        window.__stressActions.writing.click();
        LD.router.go('listening');
        document.querySelector('#opts .list-item').click();
        window.__stressActions.listening = document.querySelector('#next');
        window.__stressActions.listening.click();
        LD.router.go('interview');
        document.querySelector('#startBtn').click();
        window.__stressActions.interview = document.querySelector('#giveup');
        window.__stressActions.interview.click();
        LD.router.go('mockexam');
        document.querySelector('#mxStart').click();
        window.__stressActions['mockexam-skip'] = document.querySelector('#mxSkip');
        window.__stressActions['mockexam-skip'].click();
        window.__stressActions['mockexam-submit'] = document.querySelector('#mxSubmitSec');
        window.__stressActions['mockexam-submit'].click();
    }""")
    lengths_before = page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        wrong: LD.Store.s.wrong.length,
        sessions: LD.Store.s.sessions.length,
        readingDone: Object.values(LD.Store.s.readingDone).reduce((n, r) => n + r.times, 0),
        writingHist: LD.Store.s.writingHist.length,
        interviews: LD.Store.s.interviews.length,
        mockexams: LD.Store.s.mockexams.length
    })""")
    # Guarantee every route is visited even when the seeded random sample misses one.
    for route in routes:
        page.evaluate("(r) => LD.router.go(r)", route)
    actions = ["reading", "writing", "listening", "interview", "mockexam-skip", "mockexam-submit"]
    for _ in range(48):
        route = rng.choice(routes)
        page.evaluate("(r) => LD.router.go(r)", route)
        page.evaluate("""action => {
            const el = window.__stressActions[action];
            if (el) { el.click(); el.click(); }
        }""", rng.choice(actions))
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
    assert page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        wrong: LD.Store.s.wrong.length,
        sessions: LD.Store.s.sessions.length,
        readingDone: Object.values(LD.Store.s.readingDone).reduce((n, r) => n + r.times, 0),
        writingHist: LD.Store.s.writingHist.length,
        interviews: LD.Store.s.interviews.length,
        mockexams: LD.Store.s.mockexams.length
    })""") == lengths_before

    # Stale handlers must not leave current safe controls permanently disabled.
    page.evaluate("() => LD.router.go('notebook')")
    search = page.locator("#nbSearch")
    assert search.is_enabled()
    search.fill("haus")
    assert search.input_value() == "haus"
    assert search.evaluate("el => el === document.activeElement")

    page.evaluate("() => LD.router.go('demo')")
    demo_link = page.locator('[data-demo-route="sandbox"]')
    assert demo_link.is_enabled()
    demo_link.click()
    page.wait_for_function("document.body.dataset.route === 'sandbox'")

    home = page.locator('.nav-home[data-route="home"]')
    assert home.is_enabled()
    if viewport["width"] <= 680:
        page.locator("#menuBtn").click()
        page.wait_for_function("document.querySelector('#sidebar').classList.contains('open')")
    home.click()
    page.wait_for_function("document.body.dataset.route === 'home'")
    assert errors == []


def test_listening_double_click_scores_once(page):
    page.evaluate("() => LD.router.go('listening')")
    page.wait_for_selector("#opts .list-item")
    before = page.evaluate("() => LD.Store.s.log.length")
    page.locator("#opts .list-item").first.evaluate("el => { el.click(); el.click(); }")
    assert page.evaluate("() => LD.Store.s.log.length") == before + 1
    assert "1 /" in page.locator("#board").inner_text()


@pytest.mark.parametrize("mode", ["choice", "dialog"])
def test_listening_stale_option_after_next_cannot_log(page, mode):
    page.evaluate("""mode => {
        const s = LD.Store.s;
        s.log = []; s.wrong = []; s.sessions = [];
        LD.Store.save();
        sessionStorage.removeItem('lingguang.taskRun.v1');
        sessionStorage.setItem('lingguang.taskContext', JSON.stringify({
            taskId: 'listening-stale-option-' + mode, date: LD.Store.dayKey(), route: 'listening',
            text: mode + ' 3 题', min: 1, target: 3, spec: { mode }, returnTo: 'home'
        }));
        LD.router.go('listening');
    }""", mode)
    page.wait_for_selector("#opts .list-item")
    page.locator("#opts .list-item").first.evaluate("""el => {
        window.__staleListeningOption = el;
        el.click();
    }""")
    assert page.evaluate("() => LD.Store.s.log.length") == 1
    page.locator("#next").click()
    assert "第 2 / 3" in page.locator("#stage").inner_text()

    page.evaluate("() => window.__staleListeningOption.click()")
    assert page.evaluate("() => LD.Store.s.log.length") == 1
    assert page.locator("#next").count() == 0


@pytest.mark.parametrize("mode,input_selector", [
    ("dictation", "#dIn"),
    ("diktat", "#dFull"),
])
def test_listening_stale_dictation_submit_after_reentry_cannot_log(page, mode, input_selector):
    page.evaluate("""mode => {
        const s = LD.Store.s;
        s.log = []; s.wrong = []; s.sessions = [];
        LD.Store.save();
        sessionStorage.removeItem('lingguang.taskRun.v1');
        sessionStorage.setItem('lingguang.taskContext', JSON.stringify({
            taskId: 'listening-stale-dictation-' + mode,
            date: LD.Store.dayKey(), route: 'listening',
            text: mode + ' 2 题', min: 1, target: 2,
            spec: { mode }, returnTo: 'home'
        }));
        LD.router.go('listening');
    }""", mode)
    page.wait_for_selector("#dOk")
    page.locator(input_selector).fill("falsch")
    page.locator("#dOk").evaluate("el => { window.__staleDictationSubmit = el; }")

    page.evaluate("""() => {
        LD.router.go('home');
        LD.router.go('listening');
    }""")
    page.wait_for_selector("#dOk")
    page.locator(input_selector).fill("aktuelle Antwort")
    before = page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        wrong: LD.Store.s.wrong.length,
        input: document.querySelector('#dFull')?.value ?? document.querySelector('#dIn')?.value
    })""")

    page.evaluate("() => window.__staleDictationSubmit.click()")

    assert page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        wrong: LD.Store.s.wrong.length,
        input: document.querySelector('#dFull')?.value ?? document.querySelector('#dIn')?.value
    })""") == before
    assert "第 1 / 2" in page.locator("#stage").inner_text()


@pytest.mark.parametrize("mode", ["repeat", "shadow"])
def test_listening_stale_manual_submit_after_reentry_cannot_grade(page, mode):
    page.evaluate("""mode => {
        const s = LD.Store.s;
        s.log = []; s.wrong = []; s.sessions = [];
        LD.Store.save();
        sessionStorage.removeItem('lingguang.taskRun.v1');
        sessionStorage.setItem('lingguang.taskContext', JSON.stringify({
            taskId: 'listening-stale-manual-' + mode, date: LD.Store.dayKey(), route: 'listening',
            text: mode + ' 2 题', min: 1, target: 2, spec: { mode }, returnTo: 'home'
        }));
        LD.router.go('listening');
    }""", mode)
    page.wait_for_selector("#rIn")
    page.locator("#rIn").fill("falsch")
    page.locator("#rOk").evaluate("el => { window.__staleListeningManual = el; }")

    page.evaluate("""() => {
        LD.router.go('home');
        LD.router.go('listening');
    }""")
    page.wait_for_selector("#rIn")
    page.locator("#rIn").fill("aktuelle Antwort")
    before = page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        wrong: LD.Store.s.wrong.length,
        input: document.querySelector('#rIn').value,
        stage: document.querySelector('#stage').innerText
    })""")

    page.evaluate("() => window.__staleListeningManual.click()")

    assert page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        wrong: LD.Store.s.wrong.length,
        input: document.querySelector('#rIn').value,
        stage: document.querySelector('#stage').innerText
    })""") == before
    assert page.locator("#next").count() == 0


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
    page.locator("#wSubmit").evaluate("el => { el.click(); el.click(); }")
    assert page.evaluate("() => LD.Store.s.writingHist.length") == 1
    assert page.evaluate("() => window.__writingResolvers.length") == 2


def test_writing_clear_invalidates_pending_submission(page):
    page.evaluate("""() => {
        LD.Store.s.writingHist = []; LD.Store.s.log = []; LD.Store.s.sessions = [];
        LD.Store.save();
        LD.LLM.ready = () => true;
        window.__writingClearResolvers = [];
        LD.LLM.chat = () => new Promise(resolve => window.__writingClearResolvers.push(resolve));
        LD.router.go('writing');
    }""")
    page.wait_for_selector("#wSubmit")
    page.fill("#wIn", "Ich lerne Deutsch, weil ich in Deutschland studieren möchte.")
    page.locator("#wSubmit").click()
    page.wait_for_function("() => window.__writingClearResolvers.length === 1")
    page.locator("#wClear").click()

    report = json.dumps({
        "total": 88, "task": 90, "coherence": 88, "vocab": 86, "grammar": 88,
        "strengths": ["gut"], "issues": [], "advice": ["weiter üben"], "rewrite": ""
    })
    page.evaluate("(report) => window.__writingClearResolvers[0](report)", report)
    page.wait_for_timeout(100)

    assert page.evaluate("""() => ({
        hist: LD.Store.s.writingHist.length,
        log: LD.Store.s.log.length,
        sessions: LD.Store.s.sessions.length,
        input: document.querySelector('#wIn').value,
        output: document.querySelector('#wOut').innerText
    })""") == {"hist": 0, "log": 0, "sessions": 0, "input": "", "output": ""}
    assert page.locator("#wSubmit").is_enabled()


def _double_click_replacement_control(page, selector):
    """Model both clicks of a dblclick, then redispatch the stale first handler."""
    page.evaluate("""selector => {
        const first = document.querySelector(selector);
        const click = (el, detail) => el.dispatchEvent(
            new MouseEvent('click', { bubbles: true, detail }));
        click(first, 1);
        const replacement = document.querySelector(selector);
        if (replacement) click(replacement, 2);
        click(first, 1);
    }""", selector)


def test_reading_stale_card_cannot_overwrite_home(page, errors):
    page.evaluate("() => LD.router.go('reading')")
    page.wait_for_selector("[data-p]")
    page.locator("[data-p]").first.evaluate(
        "el => { window.__staleReadingCard = el; }")
    page.evaluate("() => LD.router.go('home')")
    page.wait_for_selector("#homeTitle")
    home_html = page.locator("#view").inner_html()

    page.evaluate("() => window.__staleReadingCard.click()")

    assert errors == []
    assert page.evaluate("() => document.body.dataset.route") == "home"
    assert page.locator("#view").inner_html() == home_html
    assert page.locator("#back").count() == 0


def test_reading_double_submit_records_once(page):
    page.evaluate("""() => {
        LD.Store.s.log = []; LD.Store.s.sessions = [];
        LD.Store.s.readingDone = {};
        LD.router.go('reading');
        document.querySelector('[data-p]').click();
        document.querySelector('[data-h]').value = '0';
        document.querySelector('[data-h]').dispatchEvent(new Event('change'));
    }""")
    before = page.evaluate("() => LD.Store.s.log.length")
    _double_click_replacement_control(page, "#submitBtn")
    assert page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        sessions: LD.Store.s.sessions.length,
        times: Object.values(LD.Store.s.readingDone).reduce((n, r) => n + r.times, 0)
    })""") == {"log": before + 1, "sessions": 1, "times": 1}


def test_reading_stale_submit_from_previous_paper_cannot_grade_current_paper(page):
    page.evaluate("""() => {
        LD.Store.s.log = []; LD.Store.s.sessions = []; LD.Store.s.readingDone = {};
        LD.Store.save();
        LD.router.go('reading');
        document.querySelectorAll('[data-p]')[0].click();
        let select = document.querySelector('[data-h]');
        select.value = '0'; select.dispatchEvent(new Event('change'));
        window.__staleReadingSubmit = document.querySelector('#submitBtn');
        document.querySelector('#back').click();
        document.querySelectorAll('[data-p]')[1].click();
        select = document.querySelector('[data-h]');
        select.value = '0'; select.dispatchEvent(new Event('change'));
    }""")
    current_title = page.locator("#view h1").inner_text()
    before = page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        sessions: LD.Store.s.sessions.length,
        readingDone: JSON.stringify(LD.Store.s.readingDone)
    })""")

    page.evaluate("() => window.__staleReadingSubmit.click()")

    assert page.locator("#view h1").inner_text() == current_title
    assert page.locator("#submitBtn").is_enabled()
    assert page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        sessions: LD.Store.s.sessions.length,
        readingDone: JSON.stringify(LD.Store.s.readingDone)
    })""") == before


@pytest.mark.parametrize("selector,event", [
    ('[data-h="0"]', "change"),
    ('[data-t="0"][data-v="richtig"]', "click"),
    ('[data-m="0"][data-v="0"]', "click"),
], ids=["heading", "tfng", "mcq"])
def test_reading_stale_answer_from_previous_paper_cannot_modify_current_paper(page, selector, event):
    page.evaluate("""selector => {
        LD.Store.s.log = []; LD.Store.s.sessions = []; LD.Store.s.readingDone = {};
        LD.Store.save();
        LD.router.go('reading');
        document.querySelectorAll('[data-p]')[0].click();
        const stale = document.querySelector(selector);
        if (stale.tagName === 'SELECT') stale.value = '0';
        window.__staleReadingAnswer = stale;
        document.querySelector('#back').click();
        document.querySelectorAll('[data-p]')[1].click();
    }""", selector)
    current_title = page.locator("#view h1").inner_text()
    before = page.evaluate("""selector => {
        const el = document.querySelector(selector);
        return { value: el.value, active: el.classList.contains('active') };
    }""", selector)

    page.evaluate("""args => {
        const el = window.__staleReadingAnswer;
        if (args.event === 'change') el.dispatchEvent(new Event('change', { bubbles: true }));
        else el.click();
    }""", {"event": event})

    assert page.locator("#view h1").inner_text() == current_title
    assert page.evaluate("""selector => {
        const el = document.querySelector(selector);
        return { value: el.value, active: el.classList.contains('active') };
    }""", selector) == before


@pytest.mark.parametrize("llm", [False, True], ids=["local", "llm"])
def test_writing_submit_burst_records_once(page, llm):
    page.evaluate("""llm => {
        LD.Store.s.writingHist = []; LD.Store.s.log = []; LD.Store.s.sessions = [];
        LD.LLM.ready = () => llm;
        window.__writingCalls = 0;
        LD.LLM.chat = () => {
            window.__writingCalls++;
            return new Promise(() => {});
        };
        LD.router.go('writing');
        document.querySelector('#wIn').value = 'Ich lerne Deutsch, weil ich in Deutschland studieren möchte.';
        document.querySelector('#wIn').dispatchEvent(new Event('input'));
    }""", llm)
    page.locator("#wSubmit").evaluate("el => { el.click(); el.click(); }")
    assert page.evaluate("""() => ({
        hist: LD.Store.s.writingHist.length,
        log: LD.Store.s.log.length,
        sessions: LD.Store.s.sessions.length,
        calls: window.__writingCalls
    })""") == {"hist": 1 if not llm else 0, "log": 1 if not llm else 0,
               "sessions": 1 if not llm else 0, "calls": 1 if llm else 0}
    # Repeated activation after local completion (or while LLM is pending) stays inert.
    page.evaluate("""() => {
        const button = document.querySelector('#wSubmit');
        button.click(); button.click();
    }""")
    assert page.evaluate("() => LD.Store.s.writingHist.length") == (0 if llm else 1)


@pytest.mark.parametrize("mode", ["choice", "diktat", "shadow", "dialog"])
def test_listening_next_double_click_does_not_skip_question(page, mode):
    page.evaluate("""mode => {
        sessionStorage.removeItem('lingguang.taskRun.v1');
        sessionStorage.setItem('lingguang.taskContext', JSON.stringify({
            taskId: 'listening-next-' + mode, date: LD.Store.dayKey(), route: 'listening',
            text: mode + ' 3 题', min: 1, target: 3, spec: { mode }, returnTo: 'home'
        }));
        LD.router.go('listening');
    }""", mode)
    if mode == "choice":
        page.locator("#opts .list-item").first.click()
    elif mode == "diktat":
        page.locator("#dFull").fill("falsch")
        page.locator("#dOk").click()
    elif mode == "shadow":
        page.locator("#rIn").fill("falsch")
        page.locator("#rOk").click()
    else:
        page.wait_for_selector("#dlgQ", state="visible")
        page.locator("#opts .list-item").first.click()
    _double_click_replacement_control(page, "#next")
    assert "第 2 / 3" in page.locator("#stage").inner_text()
    assert "1 / 3" in page.locator("#board").inner_text()
    if mode == "choice":
        page.locator("#opts .list-item").first.click()
    elif mode == "diktat":
        page.locator("#dFull").fill("falsch")
        page.locator("#dOk").click()
    elif mode == "shadow":
        page.locator("#rIn").fill("falsch")
        page.locator("#rOk").click()
    else:
        page.wait_for_selector("#dlgQ", state="visible")
        page.locator("#opts .list-item").first.click()
    page.locator("#next").click()
    assert "第 3 / 3" in page.locator("#stage").inner_text()
    assert "2 / 3" in page.locator("#board").inner_text()


@pytest.mark.parametrize("selector", ["#submit", "#giveup"])
def test_interview_action_burst_advances_only_current_question(page, selector):
    page.evaluate("""() => {
        LD.Store.s.interviews = []; LD.Store.s.sessions = []; LD.Store.s.log = [];
        LD.router.go('interview');
        document.querySelector('#startBtn').click();
    }""")
    if selector == "#submit":
        page.locator("#aIn").fill("Meine erste Antwort")
    _double_click_replacement_control(page, selector)
    assert "第 2 / 5 题" in page.locator("#stage").inner_text()
    assert page.locator("#aIn").input_value() == ""
    page.locator("#aIn").fill("Meine zweite Antwort")
    page.locator("#submit").click()
    assert "第 3 / 5 题" in page.locator("#stage").inner_text()
    assert page.locator("#aIn").input_value() == ""
    assert page.evaluate("() => LD.Store.s.interviews.length") == 0


def test_interview_stale_start_cannot_reset_active_question(page):
    page.evaluate("""() => {
        LD.Store.s.interviews = []; LD.Store.s.sessions = []; LD.Store.s.log = [];
        LD.Store.save();
        LD.router.go('interview');
        window.__staleInterviewStart = document.querySelector('#startBtn');
        document.querySelector('#startBtn').click();
        document.querySelector('#aIn').value = 'Erste aktive Antwort';
        LD.router.go('home');
        LD.router.go('interview');
        document.querySelector('#startBtn').click();
        document.querySelector('#aIn').value = 'Neue aktive Antwort';
        document.querySelector('#startBtn').click();
        window.__staleInterviewStart.click();
    }""")
    assert "第 1 / 5 题" in page.locator("#stage").inner_text()
    assert page.locator("#aIn").input_value() == "Neue aktive Antwort"
    assert page.evaluate("() => LD.Store.s.interviews.length") == 0


def test_interview_stale_mode_chip_cannot_overwrite_home(page, errors):
    page.evaluate("() => LD.router.go('interview')")
    page.wait_for_selector('[data-m="zulassung"]')
    page.locator('[data-m="zulassung"]').evaluate(
        "el => { window.__staleInterviewMode = el; }")
    page.evaluate("() => LD.router.go('home')")
    page.wait_for_selector("#homeTitle")
    home_html = page.locator("#view").inner_html()

    page.evaluate("() => window.__staleInterviewMode.click()")

    assert errors == []
    assert page.evaluate("() => document.body.dataset.route") == "home"
    assert page.locator("#view").inner_html() == home_html
    page.evaluate("() => LD.router.go('interview')")
    assert page.locator("[data-m].active").get_attribute("data-m") == "aps"


def test_mockexam_stale_start_does_not_reset_active_section(page):
    page.evaluate("() => LD.router.go('mockexam')")
    page.wait_for_selector("#mxStart")
    page.locator("#mxStart").evaluate("""el => {
        window.__staleStart = el;
        el.click();
        document.querySelector('#mxSkip').click();
        window.__staleStart.click();
        window.__staleStart.click();
    }""")
    assert "第 2/4 节" in page.locator("#view").inner_text()
    assert page.locator("#mxSkip").is_visible()
    assert page.locator("#mxStart").count() == 0


def test_mockexam_stale_option_cannot_enable_current_next(page):
    page.evaluate("() => LD.router.go('mockexam')")
    page.locator("#mxStart").click()
    page.wait_for_selector("#mxOpts .list-item")
    page.locator("#mxOpts .list-item").first.evaluate("""el => {
        window.__staleMockexamOption = el;
        el.click();
    }""")
    assert page.locator("#mxNext").is_enabled()
    page.locator("#mxNext").click()
    assert "第 2 /" in page.locator("#view").inner_text()
    assert page.locator("#mxNext").is_disabled()

    page.evaluate("() => window.__staleMockexamOption.click()")
    assert page.locator("#mxNext").is_disabled()
    assert "第 2 /" in page.locator("#view").inner_text()


@pytest.mark.parametrize("selector", ["#mxSkip", "#mxSubmitSec"])
def test_mockexam_stale_question_control_cannot_finish_later_question(page, selector):
    page.evaluate("""selector => {
        LD.Store.s.log = []; LD.Store.s.sessions = []; LD.Store.save();
        LD.router.go('mockexam');
        document.querySelector('#mxStart').click();
        window.__staleMockexamQuestionControl = document.querySelector(selector);
    }""", selector)
    page.locator("#mxOpts .list-item").first.click()
    page.locator("#mxNext").click()
    assert "第 2 /" in page.locator("#view").inner_text()
    before = page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        sessions: LD.Store.s.sessions.length
    })""")

    page.evaluate("() => window.__staleMockexamQuestionControl.click()")

    assert "第 2 /" in page.locator("#view").inner_text()
    assert page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        sessions: LD.Store.s.sessions.length
    })""") == before


def test_mockexam_stale_intro_select_cannot_repaint_active_exam(page):
    page.evaluate("""() => {
        LD.router.go('mockexam');
        window.__staleMockexamSelect = document.querySelector('#mxExam');
        document.querySelector('#mxStart').click();
        const select = window.__staleMockexamSelect;
        select.value = 'GOETHE_B1';
        select.dispatchEvent(new Event('change', { bubbles: true }));
    }""")
    assert page.locator("#mxStart").count() == 0
    assert page.locator("#mxExam").count() == 0
    assert "第 1 /" in page.locator("#view").inner_text()


@pytest.mark.parametrize("action", ["leave", "rerender"])
def test_mockexam_stale_plan_response_cannot_repaint_newer_render(page, action):
    page.evaluate("""() => {
        const realFetch = window.fetch.bind(window);
        window.__examPlanResolvers = [];
        window.fetch = (url, options) => {
            if (String(url).includes('/api/exam-plan')) {
                return new Promise(resolve => window.__examPlanResolvers.push(resolve));
            }
            return realFetch(url, options);
        };
        LD.Backend.ready = () => true;
        LD.Backend.base = () => '';
        LD.router.go('mockexam');
    }""")
    page.wait_for_function("() => window.__examPlanResolvers.length === 1")

    if action == "leave":
        page.evaluate("() => LD.router.go('listening')")
        page.wait_for_selector("#stage")
    else:
        page.evaluate("""() => {
            LD.router.go('mockexam');
            document.querySelector('#mxExamNote').dataset.stalePlanSentinel = 'current-render';
        }""")

    plan = {"ok": True, "exams": [{
        "exam_id": "TESTDAF", "name": "迟到考试计划", "provider": "test", "level_code": "TDN5",
        "pass": {"criteria_zh": "迟到标准"}, "tasks": [{
            "task_id": 1, "module": "Lesen", "part": "LV", "minutes": 99,
            "items": 33, "task_type": "迟到题型"
        }]
    }]}
    page.evaluate("""plan => {
        window.__examPlanResolvers[0]({ ok: true, json: () => Promise.resolve(plan) });
    }""", plan)
    page.wait_for_timeout(100)

    if action == "leave":
        assert page.evaluate("() => document.body.dataset.route") == "listening"
        assert page.locator("#stage").count() == 1
        assert page.locator("#mxStart").count() == 0
    else:
        assert page.evaluate("() => document.querySelector('#mxExamNote').dataset.stalePlanSentinel") == "current-render"
        assert "迟到考试计划" not in page.locator("#view").inner_text()


@pytest.mark.parametrize("section,selector", [
    (0, "#mxSkip"),
    (0, "#mxSubmitSec"),
    (1, "#mxSubmitSec"),
    (2, "#mxSubmitSec"),
    (3, "#mxSubmitSec"),
])
def test_mockexam_double_click_each_section_control_advances_once(page, section, selector):
    page.evaluate("() => LD.router.go('mockexam')")
    page.locator("#mxStart").click()
    for _ in range(section):
        page.locator("#mxSkip").click()
        page.wait_for_timeout(100)
    page.wait_for_selector(selector)
    before = page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        sessions: LD.Store.s.sessions.length,
        exams: LD.Store.s.mockexams.length
    })""")

    _double_click_replacement_control(page, selector)

    if section < 3:
        page.wait_for_selector("h1:text('第 %d/4 节')" % (section + 2))
    else:
        page.wait_for_selector("h1:text('模考报告')")
    after = page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        sessions: LD.Store.s.sessions.length,
        exams: LD.Store.s.mockexams.length
    })""")
    assert after["log"] == before["log"] + 1
    assert after["sessions"] == before["sessions"] + 1
    assert after["exams"] == before["exams"] + (1 if section == 3 else 0)


def test_mockexam_auto_timeout_still_completes_all_sections(page):
    page.evaluate("""() => {
        const realNow = Date.now.bind(Date);
        const realSetInterval = window.setInterval.bind(window);
        window.__mxNowOffset = 0;
        Date.now = () => realNow() + window.__mxNowOffset;
        window.setInterval = (fn, ms) => realSetInterval(fn, Math.min(ms, 10));
        LD.router.go('mockexam');
    }""")
    page.locator("#mxStart").click()
    before = page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        sessions: LD.Store.s.sessions.length,
        exams: LD.Store.s.mockexams.length
    })""")

    for section in range(4):
        page.evaluate("() => { window.__mxNowOffset += 3600000; }")
        expected = "第 %d/4 节" % (section + 2) if section < 3 else "模考报告"
        page.wait_for_function(
            "expected => document.querySelector('#view h1')?.textContent.includes(expected)",
            arg=expected, timeout=2000)
    after = page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        sessions: LD.Store.s.sessions.length,
        exams: LD.Store.s.mockexams.length
    })""")
    assert after == {"log": before["log"] + 4, "sessions": before["sessions"] + 4,
                     "exams": before["exams"] + 1}


@pytest.mark.parametrize("outcome", ["resolve", "reject"])
def test_chat_stale_chinese_translation_cannot_write_or_send(page, errors, outcome):
    page.evaluate("""() => {
        const s = LD.Store.s;
        s.chats = {}; s.chatActive = {}; s.chatReports = []; s.log = [];
        LD.Store.save();
        LD.Backend.ready = () => false;
        window.__germanCalls = 0;
        LD.LLM.correct = () => {
            window.__germanCalls++;
            return Promise.resolve({ issues: [] });
        };
        LD.LLM.translateZh = () => new Promise((resolve, reject) => {
            window.__translation = { resolve, reject };
        });
        LD.router.go('chat');
    }""")
    page.locator("#cIn").fill("我想去德国学习")
    page.locator("#sendBtn").click()
    page.wait_for_function("() => !!window.__translation")
    page.evaluate("() => LD.router.go('home')")
    before = page.evaluate("""() => ({
        chats: JSON.stringify(LD.Store.s.chats),
        log: LD.Store.s.log.length,
        germanCalls: window.__germanCalls,
        toasts: document.querySelectorAll('.toast').length
    })""")

    page.evaluate("""outcome => {
        if (outcome === 'resolve') window.__translation.resolve('Ich möchte in Deutschland studieren.');
        else window.__translation.reject(new Error('离线翻译失败'));
    }""", outcome)
    page.wait_for_timeout(100)

    assert page.evaluate("""() => ({
        chats: JSON.stringify(LD.Store.s.chats),
        log: LD.Store.s.log.length,
        germanCalls: window.__germanCalls,
        toasts: document.querySelectorAll('.toast').length
    })""") == before
    assert errors == []


def test_chat_scene_switch_rejects_stale_stream_and_final(page, errors):
    page.evaluate("""() => {
        const s = LD.Store.s;
        s.chats = {}; s.chatActive = {}; s.chatReports = []; s.log = [];
        LD.Store.save();
        window.__chatRequests = [];
        LD.Backend.ready = () => true;
        LD.Backend.chatStream = (sceneId, history, text, onDelta) => new Promise(resolve => {
            window.__chatRequests.push({ sceneId, onDelta, resolve });
        });
        LD.LLM.correct = () => Promise.resolve({ issues: [] });
        LD.LLM.reply = () => Promise.resolve({ text: 'Fallback', tip: '' });
        LD.SpeechUtil.say = () => {};
        LD.router.go('chat');
    }""")
    page.locator("#cIn").fill("Ich lerne Deutsch.")
    page.locator("#sendBtn").click()
    page.wait_for_function("() => window.__chatRequests.length === 1")

    page.locator('.scene-chip[data-id="zulassung"]').click()
    page.locator("#cIn").fill("Ich studiere Wirtschaft.")
    page.locator("#sendBtn").click()
    page.wait_for_function("() => window.__chatRequests.length === 2")
    assert page.evaluate("() => window.__chatRequests.map(r => r.sceneId)") == ["aps", "zulassung"]
    before = page.evaluate("""() => ({
        chats: JSON.stringify(LD.Store.s.chats),
        log: LD.Store.s.log.length
    })""")

    page.evaluate("() => window.__chatRequests[0].onDelta('Alte Antwort')")
    assert "Alte Antwort" not in page.locator("#log").inner_text()
    page.evaluate("() => window.__chatRequests[0].resolve('Alte Antwort')")
    page.wait_for_timeout(100)
    assert page.evaluate("""() => ({
        chats: JSON.stringify(LD.Store.s.chats),
        log: LD.Store.s.log.length
    })""") == before
    assert page.evaluate("() => LD.Store.s.chats.aps.filter(m => m.role === 'assistant').length") == 1

    page.evaluate("() => window.__chatRequests[1].resolve('Neue Antwort')")
    page.wait_for_function("() => document.querySelector('#log')?.textContent.includes('Neue Antwort')")
    assert page.evaluate("() => LD.Store.s.log.length") == before["log"] + 1
    assert page.evaluate("() => LD.Store.s.chats.zulassung.some(m => m.content === 'Neue Antwort')")
    assert errors == []


def _defer_interview_evaluations(page):
    page.evaluate("""() => {
        LD.Store.s.interviews = [];
        LD.Store.s.sessions = [];
        LD.Store.save();
        window.__ivEvaluations = [];
        LD.LLM.evaluateInterview = items => new Promise(resolve => {
            window.__ivEvaluations.push({ items: JSON.parse(JSON.stringify(items)), resolve });
        });
        LD.router.go('interview');
    }""")


def _finish_interview(page):
    page.locator("#startBtn").click()
    for _ in range(5):
        page.locator("#giveup").click()
    page.wait_for_selector("h3:text('正在生成评估报告……')")


def _interview_report(total):
    return {"total": total, "vocab": total, "grammar": total, "logic": total,
            "delivery": total, "strengths": ["gut"], "risks": [], "advice": ["weiter"],
            "rewrite": "", "source": "local"}


def test_interview_history_view_does_not_add_session(page):
    rec = {
        "t": 1760000000000, "mode": "aps", "count": 1, "total": 72,
        "report": _interview_report(72),
        "items": [{"q": "Warum studieren Sie?", "a": "Weil ich Wirtschaft studieren möchte."}]
    }
    page.evaluate("""rec => {
        LD.Store.s.interviews = [rec];
        LD.Store.s.sessions = [];
        LD.Store.save();
        LD.router.go('interview');
    }""", rec)
    page.locator("[data-view]").click()
    assert "面试评估报告" in page.locator("#stage").inner_text()
    assert page.evaluate("() => LD.Store.s.sessions.length") == 0

    page.locator("#startBtn").click()
    assert "第 1 / 5 题" in page.locator("#stage").inner_text()
    assert page.evaluate("() => LD.Store.s.sessions.length") == 0


def test_interview_evaluation_uses_answer_and_mode_snapshot(page):
    _defer_interview_evaluations(page)
    _finish_interview(page)
    page.wait_for_function("() => window.__ivEvaluations.length === 1")
    assert page.locator("#startBtn").is_disabled()

    page.locator('[data-m="zulassung"]').click()
    assert page.locator("#startBtn").is_disabled()
    page.evaluate("(report) => window.__ivEvaluations[0].resolve(report)", _interview_report(81))
    page.wait_for_function("() => LD.Store.s.interviews.length === 1")

    rec = page.evaluate("() => LD.Store.s.interviews[0]")
    assert rec["mode"] == "aps"
    assert rec["count"] == 5
    assert len(rec["items"]) == 5
    assert page.locator("#startBtn").is_enabled()


def test_interview_mode_chip_cannot_change_active_session(page):
    _defer_interview_evaluations(page)
    page.locator("#startBtn").click()
    page.locator('[data-m="zulassung"]').click()
    assert "active" in page.locator('[data-m="aps"]').get_attribute("class")
    assert "active" not in page.locator('[data-m="zulassung"]').get_attribute("class")

    for _ in range(5):
        page.locator("#giveup").click()
    page.wait_for_function("() => window.__ivEvaluations.length === 1")
    page.evaluate("(report) => window.__ivEvaluations[0].resolve(report)", _interview_report(84))
    page.wait_for_function("() => LD.Store.s.interviews.length === 1")

    rec = page.evaluate("() => LD.Store.s.interviews[0]")
    assert rec["mode"] == "aps"
    assert "APS 面谈" in page.locator("#stage").inner_text()


def test_interview_restart_invalidates_old_evaluation(page):
    _defer_interview_evaluations(page)
    _finish_interview(page)
    page.wait_for_function("() => window.__ivEvaluations.length === 1")
    first_items = page.evaluate("() => window.__ivEvaluations[0].items")

    page.locator("#startBtn").evaluate("el => el.click()")
    assert page.locator("#startBtn").is_disabled()
    assert page.evaluate("() => window.__ivEvaluations.length") == 1
    assert "正在生成评估报告" in page.locator("#stage").inner_text()

    page.evaluate("""() => {
        LD.router.go('home');
        LD.router.go('interview');
    }""")
    page.locator('[data-m="mix"]').click()
    _finish_interview(page)
    page.wait_for_function("() => window.__ivEvaluations.length === 2")
    assert page.evaluate("() => window.__ivEvaluations[0].items") == first_items

    page.evaluate("(report) => window.__ivEvaluations[0].resolve(report)", _interview_report(11))
    page.wait_for_timeout(100)
    assert page.evaluate("() => LD.Store.s.interviews.length") == 0
    assert page.evaluate("() => LD.Store.s.sessions.length") == 0

    page.evaluate("(report) => window.__ivEvaluations[1].resolve(report)", _interview_report(77))
    page.wait_for_function("() => LD.Store.s.interviews.length === 1")
    rec = page.evaluate("() => LD.Store.s.interviews[0]")
    assert rec["mode"] == "mix"
    assert rec["count"] == 5
    assert page.evaluate("() => LD.Store.s.sessions.length") == 1


def test_listening_stale_audio_fallback_does_not_speak(page):
    page.evaluate("""() => {
        window.__staleAudios = [];
        window.__spoken = [];
        window.Audio = class {
            constructor(url) {
                this.src = url;
                window.__staleAudios.push(this);
            }
            play() { return new Promise((resolve, reject) => { this.reject = reject; }); }
            pause() {}
            addEventListener() {}
        };
        LD.Backend.tts = () => Promise.resolve('/stale-test.mp3');
        LD.SpeechUtil.say = text => { window.__spoken.push(text); };
        LD.router.go('listening');
    }""")
    page.wait_for_function("() => window.__staleAudios.length === 1")
    page.evaluate("""() => {
        LD.router.go('home');
        LD.router.go('listening');
    }""")
    page.wait_for_function("() => window.__staleAudios.length === 2")
    page.evaluate("() => window.__staleAudios[0].reject(new Error('stale audio'))")
    page.wait_for_timeout(100)
    assert page.evaluate("() => window.__spoken") == []


def test_listening_stale_transcription_after_reentry_cannot_grade(page):
    page.evaluate("""() => {
        const s = LD.Store.s;
        s.log = []; s.wrong = []; s.sessions = [];
        LD.Store.save();
        sessionStorage.removeItem('lingguang.taskRun.v1');
        sessionStorage.setItem('lingguang.taskContext', JSON.stringify({
            taskId: 'listening-stale-transcription', date: LD.Store.dayKey(), route: 'listening',
            text: 'repeat 2 题', min: 1, target: 2, spec: { mode: 'repeat' }, returnTo: 'home'
        }));
        LD.ASR.canRecord = () => true;
        LD.ASR.createRecorder = () => Promise.resolve({
            rec: { start() {}, stop() {} },
            stream: { getTracks() { return []; } },
            chunks: [], mime: 'audio/webm'
        });
        LD.ASR.stopAndTranscribe = () => new Promise(resolve => {
            window.__listeningTranscription = resolve;
        });
        LD.router.go('listening');
    }""")
    page.wait_for_selector("#rec")
    page.locator("#rec").click()
    page.wait_for_function("document.querySelector('#rec').classList.contains('recording')")
    page.locator("#rec").click()
    page.wait_for_function("() => !!window.__listeningTranscription")

    page.evaluate("""() => {
        LD.router.go('home');
        LD.router.go('listening');
    }""")
    page.wait_for_selector("#rIn")
    page.locator("#rIn").fill("aktuelle Antwort")
    before = page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        wrong: LD.Store.s.wrong.length,
        input: document.querySelector('#rIn').value
    })""")

    page.evaluate("() => window.__listeningTranscription({ text: 'alte Transkription' })")
    page.wait_for_timeout(100)

    assert page.evaluate("""() => ({
        log: LD.Store.s.log.length,
        wrong: LD.Store.s.wrong.length,
        input: document.querySelector('#rIn').value
    })""") == before


@pytest.mark.parametrize("mode", ["dialog", "choice", "dictation", "diktat", "shadow", "repeat"])
def test_listening_stale_autoplay_after_reentry_does_not_speak(page, mode):
    page.evaluate("""mode => {
        window.__listeningSpoken = [];
        LD.Backend.tts = () => Promise.resolve(null);
        LD.SpeechUtil.say = text => { window.__listeningSpoken.push(text); };
        sessionStorage.removeItem('lingguang.taskRun.v1');
        sessionStorage.setItem('lingguang.taskContext', JSON.stringify({
            taskId: 'listening-stale-autoplay-' + mode, date: LD.Store.dayKey(), route: 'listening',
            text: mode + ' 2 题', min: 1, target: 2, spec: { mode }, returnTo: 'home'
        }));
        LD.router.go('listening');
        LD.router.go('home');
        LD.router.go('listening');
    }""", mode)
    page.wait_for_timeout(650)
    assert page.evaluate("() => window.__listeningSpoken.length") == 1

    page.evaluate("() => LD.router.go('home')")
    page.wait_for_timeout(500)
    assert page.evaluate("() => window.__listeningSpoken.length") == 1


@pytest.mark.parametrize("mode,input_selector,button_selector", [
    ("diktat", "#dFull", "#dOk"),
    ("shadow", "#rIn", "#rOk"),
    ("repeat", "#rIn", "#rOk"),
])
def test_listening_repeated_grading_and_finish_record_once(page, mode, input_selector, button_selector):
    page.evaluate("""mode => {
        const s = LD.Store.s;
        s.log = []; s.wrong = []; s.sessions = [];
        LD.Store.save();
        sessionStorage.removeItem('lingguang.taskRun.v1');
        sessionStorage.setItem('lingguang.taskContext', JSON.stringify({
            taskId: 'listening-repeat-' + mode,
            date: LD.Store.dayKey(), route: 'listening',
            text: mode + ' 1 题', min: 1, target: 1,
            spec: { mode }, returnTo: 'home'
        }));
        LD.router.go('listening');
    }""", mode)
    page.wait_for_selector(button_selector)
    page.locator(input_selector).fill("falsch")
    page.locator(button_selector).evaluate("el => { el.click(); el.click(); }")

    assert page.evaluate("() => LD.Store.s.log.length") == 1
    assert page.evaluate("() => LD.Store.s.wrong.length") == 1
    if mode == "repeat":
        wrong = page.evaluate("() => LD.Store.s.wrong[0]")
        assert wrong["type"] == "复述"
        assert "复述评分" in wrong["why"]
    assert "1 / 1" in page.locator("#board").inner_text()
    assert page.evaluate("() => LD.Store.s.sessions.length") == 0

    page.locator("#next").evaluate("el => { el.click(); el.click(); }")
    page.wait_for_selector("h2:text('听力训练完成')")
    assert page.evaluate("() => LD.Store.s.log.length") == 1
    assert page.evaluate("() => LD.Store.s.wrong.length") == 1
    assert page.evaluate("() => LD.Store.s.sessions.length") == 1


# ---- 终审收口：路由离开清理 + 控件绑定 originating render ----

def test_listening_route_leave_invalidates_pending_tts(page):
    """离开听力后迟到的 TTS 合成不得发声，也不得改写新页面。"""
    page.evaluate("""() => {
        window.__spoken = [];
        window.__lateAudios = [];
        window.__ttsResolvers = [];
        window.Audio = class {
            constructor(url) { this.src = url; this.paused = false; window.__lateAudios.push(this); }
            play() { return new Promise((resolve, reject) => { this.reject = reject; }); }
            pause() { this.paused = true; }
            addEventListener() {}
        };
        LD.Backend.tts = () => new Promise(resolve => window.__ttsResolvers.push(resolve));
        LD.SpeechUtil.say = text => window.__spoken.push(text);
        sessionStorage.removeItem('lingguang.taskRun.v1');
        LD.router.go('listening');
    }""")
    page.wait_for_function("() => window.__ttsResolvers.length > 0", timeout=6000)
    page.evaluate("() => LD.router.go('home')")
    home_html = page.locator("#view").inner_html()
    page.evaluate("() => window.__ttsResolvers[0]('/late.mp3')")
    page.wait_for_timeout(120)
    # 迟到响应被 token 校验拦下，连 Audio 都不该创建，更不该发声。
    assert page.evaluate("() => window.__lateAudios.length") == 0
    assert page.evaluate("() => window.__spoken") == []
    assert page.evaluate("() => document.body.dataset.route") == "home"
    assert page.locator("#view").inner_html() == home_html

    # 另一路：Audio 在离开前已创建，离开时应被暂停，其失败兜底也不得发声。
    page.evaluate("() => LD.router.go('listening')")
    page.wait_for_function("() => window.__ttsResolvers.length > 1", timeout=6000)
    page.evaluate("() => window.__ttsResolvers[1]('/before-leave.mp3')")
    page.wait_for_function("() => window.__lateAudios.length === 1")
    page.evaluate("() => LD.router.go('home')")
    assert page.evaluate("() => window.__lateAudios[0].paused") is True
    page.evaluate("() => window.__lateAudios[0].reject(new Error('stale'))")
    page.wait_for_timeout(120)
    assert page.evaluate("() => window.__spoken") == []


def test_listening_route_leave_stops_active_recorder(page):
    """离开听力时必须释放正在工作的录音器，麦克风不能跨页继续。"""
    page.evaluate("""() => {
        window.__stopped = 0;
        LD.ASR.canRecord = () => true;
        LD.ASR.createRecorder = () => Promise.resolve({
            rec: { start() {}, stop() { window.__stopped++; } },
            stream: { getTracks() { return []; } }, chunks: [], mime: 'audio/webm'
        });
        sessionStorage.removeItem('lingguang.taskRun.v1');
        sessionStorage.setItem('lingguang.taskContext', JSON.stringify({
            taskId: 'route-leave-recorder', date: LD.Store.dayKey(), route: 'listening',
            text: 'repeat 2 题', min: 1, target: 2, spec: { mode: 'repeat' }, returnTo: 'home'
        }));
        LD.router.go('listening');
    }""")
    page.wait_for_selector("#rec")
    page.locator("#rec").click()
    page.wait_for_function("document.querySelector('#rec').classList.contains('recording')")
    assert page.evaluate("() => window.__stopped") == 0
    page.evaluate("() => LD.router.go('home')")
    assert page.evaluate("() => window.__stopped") >= 1


def test_listening_route_leave_transcription_cannot_grade(page):
    """离开听力后迟到的转写不得计分或写入错题。"""
    page.evaluate("""() => {
        const s = LD.Store.s; s.log = []; s.wrong = []; s.sessions = []; LD.Store.save();
        LD.ASR.canRecord = () => true;
        LD.ASR.createRecorder = () => Promise.resolve({
            rec: { start() {}, stop() {} }, stream: { getTracks() { return []; } },
            chunks: [], mime: 'audio/webm'
        });
        LD.ASR.stopAndTranscribe = () => new Promise(resolve => { window.__listeningTranscribe = resolve; });
        sessionStorage.removeItem('lingguang.taskRun.v1');
        sessionStorage.setItem('lingguang.taskContext', JSON.stringify({
            taskId: 'route-leave-transcription', date: LD.Store.dayKey(), route: 'listening',
            text: 'repeat 2 题', min: 1, target: 2, spec: { mode: 'repeat' }, returnTo: 'home'
        }));
        LD.router.go('listening');
    }""")
    page.wait_for_selector("#rec")
    page.locator("#rec").click()
    page.wait_for_function("document.querySelector('#rec').classList.contains('recording')")
    page.locator("#rec").click()
    page.wait_for_function("() => !!window.__listeningTranscribe")
    page.evaluate("() => LD.router.go('home')")
    page.evaluate("() => window.__listeningTranscribe({ text: 'alte Antwort' })")
    page.wait_for_timeout(120)
    assert page.evaluate("() => LD.Store.s.log.length") == 0
    assert page.evaluate("() => LD.Store.s.wrong.length") == 0


def test_interview_route_leave_invalidates_pending_evaluation(page):
    """面试评估进行中离开路由，评估报告落地后不得写进新页面。"""
    _defer_interview_evaluations(page)
    _finish_interview(page)
    page.wait_for_function("() => window.__ivEvaluations.length === 1")
    page.evaluate("() => LD.router.go('home')")
    page.wait_for_selector("#homeTitle")
    home_html = page.locator("#view").inner_html()
    page.evaluate("(report) => window.__ivEvaluations[0].resolve(report)", _interview_report(88))
    page.wait_for_timeout(150)
    assert page.evaluate("() => document.body.dataset.route") == "home"
    assert page.locator("#view").inner_html() == home_html
    assert page.evaluate("() => LD.Store.s.interviews.length") == 0
    assert page.evaluate("() => LD.Store.s.sessions.length") == 0


def test_listening_stale_mode_chip_cannot_rebind_current_render(page):
    page.evaluate("() => { sessionStorage.removeItem('lingguang.taskRun.v1'); LD.router.go('listening'); }")
    page.wait_for_selector('[data-m="choice"]')
    page.locator('[data-m="choice"]').click()
    page.wait_for_timeout(120)
    page.evaluate("""() => {
        window.__staleMode = document.querySelector('[data-m="diktat"]');
        LD.router.go('listening');
    }""")
    page.wait_for_timeout(120)
    assert "active" in (page.locator('[data-m="choice"]').get_attribute("class") or "")
    page.evaluate("() => window.__staleMode.click()")
    page.wait_for_timeout(120)
    assert "active" in (page.locator('[data-m="choice"]').get_attribute("class") or "")
    assert "active" not in (page.locator('[data-m="diktat"]').get_attribute("class") or "")


def test_listening_stale_shadow_rate_and_show_text_cannot_mutate(page):
    page.evaluate("() => LD.router.go('listening')")
    page.wait_for_selector('[data-m="shadow"]')
    page.locator('[data-m="shadow"]').click()
    page.wait_for_selector("#showText")
    page.evaluate("""() => {
        window.__staleSl = document.querySelector('[data-sl="lag"]');
        window.__staleShow = document.querySelector('#showText');
        window.__staleRate = document.querySelector('#rate');
        LD.router.go('listening');
    }""")
    page.wait_for_selector("#showText")
    assert "active" in (page.locator('[data-sl="pause"]').get_attribute("class") or "")
    rate_before = page.locator("#rateVal").inner_text()
    checked_before = page.locator("#showText").is_checked()
    page.evaluate("""() => {
        const s = window.__staleShow; s.checked = !s.checked; s.dispatchEvent(new Event('change', { bubbles: true }));
        const r = window.__staleRate; r.value = '125'; r.dispatchEvent(new Event('input', { bubbles: true }));
        window.__staleSl.click();
    }""")
    page.wait_for_timeout(120)
    assert "active" in (page.locator('[data-sl="pause"]').get_attribute("class") or "")
    assert "active" not in (page.locator('[data-sl="lag"]').get_attribute("class") or "")
    assert page.locator("#rateVal").inner_text() == rate_before
    page.evaluate("() => LD.router.go('listening')")
    page.wait_for_selector("#showText")
    assert page.locator("#showText").is_checked() == checked_before
    assert page.locator("#rateVal").inner_text() == rate_before


def test_reading_stale_filter_chip_cannot_repaint_newer_list(page):
    page.evaluate("() => LD.router.go('reading')")
    page.wait_for_selector('[data-lv="B1"]')
    page.evaluate("""() => {
        window.__staleLv = document.querySelector('[data-lv="B1"]');
        LD.router.go('reading');
        document.querySelector('[data-lv="B1"]').dataset.sentinel = 'fresh';
    }""")
    page.evaluate("() => window.__staleLv.click()")
    page.wait_for_timeout(120)
    assert page.evaluate("() => document.querySelector('[data-lv=\"B1\"]').dataset.sentinel") == 'fresh'
    assert "active" not in (page.locator('[data-lv="B1"]').get_attribute("class") or "")


def test_reading_stale_filter_chip_after_leave_cannot_replace_home(page):
    page.evaluate("""() => {
        LD.router.go('reading');
        window.__staleLv = document.querySelector('[data-lv="A2"]');
        LD.router.go('home');
    }""")
    page.wait_for_selector("#homeTitle")
    home_html = page.locator("#view").inner_html()
    page.evaluate("() => window.__staleLv.click()")
    page.wait_for_timeout(120)
    assert page.locator("#view").inner_html() == home_html


def test_writing_stale_clear_cannot_wipe_current_draft(page):
    page.evaluate("""() => {
        LD.router.go('writing');
        window.__staleClear = document.querySelector('#wClear');
        LD.router.go('writing');
        document.querySelector('#wOut').innerHTML = '<div id="sentinel">current</div>';
        document.querySelector('#wIn').value = 'Aktueller Text';
    }""")
    page.evaluate("() => window.__staleClear.click()")
    page.wait_for_timeout(120)
    assert page.evaluate("() => !!document.querySelector('#wOut #sentinel')")
    assert page.locator("#wIn").input_value() == "Aktueller Text"


def _interview_history_rec():
    return {
        "t": 1760000000000, "mode": "aps", "count": 1, "total": 72,
        "report": _interview_report(72),
        "items": [{"q": "Warum studieren Sie?", "a": "Weil ich Wirtschaft studieren möchte."}]
    }


def test_interview_stale_history_view_after_leave_cannot_open_report(page, errors):
    page.evaluate("""rec => {
        LD.Store.s.interviews = [rec]; LD.Store.save();
        LD.router.go('interview');
        window.__staleView = document.querySelector('[data-view]');
        LD.router.go('home');
    }""", _interview_history_rec())
    page.wait_for_selector("#homeTitle")
    home_html = page.locator("#view").inner_html()
    page.evaluate("() => window.__staleView.click()")
    page.wait_for_timeout(120)
    assert errors == []
    assert page.locator("#view").inner_html() == home_html


def test_interview_stale_history_view_after_rerender_cannot_open_report(page, errors):
    page.evaluate("""rec => {
        LD.Store.s.interviews = [rec]; LD.Store.save();
        LD.router.go('interview');
        window.__staleView = document.querySelector('[data-view]');
        LD.router.go('interview');
        document.querySelector('[data-view]').dataset.sentinel = 'fresh';
    }""", _interview_history_rec())
    page.evaluate("() => window.__staleView.click()")
    page.wait_for_timeout(120)
    assert errors == []
    assert page.evaluate("() => document.querySelector('[data-view]').dataset.sentinel") == 'fresh'
    assert "面试评估报告" not in page.locator("#stage").inner_text()


def _reach_mockexam_report(page):
    page.evaluate("() => LD.router.go('mockexam')")
    page.locator("#mxStart").click()
    for selector in ("#mxSkip", "#mxSubmitSec", "#mxSubmitSec", "#mxSubmitSec"):
        page.wait_for_selector(selector)
        page.locator(selector).click()
        page.wait_for_timeout(120)
    page.wait_for_selector("#mxAgain")


def test_mockexam_stale_again_after_leave_cannot_replace_home(page):
    _reach_mockexam_report(page)
    page.evaluate("""() => {
        window.__staleAgain = document.querySelector('#mxAgain');
        LD.router.go('home');
    }""")
    page.wait_for_selector("#homeTitle")
    home_html = page.locator("#view").inner_html()
    page.evaluate("() => window.__staleAgain.click()")
    page.wait_for_timeout(120)
    assert page.evaluate("() => document.body.dataset.route") == "home"
    assert page.locator("#view").inner_html() == home_html


def test_mockexam_stale_again_after_rerender_cannot_repaint_intro(page):
    _reach_mockexam_report(page)
    page.evaluate("""() => {
        window.__staleAgain = document.querySelector('#mxAgain');
        LD.router.go('mockexam');
        document.querySelector('#mxExamNote').dataset.sentinel = 'fresh';
    }""")
    page.evaluate("() => window.__staleAgain.click()")
    page.wait_for_timeout(120)
    assert page.evaluate("() => document.querySelector('#mxExamNote').dataset.sentinel") == 'fresh'
    assert page.locator("#mxStart").count() == 1


# ---- 收口：面试重绘也要释放正在工作的录音器 ----

def test_interview_rerender_stops_active_recorder_without_breaking_dictation(page):
    """留在面试路由重绘必须停止正在录的音；正常二次点击仍能完成转写。"""
    page.evaluate("""() => {
        window.__ivStops = 0;
        window.__ivTranscribed = 0;
        LD.ASR.canRecord = () => true;
        LD.ASR.createRecorder = () => Promise.resolve({
            rec: { start() {}, stop() { window.__ivStops++; } },
            stream: { getTracks() { return []; } }, chunks: [], mime: 'audio/webm'
        });
        LD.ASR.stopAndTranscribe = () => {
            window.__ivTranscribed++;
            return Promise.resolve({ text: 'Guten Tag' });
        };
        LD.router.go('interview');
    }""")
    page.locator("#startBtn").click()
    page.locator("#dictate").click()
    page.wait_for_function("() => document.querySelector('#dictate').textContent.includes('结束')")
    # 正常听写：再次点击结束并落盘转写文本，不能被清理逻辑破坏。
    page.locator("#dictate").click()
    page.wait_for_function("() => document.querySelector('#aIn').value === 'Guten Tag'")
    assert page.evaluate("() => window.__ivTranscribed") == 1

    # 重绘（路由未变，ROUTE 监听器不会触发 invalidateForRoute）：正在录的音必须停止。
    page.locator("#dictate").click()
    page.wait_for_function("() => document.querySelector('#dictate').textContent.includes('结束')")
    stops_before = page.evaluate("() => window.__ivStops")
    page.evaluate("() => LD.router.go('interview')")
    assert page.evaluate("() => window.__ivStops") > stops_before


def test_boundary_copy_is_actionable():
    """导入、云端恢复、真题正文的兜底文案必须存在源码中，且不得向用户暴露环境变量名。"""
    ui = _src_text("src/core/ui.js")
    exam = _src_text("src/core/examtext.js")
    assert IMPORT_FAILED_PREFIX in ui
    assert IMPORT_ACTION_HINT in ui
    assert SAFE_CHECKSUM_REASON in ui
    assert SAFE_LICENCE_REASON in ui
    assert "JSON 解析失败" not in ui
    assert CLOUD_RESTORE_FAILED in ui
    assert EXAM_TEXT_FAILED in exam
    assert "LINGUANG_EXAM_TEXT_DIR" not in exam


def _import_file(page, name, text):
    """通过隐藏的 file input 触发一次导入，返回出现的错误提示文本。"""
    page.evaluate("() => { document.getElementById('toastWrap').innerHTML = ''; }")
    page.locator("#importFile").set_input_files({
        "name": name,
        "mimeType": "application/json",
        "buffer": text.encode("utf-8"),
    })
    page.wait_for_function(
        "() => document.querySelectorAll('#toastWrap .toast.err').length > 0")
    return page.locator("#toastWrap .toast.err").first.inner_text()


def test_import_failure_preserves_safe_reason(page):
    """白名单内的校验和 / 授权原因必须随可执行提示一起展示。"""
    raw = page.evaluate("() => LD.Store.exportData()")
    data = json.loads(raw)
    data.setdefault("profile", {})["name"] = "被改动的姓名"
    checksum_msg = _import_file(page, "tampered.json", json.dumps(data, ensure_ascii=False))
    assert SAFE_CHECKSUM_REASON in checksum_msg
    assert IMPORT_FAILED_PREFIX in checksum_msg
    assert IMPORT_ACTION_HINT in checksum_msg

    licence_pack = {
        "pack": "audio", "license": "CC-BY-NC",
        "items": [{"id": "x1", "text": "Haus", "file": "x1.mp3"}],
    }
    licence_msg = _import_file(page, "licence-pack.json", json.dumps(licence_pack, ensure_ascii=False))
    assert SAFE_LICENCE_REASON in licence_msg
    assert IMPORT_FAILED_PREFIX in licence_msg
    assert IMPORT_ACTION_HINT in licence_msg


def test_import_failure_hides_raw_exception(page):
    """原生 JSON 解析异常文本不得回显，只给通用可执行提示。"""
    msg = _import_file(page, "broken.json", '{"_export":')
    assert msg == IMPORT_FAILED
    assert "JSON 解析失败" not in msg
    assert "Unexpected" not in msg
    assert "e.message" not in msg


def test_boundary_modules_do_not_render_raw_error_details():
    """语音、拍照批改、词条卡片的不可用态不得把底层错误对象文案直接渲染给用户。"""
    for rel in ("src/modules/speech.js", "src/modules/ocrgrade.js", "src/core/wordlink.js"):
        text = _src_text(rel)
        assert "e.message" not in text, rel
        assert "ev.error" not in text, rel
        assert "r.message" not in text, rel


# ---- 启动反馈与数据归属提示 ----

BOOT_STAGES = ["正在检查本机学习记录…", "恢复云端进度…", "加载离线词库与模块…"]


def test_settings_data_ownership_hint(page):
    """设置抽屉的数据管理区应说明数据归属，并列出可带走的导出格式。"""
    page.locator("#settingsBtn").click()
    page.wait_for_timeout(150)
    hint = page.locator("#dataFreedomHint")
    assert hint.count() == 1
    text = hint.inner_text()
    for token in ("数据属于你", "JSON", "Anki TSV"):
        assert token in text, token
    order = page.evaluate("""() => {
        const hint = document.getElementById('dataFreedomHint');
        const row = hint && hint.nextElementSibling;
        return {
            insideSettings: !!hint && !!hint.closest('#settingsDrawer'),
            rowIsBtnRow: !!row && row.classList.contains('btn-row'),
            hasExportBtn: !!document.getElementById('exportBtn'),
            hasTsvBtn: !!document.getElementById('exportTsvBtn')
        };
    }""")
    assert order == {
        "insideSettings": True,
        "rowIsBtnRow": True,
        "hasExportBtn": True,
        "hasTsvBtn": True,
    }


def test_boot_loader_removed_after_startup(page):
    """启动完成后加载态必须让位给真实首屏，且加载态标记本身符合无障碍要求。"""
    assert page.locator("#bootLoader").count() == 0
    assert page.evaluate("() => document.getElementById('view').innerText.trim().length") > 0

    html = _src_text("index.html")
    match = re.search(r'<div[^>]*\bid="bootLoader"[^>]*>', html)
    assert match, "index.html 应包含 #bootLoader"
    attrs = match.group(0)
    assert 'role="status"' in attrs
    assert 'aria-live="polite"' in attrs
    for cls in ("boot-mark", "boot-title", "boot-status"):
        assert cls in html, cls


def test_startup_stages_are_reported(browser, site_url):
    """加载态文案必须在真实启动阶段更新，而不是用假等待堆时长。"""
    from conftest import SEED

    ctx = browser.new_context()
    ctx.add_init_script(
        "localStorage.setItem('lingguang.v1', %s)" % json.dumps(json.dumps(SEED, ensure_ascii=False)))
    ctx.add_init_script("""(() => {
        window.__bootStages = [];
        const desc = Object.getOwnPropertyDescriptor(Node.prototype, 'textContent');
        Object.defineProperty(Node.prototype, 'textContent', {
            configurable: true,
            get() { return desc.get.call(this); },
            set(v) {
                if (this.id === 'bootStatus' && typeof v === 'string') {
                    window.__bootStages.push(v);
                }
                desc.set.call(this, v);
            }
        });
    })();""")
    pg = ctx.new_page()
    try:
        pg.goto(site_url + "/index.html")
        pg.wait_for_selector(".nav-item", timeout=20000)
        stages = pg.evaluate("() => window.__bootStages || []")
        assert stages == BOOT_STAGES, stages
        assert pg.locator("#bootLoader").count() == 0
    finally:
        ctx.close()


# ---- 依赖锁定：可复现安装（CI / Docker 必须走带哈希的锁文件） ----

def test_python_dependency_locks_are_hashed_and_referenced():
    dev_lock = _src_text("tests/requirements-dev.lock")
    deploy_lock = _src_text("deploy/requirements.lock")

    for name, text in (("tests/requirements-dev.lock", dev_lock),
                       ("deploy/requirements.lock", deploy_lock)):
        assert "--hash=sha256:" in text, name
        assert "--python-platform x86_64-manylinux_2_28" in text, name
        assert "pyyaml==6.0.4" in text, name
        assert "uvloop==" in text, name
        assert "colorama" not in text, name

    ci = _src_text(".github/workflows/ci.yml")
    assert "tests/requirements-dev.lock" in ci
    assert "--require-hashes" in ci

    dockerfile = _src_text("deploy/Dockerfile.backend")
    assert "COPY deploy/requirements.lock" in dockerfile
    assert "--require-hashes" in dockerfile


# ---- 3.35.0 发布事实与核心不变量（静态检查，不依赖浏览器） ----

RELEASE_VERSION = "3.35.0"
RELEASE_TEST_TOTAL = "595 passed"   # .venv/Scripts/python.exe -m pytest tests -q -o addopts=
RELEASE_DIST_BYTES = "3416590"      # dist/index.html 实测字节数

DESIGN_INTENT_MARKERS = [
    ("src/engine.js", "设计意图：队列预算"),
    ("src/store.js", "设计意图：保存失败不推进"),
    ("src/core/router.js", "设计意图：诊断未过拉回"),
    ("src/core/srs.js", "设计意图：Srs 是纯函数"),
    ("src/core/placement.js", "设计意图：词汇量是"),
    ("src/core/report.js", "设计意图：report-v1 口径"),
]

STALE_FACTS = [
    ("README.md", "344 项"),
    ("README.md", "344 passed"),
    ("README.md", "2.76MB"),
    ("README.md", "**第二十七轮（当前）**"),
    ("README.md", "22 个功能模块"),
    ("README.md", "14 个导航主入口"),
    ("README.md", "251 e2e"),
    ("README.md", "93 项 API/单元"),
    ("README.md", "7 个仅路由可达"),
    ("README.md", "其余 6 个模块保留路由可达"),
    ("index.html", "19 个自适应学习模块"),
    ("dist/landing.html", 'data-n="19">19<'),
    ("backend/app/main.py", 'version="3.18.9"'),
]


def test_release_version_is_current():
    """最近一次已发布版本与 backend/app/main.py 的 version 一致。

    允许最上面有一段「## [未发布]」记录分支上尚未发布的改动（2026-12-07 整改方案落地）；
    它不算发布，也不能改掉上一次发布的版本号。"""
    changelog = _src_text("CHANGELOG.md")
    entries = [line for line in changelog.splitlines() if line.startswith("## [")]
    assert entries, "CHANGELOG 缺少版本小节"
    while entries and entries[0].startswith("## [未发布]"):
        entries = entries[1:]
    assert entries[0] == "## [3.35.0] — 比赛升级收口", entries[0]
    assert 'version="%s"' % RELEASE_VERSION in _src_text("backend/app/main.py")


def test_release_changelog_entry_has_no_stale_counters():
    head = _src_text("CHANGELOG.md").split("## [", 2)[1]
    for stale in ("344", "2.76MB", "22 个", "14 个导航", "3.18.0", "19 个自适应"):
        assert stale not in head, stale


def test_release_counters_are_aligned():
    readme = _src_text("README.md")
    assert "21 个功能模块 = 9 个导航主入口 + 1 个一次性诊断 + 11 个仅路由可达" in readme
    assert RELEASE_TEST_TOTAL in readme
    assert RELEASE_DIST_BYTES in readme
    assert "x86_64-manylinux_2_28" in readme
    assert "uv pip compile" in readme
    assert "21 个自适应学习模块" in _src_text("index.html")
    assert 'data-n="21">21<' in _src_text("dist/landing.html")
    # 三份答辩材料与上述发布事实同源，纳入同一条静态检查（不新增计数字段）
    _assert_defense_materials_are_consistent()


@pytest.mark.parametrize("rel,marker", DESIGN_INTENT_MARKERS)
def test_design_intent_comment_present(rel, marker):
    assert marker in _src_text(rel), rel


@pytest.mark.parametrize("rel,stale", STALE_FACTS)
def test_stale_release_fact_removed(rel, stale):
    assert stale not in _src_text(rel), (rel, stale)


# ---- 答辩材料的静态守护：存在 / 无占位 / 计数口径一致 ----
# 由 test_release_counters_are_aligned 调用；保持已核实的 595 passed 基线不变。

DEFENSE_DOCS = (
    "docs/比赛升级-技术方案.md",
    "docs/比赛升级-演示脚本.md",
    "docs/比赛升级-答辩QA.md",
)

DEFENSE_VERIFIED_MARKERS = (
    RELEASE_VERSION,                       # 3.35.0
    "21 个功能模块",                        # 9 导航 + 1 诊断 + 11 仅路由
    "9 个导航主入口",
    "1 个一次性诊断",
    "11 个仅路由可达",
    RELEASE_TEST_TOTAL,                    # 595 passed
    "3,326,275",                           # 文档采用带千位分隔符写法，实测 3326275 字节
)

DEFENSE_STALE_MARKERS = (
    "3.29.3", "342", "59 个测试文件", "7 个功能模块", "19 个自适应",
)


def _assert_defense_materials_are_consistent():
    """静态断言：三份答辩材料存在、无占位符，且只引用已核实的发布事实。"""
    for rel in DEFENSE_DOCS:
        path = _ROOT / rel
        assert path.is_file(), rel
        assert path.stat().st_size > 0, rel
        text = path.read_text(encoding="utf-8")
        assert "【待填】" not in text, rel
        assert "TODO" not in text, rel
        for marker in DEFENSE_VERIFIED_MARKERS:
            assert marker in text, (rel, marker)
        for stale in DEFENSE_STALE_MARKERS:
            assert stale not in text, (rel, stale)
