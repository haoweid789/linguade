/* 模块 19 · 全真模考：按考试组卷的四节限时整卷 + 估分报告
   默认 TestDaF（四节 60'/40'/60'/30' + TDN 启发式估分）；另支持 GOETHE_B1/B2、TELC_B1、OSD，
   时长/题量来自 exam-plan.js，题库仍复用现有原创题（阅读 PASSAGES / 听力 DIALOG+DIALOGUES / 写作 TASKS / 口语 LINES）。
   页面明示「题型对标原创题，非官方真题/成绩」；官方真题只以资料库外链形式提供。
   TDN 换算（≥85%→TDN5，≥70%→TDN4，≥50%→TDN3）仅用于 TestDaF，非官方评分。 */
(function () {
  const S = () => window.LD.Store.s, E = () => window.LD.Engine;

  const SECTIONS = [
    { id: "lesen", nm: "阅读 Leseverstehen", minutes: 60, ability: "reading", ic: "▣" },
    { id: "hoeren", nm: "听力 Hörverstehen", minutes: 40, ability: "listening", ic: "headphones" },
    { id: "schreiben", nm: "写作 Schreiben", minutes: 60, ability: "writing", ic: "pen" },
    { id: "sprechen", nm: "口语 Sprechen", minutes: 30, ability: "speaking", ic: "◔" }
  ];

  /* 可按考试组卷的考试（与 docs/Spec/专项合并与进度回退-2026-11-18/SPEC.md G3 一致）。
     题目仍复用现有原创题库：只按 exam-plan 的时长/题量调节奏，不引入官方真题原文。 */
  const MOCK_EXAMS = ["TESTDAF", "GOETHE_B1", "GOETHE_B2", "TELC_B1", "OSD"];
  let examId = "TESTDAF";   // 默认 TestDaF，保持旧行为与 TDN 报告口径
  const examDef = id => {
    const p = window.LD_EXAM_PLAN;
    return p && Array.isArray(p.exams) ? p.exams.find(e => e.exam_id === id) : null;
  };
  function currentTasks() {
    const def = examDef(examId), plan = window.LD_EXAM_PLAN;
    if (def && Array.isArray(def.tasks)) return def.tasks;
    return plan && Array.isArray(plan.tasks) ? plan.tasks.filter(t => t.exam_id === examId) : [];
  }
  function currentPass() {
    const def = examDef(examId), plan = window.LD_EXAM_PLAN;
    if (def && typeof def.pass === "object") return def.pass;
    return plan && Array.isArray(plan.pass) ? plan.pass.find(p => p.exam_id === examId) || null : null;
  }
  /* 当前考试的四节：时长/题量来自 exam_tasks；无数据时回退到上面默认四节。 */
  function activeSections() {
    const tasks = currentTasks();
    const map = { Lesen: "lesen", Hören: "hoeren", Schreiben: "schreiben", Sprechen: "sprechen" };
    return SECTIONS.map(sec => {
      const t = tasks.find(x => map[x.module] === sec.id);
      return t ? Object.assign({}, sec, { minutes: t.minutes || sec.minutes, items: t.items || 0, part: t.part || "", taskType: t.task_type || "" }) : Object.assign({}, sec);
    });
  }
  /* 资料库类别与考试族的对应（无匹配时留空 = 全部） */
  const RES_CAT_OF = { TESTDAF: "TestDaF", GOETHE_B1: "歌德学院", GOETHE_B2: "歌德学院", TELC_B1: "telc", OSD: "ÖSD 奥地利" };

  /* TDN 换算（启发式，页面上明示非官方） */
  const tdnOf = pct => pct >= 85 ? 5 : pct >= 70 ? 4 : pct >= 50 ? 3 : 2;

  let stage = "intro", secIdx = 0;
  let qs = [], qi = 0, answers = [];            // lesen / hoeren 共用题流
  let writeText = "", writeTask = null;
  let speakDone = 0, speakIdx = 0, speakPhase = "prep";
  let timerHandle = null, timerTick = null, deadline = 0, timerHost = null;
  let result = null;
  let sectionFinishing = false, sectionToken = 0;
  // sectionToken 标识一整节；controlToken 标识每一次实际渲染，防止保留的旧控件操作新题。
  let controlToken = 0;

  /* ============ 草稿：离开不丢整卷 ============
     离开路由 / 关页时把当前节与剩余时间存到本机；再进模考页可续考。
     切走即暂停计时，回来按剩余时间继续。 */
  const DRAFT_KEY = "lingguang.mockexam.draft";
  const SECTION_STAGES = ["lesen", "hoeren", "schreiben", "sprechen"];
  const isSectionStage = () => SECTION_STAGES.indexOf(stage) >= 0;

  function readDraft() {
    try {
      const d = JSON.parse(localStorage.getItem(DRAFT_KEY) || "null");
      if (!d || d.v !== 1 || !d.examId || SECTION_STAGES.indexOf(d.stage) < 0) return null;
      if (!(d.remainMs > 0) || !(d.secIdx >= 0)) return null;
      if (d.stage === "lesen" || d.stage === "hoeren") {
        if (!Array.isArray(d.qs) || !d.qs.length || !(d.qi >= 0 && d.qi < d.qs.length)) return null;
      }
      return d;
    } catch (e) { return null; }
  }
  function clearDraft() {
    try { localStorage.removeItem(DRAFT_KEY); } catch (e) { /* 忽略 */ }
  }
  function persistDraft() {
    if (!isSectionStage()) return;
    const d = {
      v: 1, examId, secIdx, stage, qi, answers, writeText, speakDone,
      writeTaskId: writeTask && writeTask.id,
      remainMs: Math.max(0, deadline - Date.now()),
      pct: (result && result.pct) || {}, savedAt: Date.now()
    };
    if (stage === "lesen" || stage === "hoeren") d.qs = qs;
    try { localStorage.setItem(DRAFT_KEY, JSON.stringify(d)); } catch (e) { /* 配额满时放弃草稿 */ }
  }
  /* 切去其他路由：保存当前节（计时暂停），回来时在模考页继续 */
  window.addEventListener("ld:route", e => {
    const r = e && e.detail && e.detail.route;
    if (r && r !== "mockexam" && isSectionStage()) persistDraft();
  });
  window.addEventListener("beforeunload", () => { if (isSectionStage()) persistDraft(); });

  const Mod = {
    title: "TestDaF 全真模考",
    desc: "读听写说四节限时整卷 + TDN 估分报告",
    render(host, ctx) {
      if (isSectionStage()) persistDraft();   // 同路由重进时也先落草稿
      stopTimer();
      sectionToken++;
      stage = "intro"; secIdx = 0; result = null; sectionFinishing = false;
      paintIntro(host, ctx);
    }
  };

  /* 考试结构优先读库（/api/exam-plan，由 scripts/import_exam_plan.py 灌入）；
     后端不可达或库里没数据时保留内置 src/data/exam-plan.js 作为离线回退。

     接口返回后先标记 done，再重绘一次首页，使时长、题量和及格标准一起生效。
     done 状态保证 paintIntro() 不会再次发起请求，避免历史上的无限重绘。 */
  let planState = "idle";   /* idle | loading | done | failed */

  function loadExamPlan(host, ctx) {
    if (planState === "loading" || planState === "done") return;
    if (!window.LD.Backend || !LD.Backend.ready || !LD.Backend.ready()) return;
    planState = "loading";
    const renderToken = controlToken;
    const start = host.querySelector("#mxStart");
    const base = String(LD.Backend.base()).replace(/\/+$/, "");
    fetch(base + "/api/exam-plan")
      .then(r => (r && r.ok ? r.json() : null))
      .then(j => {
        if (!j || !j.ok || !Array.isArray(j.exams) || !j.exams.length) {
          planState = "failed";
          return;
        }
        if (!j.exams[0] || !Array.isArray(j.exams[0].tasks) || !j.exams[0].tasks.length) {
          planState = "failed";
          return;
        }
        window.LD_EXAM_PLAN = j;
        planState = "done";
        /* 数据可以缓存，但迟到响应不得重绘已离开或已重新渲染的首页。 */
        if (renderToken !== controlToken || !host || !host.isConnected || stage !== "intro" ||
            !start || !host.contains(start) || host.querySelector("#mxStart") !== start) return;
        paintIntro(host, ctx);
      })
      .catch(() => { planState = "failed"; /* 保留内置结构 */ });
  }

  /* ============ 首页 / 历史 ============ */
  function paintIntro(host, ctx) {
    const token = ++controlToken;
    const hist = (S().mockexams || []).slice(0, 6);
    const secs = activeSections();
    const def = examDef(examId);
    const draft = readDraft();
    let draftHtml = "";
    if (draft) {
      const dSec = secs[draft.secIdx] || {};
      const dExam = (examDef(draft.examId) || {}).name || draft.examId;
      const left = Math.max(0, Math.round(draft.remainMs / 1000));
      const saved = new Date(draft.savedAt || Date.now()).toLocaleString("zh-CN");
      draftHtml = `<div class="card card-pad" style="margin-bottom:14px;border-color:var(--accent)">
        <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;justify-content:space-between">
          <div>
            <b>上次模考未完成</b>
            <div class="hint" style="margin:4px 0 0">${esc(dExam)} · 第 ${draft.secIdx + 1}/4 节${dSec.nm ? " · " + esc(dSec.nm) : ""} · 剩余 ${Math.floor(left / 60)} 分 ${left % 60} 秒 · 保存于 ${esc(saved)}</div>
            <div class="hint" style="margin:2px 0 0">离开期间计时已暂停；继续后从剩余时间接着考。</div>
          </div>
          <div class="btn-row" style="margin:0">
            <button class="btn btn-primary" id="mxResume">继续上次</button>
            <button class="btn" id="mxDrop">放弃上次</button>
          </div>
        </div>
      </div>`;
    }
    host.innerHTML = `
      <div class="page-head"><h1>全真模考</h1>
        <p>四节限时整卷：阅读 → 听力 → 写作 → 口语。计时结束自动交卷，也可提前提交。</p></div>
      <div class="card card-pad" style="margin-bottom:14px">
        <div class="er-toolbar">
          <label for="mxExam" style="font-weight:600;font-size:13px">组卷考试</label>
          <select id="mxExam" class="er-select" aria-label="选择组卷考试">
            ${MOCK_EXAMS.map(id => {
              const e = examDef(id);
              return e ? `<option value="${id}" ${id === examId ? "selected" : ""}>${esc(e.name)}（${esc(e.level_code)}）</option>` : "";
            }).join("")}
          </select>
          <span class="hint" id="mxExamNote" style="margin:0">${examId === "TESTDAF" ? "默认口径：TDN 启发式估分，非官方成绩。" : "题型对标原创题；按百分制估分，非官方真题与成绩。"}</span>
        </div>
      </div>
      ${draftHtml}
      <div class="card mx-brief" style="margin-bottom:14px">
        <div class="mx-sections">
          ${secs.map(s => `<div class="mx-section"><span class="mx-ic" aria-hidden="true">${window.LD.icon(s.ic)}</span><b>${s.nm.split(" ")[0]}</b><span>${s.nm.split(" ").slice(1).join(" ")}</span><em>${s.minutes} 分钟</em></div>`).join("")}
        </div>
        <div class="mx-brief-body">
          <div class="mx-copy">
            <b>全程 ${(() => { const m = secs.reduce((a, s) => a + s.minutes, 0); return m % 60 === 0 ? (m / 60) + " 小时" : Math.floor(m / 60) + " 小时 " + (m % 60) + " 分"; })()} · 四节独立计时</b>
            <p>${def ? esc(def.name) : "本考试"} · 时长按官方考试结构（${secs.map(s => `${s.minutes}′`).join(" / ")}）设置。题目为题型对标的原创题，非官方真题；阅读听力客观判分，写作按要点覆盖估分，口语按任务完成度计。${examId === "TESTDAF" ? "交卷后输出四节 TDN 启发式估分（非官方）。" : "交卷后输出四节百分制参考分与官方及格口径（非官方评分）。"}</p>
          </div>
          <button class="btn btn-primary" id="mxStart">开始整卷模考</button>
        </div>
        <div class="hint">想快速体验流程（演示/测试）？每节都有「跳过本节」，可直接走到报告页。</div>
      </div>
      <div id="mxExamPlan">${examPlanHtml()}</div>
      <div class="card card-pad" style="margin-bottom:14px;border-color:var(--accent)" id="mxExamTextCard">
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px">
          <b style="font-size:14px">真题演练 · 官方样卷</b>
          <span class="hint" style="margin:0">Goethe / telc / TestDaF / ÖSD / DSH 等 323 套 · 自动切题判分，也可只看原文</span>
        </div>
        <div id="mxExamText"></div>
      </div>
      ${officialResourcesHtml()}
      ${hist.length ? `<div class="card card-pad">
        <h2 style="margin:0 0 10px;font-size:13.5px">历史模考（${hist.length}）</h2>
        <table class="tbl"><thead><tr><th>时间</th><th>考试</th><th>读</th><th>听</th><th>写</th><th>写作题目</th><th>说</th><th>综合</th></tr></thead><tbody>
        ${hist.map(h => `<tr><td>${new Date(h.t).toLocaleString("zh-CN")}</td>
          <td>${esc((examDef(h.examId) || {}).name || (h.examId || "TestDaF"))}</td>
          <td>${h.pct.lesen}%</td><td>${h.pct.hoeren}%</td><td>${h.pct.schreiben}%</td><td>${esc((window.LD_WRITING_BANK || []).find(x => x.id === h.writeTask)?.title || "—")}</td><td>${h.pct.sprechen}%</td>
          <td><b style="color:${h.overall >= 4 ? "var(--ok)" : h.overall >= 3 ? "var(--warn)" : "var(--danger)"}">${(h.examId || "TESTDAF") === "TESTDAF" ? "TDN " + h.overall : h.overall + "%"}</b></td></tr>`).join("")}
        </tbody></table></div>` : `<div class="card card-pad">
          <h2 style="margin:0 0 10px;font-size:13.5px">历史模考（0）</h2>
          <div class="empty"><div class="big">◷</div><strong>还没有模考记录</strong><p>完成一次整卷后，这里会保存四节正确率与 TDN 估分。</p></div>
        </div>`}`;
    const start = host.querySelector("#mxStart");
    start.onclick = () => {
      if (token !== controlToken || stage !== "intro" || !host.isConnected || !host.contains(start) || host.querySelector("#mxStart") !== start) return;
      if (readDraft() && !window.confirm("开始新模考会丢弃上次未完成的进度，确定吗？")) return;
      clearDraft();
      secIdx = 0;
      startSection(host, ctx);
    };
    const resumeBtn = host.querySelector("#mxResume");
    if (resumeBtn) resumeBtn.onclick = () => {
      if (token !== controlToken || stage !== "intro" || !host.isConnected || !host.contains(resumeBtn)) return;
      const d = readDraft();
      if (!d) { paintIntro(host, ctx); return; }
      resumeDraft(host, ctx, d);
    };
    const dropBtn = host.querySelector("#mxDrop");
    if (dropBtn) dropBtn.onclick = () => {
      if (token !== controlToken || stage !== "intro" || !host.isConnected || !host.contains(dropBtn)) return;
      clearDraft();
      paintIntro(host, ctx);
    };
    const examSel = host.querySelector("#mxExam");
    if (examSel) examSel.onchange = () => {
      if (token !== controlToken || stage !== "intro" || !host.isConnected || !host.contains(examSel) || host.querySelector("#mxExam") !== examSel) return;
      examId = examSel.value;
      // 切考试即重绘首页：时长、说明、历史筛选与资料库定位一起更新
      paintIntro(host, ctx);
    };
    bindExamPlan(host);
    bindOfficialResources(host);
    /* 真题演练：把原「真题库」嵌入模考页（2026-11-22 合并） */
    const etHost = host.querySelector("#mxExamText");
    if (etHost && window.LD.ExamText && LD.ExamText.mount) {
      LD.ExamText.mount(etHost, { go: ctx.go }, { embedded: true });
      if (ctx.payload && ctx.payload.tab === "examtext") {
        setTimeout(() => { const c = host.querySelector("#mxExamTextCard"); if (c) c.scrollIntoView({ block: "start" }); }, 120);
      }
    }
    loadExamPlan(host, ctx);
  }

  /* ============ 官方真题与练习资源（exam-resources.js，2026-11-18 核验） ============
     只汇总官方公开链接与说明，不托管试题文件；版权归原发布机构。 */
  const RES_Q = "mxResQ", RES_CAT = "mxResCat", RES_FMT = "mxResFmt";
  let resState = { q: "", cat: "", fmt: "" };

  function resFmtGroup(fmt) {
    const f = String(fmt || "");
    if (f.indexOf("ZIP") >= 0) return "ZIP";
    if (f.indexOf("PDF") >= 0) return "PDF";
    if (f.indexOf("MP3") >= 0) return "MP3";
    if (f.indexOf("MP4") >= 0 || f.indexOf("OGG") >= 0 || f.indexOf("M4A") >= 0) return "音频/视频";
    if (f.indexOf("在线") >= 0 || f.indexOf("网页") >= 0 || f.indexOf("App") >= 0) return "在线";
    return "其他";
  }
  function resFiltered() {
    const d = window.LD_EXAM_RESOURCES;
    if (!d || !Array.isArray(d.items)) return [];
    const q = resState.q.trim().toLowerCase();
    return d.items.filter(it => {
      if (resState.cat && it.cat !== resState.cat) return false;
      if (resState.fmt && resFmtGroup(it.fmt) !== resState.fmt) return false;
      if (!q) return true;
      return [it.exam, it.level, it.title, it.qtype, it.year, it.org, it.fmt, it.rights, it.note,
              it.cat, it.country, it.id]
        .some(v => String(v || "").toLowerCase().indexOf(q) >= 0);
    });
  }
  function officialResourcesHtml() {
    const d = window.LD_EXAM_RESOURCES;
    if (!d || !Array.isArray(d.items) || !d.items.length) return "";
    const cats = d.cats || [];
    const focus = RES_CAT_OF[examId];
    return `<details class="card card-pad" style="margin-bottom:14px" id="mxResDetails" ${focus ? "open" : ""}>
      <summary style="cursor:pointer;font-weight:600;font-size:13.5px">官方真题与练习资源库（${d.count} 条 · ${cats.length} 类 · 覆盖歌德 / TestDaF / telc / ÖSD / DSH / ECL 等）</summary>
      <div class="hint" style="margin-top:6px">${focus ? `当前组卷考试：<b>${esc((examDef(examId) || {}).name || examId)}</b>，已自动定位到「${esc(focus)}」类资料；点「全部」查看其他。　` : ""}每条都指向**原机构官方服务器**，点击「打开 / 下载」跳转后自行下载。<b>本站不托管任何试题文件</b>；${esc(d.rights || "版权归各命题机构，仅供个人备考与教学研究。")}核验日期：${esc(d.updated)}。</div>
      <div class="er-toolbar" style="margin-top:9px">
        <input type="search" id="${RES_Q}" class="er-input" placeholder="搜索考试、资料名、机构、类别、国家、编号…" aria-label="搜索官方真题资源">
        <select id="${RES_FMT}" class="er-select" aria-label="按格式筛选">
          <option value="">全部格式</option>
          ${["PDF", "ZIP", "MP3", "音频/视频", "在线", "其他"].map(f => `<option value="${f}">${f}</option>`).join("")}
        </select>
        <button type="button" class="btn btn-sm" id="mxResReset">重置</button>
      </div>
      <div class="er-chips" id="${RES_CAT}">
        <button type="button" class="btn btn-sm er-chip on" data-cat="">全部</button>
        ${cats.map(c => `<button type="button" class="btn btn-sm er-chip" data-cat="${esc(c)}">${esc(c)}</button>`).join("")}
      </div>
      <div class="hint" id="mxResStats" style="margin:8px 0"></div>
      <div id="mxResTable"></div>
    </details>`;
  }
  function bindOfficialResources(host) {
    const $table = host.querySelector("#mxResTable"), $stats = host.querySelector("#mxResStats");
    if (!$table || !$stats) return;
    // 随当前组卷考试定位资料类别；用户 subsequent 手动筛选仍可覆盖。
    // 搜索词与格式筛选**跨重绘保留**：重建输入框时回填状态，输入框里的字才不会被抹掉。
    resState.cat = RES_CAT_OF[examId] || "";
    const $q = host.querySelector("#" + RES_Q), $fmt = host.querySelector("#" + RES_FMT);
    host.querySelectorAll("#" + RES_CAT + " .er-chip").forEach(b => b.classList.toggle("on", b.dataset.cat === resState.cat));
    if ($q) $q.value = resState.q;
    if ($fmt) $fmt.value = resState.fmt;
    const paint = () => {
      const rows = resFiltered();
      const freeN = rows.filter(x => x.free === "是").length;
      const aN = rows.filter(x => x.reliability === "A").length;
      $stats.textContent = `当前显示 ${rows.length} 条`
        + (resState.q || resState.cat || resState.fmt ? "（已筛选）" : "")
        + ` · 免费 ${freeN} · 官方 A 级来源 ${aN}`;
      if (!rows.length) { $table.innerHTML = '<div class="empty"><div class="big">⌕</div><strong>没有匹配的资料</strong><p>换个关键词，或重置筛选试试。</p></div>'; return; }
      $table.innerHTML = `<div class="er-scroll"><table class="tbl er-tbl">
        <thead><tr><th>考试 / 等级</th><th>资料名称</th><th>题型</th><th>题量</th><th>格式</th><th>来源</th><th>可靠性</th><th>链接</th></tr></thead>
        <tbody>${rows.map(it => `<tr>
          <td><b>${esc(it.exam)}</b><br><span class="er-dim">${esc(it.level)}</span></td>
          <td>${esc(it.title)}${it.note ? `<br><span class="er-dim">${esc(it.note)}</span>` : ""}</td>
          <td>${esc(it.qtype)}</td>
          <td>${it.items ? esc(it.items) + " 题" : "—"}</td>
          <td><span class="er-fmt">${esc(resFmtGroup(it.fmt))}</span><br><span class="er-dim">${esc(it.fmt)}</span></td>
          <td>${esc(it.org)}${it.country ? `<br><span class="er-dim">${esc(it.country)}</span>` : ""}</td>
          <td><span class="tag ${it.reliability === "A" ? "tag-ok" : it.reliability === "B" ? "" : "tag-warn"}">${esc(it.reliability || "—")}</span></td>
          <td><a href="${esc((window.LD.UI && LD.UI.safeUrl ? LD.UI.safeUrl(it.url) : "about:blank"))}" target="_blank" rel="noopener noreferrer">打开 / 下载 ↗</a></td>
        </tr>`).join("")}</tbody></table></div>`;
    };
    let timer = null;
    $q.oninput = () => { clearTimeout(timer); timer = setTimeout(() => { resState.q = $q.value; paint(); }, 120); };
    $fmt.onchange = () => { resState.fmt = $fmt.value; paint(); };
    host.querySelector("#mxResReset").onclick = () => {
      resState = { q: "", cat: "", fmt: "" };
      $q.value = ""; $fmt.value = "";
      host.querySelectorAll("#" + RES_CAT + " .er-chip").forEach(b => b.classList.toggle("on", b.dataset.cat === ""));
      paint();
    };
    host.querySelectorAll("#" + RES_CAT + " .er-chip").forEach(btn => {
      btn.onclick = () => {
        resState.cat = btn.dataset.cat;
        host.querySelectorAll("#" + RES_CAT + " .er-chip").forEach(b => b.classList.toggle("on", b === btn));
        paint();
      };
    });
    paint();
  }

  /* ============ 考试结构速查（german_exam.db exams / exam_tasks） ============ */
  function examPlanHtml() {
    const plan = window.LD_EXAM_PLAN;
    if (!plan || !Array.isArray(plan.exams) || !plan.exams.length) return "";
    const def = plan.exams.some(e => e.exam_id === "TESTDAF") ? "TESTDAF" : plan.exams[0].exam_id;
    return `<details class="card card-pad" style="margin-bottom:14px">
      <summary style="cursor:pointer;font-weight:600;font-size:13.5px">考试结构速查（Goethe / telc / TestDaF）</summary>
      <div class="hint" style="margin-top:6px">选一个考试查看模块、时长与题量。数据来自公开考试说明，非官方评分细则。</div>
      <select id="mxPlanExam" aria-label="选择要查看的考试结构" style="width:100%;margin:8px 0">
        ${plan.exams.map(e => `<option value="${esc(e.exam_id)}" ${e.exam_id === def ? "selected" : ""}>${esc(e.name)}（${esc(e.level_code)}）</option>`).join("")}
      </select>
      <div id="mxPlanBody" style="overflow:auto"></div>
    </details>`;
  }

  function bindExamPlan(host) {
    const plan = window.LD_EXAM_PLAN;
    const sel = host.querySelector("#mxPlanExam");
    const body = host.querySelector("#mxPlanBody");
    if (!plan || !sel || !body) return;
    const paint = () => {
      const exam = plan.exams.find(e => e.exam_id === sel.value);
      const tasks = Array.isArray(exam.tasks) ? exam.tasks
        : (Array.isArray(plan.tasks) ? plan.tasks.filter(t => t.exam_id === sel.value) : []);
      const pass = exam.pass && typeof exam.pass === "object" ? exam.pass
        : (Array.isArray(plan.pass) ? plan.pass.find(p => p.exam_id === sel.value) || null : null);
      if (!exam) { body.innerHTML = ""; return; }
      body.innerHTML = `
        <div style="font-size:12.5px;line-height:1.8;margin-bottom:8px">
          <b>${esc(exam.name)}</b><br><span class="hint">${esc(exam.provider || "")} · ${esc(exam.level_code)}${exam.official_wordlist ? " · 有官方词表" : " · 词表为词频派生/参考"}</span>
        </div>
        <table class="tbl"><thead><tr><th>模块</th><th>部分</th><th>时长</th><th>题量</th><th>题型 / 说明</th></tr></thead><tbody>
        ${tasks.map(t => `<tr>
          <td>${esc(t.module)}</td><td>${esc(t.part || "—")}</td>
          <td>${t.minutes ? t.minutes + "′" : "—"}</td><td>${t.items || "—"}</td>
          <td style="font-size:12px"><b>${esc(t.task_type || "")}</b>${t.description_zh ? `<div class="hint" style="margin-top:2px">${esc(t.description_zh)}</div>` : ""}</td>
        </tr>`).join("")}
        </tbody></table>
        ${pass && pass.criteria_zh ? `<div class="hint" style="margin-top:8px">及格标准：${esc(pass.criteria_zh)}</div>` : ""}`;
    };
    sel.onchange = paint;
    paint();
  }

  /* ============ 节奏控制 ============ */
  function startSection(host, ctx) {
    sectionToken++;
    sectionFinishing = false;
    const sec = activeSections()[secIdx];
    stage = sec.id;
    answers = []; qi = 0; writeText = ""; speakDone = 0; speakIdx = 0;
    if (sec.id === "lesen") qs = buildLesen();
    if (sec.id === "hoeren") qs = buildHoeren();
    if (sec.id === "schreiben") writeTask = pickWriteTask();
    deadline = Date.now() + sec.minutes * 60000;
    // 先渲染计时器节点，再启动首个 tick；否则首节会在 intro 上立即 stopTimer。
    paintSection(host, ctx);
    startTimer(host);
    persistDraft();
  }

  /* 从本机草稿恢复：题组/已答/写作正文/口语完成数原样带回，计时从剩余时间继续 */
  function resumeDraft(host, ctx, d) {
    examId = d.examId;
    secIdx = Math.max(0, Math.min(d.secIdx | 0, activeSections().length - 1));
    stage = d.stage;
    result = { pct: d.pct || {} };
    sectionToken++;
    sectionFinishing = false;
    answers = Array.isArray(d.answers) ? d.answers : [];
    qi = d.qi | 0;
    writeText = d.writeText || "";
    speakDone = d.speakDone | 0;
    speakIdx = 0;
    if (stage === "lesen" || stage === "hoeren") qs = d.qs || [];
    if (stage === "schreiben") {
      writeTask = (window.LD_WRITING_BANK || []).find(t => t.id === d.writeTaskId) || pickWriteTask();
      if (!writeTask) { clearDraft(); paintIntro(host, ctx); return; }
    }
    deadline = Date.now() + Math.max(1000, d.remainMs);
    paintSection(host, ctx);
    startTimer(host);
    persistDraft();
  }

  function startTimer(host) {
    stopTimer();
    const token = sectionToken;
    timerHost = host;    // 切到别页时收口，避免向任意路由交付答卷（deadline 自行交卷 bug）
    timerTick = () => {
      if (token !== sectionToken) return;
      const el = document.getElementById("mxTimer");
      const left = Math.max(0, deadline - Date.now());
      if (!el) { stopTimer(); return; }   // 人已不在模考页：先收口，不交付
      const m = Math.floor(left / 60000), s = Math.floor(left % 60000 / 1000);
      el.textContent = `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
      el.style.color = left < 5 * 60000 ? "var(--danger)" : "";
      if (left <= 0) {
        stopTimer();
        const host = (timerHost && document.contains(timerHost)) ? timerHost : null;
        if (host) finishSection(host, null, true, token, controlToken);
      }
    };
    timerTick();
    timerHandle = setInterval(timerTick, 1000);
  }
  function stopTimer() { if (timerHandle) { clearInterval(timerHandle); timerHandle = null; } timerTick = null; }
  

  function sectionShell(host, ctx, inner) {
    const sec = activeSections()[secIdx];
    const section = sectionToken;
    const token = ++controlToken;
    host.innerHTML = `
      <div class="page-head" style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap">
        <div><h1 style="font-size:19px">${window.LD.icon(sec.ic)} 第 ${secIdx + 1}/4 节 · ${sec.nm}</h1>
        <p style="margin:0">限时 ${sec.minutes} 分钟</p></div>
        <div style="display:flex;gap:8px;align-items:center">
          <span class="tag" style="font-size:15px;font-weight:700;font-family:monospace" id="mxTimer">--:--</span>
          <button class="btn" id="mxExit">保存并退出</button>
          <button class="btn" id="mxSkip">跳过本节</button>
        </div>
      </div>
      <div class="card card-pad">${inner}</div>`;
    const skip = host.querySelector("#mxSkip");
    skip.onclick = e => {
      if (skip.disabled || (e && e.detail > 1)) return;
      if (token !== controlToken || section !== sectionToken || !host.isConnected || !host.contains(skip) || host.querySelector("#mxSkip") !== skip) return;
      skip.disabled = true;
      finishSection(host, ctx, false, section, token);
    };
    const exit = host.querySelector("#mxExit");
    if (exit) exit.onclick = e => {
      if (exit.disabled || (e && e.detail > 1)) return;
      if (token !== controlToken || section !== sectionToken || !host.isConnected || !host.contains(exit) || host.querySelector("#mxExit") !== exit) return;
      persistDraft();
      exit.disabled = true;
      const go = ctx && ctx.go ? ctx.go : window.LD.router.go;
      go("home");
    };
    return token;
  }

  function bindSectionSubmit(host, ctx, token) {
    const section = sectionToken;
    const submit = host.querySelector("#mxSubmitSec");
    if (submit) submit.onclick = e => {
      if (e && e.detail > 1) return;
      if (token !== controlToken || section !== sectionToken || !host.isConnected || !host.contains(submit) || host.querySelector("#mxSubmitSec") !== submit) return;
      finishSection(host, ctx, false, section, token);
    };
  }

  function finishSection(host, ctx, auto, token, control) {
    if (token !== sectionToken || sectionFinishing || (control != null && control !== controlToken)) return;
    sectionFinishing = true;
    stopTimer();
    const sec = activeSections()[secIdx];
    const pct = gradeSection(sec.id);
    result = result || { pct: {} };
    result.pct[sec.id] = pct;
    window.LD.Store.logAnswer({
      type: "mockexam", ability: sec.ability, ok: pct >= 50, ms: sec.minutes * 60000,
      item: "TestDaF 模考·" + sec.nm, skill: "mx:" + sec.id
    });
    window.LD.Store.addSession({ module: "mockexam", ms: 60000, count: 1 });
    secIdx++;
    if (secIdx >= activeSections().length) return finishExam(host, ctx);
    startSection(host, ctx);
  }

  /* ============ 阅读：复用 PASSAGES 组题 ============ */
  function buildLesen() {
    const bank = window.LD.ReadingPool ? window.LD.ReadingPool() : (window.LD_READING_PASSAGES || []);
    const readDone = S().readingDone || {};
    const ps = bank.slice().sort((a, b) => ((readDone[a.id] && readDone[a.id].times) || 0) - ((readDone[b.id] && readDone[b.id].times) || 0)).slice(0, 2);
    const out = [];
    ps.forEach(p => {
      p.paras.forEach((para, i) => {
        out.push({
          kind: "heading", lv: p.lv,
          q: `第 ${i + 1} 段的小标题是？`,
          sub: para.de.length > 160 ? para.de.slice(0, 160) + "…" : para.de,
          opts: p.headings.map((h, k) => `${h}（${p.headingZh[k]}）`),
          a: p.headingAns[i], why: `正确标题：${p.headings[p.headingAns[i]]}`
        });
      });
      p.tfng.forEach(t => out.push({
        kind: "tfng", lv: p.lv, q: t.qzh, sub: t.q,
        opts: ["richtig（正确）", "falsch（错误）", "nicht im Text（原文未提及）"],
        a: ["richtig", "falsch", "nicht im Text"].indexOf(t.a), why: t.why
      }));
      p.mcq.forEach(m => out.push({
        kind: "mcq", lv: p.lv, q: m.qzh, sub: m.q,
        opts: m.opts, a: m.a, why: m.why
      }));
    });
    return out;
  }

  /* ============ 听力：4 句单句听选 + 2 段双人对话 ============ */
  function buildHoeren() {
    const singles = (window.LD_LISTEN_BANK || []).slice(0, 4);
    const others = (window.LD_LISTEN_BANK || []).slice(4, 8);
    const pack = (((window.LD.Store.s.contentPack || {}).speech) || [])
      .filter(x => x.de && x.hasAudio && x.audioLicense && !/NC/i.test(x.audioLicense));
    const variedPack = pack.slice().sort(() => Math.random() - 0.5);
    const realAudioQs = variedPack.slice(0, 2).map(x => {
      const distractors = [...pack.filter(y => y.id !== x.id).map(y => y.de), ...singles.map(y => y.de), ...others.map(y => y.de)]
        .filter((de, k, all) => de !== x.de && all.indexOf(de) === k).slice(0, 3);
      return {
        kind: "hear", q: "你听到的是哪一句德语？", sub: "开放许可真人录音 · 可重复播放",
        opts: [x.de].concat(distractors), a: 0, why: `原句：${x.de}`,
        audioUrl: x.audioUrl || `https://audio.tatoeba.org/sentences/deu/${encodeURIComponent(x.id)}.mp3`,
        audioBy: x.audioBy || "Tatoeba contributor", audioLicense: x.audioLicense, realAudio: true
      };
    });
    const out = singles.slice(0, Math.max(0, 4 - realAudioQs.length)).map(x => ({
      kind: "hear", q: "这句话说了什么？", sub: "点击播放，可重复听",
      opts: [x.zh].concat(others.slice(0, 3).map(o => o.zh)), a: 0,
      why: `原句：${x.de}`, audio: x.de
    }));
    out.push(...realAudioQs);
    (window.LD_LISTEN_DIALOGUES || []).slice(0, 2).forEach(d => {
      out.push({
        kind: "dlg", q: d.q, sub: `对话场景：${d.scene}`,
        opts: d.opts, a: d.a, why: d.why, dialogue: d
      });
    });
    return shuffleMix(out);
  }

  /* 单句正确项恒在 A 不好，做一次固定打乱并记录答案 */
  function shuffleMix(arr) {
    const out = arr.map(item => {
      const idx = item.opts.map((_, k) => k).sort(() => Math.random() - 0.5);
      return Object.assign({}, item, {
        opts: idx.map(k => item.opts[k]),
        a: idx.indexOf(item.a)
      });
    });
    return out;
  }

  function pickWriteTask() {
    const bank = window.LD_WRITING_BANK || [];
    if (!bank.length) return null;
    const used = S().mockexams || [];
    const counts = new Map(bank.map(t => [t.id, used.filter(x => x.writeTask === t.id).length]));
    const min = Math.min(...counts.values());
    const leastUsed = bank.filter(t => counts.get(t.id) === min);
    const last = used[0] && used[0].writeTask;
    const choices = leastUsed.length > 1 ? leastUsed.filter(t => t.id !== last) : leastUsed;
    return (choices.length ? choices : leastUsed)[Math.floor(Math.random() * (choices.length || leastUsed.length))];
  }

  /* ============ 各节渲染 ============ */
  function paintSection(host, ctx) {
    const sec = activeSections()[secIdx];
    if (sec.id === "lesen" || sec.id === "hoeren") return paintQuiz(host, ctx);
    if (sec.id === "schreiben") return paintWrite(host, ctx);
    return paintSpeak(host, ctx);
  }

  function paintQuiz(host, ctx) {
    const section = sectionToken;
    if (qi >= qs.length) return finishSection(host, ctx, false, section, controlToken);
    const questionIndex = qi;
    const q = qs[questionIndex];
    const inner = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
        <span class="tag tag-blue">第 ${qi + 1} / ${qs.length} 题</span>
        <span class="tag">${q.kind === "heading" ? "小标题匹配" : q.kind === "tfng" ? "判断正误" : q.kind === "mcq" ? "细节理解" : q.kind === "hear" ? "单句听力" : "对话听力"}</span>
      </div>
      ${q.audio || q.audioUrl ? `<div style="text-align:center;margin:14px 0">
        <button class="mic-btn" id="mxPlay" style="background:var(--grad)" aria-label="播放">${window.LD.icon("volume")}</button>
        ${q.realAudio ? `<div class="hint" style="margin-top:8px">真人录音 · ${esc(q.audioBy)} · ${esc(q.audioLicense)}</div>` : ""}
      </div>` : ""}
      ${q.dialogue ? `<div style="text-align:center;margin:14px 0">
        <button class="mic-btn" id="mxPlayDlg" style="background:var(--grad)" aria-label="播放对话">${window.LD.icon("play")}${window.LD.icon("people")}</button>
        <div class="hint" id="mxDlgHint" style="margin-top:8px">点击播放整段对话（可重复）</div>
      </div>` : ""}
      ${q.sub ? `<div style="font-size:13.5px;color:var(--text-2);line-height:1.8;margin-bottom:12px">${esc(q.sub)}</div>` : ""}
      <div style="font-size:15px;font-weight:600;margin-bottom:12px">${esc(q.q)}</div>
      <div id="mxOpts" style="display:flex;flex-direction:column;gap:8px"></div>
      <div style="margin-top:16px;display:flex;gap:8px">
        <button class="btn btn-primary" id="mxNext" disabled>下一题</button>
        <button class="btn" id="mxSubmitSec">提前交本节</button>
      </div>`;
    const token = sectionShell(host, ctx, inner);
    const play = host.querySelector("#mxPlay");
    if (play) play.onclick = () => {
      if (!q.audioUrl || !/^https?:$/.test(location.protocol)) return window.LD.SpeechUtil.say(q.audio || q.why.replace(/^原句：/, ""), 0.95);
      const audio = new Audio(q.audioUrl);
      if (window.LD.UI && window.LD.UI.registerAudio) window.LD.UI.registerAudio(audio);
      audio.playbackRate = 0.95;
      audio.onerror = () => window.LD.SpeechUtil.say(q.audio || q.why.replace(/^原句：/, ""), 0.95);
      audio.play().catch(() => window.LD.SpeechUtil.say(q.audio || q.why.replace(/^原句：/, ""), 0.95));
    };
    const playDlg = host.querySelector("#mxPlayDlg");
    if (playDlg) playDlg.onclick = () => {
      const st = { querySelector: () => null };  // 模考不显示逐句文稿（考试形态）
      window.LD.ListeningPlay ? window.LD.ListeningPlay(q.dialogue) : playDialogueLocal(q.dialogue);
    };
    let picked = -1;
    const oBox = host.querySelector("#mxOpts");
    q.opts.forEach((o, k) => {
      const b = document.createElement("div");
      b.className = "list-item"; b.style.cursor = "pointer";
      b.innerHTML = `<div class="main"><div class="t1">${String.fromCharCode(65 + k)}. ${esc(o)}</div></div>`;
      b.onclick = () => {
        if (token !== controlToken || section !== sectionToken || questionIndex !== qi || q !== qs[qi] || !host.isConnected || !host.contains(b)) return;
        picked = k;
        [...oBox.children].forEach((c, j) => c.style.background = j === k ? "var(--brand-soft)" : "");
        host.querySelector("#mxNext").disabled = false;
      };
      oBox.appendChild(b);
    });
    const next = host.querySelector("#mxNext");
    next.onclick = () => {
      if (next.disabled || token !== controlToken || section !== sectionToken || questionIndex !== qi || !host.isConnected || !host.contains(next) || host.querySelector("#mxNext") !== next) return;
      next.disabled = true;
      answers[questionIndex] = picked;
      qi++;
      persistDraft();
      paintQuiz(host, ctx);
    };
    bindSectionSubmit(host, ctx, token);
  }

  /* 对话播放（模考内不显示文稿的简化版：顺序朗读两个角色） */
  function playDialogueLocal(dlg) {
    const SU = window.LD.SpeechUtil;
    const vs = SU && SU.deVoices ? SU.deVoices() : [];
    let k = 0;
    const step = () => {
      if (k >= dlg.turns.length) return;
      const t = dlg.turns[k];
      SU.say(t.de, 0.95, {
        voice: vs.length >= 2 ? vs[t.s === "A" ? 0 : 1] : undefined,
        pitch: vs.length >= 2 ? 1 : (t.s === "A" ? 1.15 : 0.85),
        onend: () => { k++; setTimeout(step, 200); }
      });
    };
    step();
  }

  function paintWrite(host, ctx) {
    const t = writeTask;
    const inner = `
      <div style="display:flex;gap:8px;margin-bottom:10px;flex-wrap:wrap">
        <span class="tag tag-blue">${t.exam} · ${t.type}</span><span class="tag">建议 ${t.min} 词以上</span>
      </div>
      <div style="font-weight:600;font-size:15px;margin-bottom:6px">${esc(t.title)}</div>
      <div style="font-size:13.5px;color:var(--text-2);line-height:1.8;margin-bottom:8px">${esc(t.prompt)}</div>
      <div class="hint">评分要点：${t.points.join(" / ")}</div>
      <textarea id="mxWrite" rows="12" style="width:100%;margin-top:12px;padding:10px 12px;border:1px solid var(--line);border-radius:9px;background:var(--panel);color:var(--text);font-size:14.5px;line-height:1.8;resize:vertical" placeholder="用德语写作……（考试形态：不显示范文，交卷后可回写作模块查看）"></textarea>
      <div style="display:flex;justify-content:space-between;align-items:center;margin-top:10px">
        <span class="hint" id="mxWC" style="margin:0">0 词</span>
        <button class="btn btn-primary" id="mxSubmitSec">提交本节（写作）</button>
      </div>`;
    const section = sectionToken;
    const token = sectionShell(host, ctx, inner);
    const ta = host.querySelector("#mxWrite");
    let wTimer = null;
    ta.addEventListener("input", () => {
      if (token !== controlToken || section !== sectionToken || !host.isConnected || !host.contains(ta) || host.querySelector("#mxWrite") !== ta) return;
      writeText = ta.value;
      host.querySelector("#mxWC").textContent = (writeText.trim().match(/\S+/g) || []).length + " 词";
      clearTimeout(wTimer);
      wTimer = setTimeout(persistDraft, 400);
    });
    bindSectionSubmit(host, ctx, token);
  }

  function paintSpeak(host, ctx) {
    const lines = ((window.LD_SPEECH_BANK || []).slice(0, 3));
    const inner = `
      <div class="hint" style="margin-bottom:12px">口语节按「任务完成度」计分（模拟考试节奏：每题 30 秒准备 + 60 秒作答倒计时，完成后点「已完成」）。录音评分请到「口语测评」模块做精练。</div>
      ${lines.map((l, k) => `
        <div style="padding:10px 0;border-bottom:1px solid var(--line-soft)">
          <div style="display:flex;justify-content:space-between;gap:10px;align-items:center;flex-wrap:wrap">
            <div style="flex:1;min-width:220px">
              <div class="de" style="font-size:14px">${esc(l.de)}</div>
              <div style="font-size:12px;color:var(--text-3);margin-top:3px">${esc(l.zh)} · ${l.lv}</div>
            </div>
            <button class="btn ${speakDone > k ? "" : "btn-primary"}" data-mxdone="${k}">${speakDone > k ? "✓ 已完成" : "已完成"}</button>
          </div>
        </div>`).join("")}
      <div style="margin-top:16px;display:flex;gap:8px">
        <button class="btn btn-primary" id="mxSubmitSec">提交本节（口语）</button>
      </div>`;
    const section = sectionToken;
    const token = sectionShell(host, ctx, inner);
    host.querySelectorAll("[data-mxdone]").forEach(b => b.onclick = () => {
      if (token !== controlToken || section !== sectionToken || !host.isConnected || !host.contains(b)) return;
      const k = +b.dataset.mxdone;
      if (speakDone <= k) speakDone = k + 1;
      b.textContent = "✓ 已完成"; b.classList.remove("btn-primary");
      persistDraft();
    });
    bindSectionSubmit(host, ctx, token);
  }

  /* ============ 判分 ============ */
  /* 统一收口为 0–100 的有限数：写作本地评估在空文本/无题库时可能返回 null，
     旧 TDN 路径把它当 2 档掩盖了；百分制报告必须显式兜底，否则 overall 变 NaN。 */
  const pctOf = v => {
    const n = Number(v);
    return Number.isFinite(n) ? Math.max(0, Math.min(100, Math.round(n))) : 0;
  };
  function gradeSection(id) {
    if (id === "lesen" || id === "hoeren") {
      if (!qs.length) return 0;
      const okN = qs.reduce((a, q, k) => a + (answers[k] === q.a ? 1 : 0), 0);
      return pctOf(okN / qs.length * 100);
    }
    if (id === "schreiben") {
      if (!writeTask) return 0;
      return pctOf(window.LD.Writing && window.LD.Writing.evaluateLocal
        ? window.LD.Writing.evaluateLocal(writeText, writeTask).total
        : Math.min(100, Math.round((writeText.trim().match(/\S+/g) || []).length / writeTask.min * 100)));
    }
    if (id === "sprechen") return pctOf(speakDone / 3 * 100);
    return 0;
  }

  function finishExam(host, ctx) {
    stopTimer();
    sectionToken++;
    stage = "report";
    clearDraft();
    const token = controlToken;
    const secs = activeSections();
    const isTdn = examId === "TESTDAF";
    const tdn = {};
    secs.forEach(s => tdn[s.id] = isTdn ? tdnOf(result.pct[s.id]) : 0);
    const overall = isTdn
      ? Math.round(secs.reduce((a, s) => a + tdn[s.id], 0) / secs.length)
      : Math.round(secs.reduce((a, s) => a + result.pct[s.id], 0) / secs.length);
    const rec = { t: Date.now(), examId, pct: result.pct, tdn, overall, writeTask: writeTask && writeTask.id };
    S().mockexams = S().mockexams || [];
    S().mockexams.unshift(rec);
    if (S().mockexams.length > 30) S().mockexams = S().mockexams.slice(0, 30);
    S().ability.reading = Math.round((S().ability.reading * 3 + Math.min(95, result.pct.lesen)) / 4);
    S().ability.listening = Math.round((S().ability.listening * 3 + Math.min(95, result.pct.hoeren)) / 4);
    window.LD.Store.save();
    window.LD.Store.addXp(80);

    const nm = { lesen: "阅读", hoeren: "听力", schreiben: "写作", sprechen: "口语" };
    const weak = secs.slice().sort((a, b) => result.pct[a.id] - result.pct[b.id])[0];
    const weakModule = { lesen: "reading", hoeren: "listening", schreiben: "writing", sprechen: "speech" };
    const pass = currentPass();
    host.innerHTML = `
      <div class="page-head"><h1>模考报告 · ${isTdn ? "综合 TDN " + overall : "平均 " + overall + "%"}</h1>
        <p>${isTdn
          ? "TDN 3 为多数德国高校入学门槛，TDN 4 为优势线；本估分为启发式换算，非官方成绩。"
          : `题型对标 ${esc((examDef(examId) || {}).name || examId)} 的原创题，按百分制参考估分，非官方真题与成绩。${pass && pass.criteria_zh ? "官方及格口径：" + esc(pass.criteria_zh) : ""}`}</p></div>
      <div class="grid g4">
        ${secs.map(s => `<div class="card card-pad stat">
          <div class="k">${nm[s.id]}</div>
          <div class="v" style="color:${(isTdn ? tdn[s.id] >= 3 : result.pct[s.id] >= 60) ? "var(--ok)" : "var(--warn)"}">${isTdn ? "TDN " + tdn[s.id] : result.pct[s.id] + "%"}</div>
          <div class="s">${result.pct[s.id]}%</div></div>`).join("")}
      </div>
      <div class="card card-pad" style="margin-top:14px">
        <h2 style="margin:0 0 8px;font-size:14px">下一步建议</h2>
        <ul style="margin:0;padding-left:18px;font-size:13.5px;line-height:2;color:var(--text-2)">
          <li>最弱一节是 <b>${nm[weak.id]}</b>（${result.pct[weak.id]}%）—— 优先安排对应模块的专项训练；</li>
          <li>写作估分基于要点覆盖，请到「写作批改」模块用大模型做逐句精批；</li>
          <li>口语为完成度计分，发音与流利度请以「口语测评」的三维评分为准。</li>
        </ul>
        <div class="btn-row" style="margin-top:10px">
          <button class="btn btn-primary" id="mxWeakModule">去${nm[weak.id]}训练</button>
          <button class="btn" id="mxWeak">去弱点突破</button>
          <button class="btn" id="mxDrill">去专项训练</button>
        </div>
      </div>
      <div class="btn-row" style="margin-top:16px">
        <button class="btn btn-primary" id="mxAgain">再考一次</button>
        <button class="btn" id="mxHome">返回首页</button>
      </div>`;
    const go = ctx && ctx.go ? ctx.go : window.LD.router.go;
    /* 再考一次属于生成这份报告的那次 render；迟到点击不得重绘已离开或更新的页面。 */
    const again = host.querySelector("#mxAgain");
    if (again) again.onclick = () => {
      if (token !== controlToken || !again.isConnected || !host.isConnected ||
          !host.contains(again) || host.querySelector("#mxAgain") !== again) return;
      Mod.render(host, ctx || { go });
    };
    host.querySelector("#mxHome").onclick = () => go("home");
    host.querySelector("#mxWeakModule").onclick = () => go(weakModule[weak.id]);
    host.querySelector("#mxWeak").onclick = () => go("weak");
    host.querySelector("#mxDrill").onclick = () => go("special");
  }

  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  /* 模块元数据：分组 / 图标 / 名称 / 优先级 / 顺序 / 简介（导航与首页据此渲染） */
  Object.assign(Mod, { label: "全真模考", icon: "⏱", group: "场景实战", priority: "P0", order: 19, tags: ["考试"], ds: "TestDaF / 歌德 / telc / ÖSD 四节限时整卷 + 估分报告" });
  window.LD.define("mockexam", Mod);
})();
