/* 灵光 Lingguang · 起点摸底漏斗（landing / diagnostic / result 共用）
   设计原则：
   - 六维全部由客观题实测：词汇 / 格与冠词 / 动词与时态 / 语序 / 阅读 / 听力，
     不包含需要开口动笔的口语与写作，因此雷达图不会出现任何缺口式标签。
   - 结果先给、进入应用需账号：全部结果只写本机 localStorage（lingguang.v1 / lingguang.diag），
     与 src/store.js 的 DEF/migrate 兼容，进入应用后同一浏览器可直接继承。
   - 零外部请求：题目与录音（Tatoeba CC BY 4.0，逐条署名朗读者）都在站内。 */
(function () {
  "use strict";
  const LD = (window.LD_FUNNEL = window.LD_FUNNEL || {});
  const LS_STATE = "lingguang.v1";
  const LS_DIAG = "lingguang.diag";
  const LS_SESSION = "lingguang.diag.session";
  const SVGNS = "http://www.w3.org/2000/svg";
  const VERSION = 2;                       // lingguang.diag 六维结构版本；v1 = 旧的四维结果

  /* 品牌改名迁移：把旧 linguade.* 键复制到 lingguang.*（幂等，旧键保留） */
  (function migrateBrandKeys() {
    try {
      const OLD = ["lingua", "de"].join("") + ".";
      const NEW = "lingguang.";
      const keys = [];
      for (let i = 0; i < localStorage.length; i++) {
        const k = localStorage.key(i);
        if (k && k.indexOf(OLD) === 0) keys.push(k);
      }
      keys.forEach(k => {
        const nk = NEW + k.slice(OLD.length);
        if (localStorage.getItem(nk) == null) localStorage.setItem(nk, localStorage.getItem(OLD + k.slice(OLD.length)));
      });
    } catch (e) { /* 隐私模式/配额不足：readJSON 仍可直接读新键 */ }
  })();

  /* 六维与每次抽题数（方案 4.2 / 4.7）：题数 3/3/3/2/2/2 = 15，难度分层固定 */
  const DIMS = [
    { key: "vocab", label: "词汇", de: "Wortschatz" },
    { key: "kasus", label: "格与冠词", de: "Kasus & Artikel" },
    { key: "verb", label: "动词与时态", de: "Verben & Zeitformen" },
    { key: "order", label: "语序", de: "Satzstellung" },
    { key: "reading", label: "阅读", de: "Leseverständnis" },
    { key: "listening", label: "听力", de: "Hörverständnis" }
  ];
  const PLAN = {
    vocab: ["A1", "A2", "B1"],
    kasus: ["A1", "A2", "B1"],
    verb: ["A1", "A2", "B1"],
    order: ["A2", "B1"],
    reading: ["A2", "B1"],
    listening: ["A1", "A2"]
  };
  const TOTAL = Object.keys(PLAN).reduce((n, k) => n + PLAN[k].length, 0);   // 15
  const DIM_LABEL = {};
  DIMS.forEach(d => { DIM_LABEL[d.key] = d.label; });
  const LABEL_KEY = {};
  DIMS.forEach(d => { LABEL_KEY[d.label] = d.key; });
  /* 示例画像 / 未作答维度的先验值：全部 50，不冒充任何实测 */
  const EXAMPLE = {};
  DIMS.forEach(d => { EXAMPLE[d.key] = 50; });

  const POOL = (window.LD_FUNNEL_POOL || []).slice();
  const TASK = {
    vocab: "生词卡 10 分钟（到期词优先）",
    kasus: "格与冠词专项 10 分钟（冠词/介词配格）",
    verb: "动词与时态专项 10 分钟（含规则讲解）",
    order: "语序专项 10 分钟（从句与框型结构）",
    reading: "分级阅读 1 篇 + 3 题",
    listening: "听写 1 组（真人录音逐句对齐）",
    speaking: "跟读 1 组（音素对齐）",
    writing: "写作 1 篇（四维批改）"
  };

  /* ---------- 基础工具 ---------- */
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function readJSON(key) {
    try { return JSON.parse(localStorage.getItem(key) || "null"); } catch (e) { return null; }
  }
  function writeJSON(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); return true; } catch (e) { return false; }
  }
  function removeKey(key) { try { localStorage.removeItem(key); } catch (e) { /* 忽略 */ } }
  function fmtDate(ts) {
    try { return new Date(ts || Date.now()).toLocaleString("zh-CN", { hour12: false }); } catch (e) { return ""; }
  }
  function fmtDur(ms) {
    const s = Math.max(0, Math.round((ms || 0) / 1000));
    return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
  }
  function reduceMotion() {
    try { return matchMedia("(prefers-reduced-motion: reduce)").matches; } catch (e) { return false; }
  }

  /* ---------- 抽题：分层随机 + 种子（方案 4.7） ---------- */
  function mulberry32(a) {
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  /* 题号哈希：让每道题获得不同但可复现的选项顺序 */
  function hashText(text) {
    let h = 2166136261;
    const s = String(text || "");
    for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function newSeed() {
    try {
      const buf = new Uint32Array(1);
      crypto.getRandomValues(buf);
      return buf[0] || 1;
    } catch (e) { return (Date.now() % 2147483647) || 1; }
  }
  function pickOne(list, rnd) {
    return list[Math.floor(rnd() * list.length) % Math.max(1, list.length)];
  }
  /* 同一种子 → 同一套题；exclude 里的题号（上次摸底）不再出现。 */
  function draw(seed, exclude) {
    const skip = new Set(exclude || []);
    const rnd = mulberry32(seed >>> 0);
    const byCell = {};
    POOL.forEach(q => {
      const k = q.dim + ":" + q.lv;
      (byCell[k] = byCell[k] || []).push(q);
    });
    const picked = [];
    const first = pickOne((byCell["verb:A2"] || []).filter(q => q.kind === "token" && !skip.has(q.id)), rnd);
    if (!first) throw new Error("题池缺少动词与时态 · A2 的找错题");
    picked.push(first);
    skip.add(first.id);
    DIMS.forEach(d => {
      PLAN[d.key].forEach(lv => {
        if (d.key === "verb" && lv === "A2") return;          // 第 1 题已经占了这一格
        const cell = (byCell[d.key + ":" + lv] || []).filter(q => !skip.has(q.id) && q.kind !== "token");
        const q = pickOne(cell, rnd);
        if (!q) throw new Error("题池不足：" + d.key + " · " + lv);
        picked.push(q);
        skip.add(q.id);
      });
    });
    return picked.map(q => q.id);
  }
  function questionsByIds(ids) {
    const byId = {};
    POOL.forEach(q => { byId[q.id] = q; });
    return ids.map(id => byId[id]).filter(Boolean);
  }
  /* 每次答题的选项顺序由种子打乱（同一会话刷新后不变；记录里存原始下标） */
  function optionOrder(seed, q) {
    if (!q || q.kind === "token") return null;
    const rnd = mulberry32((seed ^ hashText(q.id) ^ 0x9E3779B9) >>> 0);
    const idx = q.opts.map((_, i) => i);
    for (let i = idx.length - 1; i > 0; i--) {
      const j = Math.floor(rnd() * (i + 1));
      const t = idx[i]; idx[i] = idx[j]; idx[j] = t;
    }
    return idx;
  }

  function readSession() {
    const s = readJSON(LS_SESSION);
    if (!s || typeof s !== "object" || !Array.isArray(s.ids) || s.ids.length !== TOTAL) return null;
    if (!Array.isArray(s.answers)) s.answers = [];
    return s;
  }
  function startSession() {
    const last = readJSON(LS_DIAG);
    const exclude = last && Array.isArray(last.ids) ? last.ids : [];
    let seed = newSeed();
    if (last && last.seed === seed) seed = seed + 1;
    const session = { seed: seed, ids: draw(seed, exclude), answers: [], startedAt: Date.now() };
    writeJSON(LS_SESSION, session);
    return session;
  }
  function ensureSession() { return readSession() || startSession(); }
  function clearSession() { removeKey(LS_SESSION); }

  /* ---------- 评分（方案 4.6：维度先验收缩 + 总正确率按题数） ---------- */
  function score(answers, durationMs) {
    const by = {};
    DIMS.forEach(d => { by[d.key] = { n: 0, ok: 0 }; });
    (answers || []).forEach(a => {
      const cell = by[a.dim];
      if (!cell) return;
      cell.n++;
      if (a.ok) cell.ok++;
    });
    const ability = {};
    Object.keys(by).forEach(k => {
      const cell = by[k];
      /* 先验收缩：(对+1)/(题数+2)，2 题维度不会直接变成 0 或 100；未作答的维度取先验 50 */
      ability[k] = cell.n ? clamp(Math.round((cell.ok + 1) / (cell.n + 2) * 100), 5, 95) : 50;
    });
    const total = (answers || []).length;
    const totalOk = (answers || []).filter(a => a.ok).length;
    const acc = total ? Math.round(totalOk / total * 100) : 0;
    const level = acc >= 80 ? "B1" : acc >= 60 ? "A2" : "A1";
    const min = acc >= 70 ? 45 : acc >= 50 ? 35 : 25;
    const measured = DIMS.map(d => d.key).filter(k => by[k].n > 0);
    const rate = k => by[k].n ? by[k].ok / by[k].n : 0;
    const val = k => ability[k];
    const order = k => DIMS.findIndex(d => d.key === k);
    const ranked = measured.slice().sort((a, b) => val(a) - val(b) || rate(a) - rate(b) || order(a) - order(b));
    const weak = ranked.filter(k => by[k].ok < by[k].n);
    const keep = ranked.filter(k => by[k].ok >= by[k].n);
    const focus = weak.concat(keep).slice(0, 2);
    const focusKind = {};
    focus.forEach(k => { focusKind[k] = by[k].ok < by[k].n ? "weak" : "keep"; });
    return {
      answers: (answers || []).slice(),
      by, ability, acc, level, min, measured, total, totalOk,
      strongest: ranked.length ? ranked[ranked.length - 1] : null,
      focus, focusKind,
      durationMs: +durationMs || 0,
      at: Date.now()
    };
  }

  /* 应用内能力键（src/ 的六键模型）：vocab / reading / listening 直接对应，
     grammar = 格与冠词 + 动词与时态 + 语序 三维合并后按同一公式计算（共 8 题）。 */
  function appAbility(result) {
    const g = result.by ? ["kasus", "verb", "order"].reduce((s, k) => {
      s.n += result.by[k] ? result.by[k].n : 0;
      s.ok += result.by[k] ? result.by[k].ok : 0;
      return s;
    }, { n: 0, ok: 0 }) : { n: 0, ok: 0 };
    return {
      vocab: result.ability.vocab,
      grammar: g.n ? clamp(Math.round((g.ok + 1) / (g.n + 2) * 100), 5, 95) : 50,
      listening: result.ability.listening,
      reading: result.ability.reading
    };
  }

  function save(result) {
    const diagOk = writeJSON(LS_DIAG, {
      v: VERSION, level: result.level, acc: result.acc, min: result.min,
      focus: result.focus.map(k => DIM_LABEL[k]),
      t: result.at, funnel: true, dims: result.by,
      answers: result.answers.map(a => ({ id: a.id, dim: a.dim, ok: a.ok, picked: a.picked })),
      ids: result.ids, seed: result.seed,
      strongest: result.strongest, durationMs: result.durationMs
    });
    const s = readJSON(LS_STATE) && typeof readJSON(LS_STATE) === "object" ? readJSON(LS_STATE) : {};
    const hadDaily = !!(s.profile && typeof s.profile === "object" && Number.isFinite(+s.profile.dailyMin));
    s.version = 4;
    s.diagnosed = true;
    s.ability = Object.assign({}, EXAMPLE_APP(), s.ability && typeof s.ability === "object" ? s.ability : {}, appAbility(result));
    s.abilityAt = Object.assign({}, s.abilityAt && typeof s.abilityAt === "object" ? s.abilityAt : {});
    result.measured.forEach(k => {
      const appKeys = k === "kasus" || k === "verb" || k === "order" ? ["grammar"] : [k];
      appKeys.forEach(ak => { s.abilityAt[ak] = result.at; });
    });
    s.profile = Object.assign(
      { name: "学习者", exam: "TestDaF", level: "B1", levelTouched: false, dailyMin: 30, lang: "bilingual", examDate: "" },
      s.profile && typeof s.profile === "object" ? s.profile : {}
    );
    if (!s.profile.levelTouched) s.profile.level = result.level;
    if (!hadDaily) s.profile.dailyMin = result.min;
    s.updatedAt = result.at;
    try { sessionStorage.setItem("lingguang.diag.done", "1"); } catch (e) { /* 隐私模式忽略 */ }
    return writeJSON(LS_STATE, s) && diagOk;
  }
  function EXAMPLE_APP() {
    return { vocab: 50, grammar: 50, listening: 40, speaking: 40, reading: 50, writing: 45 };
  }

  /* 读取已有结果：v2 = 本次六维；旧的四维结果与应用内诊断（没有六维数据）标 legacy，不画残缺雷达。 */
  function load() {
    const state = readJSON(LS_STATE);
    const diag = readJSON(LS_DIAG);
    if (!state || !state.diagnosed) return null;
    const isFunnel = !!(diag && diag.funnel && diag.dims);
    const six = !!(isFunnel && diag.v === VERSION && DIMS.every(d => diag.dims[d.key]));
    if (!six) {
      return {
        source: isFunnel ? "funnel" : "app", legacy: true,
        at: (diag && +diag.t) || state.updatedAt || Date.now(),
        level: (diag && diag.level) || (state.profile && state.profile.level) || "B1",
        acc: diag && Number.isFinite(+diag.acc) ? +diag.acc : null,
        min: (diag && +diag.min) || (state.profile && +state.profile.dailyMin) || 30
      };
    }
    const by = diag.dims;
    const measured = DIMS.map(d => d.key).filter(k => by[k] && +by[k].n > 0);
    const ability = {};
    DIMS.forEach(d => {
      const cell = by[d.key] || { n: 0, ok: 0 };
      ability[d.key] = cell.n ? clamp(Math.round((cell.ok + 1) / (cell.n + 2) * 100), 5, 95) : 50;
    });
    const focus = Array.isArray(diag.focus) ? diag.focus.map(l => LABEL_KEY[l]).filter(Boolean) : [];
    const strongest = diag.strongest || null;
    const focusKind = {};
    focus.forEach(k => { if (by[k]) focusKind[k] = by[k].ok < by[k].n ? "weak" : "keep"; });
    return {
      source: "funnel", legacy: false,
      at: +diag.t || state.updatedAt || Date.now(),
      level: diag.level || "B1", acc: Number.isFinite(+diag.acc) ? +diag.acc : null,
      min: +diag.min || (state.profile && +state.profile.dailyMin) || 30,
      ability, measured, by, answers: Array.isArray(diag.answers) ? diag.answers : [],
      strongest, focus, focusKind, durationMs: +diag.durationMs || 0,
      ids: Array.isArray(diag.ids) ? diag.ids : [], seed: diag.seed || 0
    };
  }

  /* ---------- 雷达图（方案 4.5） ---------- */
  function svgEl(tag, attrs) {
    const node = document.createElementNS(SVGNS, tag);
    Object.keys(attrs || {}).forEach(k => node.setAttribute(k, attrs[k]));
    return node;
  }

  function createRadar(host, opts) {
    opts = opts || {};
    const W = 320, H = 268, cx = 160, cy = 130, R = 82;
    const svg = svgEl("svg", { viewBox: "0 0 " + W + " " + H, class: "fr", role: "img" });
    if (opts.dark) svg.classList.add("fr-dark");
    svg.setAttribute("aria-label", "德语能力雷达图：" + DIMS.map(d => d.label).join("、"));
    const ang = i => -Math.PI / 2 + i * Math.PI * 2 / DIMS.length;
    const pt = (i, r) => [cx + Math.cos(ang(i)) * r, cy + Math.sin(ang(i)) * r];

    [0.25, 0.5, 0.75, 1].forEach(k => {
      const points = DIMS.map((_, i) => pt(i, R * k).join(",")).join(" ");
      svg.appendChild(svgEl("polygon", { points: points, class: "fr-grid" }));
    });
    const axisEls = {}, labelEls = {}, countEls = {};
    DIMS.forEach((d, i) => {
      const p = pt(i, R);
      axisEls[d.key] = svgEl("line", { x1: cx, y1: cy, x2: p[0], y2: p[1], class: "fr-axis" });
      svg.appendChild(axisEls[d.key]);
      const lp = pt(i, R + 22);
      const label = svgEl("text", { x: lp[0], y: lp[1] + 4, "text-anchor": "middle", class: "fr-label" });
      label.textContent = d.label;
      svg.appendChild(label);
      labelEls[d.key] = label;
      const cp = pt(i, R + 38);
      const count = svgEl("text", { x: cp[0], y: cp[1] + 4, "text-anchor": "middle", class: "fr-val" });
      svg.appendChild(count);
      countEls[d.key] = count;
    });
    const examplePoly = svgEl("polygon", { class: "fr-example" });
    svg.appendChild(examplePoly);
    const shape = svgEl("polygon", { class: "fr-shape" });
    svg.appendChild(shape);
    const dots = svgEl("g");
    svg.appendChild(dots);
    host.innerHTML = "";
    host.appendChild(svg);
    // 焦点标注改为图例（HTML，放雷达下方）：SVG 里画文字会和坐标轴标签 / 计数重叠（2026-12-08 巡检）
    const legend = document.createElement("div");
    legend.className = "fr-focus-legend";
    host.appendChild(legend);

    let cur = Object.assign({}, EXAMPLE);
    let measured = new Set();
    let rots = null;
    let raf = 0;
    let showExample = opts.example !== false;

    function shapePoints(vals) {
      return DIMS.filter(d => measured.has(d.key)).map((d, _, arr) => {
        const i = DIMS.indexOf(d);
        const v = clamp(vals[d.key] || 0, 0, 100) / 100;
        const p = pt(i, R * v);
        return p[0].toFixed(1) + "," + p[1].toFixed(1);
      }).join(" ");
    }
    function examplePoints() {
      return DIMS.map((d, i) => {
        const p = pt(i, R * (EXAMPLE[d.key] || 50) / 100);
        return p[0].toFixed(1) + "," + p[1].toFixed(1);
      }).join(" ");
    }
    function apply() {
      shape.setAttribute("points", shapePoints(cur));
      dots.innerHTML = "";
      legend.innerHTML = "";
      DIMS.forEach((d, i) => {
        const isOn = measured.has(d.key);
        axisEls[d.key].setAttribute("class", "fr-axis" + (isOn ? "" : " untested"));
        labelEls[d.key].setAttribute("class", "fr-label" + (isOn ? "" : " untested"));
        labelEls[d.key].classList.toggle("fr-focus", false);
        const cell = rots && rots.by ? rots.by[d.key] : null;
        countEls[d.key].textContent = cell && cell.n ? cell.ok + "/" + cell.n : "";
        if (isOn) {
          const p = pt(i, R * clamp(cur[d.key] || 0, 0, 100) / 100);
          dots.appendChild(svgEl("circle", { cx: p[0], cy: p[1], r: 3.4, class: "fr-dot" }));
        }
      });
      if (rots && rots.focus && rots.focus.length) {
        rots.focus.forEach(k => {
          const i = DIMS.findIndex(d => d.key === k);
          if (i < 0) return;
          if (labelEls[k]) labelEls[k].classList.add("fr-focus");
          const kind = rots.focusKind && rots.focusKind[k] === "keep" ? "建议巩固" : "建议优先";
          const item = document.createElement("span");
          item.className = "fr-focus-item";
          const b = document.createElement("b");
          b.className = "fr-weak";
          b.textContent = kind;
          item.appendChild(b);
          item.appendChild(document.createTextNode(" " + DIM_LABEL[k]));
          legend.appendChild(item);
        });
      }
    }
    function update(values, measuredList, o) {
      o = o || {};
      const next = Object.assign({}, EXAMPLE, values || {});
      measured = new Set(measuredList || []);
      if (o.result) rots = o.result;
      const from = Object.assign({}, cur);
      const dur = reduceMotion() ? 0 : 520;
      const t0 = performance.now();
      cancelAnimationFrame(raf);
      function step(t) {
        const p = dur ? Math.min(1, (t - t0) / dur) : 1;
        const e = 1 - Math.pow(1 - p, 3);
        DIMS.forEach(d => { cur[d.key] = from[d.key] + (next[d.key] - from[d.key]) * e; });
        apply();
        if (p < 1) raf = requestAnimationFrame(step);
        else { cur = next; apply(); }
      }
      if (!dur) { cur = next; apply(); }
      else raf = requestAnimationFrame(step);
      if (o.final) showExample = false;
      examplePoly.style.opacity = showExample ? "" : "0";
    }
    examplePoly.setAttribute("points", examplePoints());
    if (!showExample) examplePoly.style.opacity = "0";
    apply();
    return { update, el: svg, setExample(v) { showExample = !!v; examplePoly.style.opacity = v ? "" : "0"; } };
  }

  /* ---------- 交互式摸底 ---------- */
  function mountQuiz(host, opts) {
    opts = opts || {};
    if (!POOL.length) {
      host.dataset.fqState = "fail";
      host.innerHTML =
        '<div class="fcard" role="alert">' +
        '  <b>题库没有加载成功</b>' +
        '  <p class="fmuted" style="margin:6px 0 0">请刷新重试；离线打开时请确认 funnel-pool.js 与页面在同一目录、文件完整。</p>' +
        "</div>";
      return null;
    }
    const compact = !!opts.compact;
    if (!opts.session && !opts.fresh && !readSession()) {
      let justDone = false;
      try { justDone = sessionStorage.getItem("lingguang.diag.done") === "1"; } catch (e) {}
      const saved = justDone ? load() : null;
      if (saved && !saved.legacy) {
        renderSummary(host, saved, {
          saved: true, resultHref: opts.resultHref || "result.html",
          summaryRadar: opts.summaryRadar, quizOpts: opts
        });
        return;
      }
    }
    const session = opts.session || ensureSession();
    const questions = questionsByIds(session.ids);
    const state = {
      idx: Math.min(session.answers.length, questions.length - 1),
      answers: session.answers.slice(),
      locked: false,
      seed: session.seed,
      ids: session.ids,
      startedAt: session.startedAt || Date.now(),
      order: questions.map(q => optionOrder(session.seed, q))
    };
    const resultHref = opts.resultHref || "result.html";

    host.dataset.fqState = "ready";
    host.innerHTML =
      '<div class="fq">' +
      '  <div class="fq-head"><span class="fq-step"></span><span class="fq-meta">约 4 分钟 · 15 题</span></div>' +
      '  <div class="fq-bar"><i></i></div>' +
      '  <div class="fq-body"></div>' +
      '  <div class="fq-fb" role="status" aria-live="polite"></div>' +
      '  <div class="fq-foot"><span class="fq-hint"></span><button type="button" class="fq-next" hidden></button></div>' +
      "</div>";
    if (navigator.onLine === false) {
      const off = document.createElement("p");
      off.className = "fnote";
      off.id = "fqOffline";
      off.textContent = "当前离线：题目本身可用，听力题录音需要联网播放。";
      host.insertBefore(off, host.firstChild);
    }
    let radarCtl = null;
    if (opts.radarHost) {
      radarCtl = createRadar(opts.radarHost, { example: true });
    } else if (opts.showRadar !== false) {
      const wrap = document.createElement("div");
      wrap.className = "fq-radar";
      wrap.innerHTML =
        '<div class="fq-radar-head"><b>能力画像</b><span class="fq-radar-note">示例 · 等待摸底</span></div>' +
        '<div class="fq-radar-box"></div>';
      host.appendChild(wrap);
      radarCtl = createRadar(wrap.querySelector(".fq-radar-box"), { example: true });
    }
    const note = host.querySelector(".fq-radar-note") || opts.radarNote || null;

    const elStep = host.querySelector(".fq-step");
    const elBar = host.querySelector(".fq-bar i");
    const elBarWrap = host.querySelector(".fq-bar");
    if (elBarWrap) {
      elBarWrap.setAttribute("role", "progressbar");
      elBarWrap.setAttribute("aria-label", "摸底进度");
      elBarWrap.setAttribute("aria-valuemin", "0");
      elBarWrap.setAttribute("aria-valuemax", String(questions.length));
    }
    const elBody = host.querySelector(".fq-body");
    const elFb = host.querySelector(".fq-fb");
    const elHint = host.querySelector(".fq-hint");
    const elNext = host.querySelector(".fq-next");

    function updateRadar() {
      if (!radarCtl) return;
      const s = score(state.answers, 0);
      radarCtl.update(s.ability, s.measured, { final: false });
      if (note) {
        note.textContent = state.answers.length
          ? "实时画像 · 已答 " + state.answers.length + "/" + questions.length
          : "示例 · 等待摸底";
      }
    }

    function persist() {
      writeJSON(LS_SESSION, {
        seed: state.seed, ids: state.ids, answers: state.answers,
        startedAt: state.startedAt
      });
    }

    function renderQuestion() {
      const q = questions[state.idx];
      state.locked = false;
      elStep.textContent = "摸底 " + (state.idx + 1) + "/" + questions.length;
      elBar.style.width = Math.round((state.idx + 1) / questions.length * 100) + "%";
      if (elBarWrap) elBarWrap.setAttribute("aria-valuenow", String(state.idx + 1));
      elFb.className = "fq-fb";
      elFb.textContent = q.kind === "token" ? "点一下你认为有错的那个词。" : q.kind === "audio" ? "先听录音，再选出正确答案。" : "选一个你认为正确的答案。";
      elHint.textContent = q.kind === "token" ? "第一次点对才算答对；点错会提示。" : "选完立即给出解释。";
      elNext.hidden = true;
      elNext.textContent = state.idx === questions.length - 1 ? "查看能力画像" : "下一题";

      if (q.kind === "token") {
        elBody.innerHTML = '<p class="fq-q"><span class="fq-tag">' + esc(q.tag || "找错") + "</span>" + esc(q.prompt) + "</p>" +
          '<div class="fq-tokens" role="group" aria-label="点选有错的词"></div>';
        const box = elBody.querySelector(".fq-tokens");
        q.tokens.forEach((tok, i) => {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "fq-tok";
          b.textContent = tok;
          b.onclick = () => pickToken(q, i, box);
          box.appendChild(b);
        });
      } else {
        const order = state.order[state.idx] || q.opts.map((_, i) => i);
        elBody.innerHTML =
          (q.kind === "audio"
            ? '<div class="fq-audio"><button type="button" class="fq-play">▶ 播放录音</button><span class="fq-hint">可以再听一遍</span></div>' +
              '<p class="fq-attrib">' + esc(q.attrib || "") + "</p>"
            : "") +
          '<p class="fq-q">' + esc(q.q) + "</p>" +
          '<div class="fq-opts" role="group" aria-label="选项"></div>';
        if (q.kind === "audio") bindAudio(q, elBody);
        const box = elBody.querySelector(".fq-opts");
        order.forEach(orig => {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "fq-opt";
          b.dataset.orig = String(orig);
          b.innerHTML = '<span class="k">' + String.fromCharCode(65 + box.children.length) + "</span><span>" + esc(q.opts[orig]) + "</span>";
          b.onclick = () => pickOption(q, orig, box);
          box.appendChild(b);
        });
      }
      updateRadar();
    }

    function bindAudio(q, scope) {
      const btn = scope.querySelector(".fq-play");
      if (!btn) return;
      let audio = null;
      btn.onclick = () => {
        try {
          if (!audio) audio = new Audio(q.audio);
          audio.currentTime = 0;
          const p = audio.play();
          if (p && p.catch) p.catch(() => { elFb.textContent = "浏览器阻止了自动播放：请再点一次「播放录音」。"; });
        } catch (e) {
          elFb.textContent = "录音加载失败：请检查网络后刷新重试。";
        }
      };
    }

    function record(q, ok, picked) {
      state.answers.push({ id: q.id, dim: q.dim, ok: ok, picked: picked, ms: Date.now() - state.startedAt });
      persist();
      updateRadar();
      elNext.hidden = false;
      elNext.focus({ preventScroll: true });
    }

    function pickToken(q, i, box) {
      if (state.locked) return;
      if (q.bad.indexOf(i) > -1) {
        state.locked = true;
        q.bad.forEach(k => { box.children[k].classList.add("bad"); });
        box.children[i].classList.add("hit");
        Array.prototype.forEach.call(box.children, c => { c.disabled = true; });
        const firstWrong = box.dataset.tapped === "wrong";
        elFb.className = "fq-fb good";
        elFb.innerHTML = '<p class="fix">✓ ' + esc(q.fix) + "</p><p class=\"why\">" + esc(q.why) +
          (firstWrong ? "（第一次点错了，没关系——这条错题在应用里会自动进入错题本。）" : "") + "</p>";
        record(q, !firstWrong, i);
      } else {
        box.dataset.tapped = "wrong";
        const b = box.children[i];
        b.classList.remove("nope");
        void b.offsetWidth;
        b.classList.add("nope");
        elFb.className = "fq-fb";
        elFb.textContent = "这个词没问题，再看看动词、冠词或词序。";
        if (!box.dataset.revealed && box.querySelectorAll(".nope").length >= 2) {
          box.dataset.revealed = "1";
          setTimeout(() => {
            if (state.locked) return;
            state.locked = true;
            q.bad.forEach(k => { box.children[k].classList.add("bad"); });
            Array.prototype.forEach.call(box.children, c => { c.disabled = true; });
            elFb.className = "fq-fb bad";
            elFb.innerHTML = '<p class="fix" style="color:var(--danger)">✕ 正确位置：' + esc(q.tokens[q.bad[0]]) + "</p><p class=\"why\">" + esc(q.why) + "</p>";
            record(q, false, -1);
          }, 900);
        }
      }
    }

    function pickOption(q, orig, box) {
      if (state.locked) return;
      state.locked = true;
      const ok = orig === q.a;
      Array.prototype.forEach.call(box.children, c => {
        c.disabled = true;
        const idx = +c.dataset.orig;
        if (idx === q.a) c.classList.add("ok");
        if (idx === orig && !ok) c.classList.add("no");
      });
      elFb.className = "fq-fb " + (ok ? "good" : "bad");
      elFb.innerHTML = ok
        ? '<p class="fix">✓ 回答正确</p><p class="why">' + esc(q.why) + "</p>"
        : '<p class="fix" style="color:var(--danger)">✕ 正确答案：' + esc(q.opts[q.a]) + "</p><p class=\"why\">" + esc(q.why) + "</p>";
      record(q, ok, orig);
    }

    elNext.onclick = () => {
      if (state.idx < questions.length - 1) {
        state.idx++;
        renderQuestion();
      } else {
        finish();
      }
    };

    function finish() {
      const result = score(state.answers, Date.now() - state.startedAt);
      result.ids = state.ids;
      result.seed = state.seed;
      const saved = save(result);
      clearSession();
      if (radarCtl) radarCtl.update(result.ability, result.measured, { final: true, result: result });
      if (note) note.textContent = "本次画像 · 六个维度全部实测";
      if (opts.onFinish) { opts.onFinish(result); return; }
      renderSummary(host, result, { compact, resultHref, quizOpts: opts, summaryRadar: opts.summaryRadar, storageOk: saved });
    }

    renderQuestion();
    const handle = {
      state: state,
      questions: questions,
      redo() {
        clearSession();
        host.innerHTML = "";
        mountQuiz(host, opts);
      }
    };
    host.__fq = handle;          // 测试与调试用：读当前题号 / 答案下标（不参与产品逻辑）
    return handle;
  }

  /* ---------- 摘要（首页 / 诊断完成态） ---------- */
  function chipHTML(result) {
    const parts = [];
    if (result.acc === 0) parts.push('<span class="fs-chip warn">本次全错 · 建议重新摸底</span>');
    else if (result.strongest) parts.push('<span class="fs-chip">最强 · ' + DIM_LABEL[result.strongest] + " 约 " + result.ability[result.strongest] + "</span>");
    result.focus.forEach(k => {
      if (k === result.strongest) return;
      const keep = result.focusKind && result.focusKind[k] === "keep";
      parts.push('<span class="fs-chip' + (keep ? "" : " warn") + '">' + (keep ? "建议巩固" : "建议优先") + " · " + DIM_LABEL[k] + " 约 " + result.ability[k] + "</span>");
    });
    return parts.join("");
  }

  function renderSummary(host, result, opts) {
    opts = opts || {};
    const href = opts.resultHref || "result.html";
    const showRadar = opts.summaryRadar !== false;
    const title = opts.saved ? "上次摸底" : "摸底完成";
    const sub = opts.saved
      ? "保存于 " + fmtDate(result.at) + " · 结果在本机"
      : "用时 " + fmtDur(result.durationMs) + " · " + (opts.storageOk === false ? "结果未能保存（浏览器存储不可用或已满）" : "结果已保存在本机");
    const line = result.acc === 100
      ? "本次全对：六个维度都稳。进入应用后可以直接从更高起点开始，口语与写作可在应用里单独加测。"
      : "起点估计 <b>" + esc(result.level) + "</b>（15 题最高估到 B1，按答对题数计）· 正确率 <b>" + result.acc + "%</b>。进入应用后，计划会按你的真实答题与遗忘曲线重排。";
    host.innerHTML =
      '<div class="fs">' +
      '  <div class="fs-head"><span class="fs-badge" aria-hidden="true">✓</span><div>' +
      '    <h2 class="fs-title">' + title + "</h2>" +
      '    <p class="fs-sub">' + sub + "</p>" +
      "  </div></div>" +
      (showRadar ? '  <div class="fs-radar"></div>' : "") +
      '  <div class="fs-chips">' + chipHTML(result) + "</div>" +
      '  <p class="fs-line">' + line + "</p>" +
      '  <div class="fs-acts">' +
      '    <a class="fbtn primary sm" href="' + esc(href) + '">查看完整画像报告</a>' +
      '    <a class="fbtn ghost sm" href="' + esc(href) + '#plan">7 天弱项计划</a>' +
      '    <a class="fbtn ghost sm" href="' + esc(href) + '#waitlist" data-guest>加入等待名单</a>' +
      '    <button type="button" class="fq-replay" data-fq-redo>重新摸底</button>' +
      "  </div>" +
      '  <p class="fs-note">六个维度都由本次 15 道客观题实测得出。口语和写作需要开口和动笔，摸底里不测——进入应用后可以单独加测。</p>' +
      "</div>";
    const radarHost = host.querySelector(".fs-radar");
    if (radarHost) {
      const ctl = createRadar(radarHost, { example: false });
      ctl.update(result.ability, result.measured, { final: true, result: result });
    }
    const redo = host.querySelector("[data-fq-redo]");
    if (redo) redo.onclick = () => {
      host.innerHTML = "";
      const next = Object.assign({}, opts.quizOpts || {});
      next.session = null;
      next.fresh = true;
      try { sessionStorage.removeItem("lingguang.diag.done"); } catch (e) {}
      if (next.radarHost) next.radarHost.innerHTML = "";
      mountQuiz(host, next);
    };
  }

  /* ---------- 7 天计划（预览版，进入应用后重排） ---------- */
  function planFor(result) {
    const focus = (result.focus || []).slice(0, 2);
    while (focus.length < 2) focus.push(focus[0] || "vocab");
    const [a, b] = focus;
    const pick = (primary, alt) => {
      const out = [];
      [primary, alt, "vocab", "verb", "listening", "reading"].forEach(k => {
        if (k && out.indexOf(k) === -1) out.push(k);
      });
      return out.slice(0, 2).map(k => TASK[k]);
    };
    const days = [
      { label: "第 1 天", tasks: pick(a, "vocab") },
      { label: "第 2 天", tasks: pick(b, "verb") },
      { label: "第 3 天", tasks: pick(a, "listening") },
      { label: "第 4 天", tasks: pick(b, "reading") },
      { label: "第 5 天", tasks: pick(a, b) },
      { label: "第 6 天", tasks: [TASK.speaking, TASK.writing], note: "口语 / 写作加测" },
      { label: "第 7 天", tasks: ["本周错题重练 10 分钟", "复盘并生成下周计划 5 分钟"] }
    ];
    days.forEach((d, i) => {
      d.today = i === 0;
      d.min = i === 6 ? 15 : 20 + (i % 3) * 5;
    });
    return days;
  }

  function planHTML(result) {
    const days = planFor(result);
    return days.map(d =>
      '<div class="rp-day' + (d.today ? " today" : "") + '">' +
      "<h3>" + d.label + (d.today ? " · 今天" : "") + "</h3>" +
      "<ul>" + d.tasks.map(t => "<li>" + esc(t) + "</li>").join("") + "</ul>" +
      (d.note ? '<span class="min">' + esc(d.note) + "</span>" : "") +
      '<span class="min">约 ' + d.min + " 分钟</span>" +
      "</div>").join("");
  }

  /* ---------- 结果页转化区块（2026-12-08）：按规则聚合错题 → 今日 3 件事 ---------- */
  function ruleStats(result) {
    const byId = {};
    POOL.forEach(q => { byId[q.id] = q; });
    const map = {};
    (result.answers || []).forEach(a => {
      const q = byId[a.id];
      if (!q || !q.rule) return;
      const k = q.dim + "|" + q.rule;
      if (!map[k]) map[k] = { rule: q.rule, dim: q.dim, wrong: 0, total: 0, sample: null };
      map[k].total += 1;
      if (!a.ok) { map[k].wrong += 1; if (!map[k].sample) map[k].sample = q; }
    });
    return Object.keys(map).map(k => map[k]).filter(x => x.wrong > 0)
      .sort((a, b) => (b.wrong - a.wrong) || (b.total - a.total) || (a.rule < b.rule ? -1 : 1));
  }

  function summaryHTML(result) {
    const focus = (result.focus || []).slice(0, 2);
    const stats = ruleStats(result);
    const first = stats[0];
    const today = first ? "「" + first.rule + "」· " + (TASK[first.dim] || "")
      : (focus[0] ? TASK[focus[0]] : TASK.vocab);
    return '<div class="rp-summary">' +
      '<div class="box"><b>起点倾向</b><span>' + esc(result.level) + " · 正确率 " +
      (result.acc == null ? "—" : result.acc + "%") + "</span></div>" +
      '<div class="box"><b>最需优先</b><span>' +
      focus.map(k => DIM_LABEL[k] + " · 约 " + Math.round(result.ability[k])).join(" / ") + "</span></div>" +
      '<div class="box"><b>今天先练</b><span>' + esc(today) + "</span></div>" +
      "</div>";
  }

  function attributionHTML(result) {
    const stats = ruleStats(result);
    if (!stats.length) {
      return '<section class="rp-sec" id="attribution">' +
        '<p class="fkicker">错题归因</p>' +
        '<h2 class="fh2">这次没有错题，规则层面没有要补的洞</h2>' +
        '<p class="fsub">应用里仍会把每次练习的错句按规则归因，反复错的规则会自己浮出来。</p>' +
        "</section>";
    }
    const rows = stats.slice(0, 4).map(s => {
      const why = s.sample ? s.sample.why : "";
      return '<div class="row">' +
        '<div class="head"><b>' + esc(s.rule) + "</b>" +
        '<span class="cnt">' + s.wrong + " / " + s.total + " 题错 · " + DIM_LABEL[s.dim] + "</span></div>" +
        '<p class="why">' + esc(why) + "</p>" +
        "</div>";
    }).join("");
    const more = stats.length > 4 ? '<p class="fnote">另有 ' + (stats.length - 4) + " 条规则也错了 1 题，进入应用后会一起进错题本。</p>" : "";
    return '<section class="rp-sec" id="attribution">' +
      '<p class="fkicker">错题归因</p>' +
      '<h2 class="fh2">错的不只是这几道题，是这几条规则</h2>' +
      '<p class="fsub">按规则聚合本次答错的题：同一规则错得越多，越该先补。句子里错在哪、为什么错，下面逐条写清楚。</p>' +
      '<div class="rp-rules">' + rows + "</div>" + more +
      "</section>";
  }

  function todayHTML(result) {
    const stats = ruleStats(result);
    const focus = (result.focus || [])[0];
    const items = [];
    if (stats[0]) items.push({ act: "「" + stats[0].rule + "」· " + (TASK[stats[0].dim] || ""),
      why: "本次 " + stats[0].wrong + " / " + stats[0].total + " 题错", min: 10 });
    if (stats[1]) items.push({ act: "「" + stats[1].rule + "」· " + (TASK[stats[1].dim] || ""),
      why: "本次 " + stats[1].wrong + " / " + stats[1].total + " 题错", min: 8 });
    else if (focus) items.push({ act: TASK[focus], why: "本次最弱维度", min: 10 });
    items.push({ act: "把这两类错句抄进错题本，按 D+1 / D+3 / D+7 复习", why: "应用内自动排期", min: 5 });
    const cards = items.slice(0, 3).map((it, i) =>
      '<div class="rp-today-card"><span class="n">0' + (i + 1) + "</span><b>" + esc(it.act) + "</b>" +
      '<span class="why">' + esc(it.why) + " · 约 " + it.min + " 分钟</span></div>").join("");
    return '<section class="rp-sec" id="today">' +
      '<p class="fkicker">今天先练什么</p>' +
      '<h2 class="fh2">三件事，按你刚才的错题排的</h2>' +
      '<p class="fsub">不是笼统的「练语法」：每条都对着本次答错的具体规则，进入应用后按同一套画像继续。</p>' +
      '<div class="rp-today">' + cards + "</div>" +
      "</section>";
  }

  /* ---------- 完整报告（result.html） ---------- */
  function describeAnswer(q, picked) {
    if (!q) return { q: "", right: "", picked: "" };
    if (q.kind === "token") {
      return { q: q.tokens.join(" "), right: q.fix, picked: picked >= 0 ? q.tokens[picked] : "（未找出）" };
    }
    return { q: q.q, right: q.opts[q.a], picked: picked >= 0 ? q.opts[picked] : "（未作答）" };
  }

  function wrongJourneyHTML(result) {
    const byId = {};
    POOL.forEach(q => { byId[q.id] = q; });
    const wrong = (result.answers || []).filter(a => !a.ok).slice(0, 3);
    if (!wrong.length) {
      return '<div class="fcard"><p style="margin:0;font-size:14px;line-height:1.8">这次没有错题。任何一条错题在灵光里都会走同一条闭环：' +
        "识别错误类型 → 给出规则解释 → 写入能力画像 → 自动生成强化练习 → 在快遗忘前排入复习日历。</p></div>";
    }
    return '<div class="rp-wrong">' + wrong.map(a => {
      const q = byId[a.id];
      const d = describeAnswer(q, a.picked);
      return '<div class="item">' +
        '<p class="q">' + esc(d.q) + "</p>" +
        '<p class="fix">✓ ' + esc(d.right) + "</p>" +
        '<p class="why">' + esc(q ? q.why : "") + "</p>" +
        '<div class="journey">在应用里，这条错题会：写入能力画像（' + esc(q ? DIM_LABEL[q.dim] : "") + "）→ 自动生成 3 道同类练习 → 按遗忘曲线排入复习（D+1 / D+3 / D+7）。</div>" +
        "</div>";
    }).join("") + "</div>";
  }

  function legacyNoticeHTML(result) {
    return '<div class="rp-empty"><div class="big" aria-hidden="true">◐</div>' +
      '<h1 class="fh1">画像已升级为六维</h1>' +
      '<p class="fsub" style="margin-inline:auto">六维从「听说读写 + 词汇语法」改为词汇、格与冠词、动词与时态、语序、阅读、听力——六个维度全部由客观题实测。' +
      "你之前的结果是旧版四维结构，重新做一遍 15 题摸底（约 4 分钟）就能看到新画像。" +
      (result && result.level ? "旧结果：起点估计 " + esc(result.level) + (result.acc != null ? " · 正确率 " + result.acc + "%" : "") + "。" : "") +
      "</p>" +
      '<div class="frow" style="justify-content:center">' +
      '<a class="fbtn primary" href="diagnostic.html">重新做 15 题摸底</a>' +
      '<a class="fbtn ghost" href="methodology.html">先看方法与来源</a>' +
      "</div></div>";
  }

  function renderReport(host, result) {
    if (!result || result.legacy) { host.innerHTML = legacyNoticeHTML(result); return; }
    const dims = result.measured.map(k => {
      const v = Math.round(result.ability[k] || 0);
      const cell = result.by && result.by[k] ? result.by[k] : null;
      const detail = cell ? cell.ok + "/" + cell.n + " 题 · 约 " + v : "约 " + v;
      return '<div class="rp-dim"><span class="name">' + DIM_LABEL[k] + '</span><div class="bar"><i style="width:' + v + '%"></i></div><span class="val">' + detail + "</span></div>";
    }).join("");

    host.innerHTML =
      '<p class="fkicker">你的德语能力画像</p>' +
      '<h1 class="fh1">' + esc(result.level) + " 起点 · 正确率 " + (result.acc == null ? "—" : result.acc + "%") + "</h1>" +
      '<p class="fsub">基于 ' + fmtDate(result.at) + " 的起点摸底" + (result.durationMs ? "（用时 " + fmtDur(result.durationMs) + "）" : "") +
      "。六个维度全部实测；结果只保存在本机浏览器。</p>" +
      summaryHTML(result) +
      '<div class="rp-hero">' +
      '  <div class="fcard"><div class="rp-radar"></div><p class="fmuted" style="text-align:center">六个维度都由本次 15 道客观题实测得出。口语和写作需要开口和动笔，摸底里不测——进入应用后可以单独加测。</p></div>' +
      "  <div>" +
      '    <div class="rp-sum">' +
      '      <div class="box"><b>最强项</b><span>' + (result.acc === 0 ? "暂无明显强项" : result.strongest ? DIM_LABEL[result.strongest] + " · 约 " + Math.round(result.ability[result.strongest]) : "—") + "</span></div>" +
      result.focus.map((k, i) => {
        const keep = result.focusKind && result.focusKind[k] === "keep";
        return '<div class="box"><b>' + (keep ? "建议巩固" : "建议优先") + " " + (i + 1) + '</b><span>' + DIM_LABEL[k] + " · 约 " + Math.round(result.ability[k]) + "</span></div>";
      }).join("") +
      "    </div>" +
      '    <div class="rp-dims">' + dims + "</div>" +
      '    <p class="fmuted" style="margin-top:10px">15 道客观题最高只能估到 B1；已有 B2/C1 基础可在应用内直接调整起点，无需重做。</p>' +
      '    <div class="frow" style="margin-top:14px">' +
      '      <a class="fbtn primary" href="#today">今天先练什么 →</a>' +
      '      <a class="fbtn ghost" href="index.html" data-authed>在应用里继续</a>' +
      '      <a class="fbtn ghost" href="#waitlist" data-guest>加入等待名单</a>' +
      '      <a class="fbtn ghost" href="diagnostic.html">重新摸底</a>' +
      "    </div>" +
      '    <p class="fnote" data-guest>摸底结果只保存在本机；进入应用需账号（当前邀请制，可在下方加入等待名单），账号用于跨设备同步与云备份。</p>' +
      '    <p class="fnote" data-authed>摸底结果只保存在本机；进入应用后会同步到你的账号。</p>' +
      "  </div>" +
      "</div>" +
      attributionHTML(result) +
      todayHTML(result) +
      '<section class="rp-sec" id="plan">' +
      '  <p class="fkicker">未来 7 天</p>' +
      '  <h2 class="fh2">按你的实测画像排好的预览计划</h2>' +
      '  <p class="fsub">进入应用后，这份排期会按你的真实答题、到期复习量和考试日期重排；这里先给出可预期的节奏。</p>' +
      '  <div class="rp-plan">' + planHTML(result) + "</div>" +
      '  <p class="fnote">预览版计划基于本次摸底的两个优先弱项生成，不是承诺，也不替代应用内的自适应调度。</p>' +
      '  <div class="frow" style="margin-top:14px">' +
      '    <a class="fbtn primary" href="index.html" data-authed>进入应用生成正式计划 →</a>' +
      '    <a class="fbtn ghost" href="#waitlist" data-guest>应用开放时通知我 ↑</a>' +
      "  </div>" +
      "</section>" +
      '<section class="rp-sec">' +
      '  <div class="fcard">' +
      '    <p class="fkicker" style="margin-bottom:6px">Beta 说明</p>' +
      '    <p style="margin:0;font-size:14px;line-height:1.85">灵光 Lingguang 目前处于 Beta 阶段，起点摸底与核心学习模块开放使用。' +
      "本站不写虚构好评与使用人数：所有规模数字来自项目内置内容与自动化测试，算法与语料出处见「方法与来源」。</p>" +
      '    <div class="frow" style="margin-top:14px">' +
      '      <a class="fbtn ghost sm" href="methodology.html">方法与来源</a>' +
      '      <button type="button" class="fbtn ghost sm" data-fq-download>下载本次结果（JSON）</button>' +
      '      <a class="fbtn ghost sm" href="landing.html">返回首页</a>' +
      "    </div>" +
      "  </div>" +
      "</section>" +
      waitlistHTML();

    const radarHost = host.querySelector(".rp-radar");
    const ctl = createRadar(radarHost, { example: false });
    ctl.update(result.ability, result.measured, { final: true, result: result });
    const dl = host.querySelector("[data-fq-download]");
    if (dl) dl.onclick = () => download(result);
    mountWaitlist(host.querySelector("[data-wl]"));
  }

  function download(result) {
    try {
      const payload = {
        app: "Lingguang", kind: "diagnostic", version: VERSION, at: new Date(result.at).toISOString(),
        level: result.level, accuracy: result.acc, dailyMinutes: result.min,
        ability: result.ability, measured: result.measured, dims: result.by,
        strongest: result.strongest, focus: result.focus, answers: result.answers,
        seed: result.seed, ids: result.ids
      };
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "lingguang-diagnostic-" + new Date(result.at).toISOString().slice(0, 10) + ".json";
      document.body.appendChild(a);
      a.click();
      setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    } catch (e) { /* 下载失败不影响页面 */ }
  }

  /* ---------- 等待名单（结果页） ---------- */
  const LS_WAITLIST = "lingguang.waitlist";
  const WL_EMAIL_RE = /^[A-Za-z0-9][A-Za-z0-9._%+\-]{0,63}@(?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}$/;
  const WL_TEXT = {
    off: "当前打开的是离线或纯静态版本，没有连接等待名单服务，所以这里不收集邮箱。在线站点的结果页可以登记。",
    joined: "已加入等待名单。应用开放时会给你留的邮箱发一次通知。",
    exists: "这个邮箱已经在等待名单里了，不需要重复提交。",
    invalid: "邮箱格式不对，请检查后再提交。邮箱没有被保存。",
    busy: "提交太频繁，请 10 分钟后再试。邮箱没有被保存。",
    fail: "提交失败，邮箱没有被保存。请稍后再试。",
    left: "已退出等待名单，邮箱已从名单里删除。",
    leaveFail: "没有成功，请稍后再点一次。你仍在等待名单里。"
  };

  function mountWaitlist(host) {
    if (!host) return null;
    const online = /^https?:$/.test(location.protocol);
    let probed = null;
    const post = (path, body) => fetch(path, {
      method: "POST", credentials: "omit",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
    });

    function showOff() {
      host.dataset.wlState = "off";
      host.innerHTML = '<p class="wl-off">' + esc(WL_TEXT.off) + "</p>";
    }

    if (online && navigator.onLine === false) { showOff(); return null; }

    function showJoined(saved) {
      host.dataset.wlState = "joined";
      host.innerHTML =
        '<div class="wl-joined"><span><b aria-hidden="true">✓</b> ' + esc(WL_TEXT.joined) +
        (saved && saved.at ? "（登记于 " + esc(fmtDate(saved.at)) + "）" : "") + "</span>" +
        '<button type="button" class="fq-replay" data-wl-leave>退出等待名单</button></div>' +
        '<p class="wl-msg" role="status" aria-live="polite"></p>';
      const btn = host.querySelector("[data-wl-leave]");
      const msg = host.querySelector(".wl-msg");
      btn.onclick = () => {
        if (!online) { msg.className = "wl-msg bad"; msg.textContent = "退出等待名单需要在线打开本站。"; return; }
        btn.disabled = true;
        post("/api/waitlist/unsubscribe", { token: saved.token })
          .then(r => r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)))
          .then(() => {
            removeKey(LS_WAITLIST);
            showForm({ cls: "ok", text: WL_TEXT.left });
          })
          .catch(() => { btn.disabled = false; msg.className = "wl-msg bad"; msg.textContent = WL_TEXT.leaveFail; });
      };
    }

    function showForm(note) {
      host.dataset.wlState = "form";
      host.innerHTML =
        '<form class="wl-form" novalidate>' +
        '<label class="fsr" for="wlEmail">邮箱</label>' +
        '<input id="wlEmail" name="email" type="email" inputmode="email" autocomplete="email" maxlength="254" placeholder="you@example.com">' +
        '<button type="submit" class="fbtn primary">加入等待名单</button>' +
        "</form>" +
        '<p class="wl-msg" role="status" aria-live="polite"></p>';
      const form = host.querySelector("form");
      const input = host.querySelector("input");
      const btn = host.querySelector("button");
      const msg = host.querySelector(".wl-msg");
      const say = (cls, text) => { msg.className = "wl-msg " + cls; msg.textContent = text; host.dataset.wlState = cls || "sending"; };
      if (note) { msg.className = "wl-msg " + note.cls; msg.textContent = note.text; }

      input.addEventListener("focus", () => {
        if (probed !== null) return;
        probed = true;
        fetch("/api/health", { credentials: "omit" })
          .then(r => (r.ok && /json/i.test(r.headers.get("content-type") || "")) ? r.json() : Promise.reject(new Error("no backend")))
          .then(j => { if (!j || j.ok !== true) throw new Error("unhealthy"); })
          .catch(() => { probed = false; showOff(); });
      }, { once: true });

      form.addEventListener("submit", ev => {
        ev.preventDefault();
        const email = String(input.value || "").trim().toLowerCase();
        if (email.length > 254 || !WL_EMAIL_RE.test(email)) { say("bad", WL_TEXT.invalid); input.focus(); return; }
        btn.disabled = true;
        say("", "正在提交…");
        post("/api/waitlist", { email })
          .then(r => {
            if (r.status === 404 || r.status === 405 || r.status === 501) { probed = false; showOff(); return null; }
            if (r.status === 400) { say("bad", WL_TEXT.invalid); return null; }
            if (r.status === 429) { say("bad", WL_TEXT.busy); return null; }
            if (!r.ok) { say("bad", WL_TEXT.fail); return null; }
            return r.json();
          })
          .then(j => {
            if (!j) return;
            if (j.status === "exists") { say("dup", WL_TEXT.exists); return; }
            if (j.status === "joined" && j.token) {
              const saved = { token: String(j.token), at: Date.now() };
              writeJSON(LS_WAITLIST, saved);
              showJoined(saved);
              return;
            }
            say("bad", WL_TEXT.fail);
          })
          .catch(() => { say("bad", WL_TEXT.fail); })
          .then(() => { if (btn.isConnected) btn.disabled = false; });
      });
    }

    const saved = readJSON(LS_WAITLIST);
    if (saved && typeof saved === "object" && typeof saved.token === "string" && saved.token) showJoined(saved);
    else if (!online) showOff();
    else showForm(null);
    return { state: () => host.dataset.wlState };
  }

  function waitlistHTML() {
    return '<section class="rp-sec" id="waitlist">' +
      '  <div class="fcard wl">' +
      '    <h2 class="fh2">你的 7 天弱项计划已生成</h2>' +
      '    <div data-authed><a class="fbtn primary" href="index.html">进入 7 天计划 →</a></div>' +
      "    <div data-guest>" +
      '      <p class="wl-have"><a class="flink" href="index.html">已有账号？登录后进入 7 天计划</a></p>' +
      '      <div class="wl-or" aria-hidden="true"><span>或</span></div>' +
      '      <p class="wl-lead">应用目前是邀请制。留个邮箱，开放时第一批通知你。</p>' +
      "      <div data-wl></div>" +
      '      <p class="fnote wl-privacy">只用于发送开放通知，不做其他用途，随时可退订。你的摸底结果仍然保存在本机，不会随邮箱一起上传。</p>' +
      "    </div>" +
      "  </div>" +
      "</section>";
  }

  /* ---------- 登录态条件渲染 ---------- */
  function setAuthed(on) {
    try { document.documentElement.classList.toggle("is-authed", !!on); } catch (e) { /* 忽略 */ }
  }
  function applyAuthState(root) {
    const scope = root || document;
    let authed = false;
    try { authed = !!localStorage.getItem("lingguang.acct"); } catch (e) { authed = false; }
    setAuthed(authed);
    const targets = scope.querySelectorAll("[data-auth-login]");
    if (!authed) return Promise.resolve(false);
    targets.forEach(el => {
      if (el.dataset.guestText == null) {
        el.dataset.guestText = el.textContent;
        el.dataset.guestHref = el.getAttribute("href") || "index.html";
      }
      el.setAttribute("href", "index.html");
      el.textContent = "进入应用";
      el.classList.add("auth-user");
    });
    function revert() {
      setAuthed(false);
      targets.forEach(el => {
        el.textContent = el.dataset.guestText || el.textContent;
        el.setAttribute("href", el.dataset.guestHref || "index.html");
        el.classList.remove("auth-user");
        el.removeAttribute("title");
      });
    }
    if (!/^https?:$/.test(location.protocol)) return Promise.resolve(false);
    try {
      return fetch("/api/auth/me", { credentials: "same-origin" })
        .then(r => (r.ok && /json/i.test(r.headers.get("content-type") || "")) ? r.json() : null)
        .then(j => {
          if (j && j.authenticated === false) { revert(); return false; }
          const name = j && j.authenticated && j.username ? String(j.username) : "";
          if (name) targets.forEach(el => { el.textContent = name; el.title = "进入应用"; });
          return !!name;
        })
        .catch(() => false);
    } catch (e) { return Promise.resolve(false); }
  }

  LD.VERSION = VERSION;
  LD.DIMS = DIMS;
  LD.PLAN = PLAN;
  LD.TOTAL = TOTAL;
  LD.POOL = POOL;
  LD.EXAMPLE = EXAMPLE;
  LD.draw = draw;
  LD.questionsByIds = questionsByIds;
  LD.optionOrder = optionOrder;
  LD.readSession = readSession;
  LD.sessions = { start: startSession, read: readSession, ensure: ensureSession, clear: clearSession };
  LD.score = score;
  LD.appAbility = appAbility;
  LD.save = save;
  LD.load = load;
  LD.planFor = planFor;
  LD.mountQuiz = mountQuiz;
  LD.mountWaitlist = mountWaitlist;
  LD.createRadar = createRadar;
  LD.renderSummary = renderSummary;
  LD.renderReport = renderReport;
  LD.applyAuthState = applyAuthState;
})();
