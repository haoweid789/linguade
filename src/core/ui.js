/* LinguaDE · UI 层：全局提示 / 顶栏状态 / 设置抽屉 / 外壳事件
 * 从原 main.js 抽出，供模块通过 LD.UI.toast(...) 调用。
 */
(function () {
  const LD = (window.LD = window.LD || {});
  const S = () => LD.Store.s;
  const fmtTime = t => t ? new Date(+t).toLocaleString("zh-CN") : "未知";

  /* 网络错误 → 白话（学习者界面永不出现裸 HTTP 状态码；管理员诊断页另有原始细节） */
  function netErr(e) {
    const m = String((e && e.message) || e || "");
    if (/Failed to fetch|NetworkError|Load failed|ERR_INTERNET|abort|timed? ?out|超时/i.test(m)) return "网络不通，或后端没有响应";
    if (/后端未配置大模型/.test(m)) return "后端还没有配置大模型";
    const http = m.match(/HTTP\s*(\d{3})/i);
    if (http) {
      const n = +http[1];
      if (n === 404) return "后端接口不存在（网站可能没有部署 /api）";
      if (n === 501) return "后端还没有配置大模型通道";
      if (n === 422) return "请求被后端拒绝（格式不对）";
      if (n === 400) return "请求被后端拒绝";
      if (n === 401 || n === 403) return "没有通过后端的身份验证";
      if (n >= 500) return "后端服务出错了，稍后再试";
      return "请求没有成功";
    }
    return m || "未知原因";
  }

  function toast(msg, type) {
    const wrap = document.getElementById("toastWrap");
    if (!wrap) return;
    const d = document.createElement("div");
    d.className = "toast " + (type || "info");
    d.textContent = msg;
    wrap.appendChild(d);
    setTimeout(() => { d.style.opacity = 0; d.style.transform = "translateX(20px)"; setTimeout(() => d.remove(), 300); }, 2600);
  }

  /* 顶栏状态：连胜 / 等级 / 冻结 / 错题角标 / 模块就绪度 */
  function updateChips() {
    const gamify = S().cfg.gamify !== false;
    const streakVal = document.getElementById("streakVal");
    if (streakVal) streakVal.textContent = LD.Store.streak();

    const streakChip = document.getElementById("streakChip");
    if (streakChip) {
      streakChip.style.display = gamify ? "" : "none";
      const fr = S().freezes || 0;
      let fv = streakChip.querySelector("#freezeVal");
      if (fr > 0) {
        if (!fv) {
          fv = document.createElement("span");
          fv.id = "freezeVal";
          fv.style.marginLeft = "5px";
          streakChip.appendChild(fv);
        }
        fv.textContent = "❄" + fr;
        streakChip.title = `连续学习 ${LD.Store.streak()} 天 · 连胜冻结 ${fr} 次`;
      } else if (fv) fv.remove();
    }

    const lv = LD.Store.levelInfo();
    const chip = document.getElementById("levelChip");
    if (chip) {
      chip.style.display = gamify ? "" : "none";
      chip.textContent = `Lv.${lv.level} · ${lv.xp} XP`;
      chip.title = `目标 ${S().profile.exam} · 经验值只增不减`;
    }

    const badge = document.getElementById("badgeWrong");
    if (badge) {
      const n = LD.Store.wrongPending().length;
      badge.textContent = n;
      badge.style.display = n ? "" : "none";
    }

    const vis = LD.Store.visitedCount();
    const pct = Math.round(vis.done / vis.total * 100);
    const pctEl = document.getElementById("readyPct");
    const barEl = document.getElementById("readyBar");
    const countEl = document.getElementById("readyCount");
    if (pctEl) pctEl.textContent = pct + "%";
    if (barEl) barEl.style.width = pct + "%";
    if (countEl) {
      countEl.textContent = vis.done + "/" + vis.total;
      if (countEl.parentElement) countEl.parentElement.title = "已打开过的模块 / 全部模块";
    }
  }

  /* 链路状态徽标：显示后端 / 大模型 / 语音 / 缓存的可用性（打开设置时刷新） */
  function paintHealth() {
    const body = document.querySelector("#settingsDrawer .drawer-body");
    if (!body) return;
    let box = document.getElementById("healthBadges");
    if (!box) {
      box = document.createElement("div");
      box.id = "healthBadges";
      box.style.cssText = "display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px";
      body.insertBefore(box, body.firstChild);
    }
    if (!LD.Backend || !LD.Backend.ready()) {
      box.innerHTML = `<span class="tag tag-warn">未配置后端 · ${LD.LLM.ready() ? "浏览器直连大模型" : "离线规则引擎"}</span>`;
      return;
    }
    box.innerHTML = `<span class="tag">后端检测中…</span>`;
    LD.Backend.health().then(h => {
      const chip = (ok, nm) => `<span class="tag ${ok ? "tag-ok" : "tag-warn"}">${nm}${ok ? " ✓" : " ✕"}</span>`;
      box.innerHTML = chip(!!h.ok, "后端") + chip(!!h.llm, "大模型") +
        chip(!!h.asr, "语音转写") + chip(!!h.redis, "Redis 缓存");
    }).catch(e => {
      box.innerHTML = `<span class="tag tag-danger">后端不可达：${netErr(e)}</span>`;
    });
  }

  /* 设置抽屉：配置读取 / 回写 / 数据导出与重置 */
  function bindSettings() {
    const drawer = document.getElementById("settingsDrawer");
    const mask = document.getElementById("drawerMask");
    if (drawer) {
      /* 表单无障碍：.form-row 里 label 与控件没有 for/id 绑定，统一补 aria-label（屏幕阅读器可读） */
      drawer.querySelectorAll(".form-row").forEach(row => {
        const lab = row.querySelector("label");
        const ctrl = row.querySelector("input, select, textarea");
        if (lab && ctrl && !ctrl.getAttribute("aria-label")) {
          const txt = String(lab.textContent || "").replace(/\s+/g, " ").trim();
          if (txt) ctrl.setAttribute("aria-label", txt.replace(/\s*[▲▼?]*$/, ""));
        }
      });
    }
    const backupStatus = document.getElementById("backupStatus");
    const paintBackupStatus = () => {
      if (!backupStatus) return;
      const day = LD.Store.localBackupDay ? LD.Store.localBackupDay() : "";
      const exported = S().lastExportAt || 0;
      const protectedAt = Math.max(day ? new Date(day + "T00:00:00").getTime() : 0, exported);
      const age = protectedAt ? Math.max(0, Math.floor((Date.now() - protectedAt) / 86400000)) : Infinity;
      if (!day && !exported) { backupStatus.textContent = "尚无每日快照；产生学习记录并再次保存后会自动建立。建议先导出一份 JSON。"; return; }
      const snapshotText = day ? `最近本机快照：${day}` : "尚无每日快照";
      const exportText = exported ? `最近导出：${new Date(exported).toLocaleDateString("zh-CN")}` : "尚无浏览器之外的导出文件";
      backupStatus.textContent = age >= 7
        ? `${snapshotText} · ${exportText}。建议现在导出 JSON 到浏览器之外。`
        : `${snapshotText} · ${exportText}。若清理浏览器站点数据，本地副本也可能被删除。`;
    };

    const paintContentReports = () => {
      const box = document.getElementById("contentReportStatus");
      const row = document.getElementById("contentReportRow");
      const btn = document.getElementById("exportReportsBtn");
      if (!box) return;
      const n = (S().contentReports || []).length;
      box.textContent = n ? `词条纠错反馈：${n} 条（导出学习数据时一并带走）` : "词条纠错反馈：暂无";
      if (row) row.hidden = !n;
      if (btn) btn.onclick = () => {
        const blob = new Blob([JSON.stringify({ exportedAt: new Date().toISOString(), count: n, reports: S().contentReports }, null, 2)], { type: "application/json" });
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = "linguade-content-reports-" + new Date().toISOString().slice(0, 10) + ".json";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        toast("纠错反馈已导出", "ok");
      };
    };

    const open = () => {
      const c = S().cfg, p = S().profile;
      document.getElementById("cfgName").value = p.name || "";
      document.getElementById("cfgExam").value = p.exam;
      document.getElementById("cfgLevel").value = p.level;
      document.getElementById("cfgDaily").value = p.dailyMin;
      document.getElementById("cfgExamDate").value = p.examDate || "";
      document.getElementById("cfgLang").value = p.lang;
      const retention = document.getElementById("cfgRetention");
      if (retention) { retention.value = Math.round((c.retention || 0.9) * 100); document.getElementById("cfgRetentionVal").textContent = retention.value + "%"; }
      if (LD.Auth) { LD.Auth.syncAccountUI(); LD.Auth.loadAdminSettings(); }
      const nf = document.getElementById("cfgNotify");
      if (nf) nf.checked = !!c.notify;
      const gf = document.getElementById("cfgGamify");
      if (gf) gf.checked = c.gamify !== false;
      paintContentReports();
      paintBackupStatus();
      paintHealth();
      drawer.classList.add("show");
      mask.classList.add("show");
    };
    const close = () => { drawer.classList.remove("show"); mask.classList.remove("show"); };
    document.getElementById("settingsBtn").onclick = open;
    document.getElementById("closeDrawer").onclick = close;
    mask.onclick = close;

    const bind = (id, key, obj) => {
      const el = document.getElementById(id);
      el.addEventListener("change", () => {
        const target = obj === "cfg" ? S().cfg : S().profile;
        target[key] = el.type === "number" ? +el.value : el.value;
        LD.Store.save();
        updateChips();
        toast("已保存", "ok");
      });
    };
    bind("cfgName", "name", "profile");
    bind("cfgExam", "exam", "profile");
    bind("cfgLevel", "level", "profile");
    document.getElementById("cfgLevel").addEventListener("change", () => {
      S().profile.levelTouched = true;
      LD.Store.save();
    });
    bind("cfgDaily", "dailyMin", "profile");
    bind("cfgLang", "lang", "profile");
    bind("cfgExamDate", "examDate", "profile");

    const retention = document.getElementById("cfgRetention");
    if (retention) retention.addEventListener("input", () => {
      document.getElementById("cfgRetentionVal").textContent = retention.value + "%";
      S().cfg.retention = (+retention.value || 90) / 100;
      LD.Store.save();
    });

    /* 学习提醒：请求浏览器通知权限（拒绝时如实提示并回退开关） */
    const notifyEl = document.getElementById("cfgNotify");
    if (notifyEl) {
      notifyEl.addEventListener("change", () => {
        if (!notifyEl.checked) { S().cfg.notify = false; LD.Store.save(); toast("提醒已关闭", "ok"); return; }
        if (!("Notification" in window)) { notifyEl.checked = false; toast("当前浏览器不支持通知", "err"); return; }
        if (Notification.permission === "granted") { S().cfg.notify = true; LD.Store.save(); toast("提醒已开启", "ok"); return; }
        Notification.requestPermission().then(p => {
          if (p === "granted") { S().cfg.notify = true; LD.Store.save(); toast("提醒已开启", "ok"); }
          else { notifyEl.checked = false; toast("通知权限被拒绝，未开启提醒", "err"); }
        });
      });
    }

    /* 游戏化开关：关闭后隐藏顶栏 XP/连胜、首页每日任务与周历 */
    const gamifyEl = document.getElementById("cfgGamify");
    if (gamifyEl) {
      gamifyEl.addEventListener("change", () => {
        S().cfg.gamify = gamifyEl.checked;
        LD.Store.save();
        updateChips();
        toast(gamifyEl.checked ? "已显示游戏化元素" : "已隐藏游戏化元素", "ok");
        if (LD.router && LD.router.current() === "home") LD.router.go("home");
      });
    }

    /* 导入：JSON（全量导出/云端快照）或 Anki TSV（front/back/source → 生词本） */
    const importBtn = document.getElementById("importBtn");
    const importFile = document.getElementById("importFile");
    if (importBtn && importFile) {
      importBtn.onclick = () => importFile.click();
      importFile.onchange = () => {
        const f = importFile.files && importFile.files[0];
        if (!f) return;
        const kind = /\.(tsv|txt)$/i.test(f.name) ? "tsv" : "json";
        const reader = new FileReader();
        reader.onload = () => {
          const r = LD.Store.importData(String(reader.result || ""), kind);
          if (!r.ok) { toast(r.error || "导入失败", "err"); return; }
          if (r.kind === "tsv") toast(`已导入 ${r.imported} 个生词`, "ok");
          else { toast("数据已恢复，正在刷新……", "ok"); setTimeout(() => location.reload(), 600); }
          importFile.value = "";
        };
        reader.onerror = () => toast("文件读取失败", "err");
        reader.readAsText(f, "utf-8");
      };
    }

    /* 从云端恢复：拉取最近一次同步快照（保留本机设置与设备标识） */
    const pullBtn = document.getElementById("pullBtn");
    if (pullBtn) pullBtn.onclick = () => {
      if (!LD.Backend || !LD.Backend.ready()) { toast("当前离线模式，未连到后端", "err"); return; }
      pullBtn.disabled = true;
      LD.Backend.pullSync().then(j => {
        pullBtn.disabled = false;
        /* 恢复也走合并：两边各学过的记录取并集，不再用一边覆盖另一边 */
        const merged = LD.Store.mergeStates(LD.Store.s, j.snapshot || {});
        if (!confirm(`云端与本机会合并：新增 ${merged.stats.added} 条 · 更新 ${merged.stats.updated} 条。\n\n本机设置与设备标识保留，任何一侧的学习记录都不会被删除。继续？`)) return;
        if (LD.Store.restoreSnapshot(merged.state)) { toast("已合并云端数据，正在刷新……", "ok"); setTimeout(() => location.reload(), 600); }
        else toast("快照格式异常，合并失败", "err");
      }).catch(e => { pullBtn.disabled = false; toast("恢复失败：" + e.message, "err"); });
    };

    document.getElementById("exportBtn").onclick = () => {
      LD.Store.markExported();
      const blob = new Blob([LD.Store.exportData()], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = "linguade-export-" + new Date().toISOString().slice(0, 10) + ".json";
      a.click();
      toast("学习数据已导出", "ok");
      if (backupStatus) backupStatus.textContent = `已在 ${new Date().toLocaleString("zh-CN")} 导出一份 JSON；请将文件保存在浏览器数据目录之外。`;
    };
    const backupBtn = document.getElementById("restoreLocalBackupBtn");
    if (backupBtn) backupBtn.onclick = async () => {
      if (!confirm("用最近一次本地自动快照覆盖当前学习数据？")) return;
      if (await LD.Store.restoreLocalBackup()) { toast("本地快照已恢复，正在刷新……", "ok"); setTimeout(() => location.reload(), 500); }
      else toast("没有可恢复的本地快照", "err");
    };
    document.getElementById("resetBtn").onclick = () => {
      if (confirm("确定清空全部学习数据？该操作不可恢复。")) {
        const oid = LD.Store.s.open_id;
        const cloud = (LD.Backend && LD.Backend.ready())
          ? LD.Store.resetCloud(oid).catch(() => {})
          : Promise.resolve();
        LD.Store.reset();
        cloud.then(() => location.reload());
      }
    };
  }

  /* 外壳事件：导航（事件委托，兼容注册表动态渲染）/ 品牌 / 主题 / 同步 / 快捷键 */
  function bindShell() {
    const sidebar = document.getElementById("sidebar");
    if (sidebar) {
      sidebar.addEventListener("click", e => {
        const item = e.target.closest(".nav-item,.nav-home");
        if (item && item.dataset.route) { e.preventDefault(); closeNav(); LD.router.go(item.dataset.route); }
      });
    }
    const brand = document.querySelector(".brand");
    if (brand) {
      brand.onclick = () => LD.router.go("home");
      /* logo 是回首页的唯一入口，必须能用键盘到达并触发 */
      brand.setAttribute("role", "link");
      brand.setAttribute("tabindex", "0");
      brand.setAttribute("aria-label", "回到今天学什么");
      brand.addEventListener("keydown", e => {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); LD.router.go("home"); }
      });
    }

    /* 移动端导航：汉堡开关 + 遮罩关闭（桌面端由 CSS 隐藏，逻辑无副作用） */
    const menuBtn = document.getElementById("menuBtn");
    const navMask = document.getElementById("navMask");
    if (menuBtn) menuBtn.onclick = () => {
      const open = sidebar && sidebar.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
      if (navMask) navMask.classList.toggle("show", !!open);
    };
    if (navMask) navMask.onclick = closeNav;
    function closeNav() {
      if (sidebar) sidebar.classList.remove("open");
      if (navMask) navMask.classList.remove("show");
      if (menuBtn) menuBtn.setAttribute("aria-expanded", "false");
    }

    const themeBtn = document.getElementById("themeBtn");
    if (themeBtn) themeBtn.onclick = () => {
      const dark = document.documentElement.classList.toggle("dark");
      S().cfg.theme = dark ? "dark" : "light";
      LD.Store.save();
    };
    const syncBtn = document.getElementById("syncBtn");
    if (syncBtn) syncBtn.onclick = () => {
      if (!LD.Backend || !LD.Backend.ready()) { toast("当前离线模式，未连到后端", "err"); return; }
      syncBtn.disabled = true;
      /* 同步已改为「先拉云端 → 字段级合并 → 推并集」：不再整档覆盖，也不需要冲突确认 */
      LD.Store.sync().then(r => {
        const m = (r && r.merge) || { added: 0, updated: 0 };
        toast(`已同步：合并云端记录（新增 ${m.added} 条 · 更新 ${m.updated} 条）`, "ok");
        if (m.added || m.updated) setTimeout(() => location.reload(), 700);
      }).catch(e => toast("同步失败：" + netErr(e), "err"))
        .finally(() => { syncBtn.disabled = false; });
    };

    document.addEventListener("keydown", e => {
      if (e.target.tagName === "TEXTAREA" || e.target.tagName === "INPUT") return;
      if (e.code === "Space" && LD.router.current() === "vocab") {
        const f = document.getElementById("view").querySelector("#flipBtn");
        if (f) { e.preventDefault(); f.click(); }
      }
    });
  }

  /* 合并模块的页签：把重叠工具（透视/弱点/发音/拍照）收进同一入口 */
  function moduleTabs(host, tabs, active) {
    const html = `<div class="module-tabs" role="tablist" aria-label="相关模块">${tabs.map(t =>
      `<button type="button" class="module-tab${t.route === active ? " active" : ""}" data-tab="${t.route}" role="tab" aria-selected="${t.route === active}">${t.label}${t.note ? `<small>${t.note}</small>` : ""}</button>`
    ).join("")}</div>`;
    const head = host.querySelector(".page-head");
    if (head) head.insertAdjacentHTML("afterend", html);
    else host.insertAdjacentHTML("afterbegin", html);
    host.querySelectorAll("[data-tab]").forEach(b => { b.onclick = () => LD.router.go(b.dataset.tab); });
  }

  LD.UI = { toast, updateChips, bindSettings, bindShell, moduleTabs, netErr };
})();
