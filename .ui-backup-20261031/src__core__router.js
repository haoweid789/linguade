/* LinguaDE · 路由层：路由分发 / 侧栏导航渲染 / 首页（总览）
 * 侧栏与首页的模块清单均来自 LD.modulesByGroup()（注册表 + 清单），不再手工维护。
 */
(function () {
  const LD = (window.LD = window.LD || {});
  const S = () => LD.Store.s;
  let curRoute = "home";

  /* 最近 7 天学习时长日历（可视化连续性） */
  function weekCalendar() {
    const s = S();
    const out = [];
    const d = new Date();
    for (let i = 6; i >= 0; i--) {
      const dt = new Date(d.getTime() - i * 86400000);
      const key = dt.toISOString().slice(0, 10);
      out.push(["日一二三四五六"[dt.getDay()], s.daily[key] || 0, i < 0]);
    }
    return out;
  }

  /* 连胜冻结 / 复活提示条（对标 Duolingo Streak Freeze & Revival） */
  function reviveHint(s) {
    const today = LD.Store.todayMinutes();
    if (today > 0) return "";
    if (s.revive && Date.now() < s.revive.until) {
      const hrs = Math.max(1, Math.ceil((s.revive.until - Date.now()) / 3600000));
      return `<div style="margin-top:10px;padding:9px 12px;border-radius:9px;background:var(--warn-soft);border:1px solid var(--warn);font-size:12.5px;line-height:1.7">
        ✦ <b>连胜复活窗口开启中</b>（约 ${hrs} 小时内有效）：完成今天的任意一次学习，即可恢复 ${s.revive.target} 天连胜。</div>`;
    }
    if (LD.Store.streakBeforeToday() === 0 && (s.bestStreak || 0) >= 3) {
      return `<div style="margin-top:10px;padding:9px 12px;border-radius:9px;background:var(--warn-soft);border:1px solid var(--warn);font-size:12.5px;line-height:1.7">
        ⚠ 连胜已中断（曾连续 ${s.bestStreak} 天）：今天开始学习即可触发复活，恢复中断前的连胜。</div>`;
    }
    const cur = LD.Store.streak();
    if (cur > 0) {
      return `<div style="margin-top:10px;padding:9px 12px;border-radius:9px;background:var(--panel-2);font-size:12.5px;color:var(--text-2)">
        🔥 今天还没学习 —— 连续 ${cur} 天的记录等你续上。</div>`;
    }
    return "";
  }

  /* 隔日未复习提醒：有到期词 + 昨天空窗 → 首页横幅拉回（通知开关之外的站内提醒面） */
  function dueReminder() {
    let due = 0;
    try { due = LD.Engine.dueCount(); } catch (e) { return ""; }
    const gap = LD.Store.streakBeforeToday() === 0 && LD.Store.todayMinutes() === 0;
    if (due > 0 && gap) {
      return `<div class="card card-pad" id="dueBanner" style="margin-bottom:14px;border-color:var(--warn);background:var(--warn-soft)">
        <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
          <div style="font-size:22px">⏰</div>
          <div style="flex:1;min-width:220px">
            <div style="font-weight:600;font-size:14px">你已隔日未复习 —— ${due} 个词条正在滑向遗忘</div>
            <div class="hint" style="margin:0">HLR 模型显示这批词的回忆概率已低于阈值，现在花 5 分钟比明天花 20 分钟更划算。</div>
          </div>
          <button class="btn btn-primary" id="dueGoVocab">去清到期词</button>
        </div></div>`;
    }
    return "";
  }

  /* 部署形态内容包发现：清单由 build.py 注入，只列真实存在的文件 */
  function contentPackBanner() {
    if (!LD.ContentPacks) return "";
    const packs = LD.ContentPacks.available();
    if (!packs.length) return "";
    const total = packs.reduce((a, p) => a + (p.count || 0), 0);
    return `<div class="card card-pad" id="packBanner" style="margin-bottom:14px;border-color:var(--accent);background:var(--warn-soft)">
      <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
        <div style="font-size:22px">📦</div>
        <div style="flex:1;min-width:220px">
          <div style="font-weight:600;font-size:14px">发现 ${packs.length} 个内容包${total ? ` · 共 ${total} 条` : ""}</div>
          <div class="hint" style="margin:0">${packs.map(p => `${p.label}${p.count ? " " + p.count : ""}${p.kind === "speech" && p.withAudio ? ` · 真人录音 ${p.withAudio} 条` : ""}${p.license ? " · " + p.license : ""}${p.generatedAt ? ` · ${p.generatedAt}` : ""}`).join(" · ")}；导入后显示来源与许可，真人录音数量单独标明。</div>
        </div>
        <button class="btn btn-primary" id="importPacks">一键导入</button>
      </div></div>`;
  }

  function backupReminder() {
    const s = S();
    if (!s.updatedAt) return "";
    const day = LD.Store.localBackupDay ? LD.Store.localBackupDay() : "";
    const protectedAt = Math.max(day ? new Date(day + "T00:00:00").getTime() : 0, s.lastExportAt || 0);
    const age = protectedAt ? Math.max(0, Math.floor((Date.now() - protectedAt) / 86400000)) : Infinity;
    if (day && age < 7) return "";
    if (age < 7) return "";
    const message = s.lastExportAt && s.lastExportAt >= (day ? new Date(day + "T00:00:00").getTime() : 0)
      ? `上次导出 JSON：${new Date(s.lastExportAt).toLocaleDateString("zh-CN")}。请将导出文件保存在浏览器数据目录之外。`
      : day ? `上次本机自动快照是 ${day}。它仍位于浏览器存储中，建议导出 JSON 保存到电脑。`
      : "尚未生成每日快照。学习数据保存在本机；建议先导出 JSON，避免浏览器站点数据清理造成损失。";
    return `<div class="card card-pad backup-reminder" role="status">
      <div><b>学习数据备份提醒</b><div class="hint">${message}</div></div>
      <button class="btn btn-primary" id="homeExportBackup">导出 JSON</button>
    </div>`;
  }

  function homeModuleCard(m, s) {
    const favorite = LD.Store.isFavorite(m.route);
    return `<div class="mod-card-wrap">
      <a class="card card-pad mod-card" href="#${m.route}" data-r="${m.route}" aria-label="打开${m.label || m.route}">
        <div class="ic" aria-hidden="true">${m.icon || ""}</div>
        <div class="nm">${m.label || m.route}</div>
        <div class="ds">${m.ds || m.desc || ""}</div>
        <div class="foot"><span class="tag ${m.priority === "P0" ? "tag-blue" : ""}">${m.priority || ""}</span>
        <span class="mod-use-count">${(s.visited[m.route] || 0) > 0 ? "已使用 " + s.visited[m.route] + " 次" : "未开始"}</span></div>
      </a>
      <button type="button" class="mod-favorite" data-favorite="${m.route}" aria-label="${favorite ? "取消收藏" : "收藏"}${m.label || m.route}" aria-pressed="${favorite}">${favorite ? "★" : "☆"}</button>
    </div>`;
  }

  /* 首页（总览）：不属于注册模块，是路由默认页 */
  const HOME = {
    title: "总览",
    desc: "",
    render(host, ctx) {
      const s = S();
      const vis = LD.Store.visitedCount();
      const all = LD.moduleList();
      const due = LD.Engine.dueCount();
      const pending = LD.Store.wrongPending().length;
      const m = LD.Engine.masterySummary();
      const lv = LD.Store.levelInfo();
      const examDate = s.profile.examDate;
      const daysLeft = examDate ? Math.max(0, Math.ceil((new Date(examDate + "T23:59:59") - new Date()) / 86400000)) : null;
      const quests = LD.Store.todayQuests();
      const tl = LD.Timeline ? LD.Timeline.status() : null;
      const routes = new Map(all.map(m => [m.route, m]));
      const recentModules = LD.Store.recentRoutes().map(r => routes.get(r)).filter(Boolean);
      const favoriteModules = (s.favorites || []).map(r => routes.get(r)).filter(Boolean);
      const abilityRoutes = [
        ["vocab", "vocab", "词汇复习"], ["grammar", "grammar", "语法练习"],
        ["listening", "listening", "听力训练"], ["speaking", "speech", "口语练习"],
        ["reading", "reading", "阅读理解"], ["writing", "writing", "写作练习"]
      ];
      const practiced = new Set((s.log || []).filter(x => x && !x.noXP && x.ability).map(x => x.ability));
      const weakest = abilityRoutes.filter(x => practiced.has(x[0])).sort((a, b) => (s.ability[a[0]] || 0) - (s.ability[b[0]] || 0))[0];
      const recommendations = [];
      if (due > 0) recommendations.push({ route: "vocab", title: `先复习 ${due} 个到期词`, reason: "按当前复习队列排序，先处理即将遗忘的内容。", time: "约 5–10 分钟" });
      if (pending > 0) recommendations.push({ route: "notebook", title: `回顾 ${pending} 条未掌握错题`, reason: "把近期错误转成下一次练习目标。", time: "约 5 分钟" });
      if (weakest && !recommendations.some(x => x.route === weakest[1])) recommendations.push({ route: weakest[1], title: `练一组${weakest[2]}`, reason: "根据近期练习记录，优先补目前较弱的一项。", time: "约 10 分钟" });
      if (recommendations.length < 3) {
        const fallback = favoriteModules.find(m => !recommendations.some(x => x.route === m.route)) || routes.get("listening");
        if (fallback) recommendations.push({ route: fallback.route, title: `继续${fallback.label || fallback.route}`, reason: favoriteModules.includes(fallback) ? "来自你收藏的常用模块。" : "用一组短练习保持学习节奏。", time: "约 10 分钟" });
      }
      const stats = [
        [String(all.length), "功能模块"],
        [String(due), "今日到期复习"],
        [(m.n ? m.avg : 0) + "%", "BKT 平均掌握度"],
        [daysLeft === null ? "未设置" : daysLeft + " 天", `距 ${s.profile.exam}`]
      ];
      host.innerHTML = `
        <div class="card cover">
          <h1>AI 多模态双语留学自适应学习陪伴系统</h1>
          <div class="sub">LinguaDE · 面向留德备考群体的多模态自适应学习陪伴系统 · 第十一届华为 ICT 大赛创新赛 · 赛题一</div>
          <div style="display:flex;justify-content:center;gap:10px;flex-wrap:wrap;margin-top:14px">
            <span class="tag tag-blue">${(window.LD_LEX || []).length} 词核心词库</span>
            <span class="tag">${(window.LD_GRAMMAR_LIBRARY || []).length} 句纠错句库</span>
            <span class="tag">${(window.LD_INTERVIEW_BANK || []).length} 道面试真题</span>
            <span class="tag ${LD.LLM.ready() ? "tag-ok" : "tag-warn"}">${LD.LLM.ready() ? "大模型已接入" : "离线规则引擎运行中"}</span>
          </div>
          <div class="grid g4 mod-grid">
            ${stats.map(([v, k]) => `<div class="card" style="padding:12px;text-align:center"><div style="font-size:22px;font-weight:700">${v}</div><div style="font-size:11.5px;color:var(--text-3)">${k}</div></div>`).join("")}
          </div>
        </div>

        ${dueReminder()}
        ${backupReminder()}
        ${contentPackBanner()}

        <section class="home-focus" aria-labelledby="todayFocusTitle">
          <div class="home-section-head"><div><h2 id="todayFocusTitle">今天先做这些</h2><p>根据到期队列、错题和近期练习生成；仅作学习安排参考。</p></div><span class="tag">目标 ${s.profile.dailyMin || 30} 分钟</span></div>
          <div class="grid g3">
            ${recommendations.slice(0, 3).map((r, i) => `<a class="card home-recommendation" href="#${r.route}" data-home-route="${r.route}">
              <span class="recommendation-index">0${i + 1}</span><b>${r.title}</b><span>${r.reason}</span><small>${r.time}</small>
            </a>`).join("")}
          </div>
        </section>

        ${recentModules.length ? `<section class="home-recent" aria-label="最近使用">
          <div class="home-section-head"><div><h2>最近使用</h2><p>回到上次练习过的模块。</p></div></div>
          <div class="recent-links">${recentModules.map(m => `<a class="recent-link" href="#${m.route}" data-home-route="${m.route}">${m.icon || ""} ${m.label || m.route}</a>`).join("")}</div>
        </section>` : ""}

        ${favoriteModules.length ? `<section class="home-favorites" aria-label="收藏模块">
          <div class="home-section-head"><div><h2>常用模块</h2><p>点击模块右上角的星标可调整收藏。</p></div></div>
          <div class="grid g3 mod-grid">${favoriteModules.map(m => homeModuleCard(m, s)).join("")}</div>
        </section>` : ""}

        ${tl && tl.stages.length ? `<div class="card card-pad" style="margin-top:14px;border-color:var(--brand)">
          <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap">
            <span class="tag tag-blue">留德进度 ${tl.currentIdx + 1} / ${tl.totalStages}</span>
            <div style="flex:1;min-width:220px">
              <div style="font-weight:600;font-size:14px">${tl.current ? tl.current.nm : ""} · <span style="color:var(--text-3);font-weight:400">${tl.current ? tl.current.months : ""}</span></div>
              <div class="hint" style="margin:2px 0 0">下一步：${tl.next ? tl.next.task.text : "本阶段任务已完成"}</div>
            </div>
            <button class="btn btn-primary" id="toTimeline">查看路径</button>
          </div>
          <div class="progress-line" style="margin-top:10px;max-width:none"><i style="width:${tl.pct}%"></i></div>
        </div>` : ""}

        <div class="grid g2" style="margin-top:14px">
          <div class="card card-pad">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
              <h3 style="margin:0;font-size:15px">今日任务</h3>
              <span class="tag tag-blue">${quests.items.filter(q => q.done).length} / ${quests.items.length} 已完成</span>
            </div>
            ${quests.items.map(q => `
              <div style="padding:9px 0;border-bottom:1px solid var(--line-soft)">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
                  <span style="font-size:13.5px;${q.done ? "color:var(--text-3);text-decoration:line-through" : ""}">${q.ic} ${q.text}</span>
                  <span style="flex-shrink:0;font-size:12px;color:${q.done ? "var(--ok)" : "var(--text-3)"}">${q.done ? `✓ +${q.xp} XP` : `${q.progress}/${q.target}`}</span>
                </div>
                <div class="progress-line" style="margin-top:7px;height:5px"><i style="width:${Math.min(100, q.progress / q.target * 100)}%;background:${q.done ? "var(--ok)" : ""}"></i></div>
              </div>`).join("")}
            <div class="hint">每日任务零点轮换；完成后立即发放 XP 奖励。</div>
          </div>
          <div class="card card-pad">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">
              <h3 style="margin:0;font-size:15px">学习节奏</h3>
              <span class="tag">连续 ${LD.Store.streak()} 天${(s.freezes || 0) > 0 ? ` · ❄ ${s.freezes}` : ""}</span>
            </div>
            <div style="display:flex;gap:6px;justify-content:space-between">
              ${weekCalendar().map(([d, min, future]) => `
                <div style="flex:1;text-align:center">
                  <div style="font-size:11px;color:var(--text-3);margin-bottom:5px">${d}</div>
                  <div style="height:52px;border-radius:8px;background:${future ? "var(--panel-2)" : min > 0 ? "linear-gradient(180deg,var(--brand),#2bb0c9)" : "var(--line-soft)"};display:grid;place-items:center;font-size:11px;color:${future ? "var(--text-3)" : min > 0 ? "#fff" : "var(--text-3)"};font-weight:600">${future ? "" : min > 0 ? min + "′" : "—"}</div>
                </div>`).join("")}
            </div>
            ${reviveHint(s)}
            <div class="divider"><span>经验值</span></div>
            <div style="display:flex;align-items:center;gap:12px">
              <div style="font-size:26px;font-weight:700;color:var(--brand)">Lv.${lv.level}</div>
              <div style="flex:1">
                <div class="progress-line" style="margin-top:0"><i style="width:${lv.pct}%"></i></div>
                <div style="display:flex;justify-content:space-between;font-size:11.5px;color:var(--text-3);margin-top:4px">
                  <span>${lv.xp} XP</span><span>${lv.maxed ? "已满级" : `距 Lv.${lv.level + 1} 还需 ${lv.next - lv.xp} XP`}</span>
                </div>
              </div>
            </div>
            <div class="hint">XP 只增不减 —— 它记录的是你的投入，不是一时的表现。${(s.freezes || 0) > 0 ? `连胜冻结 ❄ ${s.freezes} 次：断学时自动豁免一天。` : "连续学习每满 7 天获得 1 次连胜冻结（上限 3）。"}</div>
          </div>
        </div>

        ${examDate ? `<div class="card card-pad" style="margin-top:14px;border-color:var(--brand)">
          <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap">
            <div style="font-size:26px;font-weight:700;color:var(--brand)">${daysLeft}<small style="font-size:13px"> 天</small></div>
            <div style="flex:1;min-width:220px">
              <div style="font-weight:600">距 ${s.profile.exam} 考试还有 ${daysLeft} 天</div>
              <div class="hint" style="margin:0">已启用考试倒排调度（fitToExam）：复习间隔自动压缩，确保考前完成全部词条过一遍。</div>
            </div>
            <button class="btn btn-primary" id="toExamQueue">进入今日倒排队列</button>
          </div></div>` : ""}

        <div style="display:flex;justify-content:space-between;align-items:center;margin:18px 0 10px">
          <h2 style="margin:0;font-size:16px">功能模块</h2>
          <span class="tag">已启用 ${vis.done} / ${vis.total} 个模块</span>
        </div>
        ${LD.modulesByGroup().map(g => `
          <div style="margin-bottom:6px;font-size:12px;color:var(--text-3);letter-spacing:1px">${g.group}</div>
          <div class="grid g3 mod-grid" style="margin-bottom:16px">
            ${g.items.map(m => homeModuleCard(m, s)).join("")}
          </div>`).join("")}`;
      [...host.querySelectorAll(".mod-card,[data-home-route]")].forEach(c => c.onclick = e => { e.preventDefault(); ctx.go(c.dataset.r || c.dataset.homeRoute); });
      host.querySelectorAll("[data-favorite]").forEach(b => b.onclick = e => {
        e.stopPropagation();
        LD.Store.toggleFavorite(b.dataset.favorite);
        HOME.render(host, ctx);
      });
      const eq = host.querySelector("#toExamQueue");
      if (eq) eq.onclick = () => ctx.go("vocab");
      const db = host.querySelector("#dueGoVocab");
      if (db) db.onclick = () => ctx.go("vocab");
      const backupBtn = host.querySelector("#homeExportBackup");
      if (backupBtn) backupBtn.onclick = () => {
        LD.Store.markExported();
        const blob = new Blob([LD.Store.exportData()], { type: "application/json" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "linguade-export-" + new Date().toISOString().slice(0, 10) + ".json";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        LD.UI.toast("学习数据已导出到下载目录", "ok");
        backupBtn.textContent = "已导出";
        backupBtn.disabled = true;
      };
      const tlGo = host.querySelector("#toTimeline");
      if (tlGo) tlGo.onclick = () => ctx.go("plan");
      const ip = host.querySelector("#importPacks");
      if (ip) ip.onclick = () => {
        ip.disabled = true;
        ip.textContent = "导入中…";
        LD.ContentPacks.importAll((done, all) => { ip.textContent = `导入中 ${done}/${all}`; })
          .then(r => {
            LD.UI.toast(`已导入 ${r.imported} 条内容（去重后）`, "ok");
            ctx.go("home");
          })
          .catch(e => {
            ip.disabled = false;
            ip.textContent = "一键导入";
            LD.UI.toast("内容包导入失败：" + e.message, "err");
          });
      };
    }
  };

  /* 侧栏导航：按清单分组渲染（保留 nav-foot 于底部） */
  function renderNav() {
    const sidebar = document.getElementById("sidebar");
    if (!sidebar) return;
    sidebar.querySelectorAll(".nav-group").forEach(n => n.remove());
    const foot = sidebar.querySelector(".nav-foot");
    const lockNote = S().diagnosed ? "" : `<div class="nav-group">
      <div class="nav-group-title">开始之前</div>
      <div style="padding:0 14px 10px;font-size:12px;line-height:1.7;color:var(--text-3)">🔒 完成入学能力测试后解锁全部学习功能；可从结果页重新诊断。</div>
    </div>`;
    const html = lockNote + LD.modulesByGroup().map(g => `
      <div class="nav-group">
        <div class="nav-group-title">${g.group}</div>
        ${g.items.map(m => `
          <a class="nav-item${m.route === curRoute ? " active" : ""}" href="#${m.route}" data-route="${m.route}"${m.route === curRoute ? ' aria-current="page"' : ""}>
            <i>${m.icon || ""}</i><span>${m.label || m.route}</span>
            ${m.route === "notebook" ? '<b class="badge" id="badgeWrong">0</b>' : ""}
            ${(m.tags && m.tags.length) ? `<em class="tag-free">${m.tags[0]}</em>` : ""}
          </a>`).join("")}
      </div>`).join("");
    if (foot) foot.insertAdjacentHTML("beforebegin", html);
    else sidebar.insertAdjacentHTML("beforeend", html);
  }

  function go(route, payload) {
    /* 入学诊断两端都锁：未完成 → 任何路由拉回测试；已完成 → 任何入口落回首页 */
    if (!S().diagnosed) route = "diagnose";
    else if (route === "diagnose") route = "home";
    curRoute = route || "home";
    const host = document.getElementById("view");
    const mod = route === "home" ? HOME : LD.Modules[route];
    if (!mod) { LD.UI.toast("模块未找到", "err"); return; }
    /* 移动端：任何导航都收起侧栏抽屉 */
    const sb = document.getElementById("sidebar");
    if (sb) sb.classList.remove("open");
    const nm = document.getElementById("navMask");
    if (nm) nm.classList.remove("show");
    const menu = document.getElementById("menuBtn");
    if (menu) menu.setAttribute("aria-expanded", "false");
    LD.Store.visit(route === "home" ? "diagnose" : route);
    try {
      mod.render(host, { go: go, payload: payload || null });
    } catch (e) {
      console.error(e);
      host.innerHTML = `<div class="card card-pad" style="background:var(--danger-soft)">模块渲染失败：${e.message}</div>`;
    }
    [...document.querySelectorAll(".nav-item")].forEach(n => {
      const active = n.dataset.route === route;
      n.classList.toggle("active", active);
      if (active) n.setAttribute("aria-current", "page"); else n.removeAttribute("aria-current");
    });
    window.scrollTo({ top: 0, behavior: "smooth" });
    LD.UI.updateChips();
    LD.bus.emit(LD.EVENTS.ROUTE, { route: route });
  }

  LD.router = { go, renderNav, current: () => curRoute, HOME };
})();
