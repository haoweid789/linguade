/* 模块 11 · 写作批改：Telc / TestDaF 题型 → 四维度评分 + 逐句批注 + 范文对照
   借鉴开源项目 deutsch-essay-evaluator 的评估思路（任务完成度 / 连贯性 / 词汇 / 语法），
   本地规则引擎可离线打分，配置大模型后升级为逐句精细批注。 */
(function () {
  const S = () => window.LD.Store.s, E = () => window.LD.Engine;

  const TASKS = [
    {
      id: "w1", exam: "Telc B1", type: "正式邮件", min: 80,
      title: "给语言班秘书处写一封邮件",
      prompt: "你报名了慕尼黑某语言中心的德语强化班，但开课时间与你大学注册冲突，需要改到下一期。请写一封正式邮件：说明情况、提出改期请求、询问手续与费用、留下联系方式。",
      points: ["说明冲突原因", "提出改期请求", "询问手续/费用", "结尾礼貌并留联系方式"],
      kw: [["überschneid", "konflikt", "leider", "grund"], ["umbuchen", "verschieben", "ändern", "verschiebung"],
        ["kosten", "gebühr", "unterlagen", "formular"], ["grüßen", "erreiche", "telefon", "mail", "kontakt"]],
      sample: "Sehr geehrte Damen und Herren,\n\nich habe mich für den Intensivkurs ab dem 3. Oktober angemeldet. Leider überschneidet sich der Kursbeginn mit meiner Immatrikulation an der Universität, die ich vor Ort persönlich erledigen muss.\n\nKönnten Sie mich bitte in den Kurs ab dem 7. November umbuchen? Ich möchte außerdem wissen, ob dadurch zusätzliche Kosten entstehen und welche Unterlagen Sie dafür brauchen.\n\nSie erreichen mich unter li.ming@example.com oder +49 151 12345678.\n\nMit freundlichen Grüßen\nLi Ming"
    },
    {
      id: "w2", exam: "TestDaF", type: "议论文", min: 180,
      title: "在线学习是否能取代课堂学习",
      prompt: "有人认为在线课程完全可以取代传统课堂。请就此发表看法，论述至少两个论据，并说明你的结论。",
      points: ["明确立场", "至少两个论据", "举例或数据支撑", "结论段"],
      kw: [["meinung", "ansicht", "ich bin der", "ich teile"], ["einerseits", "andererseits", "zudem", "außerdem", "erstens", "zweitens"],
        ["beispiel", "zum beispiel", "beispielsweise", "studie", "daten"], ["deshalb", "zusammenfassend", "daher", "fazit", "abschließend"]],
      sample: "Heutzutage lernen immer mehr Menschen online, und manche behaupten, dass digitale Kurse den Unterricht im Klassenzimmer vollständig ersetzen könnten. Ich teile diese Ansicht nur teilweise, denn beide Formen haben ihre Stärken.\n\nEinerseits bietet das Lernen im Internet große Flexibilität: Man kann Zeit und Ort selbst bestimmen und spart den langen Weg zur Schule. Zudem sind hochwertige Materialien wie Videos und Übungen oft kostenlos verfügbar, sodass man in seinem eigenen Tempo wiederholen kann.\n\nAndererseits fehlt online das direkte Feedback. In der Diskussion mit anderen lernt man, seine Meinung zu begründen, und gerade beim Sprechen ist die Präsenz im Kurs kaum zu ersetzen. Ein dritter Punkt ist die Motivation: Viele Lernende brauchen den festen Termin und die Gruppe, um am Ball zu bleiben.\n\nZum Beispiel fällt es mir leichter, wenn ein Lehrer meine Fehler sofort verbessert, statt sie wochenlang falsch zu wiederholen. Eine Studie der Universität Hamburg zeigt außerdem, dass Präsenzlerner im Schnitt schneller Fortschritte machen.\n\nDeshalb bin ich der Meinung, dass Online-Kurse eine sinnvolle Ergänzung, aber kein vollständiger Ersatz sind. Am besten kombiniert man beide Wege und nutzt digitale Angebote gezielt zum Nachbereiten."
    },
    {
      id: "w3", exam: "Telc B1", type: "论坛发帖", min: 100,
      title: "在留学生论坛分享租房经验",
      prompt: "你在慕尼黑找房花了两个月。请在留学生论坛发帖分享经验：遇到的困难、有效的渠道、给新生的建议。",
      points: ["描述困难", "给出渠道", "至少两条建议", "语气口语化"],
      kw: [["schwierig", "problem", "schwer", "anfang"], ["portal", "gruppe", "wohnungssuche", "wg-gesucht", "angebot"],
        ["tipp", "empfehl", "rat", "sollte", "am besten"], ["hallo", "ihr", "euch", "viel erfolg", "gruß"]],
      sample: "Hallo zusammen,\n\nich bin seit zwei Monaten in München und habe endlich eine Wohnung gefunden. Am Anfang war es wirklich schwierig: Die meisten Angebote waren innerhalb weniger Stunden weg, und ohne Schufa-Auskunft hatte ich kaum eine Chance.\n\nGeholfen hat mir vor allem eine Facebook-Gruppe für Studierende und das Portal wg-gesucht.de. Ich habe eine Mappe mit allen Unterlagen vorbereitet und auf jede Anzeige innerhalb von zehn Minuten geantwortet.\n\nMein Tipp an alle: Erstens, sucht frühzeitig, am besten drei Monate vorher. Zweitens, schreibt eine kurze Vorstellung auf Deutsch – das erhöht die Chance enorm.\n\nViel Erfolg!"
    },
    {
      id: "w4", exam: "TestDaF", type: "图表描述", min: 150,
      title: "描述在德中国留学生数量变化",
      prompt: "图表显示 2015 年约 30,000 名中国学生在德国高校注册，2020 年约 42,000 名，2025 年约 55,000 名。请描述趋势并分析可能原因。",
      points: ["数据描述", "趋势概括", "原因分析", "结构清晰"],
      kw: [["diagramm", "grafik", "zeigt", "zahl", "prozent"], ["gestiegen", "entwicklung", "zunahme", "verdoppelt", "trend"],
        ["ursache", "grund", "zurückzuführen", "liegt an", "weil"], ["zusammenfassend", "erstens", "zweitens", "deshalb", "abschließend"]],
      sample: "Das Diagramm zeigt die Entwicklung der Zahl chinesischer Studierender an deutschen Hochschulen zwischen 2015 und 2025.\n\nAusgehend von rund 30.000 Personen im Jahr 2015 ist die Zahl bis 2020 auf etwa 42.000 und bis 2025 auf circa 55.000 gestiegen. Damit hat sich die Zahl in zehn Jahren fast verdoppelt, und der Trend zeigt weiterhin nach oben.\n\nDiese Entwicklung lässt sich vor allem auf zwei Ursachen zurückführen: Erstens sind die Studiengebühren an den meisten deutschen Hochschulen sehr niedrig, was den Standort besonders attraktiv macht. Zweitens werden die Abschlüsse international anerkannt, sodass ein Studium in Deutschland den späteren Berufseinstieg erleichtert.\n\nHinzu kommt, dass viele Studiengänge inzwischen auf Englisch angeboten werden, was die Sprachbarriere senkt. Auch die wachsende Wirtschaftskooperation zwischen China und Deutschland spielt eine Rolle.\n\nZusammenfassend ist ein weiterer Anstieg zu erwarten, sofern die Rahmenbedingungen unverändert bleiben. Sollten sich die geopolitischen Bedingungen jedoch ändern, könnte die Kurve künftig flacher verlaufen."
    },
    {
      id: "w5", exam: "DSH", type: "说明文", min: 150,
      title: "说明 APS 审核流程",
      prompt: "请向一位准备留德的同学说明 APS 审核是什么、为何需要、流程包含哪些步骤、如何准备。",
      points: ["定义", "必要性", "流程步骤", "准备建议"],
      kw: [["aps", "prüfstelle", "verfahren", "ist ein"], ["ohne", "nicht möglich", "pflicht", "voraussetzung", "müssen"],
        ["schritt", "ablauf", "zuerst", "danach", "schließlich"], ["vorbereitung", "empfehl", "üben", "wiederholen", "tipp"]],
      sample: "Die APS-Prüfung ist ein Verfahren der Akademischen Prüfstelle, das alle Bewerber aus China durchlaufen müssen, bevor sie sich an einer deutschen Hochschule bewerben können.\n\nSie dient dazu, die Echtheit der eingereichten Unterlagen zu überprüfen und die fachliche Eignung festzustellen. Ohne APS-Zertifikat ist eine Bewerbung in der Regel nicht möglich, deshalb ist der Schritt für fast alle Studieninteressierten Pflicht.\n\nDer Ablauf besteht aus drei Schritten: Zuerst reicht man die beglaubigten Dokumente bei der Prüfstelle ein, danach folgt ein schriftlicher Test oder ein etwa zwanzigminütiges Gespräch, und schließlich erhält man das Zertifikat per Post.\n\nZwischen den einzelnen Schritten können mehrere Wochen vergehen, daher sollte man den Antrag frühzeitig stellen. Die Gebühr wird meist per Überweisung bezahlt, und die Bearbeitungszeit hängt stark von der aktuellen Auslastung ab.\n\nZur Vorbereitung empfiehlt es sich, die eigenen Studieninhalte auf Deutsch zu wiederholen und typische Fragen laut zu üben. Wer die wichtigsten Module und Fachbegriffe sicher benennen kann, geht deutlich entspannter in das Gespräch."
    },
    {
      id: "w6", exam: "Telc B1", type: "非正式邮件", min: 70,
      title: "给德国朋友写邀请邮件",
      prompt: "你的德国朋友 Tom 下个月来你的城市。请写一封非正式邮件：表达欢迎、提出两三项活动建议、询问他的到达时间与偏好。",
      points: ["欢迎", "活动建议", "询问到达信息", "du 称呼，语气亲切"],
      kw: [["schön", "freue", "willkommen", "kommst"], ["besichtigen", "besuchen", "fahren", "ausprobieren", "idee"],
        ["wann", "flug", "landest", "ankunft", "abhol"], ["du", "dir", "dich", "bis bald", "liebe"]],
      sample: "Hallo Tom,\n\nschön, dass du im nächsten Monat kommst! Ich freue mich schon sehr auf deinen Besuch.\n\nIch habe mir ein paar Ideen überlegt: Wir könnten am ersten Tag die Altstadt besichtigen, am zweiten Tag in die Berge fahren und abends ein typisches Restaurant ausprobieren. Wenn du lieber etwas anderes machen möchtest, sag mir einfach Bescheid.\n\nWann genau landest du? Schreib mir bitte deine Flugnummer, dann hole ich dich vom Flughafen ab.\n\nBis bald!\nLi Ming"
    }
  ];

  /* 每个要点与 points 一一对应的证据线索：
     strong = 能较明确证明该要点的短语/表达；weak = 只能算弱线索的宽泛词。
     宽泛词（leider/du/grund/zahl/zeigt 等）不得作为独立强证据；同一词不同时出现在 strong 与 weak。 */
  const RUBRIC = {
    w1: [
      { strong: ["überschneid", "konflikt", "kollidiert", "überschneidung", "nc-date"], weak: ["leider", "grund", "zeit"] },
      { strong: ["umbuchen", "verschieben", "verschiebung", "ändern", "anderer kurs", "nächster kurs", "nächsten kurs"], weak: ["möchte", "bitte"] },
      { strong: ["kosten", "gebühr", "unterlagen", "formular", "voraussetzung", "anmeldung"], weak: ["fragen", "wissen"] },
      { strong: ["grüßen", "erreiche", "telefon", "kontakt", "schreiben sie mir", "meine mail"], weak: ["danke", "freundlich"] }
    ],
    w2: [
      { strong: ["ich bin der meinung", "ich teile", "meiner ansicht nach", "ich vertrete", "ich stimme", "ich denke"], weak: ["meinung", "ansicht"] },
      { strong: ["einerseits", "andererseits", "erstens", "zweitens", "zudem", "außerdem", "zum einen", "zum anderen"], weak: ["weil", "deshalb"], need: 2 },
      { strong: ["beispiel", "zum beispiel", "beispielsweise", "studie", "daten", "statistik", "umfrage"], weak: ["etwa", "prozent"] },
      { strong: ["zusammenfassend", "abschließend", "daher", "deshalb", "fazit", "meiner meinung nach"], weak: ["also"] }
    ],
    w3: [
      { strong: ["schwierig", "problem", "schwer", "keine chance", "abgesagt", "zu teuer"], weak: ["anfang", "leider"] },
      { strong: ["portal", "wg-gesucht", "gruppe", "facebook", "anzeige", "wohnungssuche", "immoscout"], weak: ["angebot", "online"] },
      { strong: ["tipp", "empfehl", "am besten", "sollte", "erstens", "zweitens", "raten"], weak: ["rat", "wichtig"], need: 2 },
      { strong: ["hallo", "ihr", "euch", "viel erfolg", "liebe grüße", "schreibt", "meldet euch"], weak: ["man", "auch"] }
    ],
    w4: [
      { strong: ["diagramm", "grafik", "entwicklung", "30.000", "42.000", "55.000", "studierende", "chinesischen"], weak: ["zeigt", "zahl", "prozent"] },
      { strong: ["gestiegen", "entwicklung", "zunahme", "verdoppelt", "trend", "rückgang", "mehr geworden"], weak: ["mehr", "weniger"] },
      { strong: ["ursache", "zurückzuführen", "liegt an", "weil", "dafür", "verantwortlich"], weak: ["grund", "deshalb"] },
      { strong: ["zusammenfassend", "erstens", "zweitens", "abschließend", "insgesamt", "daraus"], weak: ["außerdem", "deshalb"] }
    ],
    w5: [
      { strong: ["aps", "prüfstelle", "verfahren", "ist ein", "bezeichnet", "akademischen prüfstelle"], weak: ["was", "erklärt"] },
      { strong: ["ohne", "nicht möglich", "pflicht", "voraussetzung", "müssen", "braucht", "zwingend"], weak: ["wichtig", "nötig"] },
      { strong: ["schritt", "ablauf", "zuerst", "danach", "schließlich", "dann", "folgt"], weak: ["prozess", "phase"] },
      { strong: ["vorbereitung", "empfehl", "üben", "wiederholen", "tipp", "sollte", "bereit"], weak: ["lernen", "machen"] }
    ],
    w6: [
      { strong: ["schön", "freue", "willkommen", "kommst", "besuch", "hallo tom"], weak: ["hallo", "dass"] },
      { strong: ["besichtigen", "besuchen", "fahren", "ausprobieren", "idee", "wir könnten", "restaurant"], weak: ["machen", "gehen"] },
      { strong: ["wann", "flug", "landest", "ankunft", "abhol", "flugnummer", "vom flughafen"], weak: ["kommst", "zeit"] },
      { strong: ["dir", "dich", "bis bald", "liebe", "dein", "deine", "deinen"], weak: ["du", "ihr"] }
    ]
  };

  let curTask = TASKS[0], lastReport = null, draftTimer = null, ocrRef = null;
  let submitToken = 0, submitState = "idle", renderToken = 0;

  const Mod = {
    title: "写作批改",
    desc: "Telc / TestDaF 写作题库，四维度评分（任务完成度·连贯性·词汇·语法）+ 逐句批注 + 范文对照",
    render(host, ctx) {
      renderToken++;
      submitToken++;
      submitState = "idle";
      const render = renderToken;
      const visionLabel = (window.LD.Backend && LD.Backend.visionLabel)
        ? LD.Backend.visionLabel()
        : (window.LD.LLM.ready() ? "浏览器直连视觉模型已就绪" : "未配置识别通道");
      /* 语义批改状态：后端（管理员统一配置）优先，其次浏览器直连本地配置 */
      const beLlm = (window.LD.Backend && window.LD.Backend.llmReady) ? window.LD.Backend.llmReady() : null;
      const backendUp = !!(window.LD.Backend && window.LD.Backend.ready && window.LD.Backend.ready());
      const semanticOn = window.LD.LLM.ready() || beLlm === true || (beLlm === null && backendUp);
      /* 直连配置入口仅管理员可用：后端部署下学员由管理员统一配置的通道提供服务；
         离线/单文件（无登录态）仍允许本机单一用户自行配置 */
      const authMe = (window.LD.Auth && window.LD.Auth.me) ? window.LD.Auth.me() : null;
      const canLocalCfg = !authMe || !!(window.LD.Auth && window.LD.Auth.isAdmin && window.LD.Auth.isAdmin());
      host.innerHTML = `
        <div class="page-head"><h1>写作批改</h1>
          <p>参照 Telc / TestDaF 写作维度提供练习反馈；本地规则或大模型评价均为参考分，不代表官方考试成绩。${semanticOn ? ' <span class="tag tag-ok">语义批改已启用</span>' : ' <span class="tag">本地规则反馈</span>'}</p></div>
        ${window.LD.FirstWeek ? window.LD.FirstWeek.notice(window.LD.FirstWeek.contextFor("writing")) : ""}
        <div class="grid" style="grid-template-columns:1fr 300px">
          <div class="card card-pad">
            <div class="iv-q">
              <div style="display:flex;gap:8px;margin-bottom:8px">
                <span class="tag tag-blue">${curTask.exam}</span><span class="tag">${curTask.type}</span>
                <span class="tag">建议 ${curTask.min} 词以上</span>
              </div>
              <div class="de" style="font-size:16px">${curTask.title}</div>
              <div class="zh" style="white-space:normal">${curTask.prompt}</div>
            </div>
            <div class="hint" style="margin-top:10px">评分要点：${curTask.points.join(" / ")}</div>
            <div class="hint">本地评分按四维逐项给出可解释依据：要点证据（强/弱线索）、篇幅与结构、相邻句衔接、实词多样度与等级覆盖、每百词确定错误数；短文本会被篇幅上限约束。它不理解完整论证，分数不能换算为正式考试成绩。</div>
            <div id="wImgZone" style="margin-top:12px;padding:12px 14px;border:1px dashed var(--brand);border-radius:10px;background:var(--brand-soft);display:flex;gap:12px;align-items:center;flex-wrap:wrap">
              <div aria-hidden="true" style="width:42px;height:42px;border-radius:10px;background:var(--panel);display:grid;place-items:center;color:var(--brand);flex-shrink:0">${window.LD.icon("camera")}</div>
              <div style="flex:1;min-width:220px">
                <div style="font-weight:600;font-size:14px;line-height:1.5">手写作文？拍照或上传图片，自动识别成文字</div>
                <div class="hint" id="wImgState" role="status" aria-live="polite" style="margin:3px 0 0;font-size:12.5px">支持手写 / 打印照片；识别后先校对再提交。识别通道：${esc(visionLabel)}${/未配置/.test(visionLabel) && canLocalCfg ? ' · <button type="button" class="inline-link" id="wVisionCfg">去配置</button>' : ""}</div>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                <button class="btn btn-primary" id="wImg" type="button">拍照 / 上传图片</button>
                <button class="btn" id="wOcrPage" type="button" title="打开拍照批改页，查看逐条修改与批注">打开拍照批改</button>
              </div>
              <div id="wImgBig" role="status" aria-live="assertive" hidden
                style="flex-basis:100%;text-align:center;font-size:18px;font-weight:700;line-height:1.6;color:var(--brand);background:var(--brand-soft);border:1px dashed var(--brand);border-radius:10px;padding:10px 14px"></div>
              <div id="wImgChoice" style="flex-basis:100%;display:none"></div>
            </div>
            <textarea id="wIn" style="margin-top:12px;min-height:230px;font-family:inherit;line-height:1.8"
              aria-label="德语作文正文" placeholder="用德语写作……写完点击「提交批改」"></textarea>
            <div class="btn-row" style="margin-top:10px">
              <button class="btn btn-primary" id="wSubmit">提交批改</button>
              <button class="btn" id="wSample">查看范文</button>
              <button class="btn" id="wHumanSample" type="button">真人评分样本</button>
              ${canLocalCfg ? `<button class="btn" id="wAiCfg" title="配置直连大模型 API Key，启用语义级批改">${window.LD.LLM.ready() ? "语义批改已启用 ⚙" : "配置语义批改 ⚙"}</button>` : ""}
              <button class="btn" id="wClear">清空</button>
              <span style="margin-left:auto;font-size:12.5px;color:var(--text-3)" id="wCount">0 词</span>
            </div>
            <div class="hint" id="wDraftState" role="status" aria-live="polite">草稿自动保存到本机</div>
            <div id="wOut"></div>
          </div>
          <div>
            <div class="card card-pad" style="margin-bottom:12px">
              <h2 style="margin:0 0 10px;font-size:13.5px">题库（${TASKS.length}）</h2>
              <div id="taskList"></div>
            </div>
            <div class="card card-pad" style="margin-bottom:12px">
              <h2 style="margin:0 0 10px;font-size:13.5px">历次成绩</h2>
              ${(S().writingHist || []).slice(-6).reverse().map((h, i) => `
                <div style="display:flex;justify-content:space-between;gap:8px;padding:6px 0;border-bottom:1px solid var(--line-soft);font-size:12.5px">
                  <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(h.task)}">${esc(h.task)}</span>
                  <b style="color:${h.total >= 70 ? "var(--ok)" : h.total >= 60 ? "var(--accent)" : "var(--danger)"}">${h.total}</b>
                  <span style="color:var(--text-3);flex-shrink:0">${new Date(h.t).toLocaleDateString("zh-CN")}</span>
                  <button class="btn btn-sm" type="button" data-history-i="${(S().writingHist || []).length - 1 - i}" ${h.text ? "" : "disabled title='旧记录没有保存作文正文'"}>查看</button>
                </div>`).join("") || `<div class="hint" style="margin:0">还没有批改记录 —— 同一题改写重交，可看到分数对比徽标。</div>`}
            </div>
            <div class="card card-pad">
              <h2 style="margin:0 0 10px;font-size:13.5px">评分维度说明</h2>
              <div style="font-size:12.5px;line-height:1.9;color:var(--text-2)">
                <div>· <b>任务完成度</b>：每个要点按证据计分（强线索满分／两不同句弱线索满分／单弱线索半分），并逐句标出证据句</div>
                <div>· <b>连贯性</b>：相邻句衔接率 + 段落完整度 + 逻辑标记密度；只有一句话时为 0</div>
                <div>· <b>词汇</b>：实词多样度 + 目标等级覆盖 + 高级词(B2+)比例；不足 30 词最高 59</div>
                <div>· <b>语法</b>：每百词确定错误密度（localCheck + 写作专项：介词格/主谓一致/英语词混入；info 不扣分）；不足 20 词最高 59</div>
                <div>· <b>总分</b>：四维加权后套篇幅/证据上限，旁附置信度</div>
                <div>· <b>篇章结构</b>：议论文「立场-论据≥2-例证-结论」/ 图表「数据-趋势-原因-总结」是否齐全（结论须在末段）</div>
                <div>· <b>语义批改</b>：配置直连大模型后，按语义判定每个要点是否完成、逐句地道性批注、论证质量与语义 CEFR；分数仍由本地门槛兜底</div>
                <div>· <b>语言画像</b>：按 6424 词分级词库估本文 CEFR 练习等级与高级词占比（非官方）</div>
                <div>· <b>表达升级</b>：把文中 A1/A2 基础词替换为更高级的 B1/B2 表达</div>
                <div>· <b>范文对照</b>：与参考范文比要点覆盖与段落结构，给「达成几成」</div>
                <div class="hint">分数为辅助参考，正式考试以官方评分为准。</div>
              </div>
            </div>
          </div>
        </div>`;

      LD.UI.moduleTabs(host, [{ route: "writing", label: "写作批改" }, { route: "ocrgrade", label: "拍照批改", note: "手写识别" }], "writing");
      const tl = host.querySelector("#taskList");
      tl.innerHTML = TASKS.map((t, i) => `
        <div class="list-item" data-i="${i}" style="padding:9px 4px;cursor:pointer">
          <div class="main"><div class="t1" style="font-size:12.5px">${t.title}</div>
          <div class="t2">${t.exam} · ${t.type}</div></div>
        </div>`).join("");
      [...tl.children].forEach(c => c.onclick = () => {
        clearTimeout(draftTimer);
        saveDraft(input.value, host.querySelector("#wDraftState"));
        curTask = TASKS[+c.dataset.i];
        host.querySelector("#wIn").value = "";
        host.querySelector("#wOut").innerHTML = "";
        ctx.go("writing");
        // 重新渲染后回填选中题目
        setTimeout(() => { const el = document.querySelector('#taskList [data-i="' + c.dataset.i + '"]'); if (el) el.style.background = "var(--brand-soft)"; }, 0);
      });

      const input = host.querySelector("#wIn");
      input.value = (S().writingDrafts || {})[curTask.id] || "";
      /* 从拍照批改「送去写作批改」跳转时带 preset：用识别转录覆盖草稿，等用户校对后再提交 */
      if (ctx && ctx.payload && ctx.payload.preset) {
        input.value = String(ctx.payload.preset);
        input.dispatchEvent(new Event("input"));
      }
      input.addEventListener("input", () => {
        if (submitState === "done") {
          submitState = "idle";
          host.querySelector("#wSubmit").disabled = false;
        }
        const n = input.value.trim().split(/\s+/).filter(Boolean).length;
        host.querySelector("#wCount").textContent = n + " 词";
        const state = host.querySelector("#wDraftState");
        if (state) state.textContent = "草稿自动保存中…";
        clearTimeout(draftTimer);
        draftTimer = setTimeout(() => saveDraft(input.value, state), 450);
      });
      input.addEventListener("blur", () => { clearTimeout(draftTimer); saveDraft(input.value, host.querySelector("#wDraftState")); });
      input.dispatchEvent(new Event("input"));
      host.querySelectorAll("[data-history-i]").forEach(b => b.onclick = () => {
        const h = S().writingHist[+b.dataset.historyI];
        if (!h || !h.text) return;
        clearTimeout(draftTimer);
        saveDraft(input.value, host.querySelector("#wDraftState"));
        const task = TASKS.find(t => t.title === h.task);
        if (task) curTask = task;
        ctx.go("writing");
        setTimeout(() => {
          const field = document.querySelector("#view #wIn");
          if (field) { field.value = h.text; field.dispatchEvent(new Event("input")); field.focus(); }
        }, 0);
      });
      const submitButton = host.querySelector("#wSubmit");
      submitButton.onclick = () => submit(host, ctx, submitButton);
      host.querySelector("#wSample").onclick = () => {
        host.querySelector("#wOut").innerHTML = `
          <div class="card card-pad" style="margin-top:14px;background:var(--panel-2)">
            <div style="font-size:12px;color:var(--text-3);margin-bottom:8px">参考范文（${curTask.exam}）</div>
            <div class="de" style="font-size:14px;line-height:1.9;white-space:pre-wrap">${curTask.sample}</div>
          </div>`;
      };
      host.querySelector("#wHumanSample").onclick = async () => {
        const out = host.querySelector("#wOut");
        const button = host.querySelector("#wHumanSample");
        if (!window.LD.Backend.ready()) {
          out.innerHTML = `<div class="hint" role="status">真人评分语料需要连接灵光后端；本地范文仍可直接查看。</div>`;
          return;
        }
        button.disabled = true;
        button.textContent = "正在读取…";
        out.innerHTML = `<div class="hint" role="status" aria-live="polite">正在从 MERLIN 人工评分语料库读取样本…</div>`;
        try {
          const result = await window.LD.Backend.listWritingSamples("", 1);
          const item = result && result.items && result.items[0];
          if (!item) throw new Error("语料库暂时没有可显示的写作样本");
          out.innerHTML = `<div class="card card-pad" style="margin-top:14px;background:var(--panel-2)">
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:8px">
              <b>MERLIN 学习者写作样本</b><span class="tag tag-blue">人工 CEFR ${esc(item.level)}</span>
            </div>
            <div class="hint">这是 CEFR 人工评级，不是 TestDaF 官方分数；建议观察篇章表现，不要照抄。</div>
            <div class="de" style="font-size:14px;line-height:1.9;white-space:pre-wrap;margin-top:10px">${esc(item.text)}</div>
            <div class="hint" style="margin-top:12px">${esc(item.attribution)} · <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener noreferrer">${esc(item.text_license)}</a> · <a href="${esc((window.LD.UI && LD.UI.safeUrl ? LD.UI.safeUrl(item.source_url) : "about:blank"))}" target="_blank" rel="noopener noreferrer">查看来源</a></div>
          </div>`;
        } catch (error) {
          out.innerHTML = `<div class="hint" role="status">${esc(error.message || "暂时无法读取人工评分样本")}</div>`;
        } finally {
          button.disabled = false;
          button.textContent = "再看一篇真人评分样本";
        }
      };
      const aiCfgBtn = host.querySelector("#wAiCfg");
      if (aiCfgBtn) aiCfgBtn.onclick = () => {
        if (!window.LD.UI || !window.LD.UI.openAiConfig) { toast("配置入口未加载", "err"); return; }
        window.LD.UI.openAiConfig().then(ok => { if (ok && ctx) ctx.go("writing"); });
      };
      const clearButton = host.querySelector("#wClear");
      if (clearButton) clearButton.onclick = () => {
        /* 清空只作用于生成它的那次 render；重绘后的旧按钮不得清掉新草稿。 */
        if (render !== renderToken || !clearButton.isConnected || !host.isConnected ||
            !host.contains(clearButton) || host.querySelector("#wClear") !== clearButton) return;
        submitToken++;
        submitState = "idle";
        input.value = ""; host.querySelector("#wOut").innerHTML = ""; host.querySelector("#wCount").textContent = "0 词";
        submitButton.disabled = false;
        clearTimeout(draftTimer); delete S().writingDrafts[curTask.id]; window.LD.Store.save();
        host.querySelector("#wDraftState").textContent = "草稿已清除";
      };
      /* 从图片导入：拍照/上传手写作文 → 识别转录 + 识别侧评分（mode=essay）→ 填入正文。
         2026-12-07：入口改为上传区；正文已有文字时先让用户选择替换 / 追加 / 取消，
         识别失败不动原文。识别结果卡提供「查看完整识别与批改」直达拍照批改。 */
      const wImg = host.querySelector("#wImg");
      const imgState = host.querySelector("#wImgState");
      const imgBig = host.querySelector("#wImgBig");
      /* 居中的大字状态条：选图/识别/完成等过程态用大字展示，证明通道在工作；小字 imgState 只留通道说明 */
      const setImgBig = text => {
        if (!imgBig) return;
        if (text) { imgBig.textContent = text; imgBig.hidden = false; }
        else { imgBig.textContent = ""; imgBig.hidden = true; }
      };
      const choiceBox = host.querySelector("#wImgChoice");
      const applyTranscript = (r, how) => {
        const transcript = String(r.transcript || "").trim();
        const existing = input.value.trim();
        if (!transcript) {
          setImgBig("没有识别到可用文字 · 请换一张更清晰的照片或手动输入");
          toast("没有识别到可用文字，正文未改动", "err");
          return;
        }
        if (how === "append") input.value = existing ? existing.replace(/\s+$/, "") + "\n\n" + transcript : transcript;
        else input.value = transcript;
        input.dispatchEvent(new Event("input"));   // 触发词数统计
        ocrRef = r;
        const out = host.querySelector("#wOut");
        if (out) {
          out.innerHTML = ocrRefHtml(r);
          const detail = out.querySelector("#wOcrDetail");
          if (detail) detail.onclick = () => ctx.go("ocrgrade", { ocrResult: r });
        }
        const wc = transcript.split(/\s+/).filter(Boolean).length;
        setImgBig(`识别成功 · 已${how === "append" ? "追加" : "填入"} ${wc} 词到正文，请校对后提交`);
        toast("已识别转录，请校对后点「提交批改」", "ok");
      };
      if (wImg) wImg.onclick = () => {
        if (!window.LD.OCRUI) { toast("图片导入工具未加载", "err"); return; }
        if (choiceBox) { choiceBox.style.display = "none"; choiceBox.innerHTML = ""; }
        setImgBig("正在打开图片选择……");
        const live = () => render === renderToken && host.isConnected;
        window.LD.OCRUI.pick({
          mode: "essay", hint: curTask.title,
          onStatus: t => { if (live()) setImgBig(t); }
        }).then(r => {
          /* 识别期间用户已切走：结果丢弃，不写回已卸载的页面 */
          if (!live()) return;
          if (!r) {
            setImgBig("未完成识别 · 正文保持不变，可重试或手动输入");
            return;
          }
          const existing = input.value.trim();
          if (!existing) { applyTranscript(r, "replace"); return; }
          const wc = String(r.transcript || "").trim().split(/\s+/).filter(Boolean).length;
          if (!choiceBox) { applyTranscript(r, "replace"); return; }
          choiceBox.style.display = "block";
          choiceBox.innerHTML = `
            <div style="margin-top:4px;padding-top:10px;border-top:1px dashed var(--line);display:flex;gap:8px;align-items:center;flex-wrap:wrap">
              <span style="font-size:13px">正文已有 ${existing.split(/\s+/).filter(Boolean).length} 词，识别结果 ${wc} 词：</span>
              <button class="btn btn-sm btn-primary" type="button" data-img-act="replace">替换正文</button>
              <button class="btn btn-sm" type="button" data-img-act="append">追加到末尾</button>
              <button class="btn btn-sm btn-ghost" type="button" data-img-act="cancel">取消</button>
            </div>`;
          [...choiceBox.querySelectorAll("[data-img-act]")].forEach(b => b.onclick = () => {
            const how = b.dataset.imgAct;
            choiceBox.style.display = "none"; choiceBox.innerHTML = "";
            if (how === "cancel") {
              setImgBig("已取消 · 正文未改动");
              return;
            }
            applyTranscript(r, how);
          });
        });
      };
      const ocrPage = host.querySelector("#wOcrPage");
      if (ocrPage) ocrPage.onclick = () => ctx.go("ocrgrade");
      const visionCfg = host.querySelector("#wVisionCfg");
      if (visionCfg) visionCfg.onclick = () => {
        const b = document.getElementById("settingsBtn");
        if (b) b.click();
        setTimeout(() => {
          const box = document.getElementById("directBox");
          if (box && box.offsetParent !== null) box.scrollIntoView({ behavior: "smooth", block: "start" });
        }, 250);
      };
    }
  };

  /* 图片识别侧的参考分：只作为「另一把尺子」并列展示，不参与本页的四维评分与历次成绩 */
  const OCR_DIM = { task: "任务完成度", coherence: "连贯性", vocab: "词汇", grammar: "语法" };
  function ocrRefHtml(r) {
    if (!r || r.ok === false) return "";
    const sc = (r.score && typeof r.score === "object") ? r.score : {};
    const dims = Object.keys(OCR_DIM).filter(k => sc[k] != null)
      .map(k => `${OCR_DIM[k]} ${sc[k]}`).join(" · ");
    return `<div class="card card-pad" style="border-color:var(--brand)">
      <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;flex-wrap:wrap">
        <b style="font-size:13.5px">图片识别参考分</b>
        <span class="tag tag-blue">来自图片识别，不计入历次成绩</span>
      </div>
      ${sc.overall != null ? `<div style="font-size:22px;font-weight:700;margin-top:6px">${sc.overall}<small style="font-size:12px;color:var(--text-3)"> / 100</small></div>` : ""}
      ${dims ? `<div class="hint" style="margin-top:4px">${esc(dims)}</div>` : ""}
      ${r.scoreCapped ? `<div class="hint" style="margin-top:4px">识别侧总分已按转录篇幅封顶（不足 80 词），仅供练习参考。</div>` : ""}
      ${r.comments ? `<div class="hint" style="margin-top:6px">${esc(r.comments)}</div>` : ""}
      <div class="hint" style="margin-top:6px">校对转录后点「提交批改」，本页会按本地规则/大模型重新评分。</div>
      <div class="btn-row" style="margin-top:8px">
        <button class="btn btn-sm" id="wOcrDetail" type="button">查看完整识别与批改 →</button>
      </div>
    </div>`;
  }

  function saveDraft(text, statusEl) {
    const s = S();
    s.writingDrafts = s.writingDrafts || {};
    const value = String(text || "");
    if (value.trim()) s.writingDrafts[curTask.id] = value.slice(0, 20000);
    else delete s.writingDrafts[curTask.id];
    window.LD.Store.save();
    if (statusEl) statusEl.textContent = value.trim() ? `草稿已保存到本机 · ${new Date().toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })}` : "草稿自动保存到本机";
  }

  /* 语义批改提示词：与后端 /api/ai/writing/grade 用同一套，保证两条通道同口径 */
  function buildGradeMessages(task, text) {
    const sys = `你是 Telc/TestDaF 德语写作阅卷专家，做语义级批改（不是关键词计数）。严格按 JSON 输出，不要输出其它内容：
{
 "pointVerdicts":[{"point":"要点原文","verdict":"done|partial|missing","evidence":"支撑该判定的德语原句(没有则空)","reason":"中文理由(为何判定 done/partial/missing)"}],
 "sentenceNotes":[{"sentence":"问题句原文","note":"中文语义/地道性/搭配/时态批注","better":"更地道的德语表达(可选)"}],
 "argument":{"depth":"论证深度中文评","evidence":"例证是否相关中文评","logic":"逻辑是否连贯中文评"},
 "cefr":"A1|A2|B1|B2|C1|C2","cefrReason":"中文：为何是这个语义等级",
 "strengths":["中文短语"],"advice":["中文建议"],"rewrite":"针对最弱段落的德语改写示范"
}
要求：pointVerdicts 必须覆盖题目给出的每个评分要点；只判断语义是否完成，不要因出现某个词就判 done；否定/跑题/自相矛盾要判 partial 或 missing。`;
    const body = `题目：${task.title}\n要求：${task.prompt}\n评分要点：${task.points.join("、")}\n\n学生作文：\n${text}`;
    return [{ role: "system", content: sys }, { role: "user", content: body }];
  }
  /* 浏览器直连语义批改：返回解析后的语义 JSON（解析失败返回 null，由调用方回落本地规则） */
  function directSemantic(task, text) {
    return window.LD.LLM.chat(buildGradeMessages(task, text), { temperature: 0.3 })
      .then(t => window.LD.LLM.safeJSON(t));
  }

  function submit(host, ctx, button) {
    if (submitState !== "idle" || !button || !host.isConnected || !host.contains(button)) return;
    const token = ++submitToken;
    const task = curTask;
    const text = host.querySelector("#wIn").value.trim();
    const out = host.querySelector("#wOut");
    const current = () => token === submitToken && task === curTask && host.querySelector("#wSubmit") === button && host.contains(button);
    ocrRef = null;
    const wc = text.split(/\s+/).filter(Boolean).length;
    if (wc < 3) { toast("先写至少一句话再批改", "err"); return; }
    submitState = "pending";
    button.disabled = true;
    const complete = () => { submitState = "done"; button.disabled = false; };
    out.innerHTML = `<div class="hint">正在批改……</div>`;
    const local = localEvaluate(text, task);
    const directReady = !!(window.LD.LLM && window.LD.LLM.ready && window.LD.LLM.ready());
    const backendGrade = !!(window.LD.Backend && window.LD.Backend.ready && window.LD.Backend.ready() && window.LD.Backend.gradeWriting);
    if (!directReady && !backendGrade) {
      out.innerHTML = reportHTML(local, text);
      bindReport(out, host, text);
      complete();
      return;
    }
    /* 通道优先级：管理员服务端配置（后端）→ 浏览器直连本地配置 → 失败回落本地规则 */
    const gradePromise = backendGrade
      ? window.LD.Backend.gradeWriting(task, text)
          .catch(() => directReady ? directSemantic(task, text) : Promise.resolve(null))
      : directSemantic(task, text);
    gradePromise
      .then(j => {
        if (!current()) return;
        if (!j || typeof j !== "object") throw new Error("无可用语义结果");
        const normalized = normalizeModelReport(j, local);
        lastReport = normalized;
        out.innerHTML = reportHTML(normalized, text);
        bindReport(out, host, text);
        complete();
      })
      .catch(() => {
        if (!current()) return;
        out.innerHTML = reportHTML(local, text);
        bindReport(out, host, text);
        complete();
      })
      .finally(() => {
        if (current() && submitState === "pending") {
          submitState = "idle";
          button.disabled = false;
        }
      });
  }

  /* 分数仍由本地门槛兜底（SPEC）；大模型贡献语义判定/批注/语义 CEFR/论证质量，
     与本地关键词证据并列。模型说 done 但本地无强线索时标冲突，不把「未发现」改成「已完成」。 */
  function normalizeModelReport(raw, local) {
    const base = (local && typeof local === "object") ? local : localEvaluate("", curTask);
    const verdicts = Array.isArray(raw.pointVerdicts)
      ? raw.pointVerdicts.filter(v => v && typeof v.point === "string" && ["done", "partial", "missing"].includes(v.verdict)).slice(0, 8) : [];
    const modelPoints = verdicts.map(v => {
      const localCov = (base.coverage || []).find(c => c.point === v.point);
      const conflict = v.verdict === "done" && localCov && localCov.status === "未发现";
      return { point: v.point, verdict: v.verdict, evidence: String(v.evidence || "").slice(0, 200), reason: String(v.reason || "").slice(0, 200), conflict: !!conflict };
    });
    const notes = Array.isArray(raw.sentenceNotes)
      ? raw.sentenceNotes.filter(n => n && typeof n.sentence === "string" && typeof n.note === "string").slice(0, 8)
          .map(n => ({ sentence: n.sentence.slice(0, 200), note: n.note.slice(0, 200), better: String(n.better || "").slice(0, 200) })) : [];
    const arg = (raw.argument && typeof raw.argument === "object") ? {
      depth: String(raw.argument.depth || "").slice(0, 200),
      evidence: String(raw.argument.evidence || "").slice(0, 200),
      logic: String(raw.argument.logic || "").slice(0, 200)
    } : null;
    const cefrSemantic = (typeof raw.cefr === "string" && /^(A1|A2|B1|B2|C1|C2)$/.test(raw.cefr))
      ? { level: raw.cefr, reason: String(raw.cefrReason || "").slice(0, 200) } : null;
    return {
      ...base,
      source: "llm",
      modelPoints, modelNotes: notes, argument: arg, cefrSemantic,
      strengths: Array.isArray(raw.strengths) && raw.strengths.length ? raw.strengths.filter(x => typeof x === "string").slice(0, 8) : base.strengths,
      issues: base.issues,
      advice: Array.isArray(raw.advice) && raw.advice.length ? raw.advice.filter(x => typeof x === "string").slice(0, 8) : base.advice,
      rewrite: typeof raw.rewrite === "string" && raw.rewrite ? raw.rewrite.slice(0, 2000) : base.rewrite
    };
  }

  /* ---------- 本地评分引擎 ----------
     四维均有可解释依据；短文本不再因型例比/无命中而拿高分。
     总分 = 四维加权后依次套用篇幅与证据上限；置信度只表示本地可依据的样本量。 */
  const STOPWORDS = new Set(("aber alle allem allen aller alles als also am an ander andere anderem anderen anderer anderes "
    + "auch auf aus bei bin bis bist da dass dein deine dem den denn der des dich die dies diese diesem diesen dieser dieses "
    + "dir doch du ein eine einem einen einer eines er es euer eure eurem euren eurer eures für hab habe haben hat hatte hier "
    + "ich ihr im in ist ja kann kein keine mit nach nicht noch nun nur ob oder ohne sehr sein seine sich sie sind so über um "
    + "und uns unser unter vom von vor war was weg weil wenn wer werden wie wieder wir wird wo zu zum zur zwar zwischen "
    + "hätte würde könnte sollte müsste möchte einfach schon immer auch mal mehr sehr viel viele").split(/\s+/));
  const LEVEL_ORDER = { A1: 1, A2: 2, B1: 3, B2: 4, C1: 5, C2: 6 };
  const CONNECTIVES = ["und", "aber", "denn", "weil", "deshalb", "trotzdem", "außerdem", "zwar",
    "einerseits", "andererseits", "zudem", "daher", "damit", "obwohl", "wenn", "als", "nachdem",
    "zuerst", "dann", "schließlich", "zusammenfassend", "erstens", "zweitens", "zum einen", "zum anderen"];
  const LOGIC_MARKERS = ["deshalb", "trotzdem", "außerdem", "zwar", "einerseits", "andererseits", "zudem",
    "daher", "damit", "obwohl", "zuerst", "schließlich", "zusammenfassend", "erstens", "zweitens",
    "zum einen", "zum anderen", "insgesamt", "daraus", "abschließend"];

  /* 常见 A1/A2 → B1/B2 表达升级（写作提分用）；词库同义回退作为补充 */
  const UPGRADE = {
    gut: "sinnvoll", machen: "durchführen", sagen: "erwähnen", wichtig: "bedeutend",
    schön: "angenehm", groß: "umfangreich", klein: "gering", schwer: "anspruchsvoll",
    bekommen: "erhalten", kaufen: "erwerben", brauchen: "benötigen", helfen: "unterstützen",
    finden: "entdecken", denken: "überlegen", glauben: "annehmen", zeigen: "darstellen",
    anfangen: "beginnen", aufhören: "beenden", versuchen: "sich bemühen", schaffen: "bewältigen",
    passieren: "sich ereignen", verstehen: "nachvollziehen", wollen: "sich vornehmen",
    oft: "häufig", immer: "stets", vielleicht: "möglicherweise", aber: "jedoch",
    sehr: "außerordentlich", auch: "ebenfalls", nur: "ausschließlich", wieder: "erneut"
  };

  /* 词库索引（等级 + 中文同义词）只建一次，6424 词避免每次重建 */
  let LEX_INDEX = null;
  function lexIndex() {
    if (LEX_INDEX) return LEX_INDEX;
    const level = new Map(), zh = new Map();
    (window.LD_LEX || []).forEach(x => {
      const w = String(x[0] || "").toLowerCase(), lv = LEVEL_ORDER[x[4]] || 0, z = String(x[2] || "");
      if (w && !level.has(w)) level.set(w, lv);
      if (z && lv) { if (!zh.has(z)) zh.set(z, []); zh.get(z).push({ w: x[0], lv }); }
    });
    LEX_INDEX = { level, zh };
    return LEX_INDEX;
  }

  /* 对一组句子按 rubric 逐要点打分，返回 pointScores（含证据句），供正文与范文对照复用 */
  function scoreRubric(sentences, sentenceTokens, matches, rubric, points) {
    return rubric.map((item, idx) => {
      const need = item.need || 1;
      let strongHits = 0, weakSentences = new Set(), weakHit = false, firstStrong = -1, firstWeak = -1;
      for (let i = 0; i < sentences.length; i++) {
        if (sentenceTokens[i].length < 5) continue;
        if ((item.strong || []).some(k => matches(sentences[i], k))) { strongHits++; if (firstStrong < 0) firstStrong = i; }
        if ((item.weak || []).some(k => matches(sentences[i], k))) { weakHit = true; weakSentences.add(i); if (firstWeak < 0) firstWeak = i; }
      }
      let score = 0;
      if (strongHits >= need) score = 1;
      else if (need === 2 && strongHits === 1) score = 0.5;
      else if (weakSentences.size >= 2) score = 1;
      else if (weakHit) score = 0.5;
      const evIdx = score >= 1 ? (firstStrong >= 0 ? firstStrong : firstWeak) : (firstWeak >= 0 ? firstWeak : firstStrong);
      return {
        point: points[idx], score, strongHits, weakCount: weakSentences.size,
        evidenceSentence: evIdx >= 0 ? sentences[evIdx] : "",
        evidenceKind: score >= 1 ? (firstStrong >= 0 && strongHits >= need ? "strong" : "weak2") : (weakHit ? "weak" : "")
      };
    });
  }

  /* 篇章结构检测（议论文四功能 / 图表四要素）；结论/总结须落在最后一段 */
  const STRUCTURE = {
    w2: { type: "议论文", items: [
      { func: "明确立场", strong: ["ich bin der meinung", "ich teile", "meiner ansicht", "ich vertrete", "ich denke", "ich stimme"] },
      { func: "至少两个论据", strong: ["einerseits", "andererseits", "erstens", "zweitens", "drittens", "zudem", "außerdem", "zum einen", "zum anderen", "ein dritter"], need: 2 },
      { func: "举例或数据", strong: ["beispiel", "zum beispiel", "beispielsweise", "studie", "daten", "umfrage", "statistik"] },
      { func: "结论段", strong: ["deshalb", "zusammenfassend", "abschließend", "daher", "fazit", "insgesamt", "meiner meinung nach"], last: true }
    ] },
    w4: { type: "图表描述", items: [
      { func: "数据描述", strong: ["diagramm", "grafik", "zeigt", "30.000", "42.000", "55.000", "personen", "studierende", "zahl"] },
      { func: "趋势概括", strong: ["gestiegen", "entwicklung", "zunahme", "verdoppelt", "trend", "rückgang", "mehr geworden"] },
      { func: "原因分析", strong: ["ursache", "zurückzuführen", "liegt an", "weil", "dafür", "zwei ursachen"] },
      { func: "总结", strong: ["zusammenfassend", "insgesamt", "daraus", "abschließend", "zu erwarten"], last: true }
    ] }
  };

  /* 写作专用高精确度语法专项（不改共享 LD_RULES，避免影响其他模块） */
  function writingCheck(sentence) {
    const out = [];
    const add = (re, why, fix) => { const m = sentence.match(re); if (m) out.push({ why, fix: fix(m), sev: "warn", wrong: m[0] }); };
    add(/\bmit (der|die|das)\b/i, "mit 支配第三格：der/die/das 应改为 dem/der/dem。", m => m[0].replace(/der|die|das/i, w => ({ der: "dem", die: "der", das: "dem" }[w.toLowerCase()])));
    add(/\bnach (der|die|das)\b/i, "nach 支配第三格：der/die/das 应改为 dem/der/dem。", m => m[0].replace(/der|die|das/i, w => ({ der: "dem", die: "der", das: "dem" }[w.toLowerCase()])));
    add(/\bfür (dem|der)\b/i, "für 支配第四格：dem/der 应改为 den/die。", m => m[0].replace(/dem|der/i, w => w.toLowerCase() === "dem" ? "den" : "die"));
    add(/\bich (ist|sind|seid)\b/i, "ich 的 sein 变位应为 bin。", m => m[0].replace(/ist|sind|seid/i, "bin"));
    add(/\bdu (ist|bin|sind|seid)\b/i, "du 的 sein 变位应为 bist。", m => m[0].replace(/ist|bin|sind|seid/i, "bist"));
    add(/\b(er|es) (bin|sind|seid)\b/i, "er/es 的 sein 变位应为 ist。", m => m[0].replace(/bin|sind|seid/i, "ist"));
    add(/\bsie (bin|seid)\b/i, "sie（他们/您）的 sein 变位应为 sind。", m => m[0].replace(/bin|seid/i, "sind"));
    add(/\bwir (bin|ist|seid)\b/i, "wir 的 sein 变位应为 sind。", m => m[0].replace(/bin|ist|seid/i, "sind"));
    add(/\bihr (bin|ist|sind)\b/i, "ihr 的 sein 变位应为 seid。", m => m[0].replace(/bin|ist|sind/i, "seid"));
    add(/\b(the|is|are|was|were|people|with|this|that|and|have|has)\b/i, "出现英语词，德语作文应使用德语表达。", m => "（英语词：" + m[0] + "）");
    return out;
  }

  function localEvaluate(text, task) {
    const words = text.trim().split(/\s+/).filter(Boolean);
    const sentences = text.split(/[.!?\n]+/).map(s => s.trim()).filter(s => s.length > 2);
    const paragraphs = text.split(/\n\s*\n/).map(p => p.trim()).filter(Boolean);
    const tokensOf = value => value.toLowerCase().match(/[\p{L}äöüß]+/giu) || [];
    const sentenceTokens = sentences.map(tokensOf);
    const matches = (sentence, keyword) => {
      const k = keyword.toLowerCase().trim();
      if (!k) return false;
      if (/\s/.test(k)) return (` ${sentence.toLowerCase().replace(/[^\p{L}äöüß]+/giu, " ")} `).includes(` ${k} `);
      return tokensOf(sentence).some(token => token === k || (k.length >= 5 && token.startsWith(k)));
    };
    const rubric = RUBRIC[task.id] || task.points.map(() => ({ strong: [], weak: [] }));

    /* 1. 任务完成度：逐要点按证据等级计分（强线索 / 两个不同弱线索 / 单一弱线索） */
    const pointScores = scoreRubric(sentences, sentenceTokens, matches, rubric, task.points);
    const pointRate = pointScores.reduce((a, p) => a + p.score, 0) / Math.max(1, pointScores.length);
    const lenRate = Math.min(1, words.length / task.min);
    const structureScore = task.min <= 100
      ? 0.6 * Math.min(1, sentences.length / 4) + 0.4 * Math.min(1, paragraphs.length / 2)
      : 0.6 * Math.min(1, sentences.length / 8) + 0.4 * Math.min(1, paragraphs.length / 3);
    const taskScore = clamp(100 * (0.7 * pointRate + 0.2 * lenRate + 0.1 * structureScore), 0, 100);
    const evidenceRate = pointRate;                          // 要点证据覆盖率

    /* 2. 连贯性：相邻句衔接率 + 段落 + 逻辑标记；单句为 0，无 40 分保底 */
    const contentTokens = tokens => tokens.filter(t => !STOPWORDS.has(t) && t.length > 2);
    const sentContent = sentenceTokens.map(contentTokens);
    let linkedPairs = 0;
    for (let i = 0; i + 1 < sentences.length; i++) {
      const a = new Set(sentContent[i]), b = new Set(sentContent[i + 1]);
      const overlap = [...b].some(t => a.has(t));
      const connective = CONNECTIVES.some(c => matches(sentences[i], c) || matches(sentences[i + 1], c));
      if (overlap || connective) linkedPairs++;
    }
    const adjRate = sentences.length > 1 ? linkedPairs / (sentences.length - 1) : 0;
    const targetParas = task.min <= 100 ? 2 : 3;
    const paraScore = Math.min(1, paragraphs.length / targetParas);
    const logicCount = LOGIC_MARKERS.reduce((a, m) => a + (text.toLowerCase().match(new RegExp("\\b" + m + "\\b", "g")) || []).length, 0);
    const logicScore = Math.min(1, logicCount / Math.max(2, Math.round(sentences.length / 3)));
    const coherence = sentences.length <= 1 ? 0
      : clamp(100 * (0.5 * adjRate + 0.3 * paraScore + 0.2 * logicScore), 0, 100);

    /* 3. 词汇：实词多样度 + 目标等级覆盖 + 高级表达比例，短样本回缩，<30 词最高 59 */
    const allTokens = words.map(w => w.toLowerCase().replace(/[^\p{L}äöüß]/giu, "")).filter(Boolean);
    const contentWords = allTokens.filter(t => !STOPWORDS.has(t) && t.length > 2);
    const uniqueContent = new Set(contentWords).size;
    const diversity = contentWords.length ? uniqueContent / contentWords.length : 0;
    const targetLevel = (task.exam === "Telc B1") ? "B1" : "B2";
    const targetIdx = LEVEL_ORDER[targetLevel] || 3;
    const { level: lexLevel, zh: zhIndex } = lexIndex();
    let levelKnown = 0, advanced = 0;
    const levelDist = { A1: 0, A2: 0, B1: 0, B2: 0, C1: 0, C2: 0 };
    const levelName = ["A1", "A2", "B1", "B2", "C1", "C2"];
    contentWords.forEach(t => {
      const lv = lexLevel.get(t);
      if (lv) { levelDist[levelName[lv - 1]]++; if (lv <= targetIdx) levelKnown++; if (lv >= 4) advanced++; }
    });
    const levelCoverage = contentWords.length ? levelKnown / contentWords.length : 0;
    const advancedRatio = contentWords.length ? advanced / contentWords.length : 0;
    const levelScore = Math.min(1, levelCoverage / 0.20);
    const advancedScore = Math.min(1, advancedRatio / 0.15);      // B2+ 实词占比达 15% 即满分
    const rawVocab = 100 * (0.55 * diversity + 0.30 * levelScore + 0.15 * advancedScore);
    let vocab = clamp(50 + (rawVocab - 50) * Math.min(1, words.length / 50), 0, 100);
    if (words.length < 30) vocab = Math.min(vocab, 59);

    /* CEFR 等级画像：按平均等级给主导标签 + 高级词比例（只作练习反馈，非官方认定） */
    const knownCount = levelName.reduce((a, n) => a + levelDist[n], 0);
    const avgLevel = knownCount ? (levelName.reduce((a, n, i) => a + levelDist[n] * (i + 1), 0) / knownCount) : 0;
    const knownRatio = knownCount / Math.max(1, contentWords.length);
    const avgName = avgLevel ? levelName[Math.max(0, Math.min(5, Math.round(avgLevel) - 1))] : "—";
    const cefr = {
      label: (knownRatio >= 0.3 && words.length >= 30) ? `约 ${avgName}` : "样本不足",
      dominant: avgName, avgLevel: +avgLevel.toFixed(1), advancedRatio: +advancedRatio.toFixed(2),
      knownRatio: +knownRatio.toFixed(2), dist: levelDist
    };

    /* 表达升级清单：只采用人工精选的 UPGRADE 映射（避免同义词回退产生噪声） */
    const upgrades = [];
    const seen = new Set();
    contentWords.forEach(t => {
      if (upgrades.length >= 8) return;
      const lv = lexLevel.get(t);
      if (!lv || lv > 2 || seen.has(t)) return;
      const to = UPGRADE[t];
      const toLv = to ? (lexLevel.get(to.toLowerCase()) || lv + 1) : 0;
      if (to && toLv > lv) { seen.add(t); upgrades.push({ from: t, fromLevel: levelName[lv - 1], to, toLevel: levelName[toLv - 1] }); }
    });

    /* 范文对照达成度：要点覆盖 + 段落结构（范文用同一 rubric 跑分） */
    let sampleMatch = null;
    if (task.sample) {
      const sp = task.sample.split(/\n\s*\n/).map(p => p.trim()).filter(Boolean);
      const ss = task.sample.split(/[.!?\n]+/).map(s => s.trim()).filter(s => s.length > 2);
      const spScores = scoreRubric(ss, ss.map(tokensOf), matches, rubric, task.points);
      const userHits = pointScores.filter(p => p.score >= 1).length;
      const sampleHits = spScores.filter(p => p.score >= 1).length;
      const covRatio = sampleHits ? Math.min(1, userHits / sampleHits) : 0;
      const strRatio = sp.length ? Math.min(1, paragraphs.length / sp.length) : 0;
      sampleMatch = {
        userHits, sampleHits, userParas: paragraphs.length, sampleParas: sp.length,
        coverageRatio: +covRatio.toFixed(2), structureRatio: +strRatio.toFixed(2),
        overall: Math.round(100 * (0.6 * covRatio + 0.4 * strRatio))
      };
    }

    /* 篇章结构：议论文四功能 / 图表四要素（结论/总结须落在最后一段） */
    let structure = null;
    const stDef = STRUCTURE[task.id];
    if (stDef) {
      const lastPara = paragraphs.length ? paragraphs[paragraphs.length - 1] : "";
      const items = stDef.items.map(it => {
        const need = it.need || 1;
        let count = 0, firstIdx = -1;
        for (let i = 0; i < sentences.length; i++) {
          if (sentenceTokens[i].length < 5) continue;
          if ((it.strong || []).some(k => matches(sentences[i], k))) { count++; if (firstIdx < 0) firstIdx = i; }
        }
        let ok, evIdx;
        if (it.last) {
          ok = (it.strong || []).some(k => matches(lastPara, k));
          evIdx = ok ? sentences.length - 1 : firstIdx;
        } else { ok = count >= need; evIdx = firstIdx; }
        return { func: it.func, ok, need, count, last: !!it.last, sentence: evIdx >= 0 ? sentences[evIdx] : "" };
      });
      structure = { type: stDef.type, items, okCount: items.filter(i => i.ok).length, total: items.length };
    }

    /* 4. 语法：localCheck + 写作专项（均仅 sev!==info 计入），按每百词错误密度；<20 词最高 59 */
    let issues = [], infoNotes = [], errorCount = 0;
    const seenWhy = new Set();
    sentences.forEach(s => {
      const r = [...(window.LD.LLM.localCheck(s + ".") || []), ...writingCheck(s)];
      r.forEach(i => {
        if (!i || !i.why) return;
        if (i.sev === "info") { infoNotes.push({ sentence: s.slice(0, 90), why: i.why, fix: i.fix || "" }); return; }
        const key = i.why.slice(0, 40);
        if (seenWhy.has(key) && issues.length >= 6) return;
        seenWhy.add(key);
        errorCount++;
        if (issues.length < 6) issues.push({ sentence: s.slice(0, 90), why: i.why, fix: i.fix || "" });
      });
    });
    const errorsPer100 = errorCount / Math.max(1, words.length) * 100;
    const rawGrammar = clamp(100 - errorsPer100 * 12, 20, 100);
    let grammar = clamp(50 + (rawGrammar - 50) * Math.min(1, words.length / 40), 0, 100);
    if (words.length < 20) grammar = Math.min(grammar, 59);

    /* 总分：加权后依次套用上限 */
    const weighted = taskScore * 0.35 + coherence * 0.20 + vocab * 0.20 + grammar * 0.25;
    const rawTotal = Math.round(weighted);
    let total = rawTotal, capReason = "";
    let cap = null;
    if (words.length < task.min * 0.5) { cap = 49; capReason = "篇幅严重不足（不足建议词数的 50%），总分上限 49"; }
    else if (words.length < task.min * 0.8 || evidenceRate < 0.5 || taskScore < 60) { cap = 69; capReason = "篇幅或要点证据不足，总分上限 69"; }
    else if (words.length < task.min) { cap = 84; capReason = "篇幅未达建议词数，总分上限 84"; }
    if (cap != null && total > cap) total = cap; else capReason = "";
    const lengthHint = words.length < task.min
      ? `篇幅不足建议词数（${words.length}/${task.min} 词），任务完成度与连贯性会受限` : "";
    const confidence = (words.length < task.min * 0.5 || sentences.length <= 1) ? "低"
      : (words.length < task.min || evidenceRate < 0.75) ? "中" : "高";

    const basis = {
      task: `要点证据 ${pointScores.filter(p => p.score >= 1).length}/${pointScores.length} · ${words.length}/${task.min} 词`,
      coherence: `相邻句衔接 ${linkedPairs}/${Math.max(0, sentences.length - 1)} · ${paragraphs.length} 段`,
      vocab: `实词多样度 ${diversity.toFixed(2)} · ${targetLevel}+ 覆盖 ${Math.round(levelCoverage * 100)}% · 高级词 ${Math.round(advancedRatio * 100)}%`,
      grammar: `${errorCount} 处确定错误 / ${words.length} 词`
    };
    if (structure) basis.structure = `篇章结构 ${structure.okCount}/${structure.total}`;
    const coverage = pointScores.map(p => {
      const status = p.score >= 1 ? "明确证据" : p.score === 0.5 ? "弱线索" : "未发现";
      return {
        point: p.point, matched: p.score >= 1, status, strongHits: p.strongHits, weakCount: p.weakCount,
        evidenceSentence: p.evidenceSentence, evidenceKind: p.evidenceKind
      };
    });

    return {
      source: "local", total, task: taskScore, coherence, vocab, grammar,
      confidence, capReason, lengthHint, basis, coverage, cefr, upgrades, sampleMatch, structure,
      strengths: buildStrengths({ taskScore, coherence, vocab, grammar, words: words.length, conCount: logicCount, taskMin: task.min, evidenceRate }),
      issues, infoNotes: infoNotes.slice(0, 6),
      advice: buildAdvice({ taskScore, coherence, vocab, grammar, words: words.length, conCount: logicCount, evidenceRate }),
      rewrite: issues.length ? (issues[0].fix ? `${issues[0].sentence} → ${issues[0].fix}` : "建议重写首句，确保谓语动词位置正确。") : ""
    };
  }

  function buildStrengths(d) {
    const s = [];
    if (d.words >= d.taskMin) s.push(`字数达到 ${d.words} 词，篇幅达标`);
    if (d.evidenceRate >= 0.75) s.push("多数评分要点都有明确证据");
    if (d.conCount >= 3) s.push(`使用了 ${d.conCount} 处逻辑标记，行文连贯`);
    if (d.vocab >= 70) s.push("实词多样度较高，避免大量重复");
    if (d.grammar >= 70) s.push("多数句子句法框架正确");
    if (!s.length) s.push("能够完成写作任务，具备基本表达能力");
    return s;
  }
  function buildAdvice(d) {
    const a = [];
    if (d.evidenceRate < 0.75) a.push("对照评分要点逐条检查，确保每个要点都有明确证据（强线索或两处不同弱线索）。");
    if (d.conCount < 3) a.push("增加 deshalb / außerdem / einerseits … andererseits 等逻辑标记，提升连贯性得分。");
    if (d.vocab < 70) a.push("替换重复用词并补足篇幅：实词多样度和等级覆盖都依赖足够的有效内容。");
    if (d.grammar < 70) a.push("重点检查动词位置与完成时助动词，这两类是扣分重灾区。");
    if (!a.length) a.push("整体达标，建议限时重做一遍以训练考试节奏。");
    return a;
  }
  const clamp = (v, a, b) => Math.max(a, Math.min(b, Math.round(v)));

  function reportHTML(r, currentText) {
    const dims = [["任务完成度", r.task], ["连贯性", r.coherence], ["词汇", r.vocab], ["语法", r.grammar]];
    const basis = r.basis || {};
    lastReport = r;
    /* 同题历史对比：上一份成绩 → 本份（首刷不显示徽标） */
    const prev = ((window.LD.Store.s.writingHist || []).filter(h => h.task === curTask.title).slice(-1)[0]) || null;
    const deltaHtml = prev ? `<span class="tag ${r.total >= prev.total ? "tag-ok" : "tag-warn"}" style="margin-left:8px">${r.total >= prev.total ? "↑" : "↓"} ${r.total - prev.total >= 0 ? "+" : ""}${r.total - prev.total} vs 上次 ${prev.total} 分</span>` : "";
    const compareHtml = prev && prev.text ? `<details class="writing-compare"><summary>展开对照上次作文（${new Date(prev.t).toLocaleDateString("zh-CN")}）</summary>
      <div class="grid g2" style="margin-top:10px"><div><b>上次</b><pre>${esc(prev.text)}</pre></div><div><b>本次</b><pre>${esc(currentText || "")}</pre></div></div></details>` : "";
    const confColor = r.confidence === "高" ? "var(--ok)" : r.confidence === "中" ? "var(--accent)" : "var(--danger)";
    const engineLabel = r.source === "llm" ? "大模型语义批改 + 本地门槛" : "本地规则估分";
    const cefr = r.cefr || null;
    const cefrTag = cefr && cefr.label !== "样本不足"
      ? `<span class="tag tag-blue" style="margin-left:8px">语言画像 ${esc(cefr.label)}</span>` : "";
    const upg = r.upgrades || [];
    const sm = r.sampleMatch || null;
    return `
      <div class="card" style="margin-top:14px;background:var(--panel-2)">
        <div class="card-pad">
          ${r.capReason ? `<div class="hint" style="margin:0 0 10px;color:var(--danger)">⚠ ${esc(r.capReason)}（原始加权 ${Math.round(r.task * 0.35 + r.coherence * 0.2 + r.vocab * 0.2 + r.grammar * 0.25)} 分）</div>`
            : r.lengthHint ? `<div class="hint" style="margin:0 0 10px">${esc(r.lengthHint)}</div>` : ""}
          <div class="score-ring">
            <div id="wRing"></div>
            <div><div style="font-weight:600;font-size:16px">${r.total} 分 · ${grade(r.total)}${deltaHtml}
                <span class="tag" style="margin-left:8px;color:${confColor}">置信度 ${esc(r.confidence || "中")}</span>${cefrTag}</div>
              <div style="font-size:12.5px;color:var(--text-3)">批改引擎：${engineLabel} · 非官方成绩，未对照正式阅卷样本校准 · 置信度仅表示本地可依据的样本量</div></div>
          </div>
          <div class="dims">
            ${dims.map(([n, v], i) => `<div class="dim-row" style="flex-wrap:wrap"><div class="n">${n}</div>
              <div class="dim-bar"><i style="width:${v}%"></i></div><div class="s">${v}</div>
              ${basis[["task", "coherence", "vocab", "grammar"][i]] ? `<div class="hint" style="flex-basis:100%;margin:2px 0 0">依据：${esc(basis[["task", "coherence", "vocab", "grammar"][i]])}</div>` : ""}</div>`).join("")}
          </div>
          ${(r.coverage || []).length ? `<div class="report-sec"><h2>要点证据（逐句对齐）</h2><div class="hint">强线索=能较明确证明该要点；弱线索=宽泛词，需两处不同句子才计分。不代表语义判断或人工确认。</div>
            ${r.coverage.map(c => `<div class="coverage-row"><span>${c.status === "明确证据" ? "✓" : c.status === "弱线索" ? "◐" : "○"} ${esc(c.point)}</span><span class="tag ${c.status === "明确证据" ? "tag-ok" : c.status === "弱线索" ? "tag-warn" : ""}">${esc(c.status)}${c.strongHits ? ` · 强线索 ${c.strongHits}` : c.weakCount ? ` · 弱线索 ${c.weakCount} 句` : ""}</span>${c.evidenceSentence ? `<div class="de coverage-quote">↳ ${esc(c.evidenceSentence)}</div>` : ""}</div>`).join("")}</div>` : ""}
          ${(r.modelPoints || []).length ? `<div class="report-sec"><h2>模型语义判定（与本地证据并列）</h2><div class="hint">大模型按语义判断要点是否完成；与本地关键词证据冲突时以本地分数为准，仅作参考。</div>
            ${r.modelPoints.map(p => `<div class="coverage-row"><span>${p.verdict === "done" ? "✓" : p.verdict === "partial" ? "◐" : "○"} ${esc(p.point)}</span><span class="tag ${p.conflict ? "tag-warn" : p.verdict === "done" ? "tag-ok" : ""}">${p.conflict ? "冲突：模型判已完成，本地未发现强线索" : p.verdict === "done" ? "模型：已完成" : p.verdict === "partial" ? "模型：部分完成" : "模型：缺失"}</span>${p.evidence ? `<div class="de coverage-quote">↳ ${esc(p.evidence)}</div>` : ""}${p.reason ? `<div class="why">${esc(p.reason)}</div>` : ""}</div>`).join("")}</div>` : ""}
          ${(r.modelNotes || []).length ? `<div class="report-sec"><h2>模型语义批注（逐句）</h2>
            ${r.modelNotes.map(n => `<div class="corr-item" style="margin-top:8px"><div class="row"><span class="badge-x" style="background:var(--brand)">✎</span><div style="flex:1">
              <div class="de wl-ctx" data-wctx="${wlAttr(n.sentence.slice(0, 120))}" style="font-size:13.5px">${wl(n.sentence)}</div>
              <div class="why">${esc(n.note)}${n.better ? " ｜ 更地道：" + `<span class="de wl-ctx" data-wctx="${wlAttr(n.better.slice(0, 120))}">${wl(n.better)}</span>` : ""}</div></div></div></div>`).join("")}</div>` : ""}
          ${r.argument && (r.argument.depth || r.argument.evidence || r.argument.logic) ? `<div class="report-sec"><h2>论证质量（模型评）</h2>
            ${r.argument.depth ? `<p>· 论证深度：${esc(r.argument.depth)}</p>` : ""}${r.argument.evidence ? `<p>· 例证：${esc(r.argument.evidence)}</p>` : ""}${r.argument.logic ? `<p>· 逻辑：${esc(r.argument.logic)}</p>` : ""}</div>` : ""}
          ${r.cefrSemantic ? `<div class="report-sec"><h2>语义 CEFR（模型评）</h2><div class="hint">模型语义判定：<b>${esc(r.cefrSemantic.level)}</b>${r.cefrSemantic.reason ? ` · ${esc(r.cefrSemantic.reason)}` : ""}（本地词库画像：${cefr ? esc(cefr.label) : "—"}）</div></div>` : ""}
          ${cefr && cefr.label !== "样本不足" ? `<div class="report-sec"><h2>语言画像（CEFR 练习参考）</h2>
            <div class="hint">本文实词等级分布（非官方认定）：A1 ${cefr.dist.A1} · A2 ${cefr.dist.A2} · B1 ${cefr.dist.B1} · B2 ${cefr.dist.B2} · C1 ${cefr.dist.C1} · C2 ${cefr.dist.C2}；平均 ${cefr.avgLevel} · 高级词(B2+) ${Math.round(cefr.advancedRatio * 100)}%</div></div>` : ""}
          ${sm ? `<div class="report-sec"><h2>对照范文达成度</h2>
            <div class="hint">要点覆盖 ${sm.userHits}/${sm.sampleHits}（范文 ${sm.sampleHits}/${sm.sampleHits}）· 段落 ${sm.userParas}/${sm.sampleParas} · 综合达成 <b>${sm.overall}%</b></div></div>` : ""}
          ${r.structure ? `<div class="report-sec"><h2>篇章结构（${esc(r.structure.type)}）</h2><div class="hint">功能段是否齐全；结论/总结须落在最后一段。</div>
            ${r.structure.items.map(it => `<div class="coverage-row"><span>${it.ok ? "✓" : "○"} ${esc(it.func)}${it.need > 1 ? `（需 ${it.need} 处，找到 ${it.count}）` : it.last ? "（末段）" : ""}</span><span class="tag ${it.ok ? "tag-ok" : "tag-warn"}">${it.ok ? "具备" : "缺失"}</span>${it.sentence ? `<div class="de coverage-quote">↳ ${esc(it.sentence)}</div>` : ""}</div>`).join("")}</div>` : ""}
          ${upg.length ? `<div class="report-sec"><h2>表达升级建议（把基础词换成更高级表达）</h2>
            ${upg.map(u => `<div class="coverage-row"><span class="de">${esc(u.from)} <span class="tag">${esc(u.fromLevel)}</span> → <b>${esc(u.to)}</b> <span class="tag tag-ok">${esc(u.toLevel)}</span></span></div>`).join("")}</div>` : ""}
          ${compareHtml}
          ${(r.strengths || []).length ? `<div class="report-sec"><h2>表现亮点</h2>${r.strengths.map(s => `<p>· ${esc(s)}</p>`).join("")}</div>` : ""}
          ${(r.issues || []).length ? `<div class="report-sec"><h2>${window.LD.icon("pen")} 逐句批注</h2>
            ${r.issues.map(i => `<div class="corr-item" style="margin-top:8px"><div class="row">
              <span class="badge-x">✕</span><div style="flex:1">
              <div class="de wl-ctx" data-wctx="${wlAttr(i.sentence.slice(0, 120))}" style="font-size:13.5px">${wl(i.sentence)}</div>
              <div class="why">${esc(i.why)}${i.fix ? " ｜ 建议：" + `<span class="de wl-ctx" data-wctx="${wlAttr(i.fix.slice(0, 120))}">${wl(i.fix)}</span>` : ""}</div></div></div></div>`).join("")}</div>` : ""}
          ${(r.infoNotes || []).length ? `<div class="report-sec"><h2>表达建议（可忽略，不扣分）</h2>
            ${r.infoNotes.map(i => `<div class="corr-item" style="margin-top:8px"><div class="row">
              <span class="badge-x" style="background:var(--accent)">i</span><div style="flex:1">
              <div class="de wl-ctx" data-wctx="${wlAttr(i.sentence.slice(0, 120))}" style="font-size:13.5px">${wl(i.sentence)}</div>
              <div class="why">${esc(i.why)}${i.fix ? " ｜ 建议：" + `<span class="de wl-ctx" data-wctx="${wlAttr(i.fix.slice(0, 120))}">${wl(i.fix)}</span>` : ""}</div></div></div></div>`).join("")}</div>` : ""}
          <div class="report-sec"><h2>改进建议</h2>${(r.advice || []).map(s => `<p>· ${esc(s)}</p>`).join("")}</div>
          ${r.rewrite ? `<div class="report-sec"><h2>${window.LD.icon("pen")} 改写示范</h2><p class="de" style="font-size:14px;line-height:1.8">${esc(r.rewrite)}</p></div>` : ""}
          <div class="btn-row" style="margin-top:12px">
            <button class="btn" id="saveW">存入错题本</button>
            <button class="btn" id="sample2">对照范文</button>
          </div>
        </div>
      </div>`;
  }

  function bindReport(out, host, text) {
    const wRun = window.LD.FirstWeek ? window.LD.FirstWeek.contextFor("writing") : null;
    if (wRun) {
      window.LD.FirstWeek.update(wRun, { progress: 1 });
      window.LD.FirstWeek.evidence(wRun, "写作提交");
      out.insertAdjacentHTML("afterbegin", window.LD.FirstWeek.receipt(wRun, {
        summary: `写作已批改 · ${lastReport.total} 分`,
        detail: `${curTask.title} · 四维参考分`,
        evidence: "写作提交",
        source: "writing-round",
        label: "完成写作任务"
      }));
    }
    window.LD.Charts.ring(out.querySelector("#wRing"), lastReport.total,
      { size: 72, color: lastReport.total >= 70 ? "var(--ok)" : lastReport.total >= 60 ? "var(--accent)" : "var(--danger)" });
    if (window.LD.WordLink) window.LD.WordLink.bind(out, { mode: "popover", module: "写作批改", ctx: curTask.title });
    /* 历史入档：同题改写对比与长期曲线的数据源 */
    const st = window.LD.Store.s;
    st.writingHist = st.writingHist || [];
    st.writingHist.push({ t: Date.now(), task: curTask.title, total: lastReport.total, src: lastReport.source,
      dims: { task: lastReport.task, coherence: lastReport.coherence, vocab: lastReport.vocab, grammar: lastReport.grammar },
      text: String(text || "").slice(0, 12000) });
    if (st.writingHist.length > 50) st.writingHist = st.writingHist.slice(-50);
    window.LD.Store.save();
    window.LD.Store.logAnswer({
      type: "writing", ability: "writing", ok: lastReport.total >= 70, ms: 120000,
      item: curTask.title, skill: "write:" + curTask.id
    });
    window.LD.Store.addSession({ module: "writing", ms: 300000, count: 1 });
    (lastReport.issues || []).forEach(i => window.LD.Store.addWrong({
      module: "写作批改", type: "写作", wrong: i.sentence, right: i.fix || "", source: curTask.title, why: i.why
    }));
    out.querySelector("#saveW").onclick = () => {
      window.LD.Store.addWrong({
        module: "写作批改", type: "写作", wrong: text.slice(0, 200), right: curTask.sample.slice(0, 200),
        source: curTask.title, why: `总分 ${lastReport.total}｜` + (lastReport.advice || []).join("；")
      });
      toast("已存入错题本", "ok");
    };
    out.querySelector("#sample2").onclick = () => {
      out.insertAdjacentHTML("beforeend", `
        <div class="card card-pad" style="margin-top:12px">
          <div style="font-size:12px;color:var(--text-3);margin-bottom:8px">参考范文</div>
          <div class="de" style="font-size:14px;line-height:1.9;white-space:pre-wrap">${esc(curTask.sample)}</div>
        </div>`);
    };
  }

  const grade = t => t >= 85 ? "优秀" : t >= 70 ? "良好" : t >= 60 ? "合格" : "需加强";
  const esc = s => String(s == null ? "" : s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const wl = s => window.LD.WordLink ? window.LD.WordLink.linkHTML(s) : esc(s);
  const wlAttr = s => window.LD.WordLink ? window.LD.WordLink.attr(s) : "";
  function toast(m, t) { window.LD.UI && window.LD.UI.toast(m, t); }

  window.LD.Writing = { evaluateLocal: localEvaluate };
  /* 模块元数据：分组 / 图标 / 名称 / 优先级 / 顺序 / 简介（导航与首页据此渲染） */
  Object.assign(Mod, { label: "写作批改", icon: "pen", group: "沉淀与复盘", priority: "P0", order: 13, ds: "Telc/TestDaF 题型，四维度评分与逐句批注" });
  window.LD.define("writing", Mod);
  /* 写作题库导出：供「全真模考」写作节复用 */
  window.LD_WRITING_BANK = TASKS;
})();
