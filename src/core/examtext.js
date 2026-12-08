/* Lingguang · 真题演练（2026-11-20；2026-11-22 并入全真模考）
 * 数据源：backend/data/exam-text（323 套官方公开样卷的文字提取，后端懒加载）
 * 本文件是 core 库（不是路由模块）：由全真模考以嵌入方式挂载，LD.ExamText.mount()。
 *
 * 两个页签：
 *   ① 题目练习 —— LD.ExamParse 启发式切题；能识别选项/空格的自动判分，其余标「开放题」自评
 *   ② 原文阅读 —— 原始 markdown 全文，任何切题结果都可回这里核对
 *
 * 诚实边界（页面必须写明）：
 *   原文来自 pdftotext -layout，双栏/表格会错位；切题是启发式，不保证完整。
 *   版权属各命题机构，仅供个人备考，不得转载或商用。
 */
(function () {
  const S = () => window.LD.Store.s;

  let cat = "", q = "", list = [], loading = false;
  let cur = null, tab = "quiz", questions = [], idx = 0, answers = {}, graded = {};
  let embedded = false;   /* 嵌入全真模考：不走路由，页内返回列表 */
  /* 只有本模块自己「点开一套题」时才进详情；从左侧导航/路由再进真题库一律回目录。
     否则打开过一套题后，cur 一直挂着，点导航也回不到搜索列表（只能找页内「返回目录」）。 */
  let holdDetail = false;

  /* 挂载入口：全真模考把真题演练嵌进自己的页面。
     opts.embedded=true 时不写路由、不显示大页头，返回按钮回到嵌入列表。 */
  function mount(host, ctx, opts) {
    if (!host) return;
    embedded = !!(opts && opts.embedded);
    if (cur) return renderDetail(host, ctx);   /* 模考页重绘时保留当前套题 */
    renderList(host, ctx);
  }

  function api(path) {
    const base = (window.LD.Backend && LD.Backend.base) ? String(LD.Backend.base()).replace(/\/+$/, "") : "";
    if (!/^https?:$/.test(location.protocol)) return Promise.reject(new Error("需 http(s) 环境"));
    if (base && !LD.Backend.ready()) return Promise.reject(new Error("后端未连接"));
    const t = (window.LD.Backend && LD.Backend.withTimeout) ? null : null;
    return fetch(base + path).then(r => (r && r.ok ? r.json() : Promise.reject(new Error("HTTP " + (r && r.status)))));
  }

  /* ---------------- 列表 ---------------- */

  function renderList(host, ctx) {
    const head = embedded
      ? `<div style="display:flex;align-items:center;gap:8px;margin-bottom:8px"><b style="font-size:14px">官方样卷真题</b><span class="hint" style="margin:0">按考试挑选，点开自动切题判分，也可只看原文</span></div>`
      : `<div class="page-head"><h1>真题库</h1>
        <p>323 套官方公开样卷的文字全文（Goethe / telc / TestDaF / ÖSD / DSH 等 15 类）。按考试挑选，点开可自动切题判分，也可只看原文。</p></div>`;
    host.innerHTML = `
      ${head}
      <div class="card card-pad" style="margin-bottom:14px;border-color:var(--accent)">
        <div class="hint" style="margin:0"><b>请先读这段</b>：文本由官方公开样卷 PDF 逐页提取，版权归各命题机构，仅供个人备考与教学研究，不得转载或商用。切题是启发式（识别题号/选项/空格），<b>双栏与表格题可能识别不全</b>，作答结果仅供参考，一切以原文为准。</div>
      </div>
      <div class="grid ex-grid">
        <div class="card card-pad" id="exList"></div>
        <div class="card card-pad" id="exFilter" style="align-self:flex-start">
          <h2 style="margin:0 0 8px;font-size:13.5px">按考试筛选</h2>
          <div id="exCats" class="er-chips"></div>
          <div class="divider"><span>搜索</span></div>
          <input type="search" id="exQ" aria-label="搜索考试、编号或机构" class="er-input" placeholder="考试 / 编号 / 机构…" style="width:100%" value="${esc(q)}">
          <div class="hint" style="margin-top:8px" id="exStat"></div>
        </div>
      </div>`;
    const catsEl = host.querySelector("#exCats");
    const listEl = host.querySelector("#exList");
    const statEl = host.querySelector("#exStat");
    const qEl = host.querySelector("#exQ");

    const paint = () => {
      const items = list.filter(it => {
        if (cat && it.cat !== cat) return false;
        if (!q) return true;
        return [it.id, it.exam, it.title, it.org, it.level, it.cat]
          .some(v => String(v || "").toLowerCase().indexOf(q.toLowerCase()) >= 0);
      });
      const gradable = items.filter(it => it.items).length;
      statEl.textContent = `共 ${list.length} 套 · 当前 ${items.length} 套 · 题量已知 ${gradable} 套`;
      if (!items.length) {
        listEl.innerHTML = `<div class="empty"><div class="big">⌕</div><strong>没有匹配的套题</strong><p>换个关键词或点「全部」。</p></div>`;
        return;
      }
      listEl.innerHTML = `<div class="er-scroll"><table class="tbl er-tbl">
        <thead><tr><th>编号</th><th>考试 / 级别</th><th>资料</th><th>题量</th><th>页数</th><th>机构</th><th></th></tr></thead>
        <tbody>${items.map(it => `<tr data-id="${esc(it.id)}" style="cursor:pointer">
          <td><span class="tag">${esc(it.id)}</span></td>
          <td><b>${esc(it.exam || "—")}</b><br><span class="er-dim">${esc(it.level || "")}</span></td>
          <td>${esc(it.title || "")}</td>
          <td>${it.items ? it.items + " 题" : "—"}</td>
          <td>${it.pages || "—"}</td>
          <td>${esc(it.org || "")}</td>
          <td><button type="button" class="btn btn-sm" data-open="${esc(it.id)}">打开</button></td>
        </tr>`).join("")}</tbody></table></div>`;
      listEl.querySelectorAll("[data-open]").forEach(b => {
        b.onclick = e => { e.stopPropagation(); open(b.dataset.open, host, ctx); };
      });
      listEl.querySelectorAll("tr[data-id]").forEach(tr => {
        tr.onclick = () => open(tr.dataset.id, host, ctx);
      });
    };

    catsEl.innerHTML = [`<button type="button" class="btn btn-sm er-chip ${cat ? "" : "on"}" data-c="">全部</button>`]
      .concat((list.length ? [] : []).map(() => ""))
      .concat((window.__exCats || []).map(c => `<button type="button" class="btn btn-sm er-chip ${cat === c ? "on" : ""}" data-c="${esc(c)}">${esc(c.replace(/^\d+_/, ""))}</button>`))
      .join("");
    catsEl.querySelectorAll("[data-c]").forEach(b => {
      b.onclick = () => {
        cat = b.dataset.c;
        catsEl.querySelectorAll("[data-c]").forEach(x => x.classList.toggle("on", x.dataset.c === cat));
        paint();
      };
    });
    let timer = null;
    qEl.oninput = () => { clearTimeout(timer); timer = setTimeout(() => { q = qEl.value.trim(); paint(); }, 150); };

    if (list.length) { paint(); return; }
    /* 后端未就绪就不发请求：离线/静态托管时给明确提示，也不在控制台留 404。
       就绪探测通过后自动重试一次（生产同源部署首屏可能还没探完）。 */
    const B = window.LD.Backend;
    if (!B || !B.ready || !B.ready()) {
      statEl.textContent = "未连接后端，无法读取题目库";
      listEl.innerHTML = `<div class="empty"><div class="big">⚠</div><strong>读不到题目库</strong><p>当前没有可用的后端通道。请在设置里配置后端地址，或用 Same-Origin 反代部署；配置后本页会自动重试。</p></div>`;
      if (B && B.probeHealth) B.probeHealth(1500).then(ok => { if (ok) renderList(host, ctx); }).catch(() => {});
      return;
    }
    statEl.textContent = "正在读取目录…";
    api("/api/exam-text").then(j => {
      list = (j && j.items) || [];
      window.__exCats = (j && j.cats) || [];
      catsEl.innerHTML = [`<button type="button" class="btn btn-sm er-chip ${cat ? "" : "on"}" data-c="">全部</button>`]
        .concat(window.__exCats.map(c => `<button type="button" class="btn btn-sm er-chip ${cat === c ? "on" : ""}" data-c="${esc(c)}">${esc(c.replace(/^\d+_/, ""))}</button>`))
        .join("");
      catsEl.querySelectorAll("[data-c]").forEach(b => {
        b.onclick = () => {
          cat = b.dataset.c;
          catsEl.querySelectorAll("[data-c]").forEach(x => x.classList.toggle("on", x.dataset.c === cat));
          paint();
        };
      });
      paint();
    }).catch(() => {
      statEl.textContent = "读不到真题正文：请检查题目库目录";
      listEl.innerHTML = `<div class="empty"><div class="big">⚠</div><strong>题目库暂不可用</strong><p>读不到真题正文。请确认题目库已随部署安装，并联系管理员检查题目库目录；你仍可使用内置练习与模考。</p></div>`;
    });
  }

  /* ---------------- 详情 ---------------- */

  function open(id, host, ctx) {
    cur = { id };
    idx = 0; answers = {}; graded = {}; questions = [];
    tab = "quiz";
    if (embedded) return renderDetail(host, ctx);   /* 嵌入：原地进详情，不动路由 */
    holdDetail = true;   /* 让紧接着的 render 进详情，而不是回目录 */
    window.LD.router.go("examtext");
  }

  function pageHead(id) {
    return `<div class="page-head"><h1>真题演练 · ${esc(id)}</h1>
        <p><button type="button" class="inline-link" id="exBack">${embedded ? "← 返回真题列表" : "← 返回目录"}</button></p></div>`;
  }
  function bindBack(host, ctx) {
    const b = host.querySelector("#exBack");
    if (b) b.onclick = () => {
      cur = null; holdDetail = false;
      if (embedded) return renderList(host, ctx);
      window.LD.router.go("examtext");
    };
  }

  function renderDetail(host, ctx) {
    const id = cur.id;
    host.innerHTML = pageHead(id) + `<div class="card card-pad"><div class="hint">正在加载原文…</div></div>`;
    bindBack(host, ctx);
    /* 已加载过就不再请求：切页签/返回都走内存里的正文 */
    if (cur.text != null) return paintDetail(host, ctx, cur);
    api("/api/exam-text/" + encodeURIComponent(id)).then(j => {
      if (!cur || cur.id !== id) return;          /* 期间用户已经走掉 */
      j.text = cleanText(j.text || "");           /* 去控制符 / PUA / 替换符 */
      cur = Object.assign(cur, j);
      paintDetail(host, ctx, cur);
    }).catch(() => {
      if (!cur || cur.id !== id) return;
      host.innerHTML = pageHead(id)
        + `<div class="card card-pad" style="background:var(--danger-soft)">读不到真题正文。请确认题目库已随部署安装，并联系管理员检查题目库目录；你仍可使用内置练习与模考。</div>`;
      bindBack(host, ctx);
    });
  }

  /* 详情正文（含页头）。切页签只重 this 函数，不再回到骨架屏、不再重新请求。 */
  function paintDetail(host, ctx, j) {
    const parsed = window.LD.ExamParse ? LD.ExamParse.parse(j.text || "") : { questions: [], sections: [], meta: {} };
    questions = parsed.questions || [];
    host.innerHTML = detailHtml(j, parsed);      /* host 就是 #view，不要再往里找 #view */
    bindDetail(host, ctx, j);
  }

  /* 文本清洗（2026-11-22）：pdftotext 产物混有控制符 / 私有区图标 / 替换符，
     直接渲染会出现豆腐块或不可见字符。统一清洗后再切题与展示。 */
  function cleanText(s) {
    let out = "";
    for (const ch of String(s == null ? "" : s)) {
      const c = ch.codePointAt(0);
      if (c === 9 || c === 10) { out += ch; continue; }              /* 保留制表与换行 */
      if (c === 12) { out += "\n"; continue; }                     /* 分页符 → 换行 */
      if (c < 32 || (c >= 127 && c <= 159)) continue;                /* C0/C1 控制符 */
      if (c >= 0xE000 && c <= 0xF8FF) { out += "□"; continue; }      /* PUA 图标 → 方框 */
      if (c === 0xFFFD) { out += "□"; continue; }                    /* 替换符 → 方框 */
      out += ch;
    }
    return out;
  }

  /* PDF 文字层损坏检测：子集字体缺 ToUnicode 表时，pdftotext 输出整体错位的假文本
     （实测 DSH 部分文件是字符码位 +29 的位移：%HVFKUHLEHQ = Beschreiben）。
     判据：抽 300 个 token 做 +29 位移解码，命中德语词根的比例 > 2% 即判损坏。
     全库标定：损坏套 0.030~0.038，干净套全部 0.000，阈值 0.02 分离干净。 */
  const _DE_ROOTS = ["unterschied", "beschreib", "schreib", "studien", "prufung", "aufgab",
    "wissenschaft", "hochschul", "universit", "beispiel", "losung", "loesung",
    "verbesse", "arbeit", "student", "sprache", "deutsch"];
  function _shiftDecode(w) {
    return w.replace(/[A-Za-z0-9]/g, c => String.fromCharCode(c.charCodeAt(0) + 29)).toLowerCase();
  }
  function textBroken(text) {
    const tokens = (String(text || "").match(/[A-Za-z0-9]{4,}/g) || []);
    if (tokens.length < 30) return false;
    const sample = tokens.slice(0, 300);
    let hit = 0;
    for (const w of sample) {
      const d = _shiftDecode(w);
      if (_DE_ROOTS.some(t => d.indexOf(t) >= 0)) hit++;
    }
    return hit / sample.length > 0.02;
  }

  function detailHtml(j, parsed) {
    const meta = parsed.meta || {};
    /* 诚实口径：「可自动判分」只数有答案键的；有结构（选项/空格）但没答案键的是「自评」 */
    const keyed = questions.filter(q => q.gradable && q.answer).length;
    const struct = questions.filter(q => q.gradable && !q.answer).length;
    const open = questions.length - keyed - struct;
    const broken = textBroken(j.text || "");
    return pageHead(j.id) + `
      ${broken ? `<div class="card card-pad" style="margin-bottom:14px;border-color:var(--danger)">
        <div class="hint" style="margin:0"><b>这份文件的 PDF 文字层已损坏</b>（字体映射异常，提取出的是错位字符）。切题与判分不适用于它，请直接点上方「官方原卷 ↗」下载原卷使用。</div>
      </div>` : ""}
      <div class="card card-pad" style="margin-bottom:14px">
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px">
          <span class="tag tag-blue">${esc(j.exam || "")}</span>
          <span class="tag">${esc(j.level || "")}</span>
          ${j.items ? `<span class="tag">${esc(j.items)} 题（官方结构）</span>` : ""}
          ${j.pages ? `<span class="tag">${esc(j.pages)} 页</span>` : ""}
          <span class="tag" style="margin-left:auto">版权归原机构 · 仅备考自用</span>
        </div>
        <div class="hint" style="margin:0">${esc(j.title || "")}${j.org ? ` · ${esc(j.org)}` : ""}${j.url ? ` · <a href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener noreferrer">官方原卷 ↗</a>` : ""}</div>
        ${j.rights ? `<div class="hint" style="margin-top:6px">${esc(j.rights)}</div>` : ""}
      </div>

      <div class="card card-pad" style="margin-bottom:14px">
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <span style="font-size:13px;color:var(--text-3)">切题结果</span>
          <span class="tag">共识别 ${questions.length} 条</span>
          <span class="tag tag-ok">可自动判分 ${keyed}</span>
          ${struct ? `<span class="tag tag-warn">无答案键 ${struct}（结构题，自评）</span>` : ""}
          ${open ? `<span class="tag tag-warn">开放题 ${open}（对照答案自评）</span>` : ""}
        </div>
        <div class="hint" style="margin-top:8px">切题是启发式：原文来自 PDF 文字层，<b>双栏排版与表格题可能识别不全或错位</b>。「可自动判分」只数答案键匹配到的题；部分机构的答案在答题卡图形或独立 PDF 里，文字层没有，只能自评。需要准确内容请看「原文」页签。</div>
      </div>

      <div class="scenes" style="padding:0;margin-bottom:14px;border:none">
        <div class="scene-chip ${tab === "quiz" ? "active" : ""}" data-tab="quiz">题目练习</div>
        <div class="scene-chip ${tab === "raw" ? "active" : ""}" data-tab="raw">原文</div>
      </div>
      <div id="exBody"></div>`;
  }

  function bindDetail(host, ctx, j) {
    bindBack(host, ctx);
    host.querySelectorAll("[data-tab]").forEach(c => {
      c.onclick = () => {
        tab = c.dataset.tab;
        /* 正文已在内存：直接按页签重绘，避免再请求一遍原文 */
        paintDetail(host, ctx, cur || j);
      };
    });
    const body = host.querySelector("#exBody");
    if (tab === "raw") {
      body.innerHTML = `<div class="card card-pad"><div style="white-space:pre-wrap;font-size:13px;line-height:1.85;font-family:inherit">${esc(j.text || "")}</div></div>`;
      return;
    }
    if (!questions.length) {
      body.innerHTML = `<div class="card card-pad empty"><div class="big">⌕</div><strong>这套没有识别出题目</strong><p>多为双栏或表格排版。请切到「原文」页签阅读，或换一套试试。</p></div>`;
      return;
    }
    paintQuestion(host, ctx);
  }

  function paintQuestion(host, ctx) {
    const box = host.querySelector("#exBody");
    if (!box) return;
    if (idx >= questions.length) {
      const done = questions.filter(q => graded[q.n] != null);
      const ok = done.filter(q => graded[q.n] === true).length;
      box.innerHTML = `<div class="card card-pad" style="text-align:center;padding:26px 0">
        <div class="fin-ico">${window.LD.icon("check")}</div>
        <h2 style="margin:10px 0 4px">本组完成</h2>
        <div style="color:var(--text-3)">共 ${questions.length} 条 · 已判 ${done.length} 条 · 正确 ${ok} 条</div>
        <div class="hint" style="margin-top:6px">判分只覆盖「识别到选项或空格」的题；开放题请在原文中自评。</div>
        <div class="btn-row" style="justify-content:center;margin-top:14px">
          <button class="btn btn-primary" id="exAgain">重做本组</button>
          <button class="btn" id="exRaw">看原文</button>
        </div></div>`;
      box.querySelector("#exAgain").onclick = () => { idx = 0; answers = {}; graded = {}; paintQuestion(host, ctx); };
      box.querySelector("#exRaw").onclick = () => { tab = "raw"; renderDetail(host, ctx); };
      return;
    }
    const q = questions[idx];
    const opts = q.options || [];
    const isChoice = q.type === "mcq" && opts.length >= 2;
    const done = graded[q.n] != null;
    box.innerHTML = `
      <div class="card card-pad" style="margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;margin-bottom:10px">
          <span class="tag tag-blue">第 ${idx + 1} / ${questions.length}</span>
          <span class="tag">${q.type === "mcq" ? "选择题" : q.type === "gap" ? "填空题" : "开放题"}</span>
        </div>
        <div class="de" style="font-size:14px;line-height:1.9;white-space:pre-wrap">${esc(q.text)}</div>
        ${isChoice ? `<div id="exOpts" style="display:flex;flex-direction:column;gap:8px;margin-top:14px">
          ${opts.map((o, i) => `<button type="button" class="btn" data-i="${i}" style="justify-content:flex-start">${String.fromCharCode(65 + i)}. ${esc(o)}</button>`).join("")}
        </div>` : q.type === "gap"
          ? `<div style="display:flex;gap:8px;margin-top:14px">
               <input id="exGap" style="flex:1;padding:10px;border:1px solid var(--line);border-radius:8px;background:var(--panel)" placeholder="填入缺失部分">
               <button class="btn btn-primary" id="exGapBtn">检查</button>
             </div>`
          : `<div class="hint" style="margin-top:12px">开放题：没有可自动判定的标准答案，请对照下方答案自评。</div>`}
        <div id="exFb" style="margin-top:12px"></div>
      </div>`;

    const fb = box.querySelector("#exFb");
    const next = () => {
      fb.innerHTML = fb.innerHTML + `<div style="margin-top:10px;text-align:right"><button class="btn btn-primary" id="exNext">${idx + 1 >= questions.length ? "完成" : "下一题"}</button></div>`;
      box.querySelector("#exNext").onclick = () => { idx++; paintQuestion(host, ctx); };
    };
    const record = ok => {
      graded[q.n] = ok;
      window.LD.Store.logAnswer({ type: "examtext", ability: q.type === "mcq" ? "grammar" : "vocab", ok, ms: 3000, item: q.n, skill: "exam:" + (cur.id || "") });
      /* 错题闭环（2026-11-21）：有答案键的题答错才进错题本；开放题 / 无键题无从判定，不进 */
      if (!ok && q.answer) {
        const stem = String(q.text || "").replace(/\s+/g, " ").trim().slice(0, 80);
        const ansText = q.type === "mcq" && q.options && "abcde".indexOf(String(q.answer).charAt(0)) >= 0
          ? q.options["abcde".indexOf(String(q.answer).charAt(0))]
          : q.answer;
        window.LD.Store.addWrong({
          module: "真题库",
          type: "examtext",
          wrong: "第 " + q.n + " 题 · " + stem,
          right: "答案：" + ansText,
          why: "真题 " + (cur.exam || cur.id || "") + " · 启发式切题，复习时以原文页签为准",
          sourceExam: cur.id || ""
        });
      }
    };

    if (isChoice) {
      box.querySelectorAll("#exOpts [data-i]").forEach(b => {
        b.onclick = () => {
          if (done) return;
          const pickIdx = +b.dataset.i;
          const ans = String(q.answer || "").toLowerCase();
          const ansIdx = "abcde".indexOf(ans.charAt(0));
          const ok = ansIdx >= 0 ? pickIdx === ansIdx : fold(opts[pickIdx]) === fold(q.answer);
          box.querySelectorAll("#exOpts [data-i]").forEach(x => { x.disabled = true; });
          b.style.background = ok ? "var(--ok-soft)" : "var(--danger-soft)";
          if (ansIdx >= 0 && box.querySelector(`#exOpts [data-i="${ansIdx}"]`)) {
            box.querySelector(`#exOpts [data-i="${ansIdx}"]`).style.background = "var(--ok-soft)";
          }
          record(ok);
          fb.innerHTML = `<div class="corr-item" style="margin-top:12px"><div class="row">
            <span class="${ok ? "badge-v" : "badge-x"}">${ok ? "✓" : "✕"}</span>
            <div><div style="font-size:13.5px">${q.answer ? "答案：" + esc(q.answer) : "（这套没有匹配到答案键）"}</div>
            <div class="why">以原文为准；识别错位时请切「原文」页签核对。</div></div>
          </div></div>`;
          next();
        };
      });
    } else if (q.type === "gap") {
      const inp = box.querySelector("#exGap");
      const run = () => {
        if (done) return;
        const v = (inp.value || "").trim();
        if (!v) { toast("请先填写", "err"); return; }
        const ok = fold(v) === fold(q.answer) || fold(q.text).indexOf(fold(v)) >= 0;
        record(ok);
        fb.innerHTML = `<div class="corr-item"><div class="row">
          <span class="${ok ? "badge-v" : "badge-x"}">${ok ? "✓" : "✕"}</span>
          <div><div style="font-size:13.5px">你的答案：<b>${esc(v)}</b>${q.answer ? ` ｜ 答案：<b>${esc(q.answer)}</b>` : "（无答案键）"}</div>
          <div class="why">判分口径：忽略大小写与 ä/ae 写法，或答案出现在原文中即算对。</div></div>
        </div></div>`;
        next();
      };
      box.querySelector("#exGapBtn").onclick = run;
      inp.onkeydown = e => { if (e.key === "Enter") run(); };
    } else {
      fb.innerHTML = `<div class="hint">开放题不计入判分。答案：${q.answer ? esc(q.answer) : "（未匹配到）"}</div>`;
      next();
    }
  }

  function fold(s) {
    return String(s == null ? "" : s).toLowerCase()
      .replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss")
      .replace(/[.,;:!?"'()\[\]]/g, " ").replace(/\s+/g, " ").trim();
  }
  function safeUrl(u) { return (window.LD.UI && LD.UI.safeUrl) ? LD.UI.safeUrl(u) : "about:blank"; }
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  function toast(m, t) { window.LD.UI && LD.UI.toast(m, t); }

  window.LD.ExamText = { mount };
})();