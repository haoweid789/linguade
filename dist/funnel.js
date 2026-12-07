/* Lingguang · 免登录诊断漏斗（landing / diagnostic / result 共用）
   设计原则：
   - 只测能测的：词汇/语法/听力/阅读实测；口语/写作明确标“待测”，不估假分。
   - 结果先给、进入应用需账号：全部结果只写本机 localStorage（lingguang.v1 / lingguang.diag），
     与 src/store.js 的 DEF/migrate 兼容，进入应用后同一浏览器可直接继承。
   - 零外部请求：题目、录音（Tatoeba CC BY 2.0 FR，逐条署名）都在站内。 */
(function () {
  "use strict";
  const LD = (window.LD_FUNNEL = window.LD_FUNNEL || {});
  const LS_STATE = "lingguang.v1";
  const LS_DIAG = "lingguang.diag";
  const SVGNS = "http://www.w3.org/2000/svg";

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
        if (localStorage.getItem(nk) == null) localStorage.setItem(nk, localStorage.getItem(k));
      });
    } catch (e) { /* 隐私模式/配额不足：readJSON 仍可直接读新键 */ }
  })();

  const DIMS = [
    { key: "vocab", label: "词汇" },
    { key: "grammar", label: "语法" },
    { key: "listening", label: "听力" },
    { key: "speaking", label: "口语" },
    { key: "reading", label: "阅读" },
    { key: "writing", label: "写作" }
  ];
  const DIM_LABEL = {};
  DIMS.forEach(d => { DIM_LABEL[d.key] = d.label; });
  const LABEL_KEY = {};
  DIMS.forEach(d => { LABEL_KEY[d.label] = d.key; });
  /* 示例画像 = app 的默认能力初值；答题前用它画半透明底图，绝不冒充实测 */
  const EXAMPLE = { vocab: 50, grammar: 50, listening: 40, speaking: 40, reading: 50, writing: 45 };

  const QUESTIONS = [
    {
      id: "f1", dim: "grammar", kind: "token", tag: "5 秒找错",
      prompt: "点一下你认为有错的那个词",
      tokens: ["Ich", "habe", "nach", "Berlin", "gefahren."],
      bad: [1],
      fix: "Ich bin nach Berlin gefahren.",
      why: "fahren 表示位置移动，完成时助动词用 sein（bin），不用 haben。"
    },
    {
      id: "f2", dim: "grammar", kind: "mcq",
      q: "哪一句的语序是正确的？",
      opts: ["Weil ich habe keine Zeit.", "Weil ich keine Zeit habe.", "Weil keine Zeit ich habe.", "Weil keine Zeit habe ich."],
      a: 1,
      why: "weil 引导的从句里，变位动词必须放在句末：…, weil ich keine Zeit habe."
    },
    {
      id: "f3", dim: "grammar", kind: "mcq",
      q: "Ich interessiere mich ______ Geschichte.",
      opts: ["für", "auf", "an", "über"], a: 0,
      why: "sich interessieren für + 第四格，是固定搭配。"
    },
    {
      id: "f4", dim: "grammar", kind: "mcq",
      q: "Er wohnt ______ einem kleinen Zimmer.",
      opts: ["in", "in dem", "im", "in der"], a: 0,
      why: "表示静态位置用 in + 第三格；中性名词 Zimmer 的第三格是 einem。"
    },
    {
      id: "f5", dim: "vocab", kind: "mcq",
      q: "选出「注册入学」的正确名词",
      opts: ["die Immatrikulation", "der Immatrikulation", "die Immatrikulate", "das Immatrikulation"], a: 0,
      why: "-tion 结尾的外来名词多为阴性：die Immatrikulation。"
    },
    {
      id: "f6", dim: "vocab", kind: "mcq",
      q: "选出「申请截止日期」的正确说法",
      opts: ["die Bewerbungsfrist", "der Bewerbungstermin", "die Bewerbungzeit", "das Bewerbungsdatum"], a: 0,
      why: "Frist 表示期限、截止日：die Bewerbungsfrist。"
    },
    {
      id: "f7", dim: "vocab", kind: "mcq",
      q: "选出「保证金账户」对应的德语词",
      opts: ["das Sperrkonto", "die Sperrung", "der Sperrmüll", "das Kontobuch"], a: 0,
      why: "Sperrkonto 是留德签证要求的保证金账户，APS / 签证高频词。"
    },
    {
      id: "f8", dim: "reading", kind: "mcq",
      q: "Dieses Modul ist eine Pflichtveranstaltung. —— 句意是？",
      opts: ["这门课可以自行选择", "这门课是必修课", "这门课已经取消", "这门课需要补考"], a: 1,
      why: "Pflicht = 义务、必修；Wahl = 选择。Pflichtfach 必修课 / Wahlfach 选修课。"
    },
    {
      id: "f9", dim: "reading", kind: "mcq",
      q: "Die Anmeldung ist nur bis zum 15. März möglich. —— 最晚什么时候可以报名？",
      opts: ["3 月 15 日", "3 月 1 日", "随时都可以", "3 月 25 日"], a: 0,
      why: "bis zum 15. März = 截止到 3 月 15 日；nur … möglich 表示仅此之前有效。"
    },
    {
      id: "f10", dim: "listening", kind: "audio",
      q: "听录音，选出你听到的句子",
      audio: "audio/795008.mp3",
      attrib: "录音：Tatoeba #795008 · 朗读 Espi · CC BY 2.0 FR",
      opts: ["Ich studiere Englisch.", "Ich studiere Deutsch.", "Ich studiere Musik.", "Ich studiere Jura."], a: 0,
      why: "录音说的是 Ich studiere Englisch.（我学英语）。注意 studieren 与学科名词的搭配。"
    },
    {
      id: "f11", dim: "vocab", kind: "mcq",
      q: "「录取通知书」对应的德语词是？",
      opts: ["die Zulassung", "der Zulassungsbescheid", "die Bewerbung", "das Visum"], a: 1,
      why: "Zulassungsbescheid = 录取通知书（Bescheid = 正式通知/决定）；Zulassung 是录取本身，Bewerbung 是申请，Visum 是签证。"
    },
    {
      id: "f12", dim: "reading", kind: "mcq",
      q: "„Die Vorlesung fällt am Freitag aus, weil der Dozent krank ist.“ —— 这句话的意思是？",
      opts: ["周五的课改到下周", "周五停课，因为老师生病了", "周五的课提前到上午", "周五的课由助教代上"], a: 1,
      why: "ausfallen = 取消（课程）；weil 表明原因：老师生病。改期是 verschieben，提前是 vorverlegen，都没出现。"
    },
    {
      id: "f13", dim: "reading", kind: "mcq",
      q: "„Bitte bringen Sie zur Immatrikulation Ihren Pass und das Foto mit.“ —— 办理注册时需要带什么？",
      opts: ["只需要护照", "护照和照片", "只需要照片", "什么都不用带"], a: 1,
      why: "und 连接两样东西：Pass（护照）和 Foto（照片）都要带。nur 只…时才可省略另一项。"
    },
    {
      id: "f14", dim: "listening", kind: "audio",
      q: "听录音，选出你听到的句子",
      audio: "audio/798519.mp3",
      attrib: "录音：Tatoeba #798519 · 朗读 Esperantostern · CC BY 2.0 FR",
      opts: ["Ich lerne Koreanisch.", "Ich lehre Koreanisch.", "Ich lerne Chinesisch.", "Ich spreche Koreanisch."], a: 0,
      why: "录音说的是 Ich lerne Koreanisch.（我学韩语）。lernen 是学习（自己学），lehren 才是教别人，注意词形只差一个字母。"
    },
    {
      id: "f15", dim: "listening", kind: "audio",
      q: "听录音，选出你听到的问题",
      audio: "audio/926069.mp3",
      attrib: "录音：Tatoeba #926069 · 朗读 Sudajaengi · CC BY 2.0 FR",
      opts: ["Sind sie befreundet?", "Sind sie verheiratet?", "Ist sie befreundet?", "Seid ihr befreundet?"], a: 0,
      why: "录音问的是 Sind sie befreundet?（他们是朋友吗？）。befreundet 是朋友（形容词），与 verheiratet（已婚）发音完全不同。"
    }
  ];

  const TASK = {
    vocab: "生词卡 10 分钟（到期词优先）",
    grammar: "句法纠错 10 分钟（含规则讲解）",
    listening: "听写 1 组（真人录音逐句对齐）",
    reading: "分级阅读 1 篇 + 3 题",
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

  /* ---------- 评分与落盘 ---------- */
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
      if (!cell.n) return;
      /* 先验收缩：(对+1)/(n+2)，1 道听力题不会直接变成 0 或 100 */
      ability[k] = clamp(Math.round((cell.ok + 1) / (cell.n + 2) * 100), 5, 95);
    });
    const totalOk = (answers || []).filter(a => a.ok).length;
    /* 等权计分：每个实测维度占同等权重，不再按题数计（避免语法 4 题主导总分） */
    const measuredCells = Object.keys(by).filter(k => by[k].n > 0);
    const weightedAcc = measuredCells.length
      ? Math.round(measuredCells.reduce((s, k) => s + by[k].ok / by[k].n, 0) / measuredCells.length * 100)
      : 0;
    const acc = weightedAcc;
    const level = acc >= 80 ? "B1" : acc >= 60 ? "A2" : "A1";
    const min = acc >= 70 ? 45 : acc >= 50 ? 35 : 25;
    const measured = Object.keys(by).filter(k => by[k].n > 0);
    const rate = k => by[k].ok / by[k].n;
    const val = k => ability[k] || 0;
    const order = k => DIMS.findIndex(d => d.key === k);
    const ranked = measured.slice().sort((a, b) => val(a) - val(b) || rate(a) - rate(b) || order(a) - order(b));
    /* 优先补：先取“做错过”的维度；全对时退化为样本最少/估计最低的维度，标为“建议巩固” */
    const weak = ranked.filter(k => by[k].ok < by[k].n);
    const keep = ranked.filter(k => by[k].ok >= by[k].n);
    const focus = weak.concat(keep).slice(0, 2);
    const focusKind = {};
    focus.forEach(k => { focusKind[k] = by[k].ok < by[k].n ? "weak" : "keep"; });
    return {
      answers: (answers || []).slice(),
      by, ability, acc, level, min,
      measured,
      strongest: ranked.length ? ranked[ranked.length - 1] : null,
      focus, focusKind,
      durationMs: +durationMs || 0,
      at: Date.now()
    };
  }

  function save(result) {
    const diagOk = writeJSON(LS_DIAG, {
      level: result.level, acc: result.acc, min: result.min,
      focus: result.focus.map(k => DIM_LABEL[k]),
      t: result.at, funnel: true, dims: result.by,
      answers: result.answers.map(a => ({ id: a.id, ok: a.ok, picked: a.picked })),
      strongest: result.strongest, durationMs: result.durationMs
    });
    const s = readJSON(LS_STATE) && typeof readJSON(LS_STATE) === "object" ? readJSON(LS_STATE) : {};
    const hadDaily = !!(s.profile && typeof s.profile === "object" && Number.isFinite(+s.profile.dailyMin));
    s.version = 4;
    s.diagnosed = true;
    s.ability = Object.assign({}, EXAMPLE, s.ability && typeof s.ability === "object" ? s.ability : {}, result.ability);
    s.abilityAt = Object.assign({}, s.abilityAt && typeof s.abilityAt === "object" ? s.abilityAt : {});
    result.measured.forEach(k => { s.abilityAt[k] = result.at; });
    s.profile = Object.assign(
      { name: "学习者", exam: "TestDaF", level: "B1", levelTouched: false, dailyMin: 30, lang: "bilingual", examDate: "" },
      s.profile && typeof s.profile === "object" ? s.profile : {}
    );
    if (!s.profile.levelTouched) s.profile.level = result.level;
    /* 老用户已设过每日目标：诊断只给建议，不覆盖 */
    if (!hadDaily) s.profile.dailyMin = result.min;
    s.updatedAt = result.at;
    /* 两处写入都成功才算已保存；任一失败（隐私模式/配额）都向调用方报错，不谎报成功 */
    return writeJSON(LS_STATE, s) && diagOk;
  }

  /* 读取已有结果：funnel = 本页诊断；app = 应用内入学诊断（只有 3 维） */
  function load() {
    const state = readJSON(LS_STATE);
    const diag = readJSON(LS_DIAG);
    if (!state || !state.diagnosed) return null;
    const ability = Object.assign({}, EXAMPLE, state.ability && typeof state.ability === "object" ? state.ability : {});
    const isFunnel = !!(diag && diag.funnel && diag.dims);
    let measured, by = null, answers = null, strongest = null, focus = null, durationMs = 0;
    if (isFunnel) {
      by = diag.dims;
      measured = Object.keys(by).filter(k => by[k] && +by[k].n > 0);
      answers = Array.isArray(diag.answers) ? diag.answers : null;
      strongest = diag.strongest || null;
      focus = Array.isArray(diag.focus) ? diag.focus.map(l => LABEL_KEY[l]).filter(Boolean) : null;
      durationMs = +diag.durationMs || 0;
    } else {
      measured = ["vocab", "grammar", "reading"];
    }
    if (!focus || !focus.length) {
      const rate = k => {
        if (by && by[k]) return by[k].ok / Math.max(1, by[k].n);
        return (ability[k] || 0) / 100;
      };
      const ranked = measured.slice().sort((a, b) => rate(a) - rate(b));
      focus = ranked.slice(0, 2);
      if (!strongest) strongest = ranked[ranked.length - 1] || null;
    }
    const acc = diag && Number.isFinite(+diag.acc) ? +diag.acc : null;
    const level = (diag && diag.level) || state.profile && state.profile.level || "B1";
    const min = (diag && +diag.min) || state.profile && +state.profile.dailyMin || 30;
    const focusKind = {};
    if (by) focus.forEach(k => { if (by[k]) focusKind[k] = by[k].ok < by[k].n ? "weak" : "keep"; });
    return {
      source: isFunnel ? "funnel" : "app",
      at: (diag && +diag.t) || state.updatedAt || Date.now(),
      level, acc, min, ability, measured, by, answers,
      strongest, focus, focusKind, durationMs
    };
  }

  /* ---------- 雷达图 ---------- */
  function svgEl(tag, attrs) {
    const node = document.createElementNS(SVGNS, tag);
    Object.keys(attrs || {}).forEach(k => node.setAttribute(k, attrs[k]));
    return node;
  }

  function createRadar(host, opts) {
    opts = opts || {};
    const W = 300, H = 250, cx = 150, cy = 128, R = 82;
    const svg = svgEl("svg", { viewBox: "0 0 " + W + " " + H, class: "fr", role: "img" });
    if (opts.dark) svg.classList.add("fr-dark");
    svg.setAttribute("aria-label", "六维能力雷达图：词汇、语法、听力、口语、阅读、写作");
    const ang = i => -Math.PI / 2 + i * Math.PI * 2 / DIMS.length;
    const pt = (i, r) => [cx + Math.cos(ang(i)) * r, cy + Math.sin(ang(i)) * r];

    [0.25, 0.5, 0.75, 1].forEach(k => {
      const points = DIMS.map((_, i) => pt(i, R * k).join(",")).join(" ");
      svg.appendChild(svgEl("polygon", { points, class: "fr-grid" }));
    });
    const axisEls = {}, labelEls = {};
    DIMS.forEach((d, i) => {
      const p = pt(i, R);
      axisEls[d.key] = svgEl("line", { x1: cx, y1: cy, x2: p[0], y2: p[1], class: "fr-axis" });
      svg.appendChild(axisEls[d.key]);
      const lp = pt(i, R + 20);
      const label = svgEl("text", { x: lp[0], y: lp[1] + 4, "text-anchor": "middle", class: "fr-label" });
      label.textContent = d.label;
      svg.appendChild(label);
      labelEls[d.key] = label;
    });
    const examplePoly = svgEl("polygon", { class: "fr-example" });
    svg.appendChild(examplePoly);
    const shape = svgEl("polygon", { class: "fr-shape" });
    svg.appendChild(shape);
    const dots = svgEl("g");
    svg.appendChild(dots);
    host.innerHTML = "";
    host.appendChild(svg);

    let cur = Object.assign({}, EXAMPLE);
    let measured = new Set();
    let raf = 0;
    let showExample = opts.example !== false;

    function shapePoints(vals) {
      const pts = [];
      DIMS.forEach((d, i) => {
        if (!measured.has(d.key)) return;
        const v = clamp(vals[d.key] || 0, 0, 100) / 100;
        const p = pt(i, R * v);
        pts.push(p[0].toFixed(1) + "," + p[1].toFixed(1));
      });
      return pts.join(" ");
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
      DIMS.forEach((d, i) => {
        const isOn = measured.has(d.key);
        axisEls[d.key].setAttribute("class", "fr-axis" + (isOn ? "" : " untested"));
        labelEls[d.key].setAttribute("class", "fr-label" + (isOn ? "" : " untested"));
        if (isOn) {
          const p = pt(i, R * clamp(cur[d.key] || 0, 0, 100) / 100);
          dots.appendChild(svgEl("circle", { cx: p[0], cy: p[1], r: 3.4, class: "fr-dot" }));
          labelEls[d.key].textContent = d.label + " · " + Math.round(cur[d.key] || 0);
        } else {
          const p = pt(i, R * 0.5);
          dots.appendChild(svgEl("circle", { cx: p[0], cy: p[1], r: 2.6, class: "fr-untested-dot" }));
          labelEls[d.key].textContent = d.label + (measured.size ? " · 待测" : "");
        }
      });
    }
    function update(values, measuredList, o) {
      o = o || {};
      const next = Object.assign({}, EXAMPLE, values || {});
      measured = new Set(measuredList || []);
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

  /* ---------- 交互式诊断 ---------- */
  function mountQuiz(host, opts) {
    opts = opts || {};
    const compact = !!opts.compact;
    const startedAt = Date.now();
    const state = { idx: 0, answers: [], locked: false };
    const resultHref = opts.resultHref || "result.html";

    host.innerHTML =
      '<div class="fq">' +
      '  <div class="fq-head"><span class="fq-step"></span><span class="fq-meta">约 4 分钟<span data-guest> · 无需注册</span>（15 题）</span></div>' +
      '  <div class="fq-bar"><i></i></div>' +
      '  <div class="fq-body"></div>' +
      '  <div class="fq-fb" role="status" aria-live="polite"></div>' +
      '  <div class="fq-foot"><span class="fq-hint"></span><button type="button" class="fq-next" hidden></button></div>' +
      "</div>";
    let radarCtl = null;
    if (opts.radarHost) {
      radarCtl = createRadar(opts.radarHost, { example: true });
    } else if (opts.showRadar !== false) {
      const wrap = document.createElement("div");
      wrap.className = "fq-radar";
      wrap.innerHTML =
        '<div class="fq-radar-head"><b>能力画像</b><span class="fq-radar-note">示例 · 等待诊断</span></div>' +
        '<div class="fq-radar-box"></div>';
      host.appendChild(wrap);
      radarCtl = createRadar(wrap.querySelector(".fq-radar-box"), { example: true });
    }
    const note = host.querySelector(".fq-radar-note") || opts.radarNote || null;

    const elStep = host.querySelector(".fq-step");
    const elBar = host.querySelector(".fq-bar i");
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
          ? "实时画像 · 已答 " + state.answers.length + "/" + QUESTIONS.length
          : "示例 · 等待诊断";
      }
    }

    function renderQuestion() {
      const q = QUESTIONS[state.idx];
      state.locked = false;
      elStep.textContent = "诊断 " + (state.idx + 1) + "/" + QUESTIONS.length;
      elBar.style.width = Math.round((state.idx + 1) / QUESTIONS.length * 100) + "%";
      elFb.className = "fq-fb";
      elFb.textContent = q.kind === "token" ? "点一下你认为有错的那个词。" : q.kind === "audio" ? "先听录音，再选出你听到的句子。" : "选一个你认为正确的答案。";
      elHint.textContent = q.kind === "token" ? "第一次点对才算答对；点错会提示。" : "选完立即给出解释。";
      elNext.hidden = true;
      elNext.textContent = state.idx === QUESTIONS.length - 1 ? "查看六维报告" : "下一题";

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
        elBody.innerHTML =
          (q.kind === "audio"
            ? '<div class="fq-audio"><button type="button" class="fq-play">▶ 播放录音</button><span class="fq-hint">可以再听一遍</span></div>' +
              '<p class="fq-attrib">' + esc(q.attrib || "") + "</p>"
            : "") +
          '<p class="fq-q">' + esc(q.q) + "</p>" +
          '<div class="fq-opts" role="group" aria-label="选项"></div>';
        if (q.kind === "audio") bindAudio(q, elBody);
        const box = elBody.querySelector(".fq-opts");
        q.opts.forEach((opt, i) => {
          const b = document.createElement("button");
          b.type = "button";
          b.className = "fq-opt";
          b.innerHTML = '<span class="k">' + String.fromCharCode(65 + i) + "</span><span>" + esc(opt) + "</span>";
          b.onclick = () => pickOption(q, i, box);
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
      state.answers.push({ id: q.id, dim: q.dim, ok, picked, ms: Date.now() - startedAt });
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

    function pickOption(q, i, box) {
      if (state.locked) return;
      state.locked = true;
      const ok = i === q.a;
      Array.prototype.forEach.call(box.children, (c, k) => {
        c.disabled = true;
        if (k === q.a) c.classList.add("ok");
        if (k === i && !ok) c.classList.add("no");
      });
      elFb.className = "fq-fb " + (ok ? "good" : "bad");
      elFb.innerHTML = ok
        ? '<p class="fix">✓ 回答正确</p><p class="why">' + esc(q.why) + "</p>"
        : '<p class="fix" style="color:var(--danger)">✕ 正确答案：' + esc(q.opts[q.a]) + "</p><p class=\"why\">" + esc(q.why) + "</p>";
      record(q, ok, i);
    }

    elNext.onclick = () => {
      if (state.idx < QUESTIONS.length - 1) {
        state.idx++;
        renderQuestion();
      } else {
        finish();
      }
    };

    function finish() {
      const result = score(state.answers, Date.now() - startedAt);
      const saved = save(result);
      if (radarCtl) radarCtl.update(result.ability, result.measured, { final: true });
      if (note) note.textContent = "诊断画像 · 4 维实测 / 2 维待测";
      if (opts.onFinish) { opts.onFinish(result); return; }
      renderSummary(host, result, { compact, resultHref, quizOpts: opts, summaryRadar: opts.summaryRadar, storageOk: saved });
    }

    renderQuestion();
    return {
      redo() {
        state.idx = 0; state.answers = []; state.locked = false;
        host.innerHTML = "";
        mountQuiz(host, opts);
      }
    };
  }

  /* ---------- 摘要（首页 / 诊断完成态） ---------- */
  function chipHTML(result) {
    const parts = [];
    if (result.strongest) parts.push('<span class="fs-chip">最强 · ' + DIM_LABEL[result.strongest] + " 约 " + result.ability[result.strongest] + "</span>");
    result.focus.forEach(k => {
      if (k === result.strongest) return;
      const keep = result.focusKind && result.focusKind[k] === "keep";
      parts.push('<span class="fs-chip' + (keep ? "" : " warn") + '">' + (keep ? "建议巩固" : "优先补") + " · " + DIM_LABEL[k] + " 约 " + result.ability[k] + "</span>");
    });
    parts.push('<span class="fs-chip mute">口语待测</span><span class="fs-chip mute">写作待测</span>');
    return parts.join("");
  }

  function renderSummary(host, result, opts) {
    opts = opts || {};
    const href = opts.resultHref || "result.html";
    const showRadar = opts.summaryRadar !== false;
    const title = opts.saved ? "上次诊断" : "诊断完成";
    const sub = opts.saved
      ? "保存于 " + fmtDate(result.at) + " · 结果在本机" + (result.source === "app" ? "（来自应用内诊断）" : "")
      : "用时 " + fmtDur(result.durationMs) + " · " + (opts.storageOk === false ? "结果未能保存（浏览器存储不可用或已满）" : "结果已保存在本机");
    const line = result.acc === 100
      ? "本次全对：4 个实测维度都稳。优先加测口语与写作，并用 7 天计划巩固样本最少的维度。"
      : "起点估计 <b>" + esc(result.level) + "</b>（15 题最高估到 B1，维度等权计分）· 正确率 <b>" + result.acc + "%</b>。进入应用后，计划会按你的真实答题与遗忘曲线重排。";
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
      '    <a class="fbtn primary sm" href="' + esc(href) + '">查看完整六维报告</a>' +
      '    <a class="fbtn ghost sm" href="' + esc(href) + '#plan">7 天弱项计划</a>' +
      '    <button type="button" class="fq-replay" data-fq-redo>重新诊断</button>' +
      "  </div>" +
      '  <p class="fs-note">口语与写作需要开口/动笔，客观题测不了——进入应用后可加测（录音音素对齐 / 四维写作批改），不估假分。</p>' +
      "</div>";
    const radarHost = host.querySelector(".fs-radar");
    if (radarHost) {
      const ctl = createRadar(radarHost, { example: false });
      ctl.update(result.ability, result.measured, { final: true });
    }
    const redo = host.querySelector("[data-fq-redo]");
    if (redo) redo.onclick = () => {
      host.innerHTML = "";
      const next = Object.assign({}, opts.quizOpts || {});
      if (next.radarHost) {
        const old = next.radarHost;
        old.innerHTML = "";
        next.radarHost = old;
      }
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
      [primary, alt, "vocab", "grammar", "listening", "reading"].forEach(k => {
        if (k && out.indexOf(k) === -1) out.push(k);
      });
      return out.slice(0, 2).map(k => TASK[k]);
    };
    const days = [
      { label: "第 1 天", tasks: pick(a, "vocab") },
      { label: "第 2 天", tasks: pick(b, "grammar") },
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
      "<h4>" + d.label + (d.today ? " · 今天" : "") + "</h4>" +
      "<ul>" + d.tasks.map(t => "<li>" + esc(t) + "</li>").join("") + "</ul>" +
      (d.note ? '<span class="min">' + esc(d.note) + "</span>" : "") +
      '<span class="min">约 ' + d.min + " 分钟</span>" +
      "</div>").join("");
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
    QUESTIONS.forEach(q => { byId[q.id] = q; });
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

  function renderReport(host, result) {
    const dims = result.measured.map(k => {
      const cell = result.by && result.by[k] ? result.by[k] : null;
      const v = Math.round(result.ability[k] || 0);
      const detail = cell ? cell.ok + "/" + cell.n + " 题 · 约 " + v : "约 " + v;
      return '<div class="rp-dim"><span class="name">' + DIM_LABEL[k] + '</span><div class="bar"><i style="width:' + v + '%"></i></div><span class="val">' + detail + "</span></div>";
    }).join("");
    const untested = ["speaking", "writing"].filter(k => result.measured.indexOf(k) === -1)
      .map(k => '<div class="rp-dim untested"><span class="name">' + DIM_LABEL[k] + '</span><div class="bar"><i></i></div><span class="val">待测 · ' + (k === "speaking" ? "需开口" : "需动笔") + "</span></div>").join("");

    host.innerHTML =
      '<p class="fkicker">你的六维能力画像</p>' +
      '<h1 class="fh1">' + esc(result.level) + " 起点 · 正确率 " + (result.acc == null ? "—" : result.acc + "%") + "</h1>" +
      '<p class="fsub">基于 ' + fmtDate(result.at) + " 的诊断" + (result.durationMs ? "（用时 " + fmtDur(result.durationMs) + "）" : "") +
      "。词汇 / 语法 / 听力 / 阅读为实测；口语与写作未测，不估假分。结果只保存在本机浏览器。</p>" +
      '<div class="rp-hero">' +
      '  <div class="fcard"><div class="rp-radar"></div><p class="fmuted" style="text-align:center">实线 = 实测维度；虚线轴 = 待测（进入应用可加测）</p></div>' +
      "  <div>" +
      '    <div class="rp-sum">' +
      '      <div class="box"><b>最强项</b><span>' + (result.strongest ? DIM_LABEL[result.strongest] + " · 约 " + Math.round(result.ability[result.strongest]) : "—") + "</span></div>" +
      result.focus.map((k, i) => {
        const keep = result.focusKind && result.focusKind[k] === "keep";
        return '<div class="box"><b>' + (keep ? "建议巩固" : "优先补") + " " + (i + 1) + '</b><span>' + DIM_LABEL[k] + " · 约 " + Math.round(result.ability[k]) + "</span></div>";
      }).join("") +
      "    </div>" +
      '    <div class="rp-dims">' + dims + untested + "</div>" +
      '    <p class="fmuted" style="margin-top:10px">10 道客观题最高只能估到 B1；已有 B2/C1 基础可进入应用直接调整起点，无需重做。</p>' +
      '    <div class="frow" style="margin-top:14px">' +
      '      <a class="fbtn primary" href="#plan">查看 7 天弱项计划 →</a>' +
      '      <a class="fbtn ghost" href="index.html">在应用里继续（需账号）</a>' +
      '      <a class="fbtn ghost" href="diagnostic.html">重新诊断</a>' +
      "    </div>" +
      '    <p class="fnote">诊断结果只保存在本机；进入应用需账号（当前邀请制），账号用于跨设备同步与云备份。</p>' +
      "  </div>" +
      "</div>" +
      '<section class="rp-sec" id="plan">' +
      '  <p class="fkicker">未来 7 天</p>' +
      '  <h2 class="fh2">按你的实测画像排好的预览计划</h2>' +
      '  <p class="fsub">进入应用后，这份排期会按你的真实答题、到期复习量和考试日期重排；这里先给出可预期的节奏。</p>' +
      '  <div class="rp-plan">' + planHTML(result) + "</div>" +
      '  <p class="fnote">预览版计划基于本次诊断的两个优先弱项生成，不是承诺，也不替代应用内的自适应调度。</p>' +
      '  <div class="frow" style="margin-top:14px"><a class="fbtn primary" href="index.html">进入应用生成正式计划 →</a></div>' +
      "</section>" +
      '<section class="rp-sec">' +
      '  <p class="fkicker">一条错题的完整旅程</p>' +
      '  <h2 class="fh2">你这次答错的题，会这样被处理</h2>' +
      '  <p class="fsub">不用记 7 个零散功能，这条闭环只需要一个场景：识别 → 解释 → 写画像 → 生成练习 → 排复习。</p>' +
      wrongJourneyHTML(result) +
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
      "</section>";

    const radarHost = host.querySelector(".rp-radar");
    const ctl = createRadar(radarHost, { example: false });
    ctl.update(result.ability, result.measured, { final: true });
    const dl = host.querySelector("[data-fq-download]");
    if (dl) dl.onclick = () => download(result);
  }

  function download(result) {
    try {
      const payload = {
        app: "Lingguang", kind: "diagnostic", at: new Date(result.at).toISOString(),
        level: result.level, accuracy: result.acc, dailyMinutes: result.min,
        ability: result.ability, measured: result.measured, dims: result.by,
        strongest: result.strongest, focus: result.focus, answers: result.answers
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

  /* 登录态条件渲染：已登录的人不再看到任何「登录 / 注册 / 已有账号」字样。
     - 信号与应用内一致（lingguang.acct）；各页 <head> 的内联脚本已据此给 <html> 加 is-authed，
       CSS 隐藏 [data-guest]、显示 [data-authed]，这里只负责入口链接与服务端复核。
     - [data-auth-login] 入口换成「进入应用」，并走同源 /api/auth/me 取用户名；
       file:// 或静态托管下探测失败时保留「进入应用」，不报错、不显示假名。
     - 服务端明确回答 authenticated:false（本机键残留但会话已退出 / 过期）时退回访客态，
       否则访客会看到一个点进去却要重新登录的「进入应用」。 */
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

  LD.DIMS = DIMS;
  LD.applyAuthState = applyAuthState;
  LD.QUESTIONS = QUESTIONS;
  LD.EXAMPLE = EXAMPLE;
  LD.score = score;
  LD.save = save;
  LD.load = load;
  LD.planFor = planFor;
  LD.mountQuiz = mountQuiz;
  LD.createRadar = createRadar;
  LD.renderSummary = renderSummary;
  LD.renderReport = renderReport;
})();
