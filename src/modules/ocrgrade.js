/* 模块 · 拍照批改：手写/印刷德语照片 → 识别转录 → 语法纠错 / 练习批改 / 写作批改
   路线见 docs/ocr-research.md：视觉 LLM 一体化（转录 + 批改一次完成），三层降级复用 LD.LLM.ocrGrade。
   隐私：图像仅在用户主动提交时上传，服务端不落盘；前端仅内存持有。 */
(function () {
  const S = () => window.LD.Store.s;

  const MODES = [
    { k: "grammar", nm: "语法纠错", hint: "手写 / 打印的德语句子或段落" },
    { k: "exercise", nm: "练习批改", hint: "练习册、作业照片（含作答）" },
    { k: "essay", nm: "写作批改", hint: "Telc / TestDaF 作文照片" }
  ];

  let mode = "grammar", imageDataUrl = "", lastResult = null;

  const Mod = {
    title: "拍照批改",
    desc: "手写/印刷德语照片 → 识别转录 → 语法纠错 / 练习批改 / 写作批改",
    render(host, ctx) {
      /* 写作批改页「查看完整识别与批改」送来识别结果：直接按写作类型展示，不重复上传 */
      const preset = ctx && ctx.payload && ctx.payload.ocrResult;
      if (preset) mode = "essay";
      /* 徽标口径：只有真的探到视觉通道才写「已就绪」。
         旧实现只看「后端是否可达」，后端可达但没配 LLM/OCR 时也会显示就绪 —— 那是误报。 */
      const aiTagHtml = () => {
        const B = window.LD.Backend;
        const st = (B && B.visionState) ? B.visionState()
          : (window.LD.LLM && window.LD.LLM.ready() ? "direct" : "unknown");
        const label = (B && B.visionLabel) ? B.visionLabel()
          : ({ huawei: "华为云手写识别已就绪", llm: "后端视觉大模型已就绪", direct: "直连视觉模型已就绪", off: "未配置识别通道", unknown: "正在检测识别通道…" }[st]);
        const cls = (st === "huawei" || st === "llm" || st === "direct") ? "tag-ok"
          : (st === "unknown" ? "" : "tag-warn");
        const clickable = (cls === "tag-warn") ? ' role="button" tabindex="0" title="点击打开设置，配置识别通道" style="margin-left:auto;cursor:pointer"' : ' style="margin-left:auto"';
        return `<span class="tag ${cls}" id="ocrAiTag"${clickable}>${esc(label)}</span>`;
      };
      host.innerHTML = `
        <div class="page-head"><h1>拍照批改</h1>
          <p>把写在纸上的德语拍下来：一次调用同时完成「识别转录 + 批改」。手写体依赖 AI 通道（后端视觉大模型，或你在「设置」中直连的视觉模型）。</p></div>

        <div class="card card-pad" style="margin-bottom:14px">
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px">
            <span style="font-size:12px;color:var(--text-3)">批改类型</span>
            ${MODES.map(m => `<div class="scene-chip ${mode === m.k ? "active" : ""}" data-mode="${m.k}" title="${m.hint}">${m.nm}</div>`).join("")}
            ${aiTagHtml()}
          </div>
          <div class="upload-zone">
            <div class="upload-icon" aria-hidden="true">▧</div>
            <div class="upload-title">拍照或选择一张德语图片</div>
            <div class="hint">建议：光线充足、纸张平整、只拍一段文字，识别率更高。</div>
            <div class="btn-row">
              <label class="btn btn-primary" style="cursor:pointer">${window.LD.icon("camera")} 拍照 / 选择图片
                <input type="file" id="ocrFile" accept="image/*" capture="environment" style="display:none">
              </label>
              <button class="btn" id="ocrRun" disabled>开始识别与批改</button>
              <button class="btn btn-ghost" id="ocrClear">清空</button>
            </div>
            <div id="ocrPreview" class="hint">尚未选择图片。</div>
          </div>
        </div>

        ${(window.LD.Backend && LD.Backend.visionState && LD.Backend.visionState() === "off") ? NO_CHANNEL_TPL : ""}
        <div id="ocrOut"></div>

        <div class="card card-pad" style="background:var(--panel-2)">
          <div class="hint" style="margin:0">识别结果会给出「转录原文」供你校对；若转录有误，可直接编辑后点『按校正文本重新批改』（走纯文本纠错，更快更准）。图片仅在本次请求中传输，服务端不落盘。</div>
        </div>`;

      /* 模块内互相返回（2026-11-20）：与写作批改互为页签 */
      if (window.LD.UI && LD.UI.moduleTabs) {
        LD.UI.moduleTabs(host, [{ route: "writing", label: "写作批改" },
                                { route: "ocrgrade", label: "拍照批改", note: "手写识别" }], "ocrgrade");
      }
      host.querySelectorAll("[data-mode]").forEach(c => c.onclick = () => { mode = c.dataset.mode; ctx.go("ocrgrade"); });
      const input = host.querySelector("#ocrFile");
      input.onchange = () => pickImage(host, input.files && input.files[0]);
      host.querySelector("#ocrRun").onclick = () => run(host, ctx);
      const aiTag = host.querySelector("#ocrAiTag");
      if (aiTag && aiTag.getAttribute("role") === "button") {
        const openSettings = () => { const b = document.getElementById("settingsBtn"); if (b) b.click(); };
        aiTag.onclick = openSettings;
        aiTag.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openSettings(); } };
      }
      host.querySelector("#ocrClear").onclick = () => { imageDataUrl = ""; lastResult = null; ctx.go("ocrgrade"); };
      /* 探测完成后刷新徽标（用户在全站任一入口进入本页也可能赶上探测竞态） */
      if (window.LD.Backend && LD.Backend.probeHealth) {
        LD.Backend.probeHealth(1800).then(() => {
          const tag = host.querySelector("#ocrAiTag");
          if (tag) tag.outerHTML = aiTagHtml();
        }).catch(() => {});
      }
      if (preset) {
        lastResult = preset;
        const pv = host.querySelector("#ocrPreview");
        if (pv) pv.textContent = "已接收写作批改页的识别结果（不重新上传图片）。";
        paintResult(host, ctx, preset, false);
      }
    }
  };

  /* 选图 → 压缩 → 预览 */
  function pickImage(host, file) {
    if (!file) return;
    if (!/^image\//.test(file.type)) { toast("请选择图片文件", "err"); return; }
    const reader = new FileReader();
    reader.onload = () => {
      compress(reader.result).then(url => {
        imageDataUrl = url;
        host.querySelector("#ocrPreview").innerHTML = `
          <div style="display:flex;gap:12px;align-items:center">
            <img src="${url}" style="max-height:120px;border-radius:8px;border:1px solid var(--line)">
            <div style="font-size:12.5px;color:var(--text-2)">${esc(file.name)} · 已压缩至适合识别的大小<br>点击「开始识别与批改」上传。</div>
          </div>`;
        host.querySelector("#ocrRun").disabled = false;
      });
    };
    reader.readAsDataURL(file);
  }

  /* 压缩复用 LD.OCRUI.compress（单一实现，避免多处重复） */
  function compress(dataUrl) {
    return window.LD.OCRUI ? LD.OCRUI.compress(dataUrl) : Promise.resolve(dataUrl);
  }

  /* 没通道时不要发请求：直接把「怎么配」讲清楚，而不是把后端的 501 原文丢给用户。
     unknown（后端已配置但还没探出能力）不拦——让请求自己去说结论。 */
  const NO_CHANNEL_TPL = `
      <div class="card card-pad" style="border-color:var(--accent)">
        <div style="font-weight:600;margin-bottom:6px">当前没有可用的 AI 通道</div>
        <div class="hint" style="margin:0 0 10px">手写/印刷体识别需要 AI 通道：下面任意一条配置都可以。识别本身是本地无依赖的，缺的只是「读图」这一步。</div>
        <div class="hint" style="margin:0 0 6px"><b>① 后端视觉模型（全站统一，管理员配置）</b>：管理端 → <b>AI 配置 → 视觉模型</b>，填服务地址 + API Key + 支持图片的模型名，保存后全站生效。也可用环境变量 <code>LINGUANG_VISION_BASE_URL</code> / <code>LINGUANG_VISION_API_KEY</code> / <code>LINGUANG_VISION_MODEL</code>。<br><span style="color:var(--text-3)">注意：对话用的文本模型（deepseek-chat 等）不能看图，需要单独配一路视觉模型。</span></div>
        <div class="hint" style="margin:0 0 6px"><b>② 华为云手写 OCR</b>：<code>LINGUANG_OCR_BASE_URL</code> / <code>OCR_PROJECT_ID</code> / <code>OCR_AK</code> / <code>OCR_SK</code> 四项填齐</div>
        <div class="hint" style="margin:0"><b>③ 由管理员配置</b>：管理员可在 设置 → <b>视觉模型（拍照批改 / 图片识别，本机直连）</b> 填 API 地址 + Key；普通学习者请联系管理员开通识别通道</div>
      </div>`;

  /* 居中「正在识别」遮罩：显示已等待秒数；成功短暂提示后自动消失，失败保留关闭按钮 */
  function ocrWaitOverlay() {
    const wrap = document.createElement("div");
    wrap.className = "ocr-wait";
    wrap.innerHTML = '<div class="ocr-wait-card" role="status" aria-live="polite">' +
      '<div class="ocr-spinner" aria-hidden="true"></div>' +
      '<div class="ocr-wait-title">正在识别与批改…</div>' +
      '<div class="ocr-wait-sub">已等待 <b>0</b> 秒 · 通常 5–30 秒，最多等待 180 秒</div></div>';
    document.body.appendChild(wrap);
    const strong = wrap.querySelector(".ocr-wait-sub b");
    const t0 = Date.now();
    const timer = setInterval(() => { if (strong) strong.textContent = String(Math.floor((Date.now() - t0) / 1000)); }, 500);
    return {
      success() {
        clearInterval(timer);
        const c = wrap.querySelector(".ocr-wait-card");
        if (!c) return;
        c.classList.add("ok");
        c.querySelector(".ocr-wait-title").textContent = "识别成功";
        c.querySelector(".ocr-wait-sub").textContent = "正在显示结果…";
        setTimeout(() => wrap.remove(), 700);
      },
      fail(msg) {
        clearInterval(timer);
        const c = wrap.querySelector(".ocr-wait-card");
        if (!c) return;
        c.classList.add("bad");
        c.querySelector(".ocr-wait-title").textContent = "识别失败";
        c.querySelector(".ocr-wait-sub").textContent = msg || "请检查网络或识别通道后重试";
        const btn = document.createElement("button");
        btn.type = "button"; btn.className = "btn btn-sm"; btn.textContent = "关闭";
        btn.style.marginTop = "10px"; btn.onclick = () => wrap.remove();
        c.appendChild(btn);
      }
    };
  }

  function run(host, ctx) {
    if (!imageDataUrl) { toast("请先选择图片", "err"); return; }
    const out = host.querySelector("#ocrOut");
    const btn = host.querySelector("#ocrRun");
    if (navigator.onLine === false) {
      out.innerHTML = '<div class="card card-pad" style="background:var(--danger-soft)">当前离线：识别与批改需要联网（后端或直连视觉模型）。可以先把文字打出来，用句法纠错或写作批改，结果会合并。</div>';
      return;
    }
    const B = window.LD.Backend;
    const st = (B && B.visionState) ? B.visionState() : "unknown";
    if (st === "off") {
      out.innerHTML = NO_CHANNEL_TPL;
      return;
    }
    btn.disabled = true;
    out.innerHTML = `<div class="card card-pad"><div class="hint" style="margin:0">正在识别与批改……（视觉模型通常需要数秒）</div></div>`;
    const wait = ocrWaitOverlay();
    window.LD.LLM.ocrGrade(imageDataUrl, mode, { level: S().profile.level })
      .then(r => { lastResult = r; wait.success(); paintResult(host, ctx, r, false); })
      .catch(err => {
        const aborted = /abort|timeout|Timeout/i.test(String(err && err.message || err));
        wait.fail(aborted ? "等待超时（180 秒），请稍后重试或换一张更清晰的图片" : "识别失败：请检查网络或识别通道后重试");
        out.innerHTML = `<div class="card card-pad" style="background:var(--danger-soft)">${aborted ? "识别等待超时（180 秒）" : "批改没有完成"}：请检查识别通道配置或稍后重试；也可以按下方校正后的文本重新批改。</div>`;
      })
      .finally(() => { btn.disabled = false; });
  }

  function paintResult(host, ctx, r, corrected) {
    const out = host.querySelector("#ocrOut");
    if (!r || r.ok === false) {
      out.innerHTML = `
        <div class="card card-pad" style="border-color:var(--accent)">
          <div style="font-weight:600;margin-bottom:6px">暂时无法批改</div>
          <div class="hint" style="margin:0">识别没有返回结果：请确认视觉通道已配置并稍后重试；也可以按下方文本框校正后重新批改。</div>
        </div>`;
      return;
    }

    const conf = r.confidence == null ? "" : `<span class="tag ${r.confidence >= 0.8 ? "tag-ok" : "tag-warn"}">识别置信度 ${Math.round(r.confidence * 100)}%</span>`;
    const srcTag = `<span class="tag">${r.source === "vision-llm" ? "后端视觉大模型" : r.source === "direct-vision" ? "直连视觉模型" : "AI"}</span>`;
    const score = (r.score && r.score.overall != null) ? `
      <div class="card card-pad stat" style="margin-bottom:10px">
        <div class="k">综合评分</div>
        <div class="v">${esc(String(Math.round(Number(r.score.overall) || 0)))}<small> / 100</small></div>
        <div class="s">${esc(dims(r.score))}</div>
      </div>` : "";

    const corr = (r.corrections || []).map((c, i) => `
      <div class="list-item" style="padding:9px 0;align-items:flex-start">
        <span class="tag tag-danger" style="flex-shrink:0">${esc(c.type || "错误")}</span>
        <div class="main" style="margin-left:8px">
          <div class="t1 de" style="font-size:13px"><s style="color:var(--danger)">${esc(c.orig)}</s> → <b style="color:var(--ok)">${esc(c.fixed)}</b></div>
          <div class="t2">${esc(c.explain || "")}</div>
        </div>
        <button class="btn btn-sm" data-keep="${i}" title="加入错题本">✕</button>
      </div>`).join("");

    const items = (r.items || []).map(it => {
      const ok = it.verdict === "正确";
      return `<div class="list-item" style="padding:9px 0;align-items:flex-start">
        <span class="tag ${ok ? "tag-ok" : "tag-warn"}" style="flex-shrink:0">${esc(it.verdict || "")}</span>
        <div class="main" style="margin-left:8px">
          <div class="t1" style="font-size:13px">${esc(it.question || "")}</div>
          <div class="t2 de">作答：${esc(it.answer || "")}${it.correct ? ` ｜ 正确：<b>${esc(it.correct)}</b>` : ""}</div>
          <div class="t2">${esc(it.explain || "")}</div>
        </div></div>`;
    }).join("");

    out.innerHTML = `
      <div class="card card-pad" style="margin-bottom:14px;border-color:var(--brand)">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px">
          <div style="font-weight:600">识别与批改结果</div>
          <div style="display:flex;gap:6px">${conf}${srcTag}${corrected ? '<span class="tag tag-blue">按校正文本重批</span>' : ""}</div>
        </div>
        ${score}
        <h2 style="margin:10px 0 6px;font-size:13.5px">转录原文（可编辑校对）</h2>
        <textarea id="ocrTranscript" class="de" style="width:100%;min-height:90px;padding:10px;border:1px solid var(--line);border-radius:8px;background:var(--panel);color:var(--text)">${esc(r.transcript || "")}</textarea>
        <div class="btn-row" style="margin-top:8px">
          <button class="btn btn-sm" id="ocrRecorrect">按校正文本重新批改</button>
          <button class="btn btn-sm" id="ocrCopyWords">转录生词存入生词本</button>
          <button class="btn btn-sm" id="ocrToGrammar" title="把转录文本送进句法纠错，结果会合并识别侧的逐条修改">送去句法纠错</button>
          <button class="btn btn-sm" id="ocrToWriting" title="把转录文本送进写作批改，识别侧评分会并列显示">送去写作批改</button>
        </div>
        ${r.comments ? `<div class="divider"><span>总评</span></div><div style="font-size:13px;line-height:1.9;color:var(--text-2)">${esc(r.comments)}</div>` : ""}
        ${(r.suggestions || []).length ? `<div class="divider"><span>改进建议</span></div>
          <ul style="margin:0;padding-left:18px;font-size:13px;line-height:1.9;color:var(--text-2)">${r.suggestions.map(s => `<li>${esc(s)}</li>`).join("")}</ul>` : ""}
        ${r.sample ? `<div class="divider"><span>德语示范</span></div><div class="de" style="font-size:13px;line-height:1.9;color:var(--text-2);white-space:pre-wrap">${esc(r.sample)}</div>` : ""}
      </div>
      ${corr ? `<div class="card card-pad" style="margin-bottom:14px"><h2 style="margin:0 0 6px;font-size:13.5px">逐条修改（点右侧 ✕ 可加入错题本）</h2>${corr}</div>` : ""}
      ${items ? `<div class="card card-pad"><h2 style="margin:0 0 6px;font-size:13.5px">逐题判定</h2>${items}</div>` : ""}`;

    host.querySelectorAll("[data-keep]").forEach(b => b.onclick = () => {
      const c = (r.corrections || [])[+b.dataset.keep];
      if (!c) return;
      window.LD.Store.addWrong({ module: "拍照批改", type: c.type || "语法", wrong: c.orig || "", right: c.fixed || "", why: c.explain || "" });
      toast("已加入错题本", "ok");
    });

    /* 跳转：识别结果不回填到输入框就作废了，所以把 transcript 直接带过去 */
    const toGrammar = host.querySelector("#ocrToGrammar");
    if (toGrammar) toGrammar.onclick = () => {
      const t = (host.querySelector("#ocrTranscript").value || "").trim();
      if (!t) { toast("转录为空，无法送出", "err"); return; }
      ctx.go("grammar", { preset: t });
    };
    const toWriting = host.querySelector("#ocrToWriting");
    if (toWriting) toWriting.onclick = () => {
      const t = (host.querySelector("#ocrTranscript").value || "").trim();
      if (!t) { toast("转录为空，无法送出", "err"); return; }
      ctx.go("writing", { preset: t });
    };

    const rc = host.querySelector("#ocrRecorrect");
    if (rc) rc.onclick = () => {
      const t = (host.querySelector("#ocrTranscript").value || "").trim();
      if (!t) { toast("转录为空", "err"); return; }
      rc.disabled = true;
      window.LD.LLM.correct(t).then(res => {
        const r2 = Object.assign({}, r, {
          transcript: t,
          corrections: res.issues || [],
          comments: (r.comments || "") + "（已按你校正后的文本重新批改）"
        });
        paintResult(host, ctx, r2, true);
      }).catch(() => toast("重新批改没有完成：请稍后重试，或检查网络后再次提交。", "err")).finally(() => { rc.disabled = false; });
    };

    const cw = host.querySelector("#ocrCopyWords");
    if (cw) cw.onclick = () => {
      const t = host.querySelector("#ocrTranscript").value || "";
      const words = [...new Set(t.match(/[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß-]{3,}/g) || [])].slice(0, 20);
      let n = 0;
      words.forEach(w => { if (window.LD.Store.addWord({ de: w, ctx: t.slice(0, 120), scene: "ocr" })) n++; });
      toast(n ? `已收录 ${n} 个生词` : "没有可收录的生词", n ? "ok" : "info");
    };
  }

  const DIM_NM = { task: "任务完成度", coherence: "连贯性", vocab: "词汇", grammar: "语法" };
  const dims = s => Object.keys(DIM_NM).filter(k => s[k] != null)
      .map(k => `${DIM_NM[k]} ${Math.round(Number(s[k]) || 0)}`).join(" · ");

  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  function toast(m, t) { window.LD.UI && window.LD.UI.toast(m, t); }

  /* 模块元数据：分组 / 图标 / 名称 / 优先级 / 顺序 / 简介（导航与首页据此渲染） */
  Object.assign(Mod, { label: "拍照批改", icon: "▨", group: "沉淀与复盘", priority: "P0", order: 98, nav: "more", ds: "拍照/上传手写德语 → 识别转录 → 语法纠错 / 练习批改 / 写作批改" });
  window.LD.define("ocrgrade", Mod);
})();