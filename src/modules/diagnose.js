/* 模块 0 · 入学能力诊断：10 分钟定位起点，生成个性化学习档案 */
(function () {
  const E = () => window.LD.Engine, S = () => window.LD.Store.s;

  const QUESTIONS = [
    { id: "d1", type: "vocab", ability: "vocab", q: "选出「大学」的正确德语表达", opts: ["die Universität", "die Schule", "das Studium", "die Lehre"], a: 0, why: "Universität（综合性大学）；Hochschule 泛指高校，Studium 指大学学业。" },
    { id: "d2", type: "vocab", ability: "vocab", q: "选出「注册入学」的正确名词", opts: ["die Immatrikulation", "der Immatrikulation", "die Immatrikulate", "das Immatrikulation"], a: 0, why: "-tion 结尾的外来名词多为阴性（die，如 die Immatrikulation）。" },
    { id: "d3", type: "grammar", ability: "grammar", q: "哪一句的语序是正确的？", opts: ["Weil ich habe keine Zeit.", "Weil ich keine Zeit habe.", "Weil keine Zeit ich habe.", "Weil keine Zeit habe ich."], a: 1, why: "weil 从句中变位动词必须置于从句末尾。" },
    { id: "d4", type: "grammar", ability: "grammar", q: "选出完成时助动词正确的一句", opts: ["Ich habe nach Berlin gefahren.", "Ich bin nach Berlin gefahren.", "Ich bin nach Berlin gefährt.", "Ich werde nach Berlin gefahren."], a: 1, why: "位移动词 fahren 完成时用 sein；fahren 的分词为 gefahren。" },
    { id: "d5", type: "grammar", ability: "grammar", q: "Er wohnt ______ einem kleinen Zimmer.", opts: ["in", "in dem", "im", "in der"], a: 0, why: "表示静态位置 in + 第三格；der/dem 均可但 einem 才是中性第三格。" },
    { id: "d6", type: "vocab", ability: "vocab", q: "选出「申请截止日期」的正确说法", opts: ["die Bewerbungsfrist", "der Bewerbungstermin", "die Bewerbungzeit", "das Bewerbungsdatum"], a: 0, why: "Frist 表示期限、截止日，是申请场景的核心词。" },
    { id: "d7", type: "grammar", ability: "grammar", q: "Ich interessiere mich ______ Geschichte.", opts: ["für", "auf", "an", "über"], a: 0, why: "sich interessieren für + A 为固定搭配。" },
    { id: "d8", type: "reading", ability: "reading", q: "Dieses Modul ist eine Pflichtveranstaltung. — 句意是？", opts: ["这门课可以自行选择", "这门课是必修课", "这门课已经取消", "这门课需要补考"], a: 1, why: "Pflicht = 义务；Wahl = 选择。Pflichtfach 必修 / Wahlfach 选修。" },
    { id: "d9", type: "grammar", ability: "grammar", q: "选出名词大写全部正确的一句", opts: ["Ich lerne jeden tag Deutsch.", "Ich lerne jeden Tag Deutsch.", "Ich lerne Jeden Tag Deutsch.", "Ich lerne jeden Tag deutsch."], a: 1, why: "仅名词 Tag 与语言名 Deutsch 需要大写。" },
    { id: "d10", type: "vocab", ability: "vocab", q: "选出「保证金账户」对应的德语词", opts: ["das Sperrkonto", "die Sperrung", "der Sperrmüll", "das Kontobuch"], a: 0, why: "Sperrkonto 是留德签证要求的保证金账户，属 APS/签证高频词。" }
  ];

  let cur = 0, answers = [], started = 0;

  const Mod = {
    title: "能力诊断",
    desc: "10 道题定位你的真实起点，系统据此调整词库难度与每日计划",
    render(host, ctx) {
      /* 已完成诊断通过结果页的「重新诊断」入口复测 */
      if (S().diagnosed) { ctx.go("home"); return; }
      answers = []; cur = 0; started = Date.now();
      host.innerHTML = `
        <div class="page-head">
          <h1>入学能力诊断</h1>
          <p>覆盖词汇、语法、阅读三类共 10 题，约 5 分钟。诊断结果直接决定自适应引擎的起点难度。</p>
        </div>
        <div class="card card-pad" style="margin-bottom:14px;border-color:var(--brand);background:var(--brand-soft)">
          <div style="font-size:13.5px;line-height:1.8">${window.LD.icon("lock")} 完成入学诊断后解锁学习模块。结果页可重新测量；诊断题不计入练习经验。</div>
        </div>
        <div class="card card-pad" id="quizBox"></div>
      `;
      renderQ(host, ctx);
    }
  };

  function renderQ(host, ctx) {
    const box = host.querySelector("#quizBox");
    if (cur >= QUESTIONS.length) return finish(box, ctx);
    const q = QUESTIONS[cur];
    box.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">
        <span class="tag tag-blue">第 ${cur + 1} / ${QUESTIONS.length} 题</span>
        <span class="tag">${ { vocab: "词汇", grammar: "语法", reading: "阅读" }[q.type] }</span>
      </div>
      <div style="font-size:16px;line-height:1.7;margin-bottom:14px">${q.q}</div>
      <div id="opts" style="display:flex;flex-direction:column;gap:8px"></div>
      <div id="fb" style="margin-top:14px"></div>
    `;
    const oBox = box.querySelector("#opts");
    q.opts.forEach((o, i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "list-item";
      b.style.cursor = "pointer";
      b.innerHTML = `<div class="main"><div class="t1">${String.fromCharCode(65 + i)}. ${o}</div></div>`;
      b.onclick = () => pick(i, q, box, oBox, ctx);
      oBox.appendChild(b);
    });
  }

  function pick(i, q, box, oBox, ctx) {
    const ok = i === q.a;
    answers.push({ id: q.id, ok, type: q.type, ability: q.ability, ms: Date.now() - started, picked: i });
    /* 诊断是「测量」不是「练习」：type=diagnose 不进每日任务，noXP 不产生经验值，
       避免新用户首日任务被诊断答案点亮、XP 虚高（真实练习的成长感知被稀释） */
    window.LD.Store.logAnswer({ type: "diagnose", ability: q.ability, ok, ms: 12000, item: q.id, noXP: true });
    [...oBox.children].forEach((c, k) => {
      c.style.pointerEvents = "none";
      /* pointer-events 拦不住键盘 Enter，禁用按钮才能保证一题只计一次 */
      c.disabled = true;
      if (k === q.a) c.style.background = "var(--ok-soft)";
      if (k === i && !ok) c.style.background = "var(--danger-soft)";
    });
    if (!ok) {
      /* 诊断是测量不是练习：错题只在结果页由用户点「存入错题本」时才落盘 */
    }
    box.querySelector("#fb").innerHTML = `
      <div class="corr-item"><div class="row"><span class="${ok ? "badge-v" : "badge-x"}">${ok ? "✓" : "✕"}</span>
      <div><div style="font-size:13.5px">${ok ? "回答正确" : "正确答案：" + q.opts[q.a]}</div>
      <div class="why">${q.why}</div></div></div></div>
      <div style="margin-top:12px;text-align:right"><button class="btn btn-primary" id="nextBtn">${cur + 1 >= QUESTIONS.length ? "查看诊断报告" : "下一题"}</button></div>
    `;
    box.querySelector("#nextBtn").onclick = () => { cur++; renderQ(document.getElementById("view"), ctx); };
  }

  function finish(host, ctx) {
    host = document.getElementById("view");
    const correct = answers.filter(a => a.ok).length;
    const acc = Math.round(correct / answers.length * 100);
    const byAb = {};
    answers.forEach(a => { byAb[a.ability] = byAb[a.ability] || { n: 0, ok: 0 }; byAb[a.ability].n++; if (a.ok) byAb[a.ability].ok++; });
    // 更新能力画像
    const ab = (window.LD.Store.s).ability;
    Object.keys(byAb).forEach(k => { ab[k] = Math.max(10, Math.min(95, Math.round(byAb[k].ok / byAb[k].n * 100))); });
    ["listening", "speaking", "writing"].forEach(k => { if (!answers.some(a => a.ability === k)) ab[k] = ab[k] || 45; });
    (window.LD.Store.s).diagnosed = true;
    window.LD.Store.save();

    // 十道客观题只能提供粗略起点，不能据此推断 B2 及以上。
    const level = acc >= 80 ? "B1" : acc >= 60 ? "A2" : "A1";
    const focus = Object.keys(byAb).map(k => ({ k, acc: byAb[k].ok / byAb[k].n })).sort((a, b) => a.acc - b.acc).slice(0, 2)
      .map(x => ({ vocab: "词汇", grammar: "语法", reading: "阅读" })[x.k]);
    const min = acc >= 70 ? 45 : acc >= 50 ? 35 : 25;
    localStorage.setItem("linguade.diag", JSON.stringify({ level, acc, min, focus, t: Date.now() }));
    /* 用户手动设过起点（设置页/结果页）时，复测只更新能力画像，不把 C1 改回 B1 */
    const prevLevel = S().profile.level;
    const keepLevel = !!S().profile.levelTouched && prevLevel && prevLevel !== level;
    const startLevel = keepLevel ? prevLevel : level;
    S().profile.dailyMin = min;
    if (!keepLevel) S().profile.level = level;
    window.LD.Store.save();
    /* 诊断完成即生成首周排期：结果页与首页共用同一份 7 天计划 */
    const fw = E().firstWeekPlan(true);
    const fwOpts = {
      full: true,
      id: "diagFirstWeek",
      title: "首周学习计划",
      subtitle: `接下来 7 天每天做什么：按诊断结果与每天约 ${min} 分钟排好（复盘日略多）`
    };

    host.innerHTML = `
      <div class="page-head"><h1>诊断完成</h1><p>系统已根据结果重建你的能力画像与学习计划</p></div>
        <div class="hint" style="margin-bottom:12px">这是基于 10 道词汇、语法和阅读题的初步估计，不代表完整 CEFR 认证或口语水平。</div>
        <div class="grid g3">
        <div class="card card-pad stat"><div class="k">正确率</div><div class="v">${acc}<small>%</small></div><div class="s">${correct} / ${answers.length} 题</div></div>
        <div class="card card-pad stat"><div class="k">初估水平</div><div class="v">${level}</div><div class="s">目标 ${S().profile.exam}</div></div>
        <div class="card card-pad stat"><div class="k">建议每日投入</div><div class="v">${min}<small>分钟</small></div><div class="s">系统已写入设置</div></div>
      </div>
      <div class="grid g2" style="margin-top:14px">
        <div class="card card-pad"><h2 style="margin:0 0 10px">能力雷达</h2><div id="rd"></div></div>
        <div class="card card-pad">
          <h2 style="margin:0 0 10px">接下来的动作</h2>
          <ol style="margin:0;padding-left:18px;line-height:2;font-size:13.5px">
            <li>优先补足薄弱项：<b>${focus.join("、")}</b></li>
            <li>已为你在「单词练习」生成今日 ${Math.min(20, 10 + correct)} 词的个性化队列</li>
            <li>诊断错题可一键存入错题本自行复盘（默认不入错题本）</li>
            <li>打开「自适应计划」查看未来 28 天的日程安排</li>
          </ol>
          <div class="form-row" style="margin-top:14px">
            <label for="diagLevel">实际起点（可调整）</label>
            <select id="diagLevel">
              ${["A1", "A2", "B1", "B2", "C1", "C2"].map(lv => `<option value="${lv}"${lv === startLevel ? " selected" : ""}>${lv}</option>`).join("")}
            </select>
            <div class="hint" style="margin-top:6px">10 道客观题最高只能估计到 B1；如果你已有 B2/C1 基础，可直接改这里，无需重做诊断。</div>
            ${keepLevel ? `<div class="hint" style="color:var(--accent-text)">系统估计 ${level}；你之前手动设置的 ${startLevel} 已保留。</div>` : ""}
          </div>
          <div class="btn-row" style="margin-top:14px">
            <button class="btn btn-primary" id="toVocab">开始今日训练</button>
            <button class="btn" id="toPlan">查看学习计划</button>
            ${answers.some(a => !a.ok) ? '<button class="btn" id="saveDiagWrong">存入错题本</button>' : ""}
            <button class="btn btn-ghost" id="redoDiag">重新诊断</button>
          </div>
        </div>
      </div>
      <div id="diagFirstWeek" style="margin-top:14px">${window.LD.FirstWeek.render(fw.plan, fwOpts)}</div>`;
    const lvSel = host.querySelector("#diagLevel");
    if (lvSel) {
      lvSel.value = startLevel;
      lvSel.onchange = () => {
        S().profile.level = lvSel.value;
        S().profile.levelTouched = true;
        window.LD.Store.save();
        window.LD.UI.toast(`起点已调整为 ${lvSel.value}`, "ok");
      };
    }
    window.LD.Store.addXp(25);   // 完成诊断一次性奖励（低于一次正常练习的量级）
    /* 完成状态跟随账号：服务端记一份（换浏览器也认），并同步学习档案 */
    if (window.LD.Auth && window.LD.Auth.markDiagnosed) window.LD.Auth.markDiagnosed();
    try { window.LD.Store.sync({ force: true }).catch(() => {}); } catch (e) { /* 离线模式忽略 */ }
    if (window.LD.router && window.LD.router.renderNav) window.LD.router.renderNav();
    if (window.LD.UI && window.LD.UI.updateChips) window.LD.UI.updateChips();
    window.LD.Charts.radar(host.querySelector("#rd"), E().radarData(), { h: 240 });
    host.querySelector("#toVocab").onclick = () => ctx.go("vocab");
    host.querySelector("#toPlan").onclick = () => ctx.go("plan");
    /* 首周计划勾选：只重绘这一块，不打断诊断结果页的其他交互 */
    const bindFirstWeek = () => window.LD.FirstWeek.bind(host, {
      onToggle: () => {
        const box = host.querySelector("#diagFirstWeek");
        if (box) {
          box.innerHTML = window.LD.FirstWeek.render(fw.plan, fwOpts);
          bindFirstWeek();
        }
      },
      onGo: route => ctx.go(route)
    });
    bindFirstWeek();
    const saveDiagWrong = host.querySelector("#saveDiagWrong");
    if (saveDiagWrong) saveDiagWrong.onclick = () => {
      const qMap = new Map(QUESTIONS.map(q => [q.id, q]));
      let n = 0;
      answers.filter(a => !a.ok).forEach(a => {
        const q = qMap.get(a.id);
        if (!q || a.picked == null) return;
        window.LD.Store.addWrong({
          module: "诊断", type: q.type, wrong: q.opts[a.picked], right: q.opts[q.a],
          source: q.q, why: q.why
        });
        n++;
      });
      saveDiagWrong.disabled = true;
      saveDiagWrong.textContent = `已存入 ${n} 条`;
      window.LD.UI.toast(n ? `已存入错题本（${n} 条），可在「错题本」中组卷重练` : "没有需要存入的错题", n ? "ok" : "warn");
    };
    host.querySelector("#redoDiag").onclick = async () => {
      const proceed = await (window.LD.Auth && window.LD.Auth.resetDiagnosed ? window.LD.Auth.resetDiagnosed() : Promise.resolve(true));
      if (!proceed) return;
      /* 不擅自清理用户已存入错题本的诊断错题 */
      S().diagnosed = false;
      window.LD.Store.save();
      cur = 0; answers = []; started = Date.now();
      window.LD.router.renderNav();
      window.LD.router.go("diagnose");
    };
  }

  /* 模块元数据：分组 / 图标 / 名称 / 优先级 / 顺序 / 简介（导航与首页据此渲染） */
  Object.assign(Mod, { label: "能力诊断", icon: "◎", group: "学习闭环", priority: "P0", order: 1, tags: ["入口"], ds: "10 题定位起点，生成能力画像与推荐强度" });
  window.LD.define("diagnose", Mod);
})();
