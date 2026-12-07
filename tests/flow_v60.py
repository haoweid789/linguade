def test_imported_exam_text_is_not_executed(page):
    page.evaluate("""async () => {
        const data = JSON.parse(LD.Store.exportData());
        data.profile.exam = '<img src=x onerror="window.__auditXss=1">';
        const fnv = str => {
            let h = 0x811c9dc5;
            for (let i = 0; i < str.length; i++) {
                h ^= str.charCodeAt(i);
                h = Math.imul(h, 0x01000193);
            }
            return (h >>> 0).toString(16).padStart(8, '0');
        };
        delete data._export;
        data._export = {app:'Lingguang', version:4, exportedAt:Date.now(),
            checksum:'fnv1a:' + fnv(JSON.stringify(data))};
        window.__importResult = LD.Store.importData(JSON.stringify(data), 'json');
        LD.router.go('home');
        await new Promise(resolve => setTimeout(resolve, 100));
    }""")
    assert page.evaluate("window.__auditXss") is None
    assert page.locator('.home-kicker img[onerror]').count() == 0


def test_plain_json_without_checksum_is_rejected(page):
    result = page.evaluate("""() => LD.Store.importData(JSON.stringify({
        diagnosed:true, profile:{exam:'TestDaF'}, cards:{}, log:[]
    }), 'json')""")
    assert result["ok"] is False
    assert "校验和" in result["error"]


def test_export_omits_cloud_bucket_and_credentials(page):
    result = page.evaluate("""() => {
        LD.Store.s.open_id = 'ld-audit-secret';
        LD.Store.s.cfg.apiKey = 'secret-key';
        LD.Store.s.cfg.asrKey = 'secret-asr';
        const data = JSON.parse(LD.Store.exportData());
        return {openId:data.open_id, apiKey:(data.cfg || {}).apiKey,
                asrKey:(data.cfg || {}).asrKey};
    }""")
    assert result == {"openId": None, "apiKey": None, "asrKey": None}


def test_auto_sync_merges_remote_and_preserves_new_dirty_generation(page):
    result = page.evaluate("""async () => {
        const calls = [];
        let releaseFirst;
        LD.Backend.ready = () => true;
        LD.Backend.base = () => '';
        localStorage.setItem('lingguang.acct', 'audit');
        LD.Store.s.open_id = 'ld-sync-audit';
        LD.Store.s.log = [{t:1,type:'vocab',item:'LOCAL',ok:true}];
        let cloud = {diagnosed:true, log:[{t:2,type:'vocab',item:'REMOTE',ok:true}], _cloudRev:'rev-1'};
        window.fetch = async (url, opts={}) => {
            const method = opts.method || 'GET';
            calls.push(method);
            if (method === 'GET') return new Response(JSON.stringify({ok:true,snapshot:cloud,revision:cloud._cloudRev}), {status:200});
            if (method === 'POST') {
                if (calls.filter(x => x === 'POST').length === 1) {
                    await new Promise(resolve => { releaseFirst = resolve; });
                }
                const body = JSON.parse(opts.body);
                cloud = body.snapshot;
                cloud._cloudRev = 'rev-' + calls.filter(x => x === 'POST').length;
                return new Response(JSON.stringify({ok:true,revision:cloud._cloudRev}), {status:200});
            }
            return new Response('{}', {status:200});
        };
        LD.Store.autoPushSchedule();
        const first = LD.Store.autoPushFlush(false);
        while (!releaseFirst) await new Promise(resolve => setTimeout(resolve, 0));
        LD.Store.logAnswer({type:'vocab',item:'DURING',ok:true,t:3,noXP:true});
        releaseFirst();
        await first;
        const second = await LD.Store.autoPushFlush(false);
        return {second, items:cloud.log.map(x => x.item), posts:calls.filter(x => x === 'POST').length};
    }""")
    assert result["second"].get("skipped") is not True
    assert set(result["items"]) == {"LOCAL", "REMOTE", "DURING"}
    assert result["posts"] == 2


def test_round_clear_waits_for_inflight_post(page):
    result = page.evaluate("""async () => {
        const calls = [];
        let release;
        LD.Backend.ready = () => true;
        LD.Backend.base = () => '';
        window.fetch = (url, opts={}) => {
            const method = opts.method || 'GET';
            calls.push(method);
            if (method === 'POST') return new Promise(resolve => {
                release = () => resolve(new Response('{"ok":true}', {status:200}));
            });
            return Promise.resolve(new Response('{"ok":true}', {status:200}));
        };
        LD.Store.roundBegin('audit-round', 'vocab', {queue:['Haus']});
        LD.Store.roundSave({idx:1});
        await new Promise(resolve => setTimeout(resolve, 2700));
        const clearing = LD.Store.roundClear();
        await Promise.resolve();
        const beforeRelease = calls.slice();
        release();
        await clearing;
        return {beforeRelease, after:calls};
    }""")
    assert result["beforeRelease"] == ["POST"]
    assert result["after"] == ["POST", "DELETE"]


