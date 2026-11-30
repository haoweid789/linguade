/* 模块 · 答辩演示模式：把分散在各处的差异化亮点串成一条可控的讲解路径
   只读，不写入任何 Store 数据、不新增持久化字段、不改变任何既有模块的行为；
   仅通过路由可达（不进导航与首页），用于演示时按顺序讲解。 */
(function () {
  const STEPS = [
    {
      k: "offline",
      nm: "离线优先，不是「能离线」",
      body: "整个系统可以只是一个 index.html，双击打开即用，不请求任何外部资源。源码在 tools/build.py 里把所有模块、内容包内联进单文件，产物经过「无外部资源引用」的自动校验。",
      hint: "现场可演示：断开网络，刷新页面，功能照常。"
    },
    {
      k: "sandbox",
      nm: "算法可复现，不是一句主张",
      body: "「算法沙盘」用同一个虚拟学生、同一批词，同时跑 HLR / SM-2 / Leitner / DSR 四套调度算法，参数（遗忘速度、每日新词、目标保持率、随机种子）随手改、结果立即变。",
      hint: "现场可演示：改随机种子重新运行，证明同参数结果可复现；改参数看结论如何变化。",
      route: "sandbox",
      label: "打开算法沙盘"
    },
    {
      k: "placement",
      nm: "先知道起点，再谈计划",
      body: "分级测评用词汇分层抽样 + 语法抽题给出参考级别与词汇量区间，首页与计划据此倒排任务——但文案始终写「参考级别」，不冒充官方认证。",
      hint: "现场可演示：进入分级测评，展示题型与结果页的诚实表述措辞。",
      route: "placement",
      label: "打开分级测评"
    },
    {
      k: "notebook",
      nm: "练错会被记住，下次还会再见",
      body: "任意模块的错题都自动沉淀进错题本，按类型组卷重练；配合 HLR 半衰期调度和 BKT 掌握度估计，决定什么时候该再见这道题。",
      hint: "现场可演示：打开错题本，展示跨模块来源和重练入口。",
      route: "notebook",
      label: "打开错题本"
    },
    {
      k: "portable",
      nm: "数据是你的，不是我们的",
      body: "默认所有学习数据只存在浏览器本地；首页「导出 JSON」随时可以把完整学习档案带走，还支持 Anki 兼容 TSV、CSV、Markdown 阶段报告等格式，换工具、换设备都带得走。",
      hint: "现场可演示：回到首页点「导出 JSON」，展示导出的数据结构。",
      route: "home",
      label: "回到首页"
    }
  ];

  const Mod = {
    title: "答辩演示模式",
    desc: "把离线单文件、可复现算法、分级测评、错题闭环、数据可导出这几个差异化点串成一条讲解路径",
    render(host) {
      host.innerHTML = `
        <div class="page-head">
          <h1>答辩演示模式</h1>
          <p>这不是一个学习功能，只是把产品里分散的几个差异化点串成一条可控的讲解顺序，方便演示时照着讲。不读取也不修改任何学习数据。</p>
        </div>
        <div class="grid" style="display:flex;flex-direction:column;gap:12px">
          ${STEPS.map((s, i) => `
            <div class="card card-pad">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px">
                <div>
                  <div style="font-size:12px;color:var(--text-3)">第 ${i + 1} 步</div>
                  <h2 style="margin:4px 0 0;font-size:16px">${s.nm}</h2>
                </div>
                ${s.route ? `<a class="btn btn-primary" data-demo-route="${s.route}" href="#${s.route}">${s.label}</a>` : ""}
              </div>
              <p style="margin:10px 0 0;font-size:14px;color:var(--text-2);line-height:1.8">${s.body}</p>
              <div class="hint" style="margin-top:8px">${s.hint}</div>
            </div>`).join("")}
        </div>
        <div class="hint" style="margin-top:14px">本页只读，不污染真实学习数据；也不出现在侧栏导航或首页，仅通过本路由访问。</div>`;
    }
  };

  /* 模块元数据：order 置于现有最大值之后，不进导航与首页（nav:"more"），仅路由可达 */
  Object.assign(Mod, { label: "答辩演示模式", icon: "zap", group: "智能内核", priority: "P2", order: 100, nav: "more", trackVisit: false, ds: "把离线单文件、可复现算法、分级测评、错题闭环、数据可导出串成一条讲解路径" });
  window.LD.define("demo", Mod);
})();
