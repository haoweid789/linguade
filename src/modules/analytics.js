/* 模块 6 · 学情分析：正确率趋势 / 能力雷达 / 分类表现 / 学习热力日历 */
(function () {
  const S = () => window.LD.Store.s, E = () => window.LD.Engine;

  const Mod = {
    title: "学情分析",
    desc: "学习数据闭环：趋势、薄弱点雷达、分类正确率与学习时长分布",
    render(host, ctx) {
      window.LD.Store.visit("analytics");
      const s = S();
      const recent = s.log.slice(-300);
      // 近 14 天趋势（按天聚合正确率）
      const days = [];
      for (let i = 13; i >= 0; i--) {
        const d = new Date(); d.setHours(0, 0, 0, 0); d.setDate(d.getDate() - i);
        const key = window.LD.Store.dayKey(d);
        const rec = recent.filter(r => window.LD.Store.dayKey(new Date(r.t)) === key);
        const acc = rec.length ? Math.round(rec.filter(r => r.ok).length / rec.length * 100) : null;
        days.push({ k: (d.getMonth() + 1) + "/" + d.getDate(), v: acc, n: rec.length, full: key });
      }
      const today = window.LD.Store.todayMinutes(), target = s.profile.dailyMin || 30;
      const totalMin = Object.values(s.daily).reduce((a, b) => a + b, 0);
      const totalLog = s.log.length;
      const acc = totalLog ? Math.round(s.log.filter(l => l.ok).length / totalLog * 100) : 0;
      const weak = E().weakPoints();
      const due = E().dueCount();
      const m = E().masterySummary();
      const badges = window.LD.Store.badgeList();

      host.innerHTML = `
        <div class="page-head"><h1>学情分析</h1>
          <p>数据驱动的学习闭环看板 · 全部数据来自本地学习记录${s.cfg.backend ? "，并可同步至后端" : ""}</p></div>
        <div class="grid g4" style="margin-bottom:14px">
          <div class="card card-pad stat"><div class="k">累计学习</div><div class="v">${totalMin}<small>分钟</small></div><div class="s">连续 ${window.LD.Store.streak()} 天 · 最长 ${s.bestStreak || 0} 天${(s.freezes || 0) > 0 ? ` · ❄ ${s.freezes}` : ""}</div></div>
          <div class="card card-pad stat"><div class="k">今日进度</div><div class="v">${Math.min(today, target)}<small>/${target}分</small></div><div class="s"><div class="pbar" style="margin-top:5px"><div class="pbar-in" style="width:${Math.min(100, today / target * 100)}%"></div></div></div></div>
          <div class="card card-pad stat"><div class="k">累计作答</div><div class="v">${totalLog}<small>题</small></div><div class="s">总正确率 ${acc}%</div></div>
          <div class="card card-pad stat"><div class="k">待复习词条</div><div class="v">${due}</div><div class="s">间隔重复队列</div></div>
        </div>
        <div class="grid g2" style="margin-bottom:14px">
          <div class="card card-pad"><h2 style="margin:0 0 10px;font-size:13.5px">近 14 天正确率趋势</h2><div id="trend"></div></div>
          <div class="card card-pad"><h2 style="margin:0 0 10px;font-size:13.5px">六维能力画像</h2>
            <div id="radar"></div>
            <div class="hint" style="text-align:center;margin-top:-6px">最薄弱：${weak.weakest.map(w => nameOf(w.key)).join(" / ")}</div></div>
        </div>
        <div class="grid g2" style="margin-bottom:14px">
          <div class="card card-pad">
            <h2 style="margin:0 0 10px;font-size:13.5px">分类正确率</h2>
            ${weak.byType.length ? `<table class="tbl"><thead><tr><th>类型</th><th>题量</th><th>正确率</th><th>状态</th></tr></thead><tbody>
              ${weak.byType.map(t => `<tr><td>${typeLabel(t.key)}</td><td>${t.total}</td><td>${t.acc}%</td>
                <td><span class="tag ${t.acc >= 80 ? "tag-ok" : t.acc >= 60 ? "tag-warn" : "tag-danger"}">${t.acc >= 80 ? "稳固" : t.acc >= 60 ? "波动" : "薄弱"}</span></td></tr>`).join("")}
            </tbody></table>` : `<div class="empty"><div class="big">▥</div><strong>暂无分类数据</strong><p>先去做一轮练习，正确率分类会自动生成。</p></div>`}
          </div>
          <div class="card card-pad">
            <h2 style="margin:0 0 10px;font-size:13.5px">近 8 周学习时长（分钟）</h2><div id="weekBars"></div>
          </div>
        </div>
        <div class="grid g2" style="margin-bottom:14px">
          <div class="card card-pad">
            <h2 style="margin:0 0 10px;font-size:13.5px">BKT 知识点掌握度分布</h2>
            <div id="mastery"></div>
            <div class="hint" style="text-align:center">${m.n ? `共 ${m.n} 个知识点 · 已达掌握阈值（≥95%）${m.mastered} 个` : "还没有知识点记录；先做一轮练习再回来。"}</div>
          </div>
          <div class="card card-pad">
            <h2 style="margin:0 0 10px;font-size:13.5px">最需要优先复习的知识点</h2>
            <div id="weakSkills"></div>
          </div>
        </div>
        <div class="card card-pad" style="margin-bottom:14px">
          <h2 style="margin:0 0 10px;font-size:13.5px">成就徽章 <span class="tag">${badges.filter(b => b.got).length} / ${badges.length}</span></h2>
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px">
            ${badges.map(b => `
              <div style="padding:10px;border-radius:10px;border:1px solid ${b.got ? "var(--brand)" : "var(--line)"};background:${b.got ? "var(--brand-soft)" : "var(--panel-2)"};opacity:${b.got ? 1 : .55}">
                <div class="badge-ic" style="line-height:1">${b.got ? window.LD.icon(b.ic) : window.LD.icon("lock")}</div>
                <div style="font-size:12.5px;font-weight:600;margin-top:5px">${b.nm}</div>
                <div style="font-size:12px;color:var(--text-3);margin-top:2px;line-height:1.5">${b.desc}</div>
              </div>`).join("")}
          </div>
          <div class="hint" style="margin-top:8px">徽章记录里程碑（连胜 / 词汇量 / 模块覆盖 / 特殊时段学习），全部本地保存；连胜冻结与复活记录计入「不屈连胜」。</div>
        </div>
        <div class="card card-pad">
          <h2 style="margin:0 0 10px;font-size:13.5px">近 10 周学习热力图</h2>
          <div id="heat" style="display:flex;gap:3px;flex-wrap:wrap"></div>
          <div style="display:flex;align-items:center;gap:6px;margin-top:10px;font-size:12px;color:var(--text-3)">
            <span>少</span>
            ${[0, 1, 2, 3, 4].map(l => `<span style="width:12px;height:12px;border-radius:3px;background:${heatColor(l)}"></span>`).join("")}
            <span>多</span>
          </div>
        </div>`;

      window.LD.Charts.line(host.querySelector("#trend"), days.map(d => ({ k: d.k, v: d.v })), { h: 190 });
      window.LD.Charts.radar(host.querySelector("#radar"), E().radarData(), { h: 230 });
      // 近 8 周时长
      const weeks = [];
      for (let i = 7; i >= 0; i--) {
        let sum = 0;
        for (let j = 0; j < 7; j++) {
          const d = new Date(); d.setDate(d.getDate() - (i * 7 + j));
          sum += s.daily[window.LD.Store.dayKey(d)] || 0;
        }
        weeks.push({ k: "W" + (8 - i), v: sum });
      }
      const weekSum = weeks.reduce((a, w) => a + w.v, 0);
      if (weekSum > 0) {
        window.LD.Charts.bars(host.querySelector("#weekBars"), weeks, { h: 170 });
      } else {
        host.querySelector("#weekBars").innerHTML = `<div class="empty"><div class="big">▥</div><strong>暂无时长记录</strong><p>先去做一轮练习，学习时长会自动统计。</p></div>`;
      }

      // BKT 掌握度分布：没有任何知识点时不要画 5 根 0 值柱（视觉上像「全部没掌握」）
      const BANDS = ["0–20%", "20–40%", "40–60%", "60–80%", "80–100%"];
      const masteryBox = host.querySelector("#mastery");
      const hasSkill = Object.keys(s.bkt || {}).length > 0;
      if (hasSkill) {
        window.LD.Charts.bars(masteryBox,
          m.bands.map((v, i) => ({ k: BANDS[i], v, color: ["var(--chart-4)", "var(--chart-2)", "var(--chart-5)", "var(--chart-1)", "var(--chart-3)"][i] })),
          { h: 160 });
      } else {
        masteryBox.innerHTML = `<div class="empty"><div class="big">▥</div><strong>还没有知识点记录</strong><p>先去「句法纠错」跑一轮，这里会按知识点汇总掌握度。</p><button type="button" class="btn btn-primary" id="toSyntax">去句法纠错</button></div>`;
      }
      const toSyntax = host.querySelector("#toSyntax");
      if (toSyntax) toSyntax.onclick = () => window.LD.router.go("syntax");

      // 最弱知识点
      const bkt = s.bkt || {};
      const worst = Object.keys(bkt).map(k => ({ k, v: bkt[k] })).sort((a, b) => a.v - b.v).slice(0, 6);
      host.querySelector("#weakSkills").innerHTML = worst.length
        ? `<table class="tbl"><thead><tr><th>知识点</th><th>掌握概率</th><th>预测正确率</th><th>训练次数</th></tr></thead><tbody>
            ${worst.map(w => `<tr><td>${skillName(w.k)}</td><td>${Math.round(w.v * 100)}%</td>
              <td>${E().bktPredict(w.k)}%</td><td>${(s.bktN && s.bktN[w.k]) || 0}</td></tr>`).join("")}
          </tbody></table>`
        : `<div class="empty"><div class="big">▥</div><strong>还没有知识点记录</strong><p>先去做一轮单词或专项训练，这里会按知识点汇总掌握度。</p></div>`;

      // 热力图
      const heat = host.querySelector("#heat");
      const cells = [];
      for (let i = 69; i >= 0; i--) {
        const d = new Date(); d.setDate(d.getDate() - i);
        const key = window.LD.Store.dayKey(d);
        const v = s.daily[key] || 0;
        cells.push(`<div title="${key} · ${v} 分钟" style="width:14px;height:14px;border-radius:3px;background:${heatColor(level(v))}"></div>`);
      }
      heat.innerHTML = cells.join("");
    }
  };

  const level = v => v === 0 ? 0 : v < 15 ? 1 : v < 30 ? 2 : v < 60 ? 3 : 4;
  const heatColor = l => ["var(--line-soft)", "#e4e8ee", "#c3ccd9", "#8b9bb3", "#5b6f90"][l];
  const nameOf = k => ({ vocab: "词汇", grammar: "语法", reading: "阅读", listening: "听力", speaking: "口语", writing: "写作" }[k] || k);
  /* 题型/模块 key 的中文名（分类正确率表用） */
  const typeLabel = k => ({ vocab: "单词", grammar: "句法纠错", chat: "对话室", speaking: "口语", listening: "听力", reading: "阅读", writing: "写作", speech: "口语测评", drill: "专项训练", phonetics: "发音", diagnose: "能力诊断", notebook: "错题本", sandbox: "算法沙盘", ocrgrade: "拍照批改", mockexam: "全真模考", interview: "AI 面试", weak: "弱点突破" }[k] || k);
  const skillName = k => {
    const [pre, valRaw] = k.split(":");
    const val = String(valRaw || "").replace(/^[a-z]{2,4}$/, s => s.toUpperCase());   // aps → APS
    return ({ v: "词汇 ", g: "语法点 ", art: "冠词 ", verb: "变位 ", aux: "助动词 ", prep: "介词 ", chat: "对话 ", speak: "口语 ", write: "写作 ", hear: "听力 ", g2: "语法点 " }[pre] || "") + (val || k);
  };

  /* 模块元数据：分组 / 图标 / 名称 / 优先级 / 顺序 / 简介（导航与首页据此渲染） */
  Object.assign(Mod, { label: "学情分析", icon: "◧", group: "沉淀与复盘", priority: "P1", order: 10, ds: "趋势、雷达、BKT 掌握度分布、成就徽章墙与学习热力" });
  window.LD.define("analytics", Mod);
})();
