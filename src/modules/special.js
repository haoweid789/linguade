/* Lingguang · 专项训练（听力 / 口语 / 阅读 / 翻译）
 * 2026-11-18 合并：原「专项训练」（drill：冠词性别 / 动词变位 / 介词支配格）与
 * 「德语特色」（german：性别训练器 / 易混字符 / 阴阳中性速查）拆散并入本模块与各技能模块：
 *   - 听力训练 / 口语测评 / 阅读理解：直接嵌入对应模块的渲染器（不复制实现）
 *   - 翻译：德→中 / 中→德 两个新题型 + 「语法专项」区（原 drill 三块）
 *   - 性别训练器 → 单词练习；易混字符 → 发音专项；阴阳中性速查 → 句法纠错速查卡
 * 原 drill / german 路由保留为兼容入口（router.go 重定向），避免收藏与任务回执断链。
 */
(function () {
  const S = () => window.LD.Store.s, E = () => window.LD.Engine;

  /* 页签只用文字：v5 的 no-emoji 规则禁止按钮/标签里出现 emoji 字形，
     模块图标统一由 registry 的 icon 字段走 LD.icon() 渲染。 */
  const TABS = [
    { k: "listening", nm: "听力训练", ic: "listening" },
    { k: "speech", nm: "口语测评", ic: "speech" },
    { k: "reading", nm: "阅读理解", ic: "reading" },
    { k: "translate", nm: "翻译", ic: "translate" }
  ];
  const SUBS = [
    { k: "de_zh", nm: "德→中" },
    { k: "zh_de", nm: "中→德" },
    { k: "grammar", nm: "语法专项", note: "冠词 / 变位 / 介词" }
  ];

  let tab = "listening", sub = "de_zh", scope = "word";

  /* ================= 语法专项题库（原 drill.js 原样搬入） ================= */

  const VERBS = [
    { inf: "sein", zh: "是", pr: ["bin", "bist", "ist", "sind", "seid", "sind"], perf: "ist", part: "gewesen", aux: "sein" },
    { inf: "haben", zh: "有", pr: ["habe", "hast", "hat", "haben", "habt", "haben"], perf: "hat", part: "gehabt", aux: "haben" },
    { inf: "werden", zh: "变成", pr: ["werde", "wirst", "wird", "werden", "werdet", "werden"], perf: "ist", part: "geworden", aux: "sein" },
    { inf: "können", zh: "能够", pr: ["kann", "kannst", "kann", "können", "könnt", "können"], perf: "hat", part: "gekonnt", aux: "haben" },
    { inf: "müssen", zh: "必须", pr: ["muss", "musst", "muss", "müssen", "müsst", "müssen"], perf: "hat", part: "gemusst", aux: "haben" },
    { inf: "wollen", zh: "想要", pr: ["will", "willst", "will", "wollen", "wollt", "wollen"], perf: "hat", part: "gewollt", aux: "haben" },
    { inf: "fahren", zh: "乘车", pr: ["fahre", "fährst", "fährt", "fahren", "fahrt", "fahren"], perf: "ist", part: "gefahren", aux: "sein" },
    { inf: "essen", zh: "吃", pr: ["esse", "isst", "isst", "essen", "esst", "essen"], perf: "hat", part: "gegessen", aux: "haben" },
    { inf: "lesen", zh: "读", pr: ["lese", "liest", "liest", "lesen", "lest", "lesen"], perf: "hat", part: "gelesen", aux: "haben" },
    { inf: "geben", zh: "给", pr: ["gebe", "gibst", "gibt", "geben", "gebt", "geben"], perf: "hat", part: "gegeben", aux: "haben" },
    { inf: "nehmen", zh: "拿", pr: ["nehme", "nimmst", "nimmt", "nehmen", "nehmt", "nehmen"], perf: "hat", part: "genommen", aux: "haben" },
    { inf: "sehen", zh: "看", pr: ["sehe", "siehst", "sieht", "sehen", "seht", "sehen"], perf: "hat", part: "gesehen", aux: "haben" },
    { inf: "sprechen", zh: "说", pr: ["spreche", "sprichst", "spricht", "sprechen", "sprecht", "sprechen"], perf: "hat", part: "gesprochen", aux: "haben" },
    { inf: "schlafen", zh: "睡觉", pr: ["schlafe", "schläfst", "schläft", "schlafen", "schlaft", "schlafen"], perf: "hat", part: "geschlafen", aux: "haben" },
    { inf: "laufen", zh: "跑", pr: ["laufe", "läufst", "läuft", "laufen", "lauft", "laufen"], perf: "ist", part: "gelaufen", aux: "sein" },
    { inf: "kommen", zh: "来", pr: ["komme", "kommst", "kommt", "kommen", "kommt", "kommen"], perf: "ist", part: "gekommen", aux: "sein" },
    { inf: "gehen", zh: "走", pr: ["gehe", "gehst", "geht", "gehen", "geht", "gehen"], perf: "ist", part: "gegangen", aux: "sein" },
    { inf: "helfen", zh: "帮助", pr: ["helfe", "hilfst", "hilft", "helfen", "helft", "helfen"], perf: "hat", part: "geholfen", aux: "haben" },
    { inf: "treffen", zh: "遇见", pr: ["treffe", "triffst", "trifft", "treffen", "trefft", "treffen"], perf: "hat", part: "getroffen", aux: "haben" },
    { inf: "vergessen", zh: "忘记", pr: ["vergesse", "vergisst", "vergisst", "vergessen", "vergesst", "vergessen"], perf: "hat", part: "vergessen", aux: "haben" },
    { inf: "beginnen", zh: "开始", pr: ["beginne", "beginnst", "beginnt", "beginnen", "beginnt", "beginnen"], perf: "hat", part: "begonnen", aux: "haben" },
    { inf: "schreiben", zh: "写", pr: ["schreibe", "schreibst", "schreibt", "schreiben", "schreibt", "schreiben"], perf: "hat", part: "geschrieben", aux: "haben" },
    { inf: "studieren", zh: "攻读", pr: ["studiere", "studierst", "studiert", "studieren", "studiert", "studieren"], perf: "hat", part: "studiert", aux: "haben" }
  ];
  const PRON = ["ich", "du", "er/sie/es", "wir", "ihr", "sie/Sie"];

  const PREPS = [
    { p: "für", zh: "为了", k: "A", tip: "für 永远支配第四格" },
    { p: "mit", zh: "和…一起", k: "D", tip: "mit 永远支配第三格" },
    { p: "bei", zh: "在…那里", k: "D", tip: "bei 支配第三格" },
    { p: "von", zh: "从；…的", k: "D", tip: "von 支配第三格" },
    { p: "zu", zh: "去（某处）", k: "D", tip: "zu 支配第三格" },
    { p: "nach", zh: "去（城市/国家）；之后", k: "D", tip: "nach 支配第三格" },
    { p: "aus", zh: "从…出来；来自", k: "D", tip: "aus 支配第三格" },
    { p: "seit", zh: "自从", k: "D", tip: "seit 支配第三格" },
    { p: "ohne", zh: "没有", k: "A", tip: "ohne 支配第四格" },
    { p: "durch", zh: "穿过；通过", k: "A", tip: "durch 支配第四格" },
    { p: "um", zh: "围绕；在…点（时间）", k: "A", tip: "um 支配第四格" },
    { p: "gegen", zh: "反对；朝", k: "A", tip: "gegen 支配第四格" },
    { p: "in", zh: "在…里 / 进入", k: "A/D", tip: "双向介词：静态（wo?）第三格，方向（wohin?）第四格" },
    { p: "an", zh: "在…旁 / 到…旁", k: "A/D", tip: "双向介词：静三动四" },
    { p: "auf", zh: "在…上 / 到…上", k: "A/D", tip: "双向介词：静三动四" },
    { p: "unter", zh: "在…下 / 到…下", k: "A/D", tip: "双向介词：静三动四" },
    { p: "über", zh: "在…上方 / 越过", k: "A/D", tip: "双向介词：静三动四" },
    { p: "neben", zh: "在…旁边", k: "A/D", tip: "双向介词：静三动四" },
    { p: "wegen", zh: "由于", k: "G", tip: "书面语支配第二格" },
    { p: "trotz", zh: "尽管", k: "G", tip: "支配第二格" },
    { p: "während", zh: "在…期间", k: "G", tip: "支配第二格" }
  ];

  /* B3 题型注册表 id：select_genus（冠词性别）/ conjugate（动词变位）/ select_case（介词支配格） */
  const GTYPES = {
    art: { nm: "冠词性别", ic: "◉" },
    verb: { nm: "动词变位", ic: "⟲" },
    prep: { nm: "介词支配格", ic: "⊕" }
  };
  let gtype = "art", gstack = [], gi = 0, gt0 = 0, combo = 0, best = 0, right = 0, wrong = 0, msSum = 0, gfinished = false;

  const shuffle = a => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1));[a[i], a[j]] = [a[j], a[i]]; } return a; };

  function articlePool() {
    return (window.LD_LEX || []).filter(x => x[3] === "n" && x[1] !== "-")
      .map(n => ({ de: n[0], zh: n[2], a: n[1], ex: n[5] }));
  }

  function shuffleUnique(arr) {
    const keep = arr[0];
    const s = [...new Set(arr)];
    while (s.length < 4) s.push(["-er", "-e", "-t", "-st"][s.length % 4]);
    let out = shuffle(s).slice(0, 4);
    if (!out.includes(keep)) out[0] = keep;
    return shuffle(out);
  }

  function buildGrammar(t) {
    const out = [];
    if (t === "art") {
      articlePool().forEach(n => out.push({
        q: `${n.de}`, sub: n.zh, a: n.a, opts: ["der", "die", "das"], ex: n.ex,
        why: `「${n.de}」= ${n.a} ${n.de}（${n.zh}）`, skill: "art:" + n.de
      }));
    } else if (t === "verb") {
      VERBS.forEach(v => {
        const pi = Math.floor(Math.random() * 6);
        out.push({
          q: `${PRON[pi]}  ______   （原形 ${v.inf}）`, sub: `${v.zh} · 现在时变位`,
          a: v.pr[pi], opts: shuffleUnique([v.pr[pi], v.pr[(pi + 1) % 6], v.inf, v.part]),
          why: `${PRON[pi]} + ${v.inf} → ${v.pr[pi]}`, skill: "verb:" + v.inf
        });
        out.push({
          q: `完成时：er  ______  ${v.part}`, sub: `${v.zh} · 助动词选择`,
          a: v.perf, opts: ["hat", "ist"],
          why: `${v.inf} 完成时助动词为 ${v.aux}：er ${v.perf} ${v.part}`, skill: "aux:" + v.inf
        });
      });
    } else {
      PREPS.forEach(p => out.push({
        q: `${p.p}  ______   （${p.zh}）`, sub: "这个介词支配第几格？",
        a: p.k, opts: p.k === "A/D" ? ["A", "D", "A/D", "G"] : ["A", "D", "G"],
        why: p.tip, skill: "prep:" + p.p
      }));
    }
    return shuffle(out).slice(0, 40);
  }

  function grammarCheat(t) {
    if (t === "art") return `
      <div>· <b>-ung / -heit / -keit / -tion / -schaft</b> → die</div>
      <div>· <b>-chen / -lein / -ment / -um</b> → das</div>
      <div>· <b>-er / -ismus / -ling</b>（人或工具）→ der</div>
      <div>· 四季、月份、星期、方位 → der</div>
      <div class="hint">训练题由真实词库生成，共 ${articlePool().length} 个名词。</div>`;
    if (t === "verb") return `
      <div>· 强动词现在时第二/三人称单数常发生<b>元音变化</b>（e→i/ie，a→ä）</div>
      <div>· fahren → er <b>fährt</b>；essen → er <b>isst</b>；geben → er <b>gibt</b></div>
      <div>· 位移动词完成时用 <b>sein</b>，其余多用 haben</div>
      <div class="hint">共 ${VERBS.length} 个高频动词。</div>`;
    return `
      <div>· <b>静三动四</b>：in / an / auf / unter / über / neben / vor / hinter</div>
      <div>· <b>永远第三格</b>：mit / bei / von / zu / nach / aus / seit</div>
      <div>· <b>永远第四格</b>：für / ohne / durch / um / gegen / bis</div>
      <div>· <b>第二格</b>：wegen / trotz / während（书面语）</div>
      <div class="hint">共 ${PREPS.length} 个介词。</div>`;
  }

  /* ================= 渲染 ================= */

  const Mod = {
    title: "专项训练",
    desc: "听力 / 口语 / 阅读 / 翻译四项技能闭环；翻译页签内含冠词性别、动词变位、介词支配格",
    render(host, ctx) {
      const p = ctx && ctx.payload;
      if (p && TABS.some(t => t.k === p.tab)) tab = p.tab;
      if (p && p.sub) { tab = "translate"; sub = p.sub; }
      /* 直达链接（学情分析 → 专项训练 · 冠词性别）用 g 预选语法子块 */
      if (p && p.g && GTYPES[p.g]) { tab = "translate"; sub = "grammar"; gtype = p.g; }
      host.innerHTML = `
        <div class="page-head"><h1>专项训练</h1>
          <p>四项技能分开练：听力、口语、阅读、翻译。翻译支持单词与整句（德→中 / 中→德）；页签里还留着一组德语语法专项（冠词性别 / 动词变位 / 介词支配格），需要时可切过去。</p></div>
        <div class="scenes" style="padding:0;margin-bottom:14px;border:none">
          ${TABS.map(t => `<div class="scene-chip ${tab === t.k ? "active" : ""}" data-tab="${t.k}">${t.nm}</div>`).join("")}
        </div>
        <div id="spBody" class="special-embed"></div>`;
      [...host.querySelectorAll("[data-tab]")].forEach(c => {
        c.onclick = () => {
          if (tab === "listening" && c.dataset.tab !== "listening" &&
              window.LD.Modules.listening && window.LD.Modules.listening.leave) {
            window.LD.Modules.listening.leave();
          }
          tab = c.dataset.tab; ctx.go("special", { tab });
        };
      });
      const body = host.querySelector("#spBody");
      if (tab === "translate") return renderTranslate(body, ctx);
      /* 嵌入三个技能模块：不重写实现，只把内部路由折回本页签 */
      const inner = {
        payload: null,
        embedded: true,
        route: "special",
        go: (route, payload) => {
          if (TABS.some(t => t.k === route)) return ctx.go("special", Object.assign({ tab: route }, payload || {}));
          return ctx.go(route, payload);
        }
      };
      const target = window.LD.Modules[tab];
      if (target && typeof target.render === "function") target.render(body, inner);
      else body.innerHTML = `<div class="card card-pad empty"><div class="big">◍</div><div>该技能模块未加载</div></div>`;
    }
  };

  /* ---------- 翻译页签 ---------- */

  function lexPool() {
    return (window.LD_LEX || []).filter(x => x && x[0] && x[2] && x[1] !== "-");
  }

  /* 句子翻译语料：词库第 6/7 列的德/中例句（约 3300 对），只取 4–14 词的完整句。
     优先取学习者当前等级 +1 以内的句子；样本不足时回退全库。 */
  const LEVEL_ORDER = { A1: 1, A2: 2, B1: 3, B2: 4, C1: 5, C2: 6 };
  function sentencePool() {
    const all = (window.LD_LEX || []).filter(x => {
      if (!x || !x[5] || !x[6]) return false;
      const n = String(x[5]).split(/\s+/).filter(Boolean).length;
      return n >= 4 && n <= 14;
    }).map(x => ({ de: x[5], zh: x[6], lv: x[4] || "" }));
    const lv = (S().profile && S().profile.level) || "B1";
    const max = (LEVEL_ORDER[lv] || 3) + 1;
    const fit = all.filter(x => LEVEL_ORDER[x.lv] && LEVEL_ORDER[x.lv] <= max);
    return fit.length >= 20 ? fit : all;
  }

  function renderTranslate(host, ctx) {
    host.innerHTML = `
      <div class="scenes" style="padding:0;margin-bottom:10px;border:none">
        ${SUBS.map(s => `<div class="scene-chip ${sub === s.k ? "active" : ""}" data-sub="${s.k}">${s.nm}${s.note ? ` <small style="opacity:.7">${s.note}</small>` : ""}</div>`).join("")}
      </div>
      ${sub === "grammar" ? "" : `
      <div class="scenes" style="padding:0;margin-bottom:14px;border:none;align-items:center">
        <span style="font-size:12.5px;color:var(--text-3);margin-right:2px">范围</span>
        <div class="scene-chip ${scope === "word" ? "active" : ""}" data-scope="word">单词</div>
        <div class="scene-chip ${scope === "sentence" ? "active" : ""}" data-scope="sentence">句子</div>
        <span class="hint" style="margin:0 0 0 8px">${scope === "sentence"
          ? "整句翻译：本地只按字面比对，不是语义评分；意思正确但用词不同可自评改判。"
          : "词级翻译：键入译文，按词库释义比对（同一词多义项写一个即可）。"}</span>
      </div>`}
      <div id="subBody"></div>`;
    [...host.querySelectorAll("[data-sub]")].forEach(c => {
      c.onclick = () => { sub = c.dataset.sub; ctx.go("special", { tab: "translate", sub }); };
    });
    [...host.querySelectorAll("[data-scope]")].forEach(c => {
      c.onclick = () => { scope = c.dataset.scope; ctx.go("special", { tab: "translate", sub }); };
    });
    const body = host.querySelector("#subBody");
    if (sub === "grammar") renderGrammar(body, ctx);
    else renderTrans(body, ctx, sub);
  }

  /* 德→中 / 中→德：单词与句子两种范围，均为键入翻译 */
  function renderTrans(host, ctx, mode) {
    if (scope === "sentence") return renderSentenceTrans(host, ctx, mode);
    const pool = lexPool();
    if (!pool.length) {
      host.innerHTML = `<div class="card card-pad empty"><div class="big">⇄</div><div>词库为空，无法出题</div></div>`;
      return;
    }
    const pick = pool[Math.floor(Math.random() * pool.length)];
    const de = pick[0], zh = pick[2];
    host.innerHTML = `
      <div class="card card-pad" style="max-width:680px">
        <div style="display:flex;justify-content:space-between;margin-bottom:10px">
          <span class="tag tag-blue">${mode === "de_zh" ? "德 → 中" : "中 → 德"} · 单词</span>
          <span class="tag">${esc(pick[4] || "")}</span>
        </div>
        ${mode === "de_zh"
          ? `<div class="vocab-word" style="font-size:26px">${esc(de)}</div>
             <div style="margin-top:8px"><button class="btn btn-sm" id="saySrc">${window.LD.icon("volume")} 发音</button></div>
             <div class="hint" style="margin-top:8px">键入中文释义（多义项写一个即可）</div>`
          : `<div class="vocab-word" style="font-size:20px">${esc(zh)}</div>
             <div class="hint" style="margin-top:6px">写出对应的德语（变元音可写 ä 或 ae）</div>`}
        <div style="display:flex;gap:8px;margin-top:12px">
          <input id="typed" style="flex:1;padding:10px;border:1px solid var(--line);border-radius:8px;background:var(--panel)" placeholder="${mode === "de_zh" ? "中文答案" : "德语答案"}">
          <button class="btn btn-primary" id="checkTyped">检查</button>
        </div>
        <div id="fb" style="margin-top:12px"></div>
      </div>`;
    const fb = host.querySelector("#fb");
    const say = host.querySelector("#saySrc");
    if (say) say.onclick = () => { if (window.LD.SpeechUtil) window.LD.SpeechUtil.say(de); };
    const input = host.querySelector("#typed");
    const check = host.querySelector("#checkTyped");
    const run = () => {
      const val = (input.value || "").trim();
      if (!val) { toast("请先写出译文", "err"); return; }
      const ok = mode === "de_zh" ? zhSenseMatch(val, zh) : fold(val) === fold(de);
      const note = mode === "zh_de" && ok && val !== de ? `（你写的是 ${esc(val)}，标准形是 ${esc(de)}）` : "";
      record(ctx, mode === "de_zh" ? "translate_de_zh" : "translate_zh_de", de, zh, ok, 0);
      fb.innerHTML = `
        <div class="corr-item"><div class="row">
          <span class="${ok ? "badge-v" : "badge-x"}">${ok ? "✓" : "✕"}</span>
          <div><div style="font-size:13.5px">${esc(de)} — ${esc(zh)}${note}</div>
          <div class="why">判分口径：${mode === "de_zh"
            ? "按词库释义比对，同义表达可能判错；不是自由翻译评分。"
            : "与词库原形比对（忽略大小写与 ä/ae 写法），不是自由翻译评分。"}</div></div>
        </div></div>
        <div style="margin-top:10px;text-align:right"><button class="btn btn-primary" id="nextT">下一题</button></div>`;
      host.querySelector("#nextT").onclick = () => renderTrans(host, ctx, mode);
    };
    check.onclick = run;
    input.onkeydown = e => { if (e.key === "Enter") run(); };
    input.focus();
  }

  /* 句子翻译：出题 → 键入 → 显示参考译文与字面接近度 → 自评后记录并下一题 */
  function renderSentenceTrans(host, ctx, mode) {
    const pool = sentencePool();
    if (!pool.length) {
      host.innerHTML = `<div class="card card-pad empty"><div class="big">⇄</div><div>暂无可用例句，无法出题</div></div>`;
      return;
    }
    const pick = pool[Math.floor(Math.random() * pool.length)];
    const de = pick.de, zh = pick.zh;
    host.innerHTML = `
      <div class="card card-pad" style="max-width:760px">
        <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;margin-bottom:10px">
          <span class="tag tag-blue">${mode === "de_zh" ? "德 → 中" : "中 → 德"} · 句子</span>
          <span class="tag">${esc(pick.lv || "")}</span>
        </div>
        ${mode === "de_zh"
          ? `<div class="de" style="font-size:19px;line-height:1.7">${esc(de)}</div>
             <div style="margin-top:8px"><button class="btn btn-sm" id="saySrc">${window.LD.icon("volume")} 发音</button></div>
             <div class="hint" style="margin-top:10px">把整句译成中文</div>`
          : `<div style="font-size:17px;line-height:1.7">${esc(zh)}</div>
             <div class="hint" style="margin-top:10px">把整句译成德语（变元音可写 ä 或 ae）</div>`}
        <textarea id="tIn" rows="2" style="width:100%;margin-top:10px;padding:10px 12px;border:1px solid var(--line);border-radius:8px;background:var(--panel);color:var(--text);font-size:14.5px;line-height:1.7;resize:vertical" placeholder="${mode === "de_zh" ? "键入你的中文译文……" : "键入你的德语译文……"}"></textarea>
        <div style="display:flex;gap:8px;margin-top:10px">
          <button class="btn btn-primary" id="tCheck">提交对照</button>
          <button class="btn" id="tSkip">换一句</button>
        </div>
        <div id="fb" style="margin-top:12px"></div>
      </div>`;
    const fb = host.querySelector("#fb");
    const input = host.querySelector("#tIn");
    const say = host.querySelector("#saySrc");
    if (say) say.onclick = () => { if (window.LD.SpeechUtil) window.LD.SpeechUtil.say(de); };
    host.querySelector("#tSkip").onclick = () => renderSentenceTrans(host, ctx, mode);
    host.querySelector("#tCheck").onclick = () => {
      const val = (input.value || "").trim();
      if (!val) { toast("请先写出译文", "err"); return; }
      const metric = mode === "de_zh" ? zhDice(val, zh) : wordAccuracy(de, val);
      const ok = mode === "de_zh" ? metric >= 0.5 : metric.acc >= 0.7;
      const pct = Math.round((mode === "de_zh" ? metric : metric.acc) * 100);
      const refHtml = mode === "de_zh"
        ? `<div style="font-size:14px;line-height:1.8">${esc(zh)}</div>`
        : `<div class="de" style="font-size:14px;line-height:1.8">${esc(de)}</div>`;
      const diffHtml = mode === "zh_de"
        ? `<div style="margin-top:8px;padding:10px 12px;border-radius:9px;background:var(--panel-2);border:1px solid var(--line)">
             <div style="font-size:12px;color:var(--text-3);margin-bottom:4px">词面差异（<span style="color:var(--ok)">绿=命中</span> · <span style="color:var(--danger)">红=漏/错</span> · <span style="color:var(--text-3)">灰=多写</span>）</div>
             <div class="de" style="font-size:14px;line-height:2">${wordDiffHtml(de, val)}</div>
           </div>` : "";
      const note = mode === "de_zh"
        ? `字面接近度 ${pct}%（中文同义改写会降低这个数字，本地不是语义评分）`
        : `词面命中率 ${pct}%（${metric.hits}/${metric.total} 词；不同表达可能被判低，本地不是语义评分）`;
      const finish = (judged, why) => {
        recordSentence(ctx, mode, pick, val, judged, why);
        renderSentenceTrans(host, ctx, mode);
      };
      fb.innerHTML = `
        <div class="corr-item"><div class="row">
          <span class="${ok ? "badge-v" : "badge-x"}">${ok ? "✓" : "✕"}</span>
          <div style="flex:1">
            <div style="font-size:13.5px">${esc(note)}</div>
            <div class="why">参考译文：</div>
            ${refHtml}
          </div>
        </div></div>
        ${diffHtml}
        <div class="hint" style="margin-top:8px">对照参考译文自评：意思译到了就算对；本地只做字面比对。</div>
        <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap">
          <button class="btn btn-primary" id="tNextOk">${ok ? "下一题（记对）" : "下一题（记错）"}</button>
          ${ok ? "" : `<button class="btn" id="tNextOk2">意思译对了（记对）</button>`}
        </div>`;
      host.querySelector("#tNextOk").onclick = () => finish(ok, note);
      const override = host.querySelector("#tNextOk2");
      if (override) override.onclick = () => finish(true, "自评：意思正确（本地字面比对偏低）");
      input.focus();
    };
    input.addEventListener("keydown", e => {
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) host.querySelector("#tCheck").click();
    });
  }

  function record(ctx, type, de, zh, ok, ms) {
    window.LD.Store.logAnswer({ type, ability: "vocab", ok, ms: ms || 1200, item: de, skill: "v:" + de });
    if (!ok) window.LD.Store.addWrong({
      module: "翻译", type: type === "translate_de_zh" ? "词汇·德→中" : "词汇·中→德",
      wrong: de, right: zh, why: "翻译题作答错误"
    });
    window.LD.Store.addSession({ module: "special", ms: ms || 1200, count: 1 });
  }

  function recordSentence(ctx, mode, item, user, ok, note) {
    const type = mode === "de_zh" ? "句子·德→中" : "句子·中→德";
    window.LD.Store.logAnswer({
      type: mode === "de_zh" ? "translate_sentence_de_zh" : "translate_sentence_zh_de",
      ability: mode === "de_zh" ? "reading" : "writing",
      ok, ms: 20000, item: item.de, skill: "tr:" + item.de.slice(0, 40)
    });
    if (!ok) window.LD.Store.addWrong({
      module: "翻译", type,
      wrong: String(user || "").slice(0, 300),
      right: mode === "de_zh" ? item.zh : item.de,
      source: mode === "de_zh" ? item.de : item.zh,
      why: "句子翻译：" + note
    });
    window.LD.Store.addSession({ module: "special", ms: 20000, count: 1 });
  }

  /* 中文释义比对：词库用分号/逗号分隔多义项，任一项与作答互相包含即算对 */
  function zhSenseMatch(user, zh) {
    const norm = s => String(s == null ? "" : s).toLowerCase()
      .replace(/[\s，。；、,.;:：!！?？"'“”‘’()（）]/g, "").replace(/[的地得]/g, "");
    const u = norm(user);
    if (!u) return false;
    return String(zh || "").split(/[；;，,、/]/).map(norm).filter(Boolean)
      .some(s => s === u || s.includes(u) || u.includes(s));
  }

  /* 中文字符二元组 Dice 系数（0–1）：只用于展示字面接近度 */
  function zhDice(a, b) {
    const norm = s => String(s == null ? "" : s).replace(/[\s\p{P}\p{S}]/gu, "");
    const A = norm(a), B = norm(b);
    if (!A || !B) return 0;
    if (A.length < 2 || B.length < 2) return A === B ? 1 : 0;
    const grams = s => {
      const m = new Map();
      for (let i = 0; i < s.length - 1; i++) { const g = s.slice(i, i + 2); m.set(g, (m.get(g) || 0) + 1); }
      return m;
    };
    const ga = grams(A), gb = grams(B);
    let inter = 0;
    ga.forEach((n, g) => { if (gb.has(g)) inter += Math.min(n, gb.get(g)); });
    return 2 * inter / ((A.length - 1) + (B.length - 1));
  }

  /* 德语词面命中率：忽略大小写、标点与 ä/ae 写法 */
  function wordAccuracy(ref, hyp) {
    const A = fold(ref).split(" ").filter(Boolean);
    const B = new Set(fold(hyp).split(" ").filter(Boolean));
    const hits = A.filter(w => B.has(w)).length;
    return { hits, total: A.length, acc: A.length ? hits / A.length : 0 };
  }

  /* 词级差异着色（与听力整句听写同一算法） */
  function wordDiffHtml(ref, hyp) {
    const A = fold(ref).split(" ").filter(Boolean);
    const B = fold(hyp).split(" ").filter(Boolean);
    const m = A.length, n = B.length;
    const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
    for (let x = 1; x <= m; x++) for (let y = 1; y <= n; y++) {
      dp[x][y] = A[x - 1] === B[y - 1] ? dp[x - 1][y - 1] + 1 : Math.max(dp[x - 1][y], dp[x][y - 1]);
    }
    let x = m, y = n; const out = [];
    while (x > 0 && y > 0) {
      if (A[x - 1] === B[y - 1]) { out.unshift(`<span style="color:var(--ok);font-weight:600">${esc(A[x - 1])}</span>`); x--; y--; }
      else if (dp[x - 1][y] >= dp[x][y - 1]) { out.unshift(`<span style="color:var(--danger);text-decoration:line-through">${esc(A[x - 1])}</span>`); x--; }
      else { out.unshift(`<span style="color:var(--text-3)">${esc(B[y - 1])}</span>`); y--; }
    }
    while (x > 0) { out.unshift(`<span style="color:var(--danger);text-decoration:line-through">${esc(A[x - 1])}</span>`); x--; }
    while (y > 0) { out.unshift(`<span style="color:var(--text-3)">${esc(B[y - 1])}</span>`); y--; }
    return out.join(" ");
  }

  /* 大小写、变元音、ß 都折到同一形态：ae/oe/ue/ss */
  function fold(s) {
    return String(s == null ? "" : s).toLowerCase()
      .replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss")
      .replace(/\s+/g, " ").trim();
  }

  /* ---------- 语法专项（原 drill） ---------- */

  function renderGrammar(host, ctx) {
    combo = 0; right = 0; wrong = 0; msSum = 0; gfinished = false; gi = 0;
    host.innerHTML = `
      <div class="scenes" style="padding:0;margin-bottom:14px;border:none">
        ${Object.keys(GTYPES).map(k => `<div class="scene-chip ${gtype === k ? "active" : ""}" data-g="${k}">${GTYPES[k].ic} ${GTYPES[k].nm}</div>`).join("")}
      </div>
      <div class="grid" style="grid-template-columns:1fr 260px">
        <div class="card card-pad" id="gquiz"></div>
        <div class="card card-pad" style="align-self:flex-start">
          <h2 style="margin:0 0 10px;font-size:13.5px">${GTYPES[gtype].nm} · 规则要点</h2>
          <div id="gcheat" style="font-size:12.5px;line-height:1.9;color:var(--text-2)"></div>
          <div class="divider"><span>本轮战绩</span></div>
          <div id="gboard"></div>
        </div>
      </div>`;
    [...host.querySelectorAll("[data-g]")].forEach(c => {
      c.onclick = () => {
        gtype = c.dataset.g;
        combo = 0; right = 0; wrong = 0; msSum = 0; gfinished = false; gi = 0;
        ctx.go("special", { tab: "translate", sub: "grammar", g: gtype });
      };
    });
    host.querySelector("#gcheat").innerHTML = grammarCheat(gtype);
    gstack = buildGrammar(gtype);
    paintGrammar(host, ctx);
    paintGBoard(host);
  }

  function paintGrammar(host, ctx) {
    const box = host.querySelector("#gquiz");
    if (!box) return;
    if (gfinished || gi >= gstack.length) return finishGrammar(box, ctx);
    const q = gstack[gi]; gt0 = Date.now();
    box.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
        <span class="tag tag-blue">第 ${gi + 1} / ${gstack.length}</span>
        <span class="tag">${GTYPES[gtype].nm}</span>
      </div>
      ${combo >= 3 ? `<div style="margin-bottom:10px"><span class="tag tag-warn">Combo ×${combo}</span></div>` : ""}
      <div class="vocab-word" style="font-size:27px;text-align:left;margin:6px 0 4px">${esc(q.q)}</div>
      <div style="color:var(--text-3);font-size:13px;margin-bottom:14px">${esc(q.sub)}</div>
      <div id="gopts" style="display:flex;flex-direction:column;gap:8px"></div>
      <div id="gfb"></div>`;
    const oBox = box.querySelector("#gopts");
    q.opts.forEach(o => {
      const b = document.createElement("div");
      b.className = "list-item";
      b.style.cursor = "pointer";
      b.innerHTML = `<div class="main"><div class="t1">${esc(o)}</div></div>`;
      b.onclick = () => {
        const ok = o === q.a, ms = Date.now() - gt0;
        msSum += ms;
        [...oBox.children].forEach(c => {
          c.style.pointerEvents = "none";
          const v = c.innerText.trim();
          if (v === q.a) c.style.background = "var(--ok-soft)";
          if (v === o && !ok) c.style.background = "var(--danger-soft)";
        });
        if (ok) { right++; combo++; } else { wrong++; combo = 0; }
        best = Math.max(best, combo);
        window.LD.Store.logAnswer({ type: "special.grammar", ability: "grammar", ok, ms, item: q.q, skill: q.skill });
        if (!ok) window.LD.Store.addWrong({ module: "语法专项", type: GTYPES[gtype].nm, wrong: q.q, right: q.a, source: q.sub, why: q.why });
        box.querySelector("#gfb").innerHTML = `
          <div class="corr-item" style="margin-top:12px"><div class="row">
            <span class="${ok ? "badge-v" : "badge-x"}">${ok ? "✓" : "✕"}</span>
            <div><div style="font-size:13.5px">${esc(q.why)}</div>
            <div class="why">BKT 掌握概率 ${Math.round(E().bktState(q.skill) * 100)}% · 预测下次正确率 ${E().bktPredict(q.skill)}%</div></div>
          </div></div>
          <div style="margin-top:10px;text-align:right"><button class="btn btn-primary" id="gnext">${gi + 1 >= gstack.length ? "查看结果" : "下一题"}</button></div>`;
        box.querySelector("#gnext").onclick = () => { gi++; paintGrammar(host, ctx); paintGBoard(host); };
        paintGBoard(host);
      };
      oBox.appendChild(b);
    });
  }

  function paintGBoard(host) {
    const b = host.querySelector("#gboard");
    if (!b) return;
    const total = right + wrong;
    b.innerHTML = `
      <div style="display:flex;flex-direction:column;gap:8px;font-size:13px">
        <div style="display:flex;justify-content:space-between"><span style="color:var(--text-3)">当前 Combo</span><b>${combo}</b></div>
        <div style="display:flex;justify-content:space-between"><span style="color:var(--text-3)">最高连击</span><b>${best}</b></div>
        <div style="display:flex;justify-content:space-between"><span style="color:var(--text-3)">正确率</span><b>${total ? Math.round(right / total * 100) : 0}%</b></div>
        <div style="display:flex;justify-content:space-between"><span style="color:var(--text-3)">平均反应</span><b>${total ? Math.round(msSum / total) : 0} ms</b></div>
      </div>`;
  }

  function finishGrammar(box, ctx) {
    gfinished = true;
    const total = right + wrong;
    window.LD.Store.addSession({ module: "special", ms: msSum, count: total });
    box.innerHTML = `<div style="text-align:center;padding:26px 0">
      <div class="fin-ico">${window.LD.icon(right / Math.max(1, total) >= .8 ? "trophy" : "zap")}</div>
      <h2 style="margin:10px 0 4px">本轮结束</h2>
      <div style="color:var(--text-3)">${total} 题 · 正确 ${right} · 最高连击 ${best} · 平均 ${Math.round(msSum / Math.max(1, total))} ms</div>
      <div class="btn-row" style="justify-content:center;margin-top:16px">
        <button class="btn btn-primary" id="gagain">再来一轮</button>
        <button class="btn" id="gtn">看错题本</button></div></div>`;
    box.querySelector("#gagain").onclick = () => ctx.go("special", { tab: "translate", sub: "grammar" });
    box.querySelector("#gtn").onclick = () => ctx.go("notebook");
  }

  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  function toast(m, t) { window.LD.UI && window.LD.UI.toast(m, t); }

  Object.assign(Mod, { label: "专项训练", icon: "◉", group: "学习闭环", priority: "P0", order: 7, ds: "听力 / 口语 / 阅读 / 翻译四项技能；翻译支持单词与整句，页签含冠词性别·动词变位·介词支配格" });
  window.LD.define("special", Mod);
})();