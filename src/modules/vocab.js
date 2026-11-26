/* 模块 1 · 单词练习：图文卡片 + 发音 + SM-2 间隔重复 + 自适应队列 */
(function () {
  const S = () => window.LD.Store.s, E = () => window.LD.Engine;
  let queue = [], idx = 0, flipped = false, t0 = 0, done = [], taskCtx = null, roundSaved = false;
  /* 本轮：roundId 为空表示尚未开始；snap 是本轮开始前的档案快照，只有它能回滚 */
  let roundId = "", snap = null;
  /* 性别反应模式：把 der/die/das 三选一嵌进单词卡片（原「德语特色 · 性别训练器」） */
  let genderMode = false;

  /* 轮次队列兼容两种历史格式：3.30 起保存的是单词字符串（queue.map(q => q.de)），
     更早的是词卡对象；旧数据里还可能有 null/空 de 的坏条目。续做前统一还原成词卡对象，
     避免把字符串或 null 直接当 c.de / c.isDue 使用。 */
  function normalizeRoundQueue(list) {
    const due = new Set((E().dueList() || []).concat((E().hlrDueList() || []).map(x => x && x.w).filter(Boolean)));
    const out = [];
    (Array.isArray(list) ? list : []).forEach(item => {
      if (typeof item === "string") {
        const word = item.trim();
        const entry = word ? E().entryOf(word, due.has(word)) : null;
        if (entry) out.push(entry);
      } else if (item && typeof item === "object" && typeof item.de === "string" && item.de.trim()) {
        out.push(Object.assign({
          art: "-", zh: "", pos: "", lv: "", ex: "", exzh: "", formOf: "", formKind: "",
          reg: "", qa: "human", isDue: false, reps: 0, ok: 0, bad: 0, ef: 2.5
        }, item));
      }
    });
    return out;
  }

  function ensureRound() {
    if (roundId) return;
    roundId = "r" + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
    snap = E().beginRound(queue.map(q => q.de));
    window.LD.Store.roundBegin(roundId, "vocab", {
      taskId: (taskCtx && taskCtx.taskId) || "", queue: queue.map(q => q.de)
    });
    window.LD.Store.roundSave({ snapshot: snap });
  }

  const Mod = {
    title: "单词练习",
    desc: "到期复习 + 自适应新词，HLR 半衰期模型 + SM-2 双调度，卡片显示记忆强度",
    render(host, ctx) {
      window.LD.Store.visit("vocab");
      taskCtx = window.LD.FirstWeek ? window.LD.FirstWeek.contextFor("vocab") : null;
      const due = E().dueCount();
      const orphans = E().orphanDue();
      const hlrDue = E().hlrDueList();
      queue = E().buildQueue(taskCtx && taskCtx.limit ? taskCtx.limit : undefined, {
        reviewOnly: !!(taskCtx && taskCtx.reviewOnly)
      });
      /* 进度来源优先级：① 本机轮次（自由练习与计划任务统一走这里）
         ② 旧版计划任务进度（linguade.taskRun.v1 里存的 data.vocab）——兼容未升级的历史档案
         都没有就从第 1 张开始。 */
      const round = window.LD.Store.roundGet();
      const legacy = taskCtx && taskCtx.data && taskCtx.data.vocab;
      let saved = (round && Array.isArray(round.queue) && round.queue.length && !round.finished) ? round
        : (legacy && Array.isArray(legacy.queue) && legacy.queue.length && !legacy.finished) ? legacy : null;
      if (saved) {
        const raw = Array.isArray(saved.queue) ? saved.queue : [];
        const cleaned = normalizeRoundQueue(raw);
        if (!cleaned.length) {
          if (window.LD.Store.s.vocabRound === saved) window.LD.Store.roundClear();
          saved = null;
        } else {
          const kept = raw.map((item, index) => ({ item, index }))
            .filter(({ item }) => normalizeRoundQueue([item]).length);
          queue = kept.map(({ item }) => normalizeRoundQueue([item])[0]);
          idx = Math.max(0, Math.min(kept.filter(({ index }) => index < (+saved.idx || 0)).length, queue.length));
          done = Array.isArray(saved.done) ? saved.done : [];
          roundId = saved.roundId || "";
          snap = saved.snapshot || null;
          roundSaved = !!saved.finished;
          if (!queue.length) {
            if (window.LD.Store.s.vocabRound === saved) window.LD.Store.roundClear();
            saved = null;
          } else if (cleaned.length !== raw.length) {
            saved.queue = queue.map(q => q.de);
            if (window.LD.Store.s.vocabRound === saved) window.LD.Store.roundSave({ queue: saved.queue, idx: idx });
          }
        }
      }
      if (!saved) {
        idx = 0; done = []; roundSaved = false;
        roundId = ""; snap = null;
      }
      const back = E().backlogStats();
      const lexiconCount = (window.LD_LEX || []).length;
      const machineCount = window.LD_LEX_MACHINE && typeof window.LD_LEX_MACHINE.size === "number" ? window.LD_LEX_MACHINE.size : 0;
      const aiReviewedCount = window.LD_LEX_AI_REVIEWED && typeof window.LD_LEX_AI_REVIEWED.size === "number" ? window.LD_LEX_AI_REVIEWED.size : 0;
      const pendingReview = Math.max(0, machineCount - aiReviewedCount);
      const humanAuthored = Math.max(0, lexiconCount - machineCount);
      // 考试倒排：设置了考试日期时，把被压缩的到期词条提前到队首
      const examDate = S().profile.examDate;
      let examAdvance = 0;
      if (examDate) {
        const eq = E().examQueue(40, examDate);
        const extra = eq.map(x => x.w).filter(w => !queue.some(q => q.de === w));
        const extraItems = extra.map(w => E().entryOf(w, true)).filter(Boolean);
        examAdvance = extraItems.length;
        const cap = taskCtx && taskCtx.limit ? Math.min(back.budget, taskCtx.limit) : back.budget;
        const inserted = extraItems.slice(0, Math.round(cap * 0.5));
        if (saved) idx += inserted.length;
        queue = inserted.concat(queue).slice(0, cap);
      }
      if (!queue.length) {
        host.innerHTML = `<div class="card card-pad empty"><div class="big">▤</div>
          <strong>今天没有到该复习的词</strong><p>词库共 ${(window.LD_LEX || []).length} 词已进入复习周期。</p>
          ${orphans.length ? `<div class="hint" style="margin-top:10px">另有 <b>${orphans.length}</b> 个本机记录到期的词不在当前词库中（可能来自旧版词库或其他设备恢复的档案），它们不计入到期数，也不会出现在队列里。</div>
          <div class="btn-row" style="justify-content:center;margin-top:8px"><button class="btn btn-ghost" id="dropOrphans">清理这些过期记录（${orphans.length}）</button></div>` : ""}
          <div class="hint">今天的复习已经清空。可以预习新词、练一组听力，或查看错题巩固。</div>
          <div class="btn-row" style="justify-content:center;margin-top:14px">
            <button class="btn btn-primary" data-go="listening">练听力</button><button class="btn" data-go="notebook">复习错题</button><button class="btn btn-ghost" data-go="reading">做阅读</button></div></div>`;
        host.querySelectorAll("[data-go]").forEach(b => b.onclick = () => ctx.go(b.dataset.go));
        const drop = host.querySelector("#dropOrphans");
        if (drop) drop.onclick = () => {
          const n = window.LD.Store.dropOrphanCards();
          toast(`已清理 ${n} 条不在当前词库中的复习记录`, "ok");
          Mod.render(host, ctx);
        };
        return;
      }
      const resumed = idx > 0 && !roundSaved;
      host.innerHTML = `
        <div class="page-head"><h1>单词练习</h1>
          ${taskCtx
            ? `<p>今日计划任务 · 本轮 ${queue.length} 张 · 预计 ${taskCtx.min} 分钟 · <button type="button" class="inline-link" id="exitTask">退出计划练习</button> · <button type="button" class="inline-link" id="exitRound">退出本轮</button></p>
               <div class="hint">${taskCtx.text}。做完本轮会自动记入今日任务；中途离开会保留进度。</div>`
            : `<p>自由练习 · 今天 ${queue.length} 张，约 ${Math.max(1, Math.round(queue.length * 1.2))} 分钟 · 到期复习 ${due} 个 · 词库 ${lexiconCount} 词${orphans.length ? ` · <span class="tag tag-warn" title="本机有复习记录，但当前词库里没有这些词">另有 ${orphans.length} 条记录待清理</span>` : ""}${examDate && examAdvance > 0 ? ` · <span class="tag tag-blue">考试倒排已启用：${examAdvance} 词被提前</span>` : ""} · <button type="button" class="inline-link" id="exitRound">退出本轮</button></p>`}
          ${resumed ? `<div class="hint" style="margin-top:6px">接着上次：本轮 ${queue.length} 张，已做 ${idx} 张。<button type="button" class="inline-link" id="resumeRound">继续本轮</button></div>` : ""}
          <div style="margin-top:8px"><div class="scene-chip ${genderMode ? "active" : ""}" id="genderMode" title="把当前词卡换成 der/die/das 三选一（原德语特色 · 性别训练器）">性别反应</div></div>
          ${!taskCtx && back.deferred > 0 ? `<div class="hint vocab-backlog" style="margin-top:6px">按你设定的每日 ${S().profile.dailyMin || 30} 分钟，今天只排得下 ${back.budget} 张：${back.reviewSlots} 张复习 + ${back.newSlots} 个新词。<b>另有 ${back.deferred} 个到期词今天排不下</b>，一个都不会丢——之后几天会自动排进队列。<button type="button" class="inline-link" id="deferBacklog">把最不着急的 ${back.deferred} 个顺延两周</button></div>` : ""}</div>
        <div id="exitRoundPane"></div>
        <details class="card card-pad vocab-why" style="margin-bottom:14px">
          <summary style="cursor:pointer;font-weight:600;font-size:14px">今天为什么练这 ${queue.length} 个词？</summary>
          <div class="hint" style="margin-top:10px">内容来源：内置人工编写 <b>${humanAuthored}</b> 条 · 自动结构校验（非人工审校）<b>${aiReviewedCount}</b> 条 · AI 辅助生成未人工审校 <b>${pendingReview}</b> 条。三个数字分开统计，自动校验不会减少待人工审校的数量。</div>
          <div class="grid g3" style="margin-top:12px">
            <div class="card card-pad stat"><div class="k">HLR 濒危</div><div class="v">${hlrDue.length}</div><div class="s">回忆概率低于 ${Math.round((S().cfg.retention || 0.9) * 100)}%</div></div>
            <div class="card card-pad stat"><div class="k">SM-2 到期</div><div class="v">${E().dueList().length}</div><div class="s">已到复习日期</div></div>
            <div class="card card-pad stat"><div class="k">自适应新词</div><div class="v">${queue.filter(q => !q.isDue).length}</div><div class="s">按等级与薄弱项加权</div></div>
          </div>
          ${hlrDue.length ? `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:10px">${hlrDue.slice(0, 4).map(x => `<span class="tag tag-warn">${x.w} · 回忆 ${x.p}%</span>`).join("")}</div>` : ""}
          <div class="hint">队列顺序：HLR 濒危词（回忆概率低于 ${Math.round((S().cfg.retention || 0.9) * 100)}%，最危急优先）→ SM-2 到期词 → 按当前等级与薄弱项加权抽取的新词${examDate && examAdvance > 0 ? `；考试倒排把 ${examAdvance} 个晚于考期的词提前` : ""}。答对会延长半衰期，答错则减半——所以明天的队列会随你今天的表现变化。「AI 辅助释义 · 未人工审校」表示该条释义没有人工语义复核；「自动结构校验 · 未人工审校」表示只通过规则检查；「人工编写 / 校订」才是人工内容。</div>
          <div class="hint" style="margin-top:6px">词库分布：${levelDistribution()}。等级为学习顺序参考（机器词条按词频估计，非官方 CEFR 认定）。</div>
        </details>
        <div class="grid" style="grid-template-columns:1fr 260px">
          <div class="card">
            <div class="vocab-stage" id="stage"></div>
            <div class="progress-line"><i id="pg" style="width:${idx / queue.length * 100}%"></i></div>
            <div style="padding:12px 18px 16px;display:flex;justify-content:space-between;color:var(--text-3);font-size:12.5px">
              <span id="leftHint">已学 ${idx} / ${queue.length}</span><span id="efHint"></span>
            </div>
          </div>
          <div class="card card-pad" style="align-self:flex-start">
            <h2 style="margin:0 0 8px;font-size:13.5px">本次回顾</h2>
            <div id="recap" class="hint">完成第一张卡片后显示。</div>
            <div class="divider"><span>今日数据</span></div>
            <div id="todayBox"></div>
          </div>
        </div>`;
      paintStage(host, ctx);
      if (done.length) paintRecap(host);
      paintToday(host);
      const defer = host.querySelector("#deferBacklog");
      if (defer) defer.onclick = () => {
        const n = E().deferDue(back.deferred, 14);
        toast(`已把 ${n} 个最不着急的到期词顺延两周；到期数会立即下降`, "ok");
        Mod.render(host, ctx);
      };
      const exitTask = host.querySelector("#exitTask");
      if (exitTask) exitTask.onclick = () => {
        if (window.LD.FirstWeek) window.LD.FirstWeek.clearContext();
        taskCtx = null;
        toast("已退出计划练习；本轮进度不会自动标记完成", "");
        Mod.render(host, ctx);
      };
      /* 退出本轮：三选。保存即"下次继续"（每张卡已经落盘，这里只确保写了轮次），
         回滚才真正撤销本轮已评卡片的调度。 */
      const exitRound = host.querySelector("#exitRound");
      if (exitRound) exitRound.onclick = () => showExitPane(host, ctx);
      /* 性别反应模式开关（原「德语特色 · 性别训练器」）：只在卡片正面加一个入口，
         作答与评分仍走同一套轮次/调度，不另开一份进度。 */
      const genderBtn = host.querySelector("#genderMode");
      if (genderBtn) genderBtn.onclick = () => {
        genderMode = !genderMode;
        /* 跳过非名词卡片的逻辑放在 paintStage（在真正渲染的那份队列上执行），
           这里只翻转开关并重绘 —— 否则会拿旧队列的 idx 去判断新队列的卡。 */
        if (genderMode) toast("性别反应已开启：选出 der / die / das", "info");
        Mod.render(host, ctx);
      };
      const resumeRound = host.querySelector("#resumeRound");
      if (resumeRound) resumeRound.onclick = () => {
        hideExitPane(host);
        Mod.render(host, ctx);
      };
    }
  };

  /* 退出确认面板：就地展开，不用原生 confirm（e2e 无法点击原生对话框） */
  function showExitPane(host, ctx) {
    const pane = host.querySelector("#exitRoundPane");
    if (!pane) return;
    const n = idx;
    if (!roundId && n === 0) {
      pane.innerHTML = `
        <div class="card card-pad" style="margin-bottom:14px;border-color:var(--line)">
          <div style="font-weight:600;margin-bottom:6px">本轮还没有作答</div>
          <div class="hint" style="margin:0 0 10px">一张卡都还没评，退出不会丢任何进度。回到首页或切到别的模块都可以。</div>
          <div class="btn-row">
            <button class="btn btn-primary" id="exitStay">继续本轮</button>
            <button class="btn" id="exitLeave">直接离开</button>
          </div>
        </div>`;
      pane.scrollIntoView({ block: "nearest" });
      pane.querySelector("#exitStay").onclick = () => { hideExitPane(host); };
      pane.querySelector("#exitLeave").onclick = () => { hideExitPane(host); ctx.go("home"); };
      return;
    }
    const canRollback = !!(roundId && snap);
    pane.innerHTML = `
      <div class="card card-pad" style="margin-bottom:14px;border-color:var(--accent)">
        <div style="font-weight:600;margin-bottom:6px">退出本轮</div>
        <div class="hint" style="margin:0 0 10px">本轮 ${queue.length} 张，已做 ${n} 张。${canRollback
          ? "可以选择下次继续，或放弃本轮——放弃会撤销这 " + n + " 张卡的评分，调度回到本轮开始前。"
          : "本轮没有可回滚的快照（旧版计划进度或历史数据），只能保留进度下次继续。"}</div>
        <div class="btn-row">
          <button class="btn btn-primary" id="exitStay">继续本轮</button>
          <button class="btn" id="exitSave">保存并退出</button>
          ${canRollback ? `<button class="btn" id="exitRollback" style="color:var(--danger)">放弃本轮并回滚</button>` : ""}
        </div>
        <div class="hint" style="margin-top:8px">保存并退出后，下次进入单词练习会回到第 ${n + 1} 张。</div>
      </div>`;
    pane.scrollIntoView({ block: "nearest" });
    pane.querySelector("#exitStay").onclick = () => { hideExitPane(host); };
    pane.querySelector("#exitSave").onclick = () => {
      window.LD.Store.roundSave({ idx, done, queue: queue.map(q => q.de) });
      hideExitPane(host);
      if (taskCtx && window.LD.FirstWeek) window.LD.FirstWeek.clearContext();
      taskCtx = null;
      toast(`已保存本轮进度（已做 ${idx} 张）；下次进入从第 ${idx + 1} 张继续`, "ok");
      Mod.render(host, ctx);
    };
    const rb = pane.querySelector("#exitRollback");
    if (rb) rb.onclick = () => {
      const words = queue.map(q => q.de);
      const touched = idx;
      const restored = E().rollbackRound(snap);
      if (restored < 0) {
        toast("本轮快照已超过 12 小时，出于安全考虑不执行回滚；请继续或保存退出", "err");
        return;
      }
      window.LD.Store.dropRoundLog(roundId);
      window.LD.Store.roundClear();
      roundId = ""; snap = null; idx = 0; done = []; roundSaved = false;
      if (taskCtx && window.LD.FirstWeek) {
        window.LD.FirstWeek.update(taskCtx, {
          progress: 0,
          data: Object.assign({}, taskCtx.data || {}, { vocab: { queue: [], idx: 0, done: [], finished: false } })
        });
      }
      hideExitPane(host);
      toast(`已放弃本轮：撤销 ${touched} 张卡的评分，调度回到本轮开始前（涉及 ${words.length} 个词的档案）`, "ok");
      Mod.render(host, ctx);
    };
  }

  function hideExitPane(host) {
    const pane = host.querySelector("#exitRoundPane");
    if (pane) pane.innerHTML = "";
  }

  function paintToday(host) {
    const s = S();
    const todayLogs = s.log.filter(l => Date.now() - l.t < 86400000 && l.type === "vocab");
    const acc = todayLogs.length ? Math.round(todayLogs.filter(l => l.ok).length / todayLogs.length * 100) : 0;
    const due = E().dueCount();
    host.querySelector("#todayBox").innerHTML = `
      <div style="display:flex;flex-direction:column;gap:8px;font-size:13px">
        <div style="display:flex;justify-content:space-between"><span style="color:var(--text-3)">今日作答</span><b>${todayLogs.length}</b></div>
        <div style="display:flex;justify-content:space-between"><span style="color:var(--text-3)">正确率</span><b>${acc}%</b></div>
        <div style="display:flex;justify-content:space-between"><span style="color:var(--text-3)">今日分钟</span><b>${window.LD.Store.todayMinutes()}</b></div>
        <div style="display:flex;justify-content:space-between"><span style="color:var(--text-3)">待复习</span><b style="color:${due ? "var(--warn)" : "var(--ok)"}">${due}</b></div>
      </div>`;
  }

  /* 德语复合词比中文更容易顶破卡片：先按可用宽度缩字号，缩到 22px 仍放不下才交给连字符断行 */
  function fitWord(stage) {
    const el = stage.querySelector(".vocab-word");
    if (!el) return;
    const fit = () => {
      if (!el.isConnected) return;
      el.style.fontSize = "";
      el.style.hyphens = "auto";
      el.style.overflowWrap = "normal";
      el.style.whiteSpace = "nowrap";
      const max = el.clientWidth;
      let fs = parseFloat(getComputedStyle(el).fontSize);
      /* 先缩到 22px 尝试单行；仍放不下就交给德语连字符断行，避免从单词中间硬切 */
      while (el.scrollWidth > max + 1 && fs > 22) {
        fs -= 1;
        el.style.fontSize = fs + "px";
      }
      const oneLine = el.scrollWidth <= max + 1;
      el.style.whiteSpace = "";
      if (!oneLine && el.scrollWidth > max + 1) el.style.overflowWrap = "anywhere";
    };
    fit();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit).catch(() => {});
  }

  function paintStage(host, ctx) {
    const stage = host.querySelector("#stage");
    /* 性别反应模式：跳过没有词性标注的卡（在渲染用的真实队列上跳，而不是开关的旧队列） */
    if (genderMode) {
      let guard = 0;
      while (idx < queue.length && queue[idx] && (!queue[idx].art || queue[idx].art === "-") && guard++ <= queue.length) idx++;
      if (idx >= queue.length || !queue[idx]) {
        genderMode = false;
        toast("本轮没有标注词性的词，性别反应已关闭", "err");
      }
    }
    while (idx < queue.length && !(queue[idx] && typeof queue[idx].de === "string" && queue[idx].de.trim())) {
      queue.splice(idx, 1);
    }
    if (idx >= queue.length) return finishRound(host, ctx);
    const c = queue[idx];
    flipped = false; t0 = Date.now();
    if (genderMode) return paintGenderCard(host, ctx, c, stage);
    const artHtml = c.art && c.art !== "-" ? `<span class="vocab-art${genClsOf(c.art)}">${esc(c.art)}</span>` : "";
    // 记忆强度（HLR 回忆概率，Duolingo strength meter 思路）
    // 文案原则：先说人话（能记住几天/开始模糊了），技术口径放进悬浮提示——透明但不打扰
    const hlrP = E().hlrRecall(c.de);
    const band = E().hlrBand(hlrP);
    const fsrsCard = E().fsrsCard(c.de, "word");
    const memDays = fsrsCard && fsrsCard.stability > 0 ? Math.round(fsrsCard.stability) : 0;
    const memDaysHtml = memDays > 0 ? ` <span title="FSRS-5 记忆稳定度 S=${fsrsCard.stability.toFixed(1)} 天：间隔超过这个天数，回忆概率会降到目标值以下">· 这个词大概还能记住 ${memDays} 天</span>` : "";
    const reason = c.isDue
      ? (hlrP > 0 && hlrP < Math.round((S().cfg.retention || 0.9) * 100)
        ? "这个词已经开始模糊了，先练它（HLR 回忆概率 " + hlrP + "%，低于目标 " + Math.round((S().cfg.retention || 0.9) * 100) + "%）"
        : "到了该复习的时候（SM-2 到期）")
      : "今天的新词（按当前等级适配 + 薄弱项加权抽的）";
    const strengthHtml = hlrP > 0 ? `
      <div style="display:flex;align-items:center;gap:8px;margin-top:10px;font-size:12px;color:var(--text-3)">
        记忆强度
        <div class="dim-bar" style="width:130px;height:6px"><i style="width:${hlrP}%;background:${band.color}"></i></div>
        <b style="color:${band.color}">${hlrP}% · ${band.nm}</b>${memDaysHtml}
      </div>` : "";
    const formLabel = c.formOf
      ? `<div class="hint" style="margin:4px 0 0">词形：${esc(c.formOf)} 的${c.formKind === "participle" ? "过去分词" : "复数"}${c.formKind === "plural" ? " · 原形将单独学习" : c.formKind === "plural-keep" ? " · 原形暂未单独收录" : ""}</div>`
      : "";
    stage.innerHTML = `
      <div class="vocab-meta" style="color:var(--text-3);font-size:12.5px">${c.lv} · ${posName(c.pos)} ${c.isDue ? `· <span class='tag tag-ok' title="${reason}">复习</span>` : `· <span class='tag' title="${reason}">新词</span>`} ${c.qa === "machine" ? '<span class="tag tag-warn" title="AI 辅助生成，释义与等级未经过人工语义审校">AI 辅助释义 · 未人工审校</span> <button type="button" class="inline-link" data-report-open>欢迎纠错</button>' : c.qa === "ai" ? '<span class="tag" title="通过结构脚本自动校验，并非人工语义审校；仍欢迎纠错">自动结构校验 · 未人工审校</span> <button type="button" class="inline-link" data-report-open>报错</button>' : '<button type="button" class="inline-link" data-report-open title="人工编写 / 校订词条">报错</button>'}${c.reg === "colloquial" ? ' <span class="tag tag-warn" title="口语 / 俚语用法，考试与正式写作不建议使用">口语 · 非正式</span>' : ""}${c.reg === "vulgar" ? ' <span class="tag tag-danger" title="粗俗用语，不会进入新词队列；查词时请谨慎使用">粗俗 · 不建议考试用</span>' : ""}</div>
      ${reportEcho(c.de)}
      <div class="vocab-word" lang="de" style="margin-top:10px">${artHtml}${esc(c.de)}</div>
      <div class="vocab-phon">${phonetic(c.de)}${phonetic(c.de) ? '<span class="phon-note">规则推导音标 · 非词典标音</span>' : ""}</div>
      ${formLabel}
      ${strengthHtml}
      <div id="reveal" style="display:none;width:100%;max-width:620px">
        <div class="vocab-zh">${esc(c.zh)}</div>
        ${c.ex ? `<div class="vocab-ex"><div class="de">${esc(c.ex)}</div><div class="zh">${esc(c.exzh || "")}</div></div>` : `<div class="hint" style="margin-top:10px">暂无可靠例句${c.qa === "machine" ? "；AI 例句未通过校验时宁可不显示" : ""}。</div>`}
      </div>
      <div class="vocab-actions">
        <button class="btn" id="flipBtn">显示释义 (空格)</button>
        <button class="btn" id="sayBtn">${window.LD.icon("volume")} 发音</button>
      </div>
      <div id="rate" style="display:none" class="rate-bar">
        <button type="button" class="rate-btn" data-v="0" aria-keyshortcuts="1">完全不会 <kbd>1</kbd></button>
        <button type="button" class="rate-btn" data-v="1" aria-keyshortcuts="2">很吃力 <kbd>2</kbd></button>
        <button type="button" class="rate-btn" data-v="2" aria-keyshortcuts="3">想起来了 <kbd>3</kbd></button>
        <button type="button" class="rate-btn" data-v="3" aria-keyshortcuts="4">很轻松 <kbd>4</kbd></button>
      </div>
      <div class="vocab-report" id="reportBox" hidden>
        <div class="btn-row" role="group" aria-label="选择要反馈的字段">
          ${["释义", "例句", "等级", "音标", "词形"].map(f => `<button type="button" class="btn btn-sm" data-report="${f}">${f}</button>`).join("")}
        </div>
        <div class="hint" style="margin:6px 0 0">反馈只保存在本机，导出学习数据时会一并带走，方便后续人工校对。</div>
      </div>`;
    fitWord(stage);
    const flip = () => {
      flipped = true;
      host.querySelector("#reveal").style.display = "block";
      host.querySelector("#rate").style.display = "flex";
    };
    host.querySelector("#flipBtn").onclick = flip;
    host.querySelector("#sayBtn").onclick = () => speak(c.de);
    host._flip = flip; host._rate = null;
    stage.querySelectorAll("[data-report-open]").forEach(b => {
      b.setAttribute("aria-controls", "reportBox");
      b.setAttribute("aria-expanded", "false");
      b.onclick = e => {
        e.stopPropagation();
        const box = stage.querySelector("#reportBox");
        if (!box) return;
        box.hidden = !box.hidden;
        b.setAttribute("aria-expanded", box.hidden ? "false" : "true");
        if (!box.hidden) {
          box.scrollIntoView({ block: "nearest" });
          const first = box.querySelector("[data-report]");
          if (first) first.focus();
        }
      };
    });
    stage.querySelectorAll("[data-report]").forEach(b => {
      b.onclick = () => {
        const n = window.LD.Store.reportContent(c.de, [b.dataset.report]);
        b.disabled = true;
        b.textContent = b.dataset.report + " ✓";
        toast(`已记录「${b.dataset.report}」问题（本机共 ${n} 条反馈）；导出学习数据时会一并带走`, "ok");
      };
    });
    [...stage.querySelectorAll(".rate-btn")].forEach(b => {
      b.onclick = () => {
        const v = +b.dataset.v, ms = Date.now() - t0;
        /* 第一张卡之前建立本轮：roundId + 档案快照。之后每张卡都往轮次里写进度，
           这样中途退出/刷新都能续，也才有回滚的依据。 */
        ensureRound();
        E().rate(c.de, v);
        const ok = v >= 2;
        window.LD.Store.logAnswer({ type: "vocab", ability: "vocab", ok, ms, item: c.de, level: c.lv, skill: "v:" + c.de, roundId });
        /* 只有「学过又忘了」才算错题：新词自评不会只影响调度，不进错题本 */
        if (v === 0 && c.isDue) window.LD.Store.addWrong({ module: "单词", type: "vocab", wrong: c.de, right: `${c.art === "-" ? "" : c.art + " "}${c.de} — ${c.zh}`, source: c.ex || "", why: c.zh });
        commitCard(host, ctx, { ...c, v, ms }, ok, ms);
      };
    });
  }

  /* 一张卡答完后的统一收尾：写轮次、写任务进度、刷新进度条与回顾。
     常规自评卡与性别反应卡共用，避免两套进度逻辑。 */
  function commitCard(host, ctx, entry, ok, ms) {
    done.push(entry);
    idx++;
    window.LD.Store.roundSave({
      queue: queue.map(q => q.de), idx, done, snapshot: snap, finished: idx >= queue.length
    });
    if (taskCtx && window.LD.FirstWeek) {
      window.LD.FirstWeek.update(taskCtx, {
        progress: idx,
        data: Object.assign({}, taskCtx.data || {}, { vocab: { queue, idx, done, finished: idx >= queue.length } })
      });
    }
    const pg = host.querySelector("#pg");
    if (pg) pg.style.width = (idx / queue.length * 100) + "%";
    const lh = host.querySelector("#leftHint");
    if (lh) lh.textContent = `已学 ${idx} / ${queue.length}`;
    const ef = host.querySelector("#efHint");
    if (ef) {
      const n = E().nextDifficulty(done.map(d => ({ ok: d.v >= 2, ms: d.ms })));
      ef.textContent = `自适应难度：L${n.level} · ${n.reason}`;
    }
    paintRecap(host); paintToday(host);
    paintStage(host, ctx);
  }

  /* 性别反应卡（原 german.js 的性别训练器）：der/die/das 三选一，不进 due 队列、
     不改 fsrs；错误进错题本，作答仍计入本轮进度。 */
  function paintGenderCard(host, ctx, c, stage) {
    const art = c.art && c.art !== "-" ? c.art : "";
    if (!art) {
      stage.innerHTML = `
        <div class="vocab-meta" style="color:var(--text-3);font-size:12.5px">性别反应</div>
        <div class="hint" style="margin-top:10px">「${esc(c.de)}」当前词库没有标注词性，跳过这张继续。</div>
        <div style="margin-top:12px"><button class="btn" id="gSkip">跳过这张</button></div>`;
      stage.querySelector("#gSkip").onclick = () => { ensureRound(); commitCard(host, ctx, { ...c, v: 2, ms: 0 }, true, 0); };
      return;
    }
    stage.innerHTML = `
      <div class="vocab-meta" style="color:var(--text-3);font-size:12.5px">性别反应 · 选出正确的冠词</div>
      <div class="vocab-word" lang="de" style="margin-top:10px">${esc(c.de)}</div>
      <div class="vocab-phon">${esc(phonetic(c.de))}</div>
      <div id="gopts" style="display:flex;gap:8px;margin-top:16px;flex-wrap:wrap">
        ${["der", "die", "das"].map(g => `<button class="btn" data-g="${g}" style="flex:1;min-width:92px">${g}</button>`).join("")}
      </div>
      <div id="gfb"></div>`;
    stage.querySelectorAll("[data-g]").forEach(b => {
      b.onclick = () => {
        ensureRound();
        const ok = b.dataset.g === art;
        const ms = Date.now() - t0;
        stage.querySelectorAll("[data-g]").forEach(x => {
          x.disabled = true;
          if (x.dataset.g === art) x.style.background = "var(--ok-soft)";
          else if (x === b) x.style.background = "var(--danger-soft)";
        });
        window.LD.Store.logAnswer({ type: "vocab", ability: "grammar", ok, ms, item: c.de, skill: "gender:" + c.de, roundId });
        if (!ok) window.LD.Store.addWrong({
          module: "单词", type: "性别", wrong: c.de,
          right: `${art} ${c.de} — ${c.zh}`, source: c.ex || "", why: `「${c.de}」是 ${art} ${c.de}`
        });
        const fb = stage.querySelector("#gfb");
        if (fb) fb.innerHTML = `
          <div class="corr-item" style="margin-top:14px"><div class="row">
            <span class="${ok ? "badge-v" : "badge-x"}">${ok ? "✓" : "✕"}</span>
            <div><div style="font-size:13.5px"><b>${art}</b> ${esc(c.de)} — ${esc(c.zh)}</div>
            <div class="why">BKT 掌握概率 ${Math.round(E().bktState("gender:" + c.de) * 100)}%</div></div>
          </div></div>
          <div style="margin-top:10px;text-align:right"><button class="btn btn-primary" id="gnext">${idx + 1 >= queue.length ? "完成本轮" : "下一张"}</button></div>`;
        const nx = stage.querySelector("#gnext");
        if (nx) nx.onclick = () => commitCard(host, ctx, { ...c, v: ok ? 2 : 0, ms }, ok, ms);
      };
    });
  }

  function paintRecap(host) {
    host.querySelector("#recap").innerHTML = done.slice(-6).reverse().map(d => `
      <div class="list-item" style="padding:7px 0">
        <span class="${d.v >= 2 ? "badge-v" : "badge-x"}" style="width:20px;height:20px;border-radius:6px;display:grid;place-items:center;font-size:12px;background:${d.v >= 2 ? "var(--ok-soft)" : "var(--danger-soft)"};color:${d.v >= 2 ? "var(--ok)" : "var(--danger)"}">${d.v >= 2 ? "✓" : "✕"}</span>
        <div class="main"><div class="t1">${d.art !== "-" ? `<span class="${genClsOf(d.art)}">${esc(d.art)}</span> ` : ""}${esc(d.de)}</div><div class="t2">${esc(d.zh)}</div></div>
        <button class="btn btn-sm" type="button" data-say="${esc(d.de)}" aria-label="朗读 ${esc(d.de)}">${window.LD.icon("volume")}</button>
      </div>`).join("");
    /* 事件委托绑定朗读按钮（2026-11-18 修复 S3：不再用内联 onclick 拼词） */
    const recap = host.querySelector("#recap");
    if (recap) {
      recap.querySelectorAll("[data-say]").forEach(b => {
        b.onclick = () => speak(b.dataset.say);
      });
    }
  }

  function finishRound(host, ctx) {
    const st = host.querySelector("#stage");
    const okN = done.filter(d => d.v >= 2).length;
    const ms = Math.round(done.reduce((a, d) => a + d.ms, 0) / 1000);
    if (!roundSaved) {
      window.LD.Store.addSession({ module: "vocab", ms: ms * 1000, count: done.length });
      roundSaved = true;
    }
    const run = taskCtx || (window.LD.FirstWeek ? window.LD.FirstWeek.contextFor("vocab") : null);
    if (run && window.LD.FirstWeek) {
      window.LD.FirstWeek.update(run, { data: Object.assign({}, run.data || {}, { vocab: { queue, idx, done, finished: true } }) });
      window.LD.FirstWeek.evidence(run, "词汇自评");
    }
    /* 本轮走完：轮次状态清掉，下次进入重新开始，不再拿一份 finished 的旧队列当起点 */
    window.LD.Store.roundClear();
    roundId = ""; snap = null;
    const planned = !!(run && run.taskId);
    st.innerHTML = `
      <div style="text-align:center;padding:20px 0">
        <div class="fin-ico">${window.LD.icon("check")}</div>
        <h2 style="margin:10px 0 4px">本轮完成</h2>
        <div style="color:var(--text-3)">${done.length} 词 · 自评想起 ${okN} · 用时 ${Math.floor(ms / 60)} 分 ${ms % 60} 秒</div>
        <div style="color:var(--text-3);font-size:12.5px;margin-top:4px">今日已学 ${window.LD.Store.todayMinutes()} 分钟（会话制）</div>

        ${planned
          ? window.LD.FirstWeek.receipt(run, {
            summary: `词汇本轮完成 ${done.length} 词`,
            detail: `自评想起 ${okN} 词 · 用时 ${Math.floor(ms / 60)} 分 ${ms % 60} 秒`,
            evidence: "词汇自评",
            source: "vocab-round",
            label: "完成词汇任务",
            embedded: true
          })
          : `<div class="btn-row" style="justify-content:center;margin-top:18px">
              <button class="btn btn-primary" id="again">再来一轮</button>
              <button class="btn" id="toNote">查看错题本</button><button class="btn" id="toBoard">学情分析</button>
            </div>`}
      </div>`;
    const again = st.querySelector("#again");
    if (again) again.onclick = () => ctx.go("vocab");
    const toNote = st.querySelector("#toNote");
    if (toNote) toNote.onclick = () => ctx.go("notebook");
    const toBoard = st.querySelector("#toBoard");
    if (toBoard) toBoard.onclick = () => ctx.go("analytics");
  }

  /* 词性三色（der/die/das 小面积冠词标记；复数 die 会落到 f 色，属可接受的启发式） */
  function genClsOf(art) {
    return { der: " gen-m", die: " gen-f", das: " gen-n" }[String(art || "").toLowerCase()] || "";
  }
  const posMap = { n: "名词", v: "动词", adj: "形容词", adv: "副词", conj: "连词", prep: "介词", phrase: "短语" };
  const posName = p => posMap[p] || p || "";

  function levelDistribution() {
    const levels = (window.LD.Engine && LD.Engine.LEVELS) || ["A1", "A2", "B1", "B2", "C1", "C2"];
    const n = {};
    (window.LD_LEX || []).forEach(w => { n[w[4]] = (n[w[4]] || 0) + 1; });
    return levels.filter(l => n[l]).map(l => `${l} ${n[l]}`).join(" · ");
  }

  /* 音标：统一走 src/phonetics.js 的规则式 G2P，避免词卡与发音专项两套结果 */
  /* 外来词（Computer / Handy / Café / Restaurant…）不守德语拼读规则，规则推导会给出错音标。
     没把握时宁可不显示：含不接 h/k 的 c、含 y、é/è、或英法式词尾的词一律跳过 */
  const LOANWORD = /c(?![hk])|y|[éèêàç]|(?:aurant|ique|eur|ance|ence)$|^(?:jazz|job|jeans|team|fair|cool|okay|baby|garage|training|meeting|marketing|shopping)$/i;
  function phonetic(w) {
    if (!w) return "";
    if (LOANWORD.test(String(w).trim())) return "";
    try {
      if (window.LD.Phonetics && window.LD.Phonetics.wordPhones) {
        const p = window.LD.Phonetics.wordPhones(w).join("");
        return p ? "/" + p + "/" : "";
      }
    } catch (e) { /* G2P 失败时宁可留空，也不回退到字母映射 */ }
    return "";
  }

  /* 无德语语音包时只提示一次（会话级），避免点击无声被当成按钮故障 */
  let voiceHintTold = false;
  function sayVoiceHint() {
    if (voiceHintTold) return;
    /* 只在用户刚点过发音时提示；自动播放、页面初始化触发的发声不打扰 */
    const ua = navigator.userActivation;
    if (ua && !ua.isActive) return;
    voiceHintTold = true;
    try {
      window.LD.UI.toast("没有找到德语语音，无法发音。Windows：设置 → 时间和语言 → 语音 → 添加语音 → Deutsch，装好后刷新页面", "info");
    } catch (e) { /* toast 不可用时静默 */ }
  }

  /* 语音合成：rate 可调（听力模块的语速滑杆依赖此参数）；opts 支持指定音色/音高/播完回调/不清理队列 */
  function speak(text, rate, opts) {
    opts = opts || {};
    if (!("speechSynthesis" in window)) {
      if (opts.onend) opts.onend();
      return;
    }
    /* 无德语语音包时发声只会静默失败，先挡掉并给用户指引 */
    if (!opts.voice && deVoices().length === 0) {
      sayVoiceHint();
      if (opts.onend) opts.onend();
      return;
    }
    const u = new SpeechSynthesisUtterance(text);
    const reg = window.LD.UI.registerSpeech; const unreg = window.LD.UI.unregisterSpeech;
    if (reg) reg(u);
    const uEnd = u.onend, uErr = u.onerror;
    u.onend = e => { if (unreg) unreg(u); if (uEnd) uEnd.call(u, e); };
    u.onerror = e => { if (unreg) unreg(u); if (uErr) uErr.call(u, e); };
    u.lang = "de-DE";
    u.rate = rate || 0.92;
    u.pitch = opts.pitch != null ? opts.pitch : 1;
    if (opts.voice) u.voice = opts.voice;
    if (!opts.keepQueue) speechSynthesis.cancel();
    if (opts.onend) u.onend = opts.onend;
    speechSynthesis.speak(u);
  }

  /* 德语语音包探测：无德语 voice 时 TTS 实际发不出声（听力模块据此给出安装指引） */
  function deVoices() {
    if (!("speechSynthesis" in window)) return [];
    try { return (speechSynthesis.getVoices() || []).filter(v => /^de/i.test(v.lang || "")); }
    catch (e) { return []; }
  }

  window.LD.SpeechUtil = { say: speak, phonetic, deVoices };
  /* 报错闭环：该词曾被用户在词卡页报过错时，词卡显式回执，避免纠错石沉大海 */
  function reportEcho(de) {
    try {
      const s = S();
      const key = String(de || "").toLowerCase();
      const mine = (s.contentReports || []).filter(r => String(r.de || "").toLowerCase() === key);
      if (!mine.length) return "";
      const fields = [...new Set(mine.flatMap(r => r.fields || []))].join("、");
      return `<div class="hint" style="margin:4px 0 0">你曾反馈该词条的「${esc(fields)}」问题（${mine.length} 条，已存入学习数据导出）。</div>`;
    } catch (e) { return ""; }
  }

  /* 模块元数据：分组 / 图标 / 名称 / 优先级 / 顺序 / 简介（导航与首页据此渲染） */
  Object.assign(Mod, { label: "单词练习", icon: "▤", group: "学习闭环", priority: "P0", order: 2, ds: "SM-2 间隔重复 + HLR 半衰期调度 + 自适应难度，图文卡片与发音" });
  window.LD.define("vocab", Mod);
  function toast(m, t) { window.LD.UI && window.LD.UI.toast(m, t); }
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
})();