def test_bad_round_queue_does_not_finish_early(page):
    page.evaluate("""() => {
        LD.Store.s.vocabRound = {roundId:'bad-round',module:'vocab',at:1,idx:2,
            queue:['Haus',null,'Buch'],done:[],finished:false,snapshot:null};
        LD.router.go('vocab');
    }""")
    page.wait_for_timeout(200)
    assert "Buch" in page.locator(".vocab-word").first.inner_text()
    assert "已学 2 / 2" not in page.locator("#view").inner_text()


def test_gender_first_card_starts_round(page):
    page.evaluate("LD.router.go('vocab')")
    page.wait_for_timeout(150)
    page.locator("#genderMode").click()
    target = page.locator("[data-g]").first
    if target.count():
        target.click()
    else:
        page.locator("#gSkip").click()
    round_id = page.evaluate("() => LD.Store.s.vocabRound && LD.Store.s.vocabRound.roundId")
    assert round_id


def test_exam_prepend_keeps_resume_position(page):
    page.evaluate("""() => {
        LD.Store.s.profile.examDate = '2026-12-01';
        LD.Store.s.vocabRound = {roundId:'prepend-round',module:'vocab',at:1,idx:1,
            queue:['Haus','Buch'],done:[{de:'Haus',v:2,ms:1}],finished:false,snapshot:null};
        LD.Engine.examQueue = () => [{w:'Katze'}];
        LD.router.go('vocab');
    }""")
    page.wait_for_timeout(200)
    assert "Buch" in page.locator(".vocab-word").first.inner_text()
    assert "已做 2 张" in page.locator("#view").inner_text()


def test_exam_plan_uses_nested_contract(page):
    page.evaluate("""async () => {
        LD.Backend.ready = () => true;
        LD.Backend.base = () => '';
        window.fetch = async url => {
            if (String(url).includes('/api/exam-plan')) return new Response(JSON.stringify({ok:true,exams:[{
                exam_id:'TESTDAF',name:'数据库 TestDaF',provider:'test',level_code:'TDN5',
                pass:{criteria_zh:'数据库及格标准'},tasks:[{task_id:1,module:'Lesen',part:'LV',
                minutes:99,items:33,task_type:'数据库题型'}]
            }]}), {status:200,headers:{'content-type':'application/json'}});
            return new Response(JSON.stringify({ok:true,items:[]}), {status:200,headers:{'content-type':'application/json'}});
        };
        LD.router.go('mockexam');
    }""")
    page.wait_for_function("window.LD_EXAM_PLAN.exams[0].name === '数据库 TestDaF'")
    page.wait_for_timeout(200)
    text = page.locator("#view").inner_text()
    plan_text = page.locator("#mxPlanBody").text_content()
    assert "99 分钟" in text
    assert "99′" in plan_text
    assert "33" in plan_text
    assert "数据库及格标准" in plan_text


def test_text_only_llm_is_not_reported_as_vision_ready(page):
    state = page.evaluate("""async () => {
        LD.Store.s.cfg.backend = 'http://backend.test';
        LD.LLM.ready = () => false;
        window.fetch = async () => new Response(JSON.stringify({ok:true,llm:true,vision:false,
            ocr:true,ocr_huawei:false,ocr_fallback:true,asr:false,tts:{ready:false}}),
            {status:200,headers:{'content-type':'application/json'}});
        await LD.Backend.probeHealth();
        return LD.Backend.visionState();
    }""")
    assert state == "off"


def test_reset_failure_keeps_local_data(page):
    page.evaluate("""async () => {
        window.confirm = () => true;
        LD.Store.s.xp = 321;
        LD.Auth.resetDiagnosed = async () => { throw new Error('reset failed'); };
        document.getElementById('resetBtn').click();
        await new Promise(resolve => setTimeout(resolve, 50));
    }""")
    assert page.evaluate("LD.Store.s.xp") == 321


def test_mobile_escape_closes_sidebar(page):
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#menuBtn").click()
    assert page.locator("#sidebar").evaluate("el => el.classList.contains('open')")
    page.keyboard.press("Escape")
    assert not page.locator("#sidebar").evaluate("el => el.classList.contains('open')")
    assert page.locator("#menuBtn").get_attribute("aria-expanded") == "false"
    assert not page.locator("#navMask").evaluate("el => el.classList.contains('show')")


def test_default_controls_have_accessible_names(page):
    unnamed = page.evaluate("""async () => {
        const found = [];
        for (const route of ['grammar','chat','notebook','reading','speech','syntax','mockexam']) {
            LD.router.go(route);
            await new Promise(resolve => setTimeout(resolve, 100));
            document.querySelectorAll('#view button,#view select,#view input,#view textarea').forEach(el => {
                if (el.hidden || !el.getClientRects().length) return;
                const named = (el.getAttribute('aria-label') || '').trim()
                    || (el.labels && el.labels.length)
                    || (el.getAttribute('title') || '').trim()
                    || (el.tagName === 'BUTTON' && (el.innerText || '').trim());
                if (!named) found.push(route + ':' + el.id);
            });
        }
        return found;
    }""")
    assert not unnamed, "\n".join(unnamed)
