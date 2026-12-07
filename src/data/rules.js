/* Lingguang 本地语法规则引擎 · 离线兜底用（无大模型时仍能给出可用诊断）
   rule: { id, name, type, sev, de便 doctor(pattern|RegExp), fix(string|fn), why, examples? }
   引擎同时提供 keys 供"薄弱点雷达"统计。 */
window.LD_RULES = {
  /* ---------- A. 词典式硬错误：常见固定搭配与词形错误 ---------- */
  dict: [
    { p: /\bich bin (seit|zu|nach)\b/i, fix: (m, s) => s.replace(/\bich bin (seit|zu|nach)\b/i, "ich bin $1"), id: "ok" },
    { p: /\bzwei jahren\b/i, why: "zwei 后面的名词不带 -n；数量词后通常用第四格复数：zwei Jahre。", fix: s => s.replace(/\bzwei jahren\b/i, "zwei Jahre") },
    { p: /\bseit zwei jahren\b/i, why: "seit 支配第三格复数时应为 seit zwei Jahren（Jahre + n）；若用数量短语则写作 seit zwei Jahren。", id: "skip" },
    { p: /\b(habe|hat|haben)\b[^.!?]*\b(gegangen|gekommen|gefahren|gelaufen|gereist|geflogen|gestiegen|geblieben)\b/i,
      why: "表示位移或状态变化的动词（gehen/kommen/fahren/laufen/reisen/fliegen/steigen/bleiben）完成时用 sein 作助动词，而不是 haben。",
      fix: s => s.replace(/\b(habe|hat|haben)\b/, (m, a) => ({ habe: "bin", hat: "ist", haben: "sind" }[a.toLowerCase()] || "sein")) },
    { p: /\b(bin|ist|sind|war|waren)\b[^.!?]*\b(gegessen|getrunken|gelesen|geschrieben|gelernt|gemacht|gearbeitet|gekauft|gefragt|vergessen)\b/i,
      sev: "info",
      why: "及物动词与一般动作动词完成时通常用 haben 作助动词；若这里是「sein + 第二分词」的被动/状态表语用法，可忽略本提示。",
      fix: s => s.replace(/\b(bin|ist|sind|war|waren)\b/, (m, a) => ({ bin: "habe", ist: "hat", sind: "haben", war: "hatte", waren: "hatten" }[a.toLowerCase()] || "haben")) },
    { p: /\bmich interessiere\b/i, why: "interessieren 的主语是事物；表达「我对…感兴趣」应用反身形式 mich interessieren für 或 ich interessiere mich für。", fix: s => s.replace(/\bmich interessiere\b/i, "interessiere mich") },
    { p: /\bich interes?siere für\b/i, why: "sich interessieren für 中的反身代词不可省略。", fix: s => s.replace(/\bich interes?siere für\b/i, "ich interessiere mich für") },
    { p: /\bin die (schule|universität|uni|arbeit|bank|stadt|post|apotheke|bibliothek|mensa)\b/i,
      why: "表示「去某地（做该地典型的事）」时常用 zu + D：zur Uni / zur Schule / zur Arbeit。强调进入建筑内部才用 in + A。",
      sev: "info", fix: s => s.replace(/\bin die (schule|universität|uni|arbeit|bank|stadt|post|apotheke|bibliothek|mensa)\b/i, (x, w) => "zur " + ({ universität: "Universität", uni: "Uni", schule: "Schule", arbeit: "Arbeit", bank: "Bank", stadt: "Stadt", post: "Post", apotheke: "Apotheke", bibliothek: "Bibliothek", mensa: "Mensa" }[w.toLowerCase()])) },
    { p: /\bmöchte (mich|mir) (gern|gerne)? ?(informieren|anmelden|bewerben|entscheiden)\b/i, id: "ok" },
    { p: /\bich freue (mich|mir) auf\b/i, id: "ok" },
    { p: /\bdas ist sehr (interessant)\b/i, id: "ok" }
  ].filter(r => r.id !== "skip"),

  /* ---------- B. 结构性检查：由 checker 实现 ---------- */
  checks: [
    {
      id: "capital",
      name: "名词首字母大写",
      weigh: 1,
      run(s, ctx) {
        const out = [];
        // 句中小写的已知德语名词（词库 + 常见核心名词）
        const nouns = new Set(ctx.nouns);
        const lowerMap = {};
        nouns.forEach(n => { const k = n.toLowerCase(); if (!lowerMap[k]) lowerMap[k] = n; });
        const tokens = s.replace(/[.,!?;:"“”„]/g, " ").split(/\s+/);
        tokens.forEach(t => {
          if (!t) return;
          const clean = t.replace(/^[-–(]|\)$/g, "");
          const k = clean.toLowerCase();
          if (lowerMap[k] && clean[0] === clean[0].toLowerCase() && clean.length > 2) {
            const fix = lowerMap[k];
            /* 双重闸门：① 改法与原文一致 → 不是错误；② 高频必须小写的词 → 不是名词 */
            if (!fix || fix === clean) return;
            if (/^(ich|du|er|sie|es|wir|ihr|man|mich|dich|sich|ihn|im|in|ins|um|zu|zur|für|fuer|mit|von|aus|bei|nach|vor|über|unter|gegen|ohne|wegen|aber|oder|und|weil|dass|wenn|nicht|kein|auch|nur|schon|noch|sehr|immer|nie|gestern|heute|morgen|jetzt|dann|hier|dort)$/.test(k)) return;
            out.push({
              type: "正字法",
              wrong: clean, fix: fix,
              why: `德语中所有名词首字母必须大写：${fix}。`
            });
          }
        });
        return out;
      }
    },
    {
      id: "verb-final",
      name: "从句动词尾语序",
      weigh: 2,
      run(s) {
        const out = [];
        const conj = ["weil", "obwohl", "dass", "wenn", "falls", "ob", "nachdem", "bevor", "damit", "sodass", "während"];
        const aux = ["habe", "hat", "haben", "bin", "ist", "sind", "war", "waren", "wird", "werden", "kann", "können", "muss", "müssen", "will", "wollen", "soll", "sollen", "darf", "dürfen", "möchte", "mag"];
        const low = s.toLowerCase();
        conj.forEach(c => {
          const re = new RegExp(`\\b${c}\\b([^.!?]*)[.!?]?`, "g");
          let m;
          while ((m = re.exec(low))) {
            const clause = m[1];
            const words = clause.trim().split(/\s+/);
            const rest = s.slice(m.index + c.length);
            const seg = low.slice(m.index, m.index + m[0].length);
            // 若从句内出现助动词且其后还有实义成分 → 语序错误
            const pos = words.findIndex(w => aux.includes(w.replace(/[.,!?]/g, "")));
            if (pos >= 0 && pos < words.length - 1) {
              // 排除从句只有 "Konjunktion Subjekt Verb." 的正解情况
              const tail = words.slice(pos + 1).join(" ");
              if (tail.split(/\s+/).length >= 1 && !/^[.!?…]*$/.test(tail)) {
                out.push({
                  type: "语序",
                  wrong: m[0].trim().slice(0, 60),
                  fix: "把变位动词移到从句末尾",
                  why: `${c} 引导的是从句，变位动词必须位于从句最后（动词尾语序 Verb-Endstellung）。`
                });
              }
            }
          }
        });
        return out;
      }
    },
    {
      id: "verb-second",
      name: "主句动词第二位",
      weigh: 2,
      run(s) {
        const out = [];
        // 检查以主语开头的陈述句： ich/er/sie/wir + 宾语/状语 + 动词
        const pats = [
          { re: /^(ich|er|sie|es|wir|ihr|man)\s+(?:[^.!?]{2,40}?)\s+(habe|hat|haben|bin|ist|sind|gehe|geht|gehen|lerne|lernt|lernen|mache|macht|machen|komme|kommt|kommen|studiere|studiert|studieren|wohne|wohnt|wohnen)\b/i, name: "主语后插入了成分再用动词" },
          { re: /^(ich|er|sie|wir)\s+(?:[^.!?]{2,40}?)\s+(spiele|spielt|lese|liest|lesen|schreibe|schreibt|schreiben)\b/i, name: "" }
        ];
        pats.forEach(p => {
          const m = s.match(p.re);
          if (m) {
            const head = s.slice(0, m[0].length);
            const words = head.split(/\s+/);
            // 动词出现在第三位及以下 → 语序问题
            const vi = words.findIndex(w => new RegExp(`^${m[2]}$`, "i").test(w.replace(/[.,!?]/g, "")));
            if (vi > 1) {
              out.push({
                type: "语序",
                wrong: head,
                fix: `${words[0]} ${m[2]} ${words.slice(1, vi).join(" ")}${words.length > vi + 1 ? " " + words.slice(vi + 1).join(" ") : ""}`,
                why: "德语陈述句为「动词第二位」结构（V2）：变位动词必须占据句子的第二个语法位置。"
              });
            }
          }
        });
        return out;
      }
    },
    {
      id: "punct",
      name: "句末标点",
      weigh: 0.5,
      run(s) {
        const t = s.trim();
        if (t && !/[.!?…]$/.test(t)) {
          return [{ type: "标点", wrong: "", fix: "", why: "德语句子通常以句号、问号或感叹号结尾。" }];
        }
        return [];
      }
    },
    {
      id: "double-verb",
      name: "变位动词重复/缺失",
      weigh: 1.5,
      run(s) {
        const out = [];
        const aux = ["habe", "hat", "haben", "bin", "ist", "sind", "kann", "können", "muss", "müssen", "will", "wollen", "möchte", "werde", "wird", "werden"];
        const words = s.toLowerCase().replace(/[.,!?]/g, "").split(/\s+/);
        const hit = words.filter(w => aux.includes(w));
        if (hit.length > 1) {
          out.push({
            type: "动词框架",
            wrong: hit.join(", "),
            fix: "",
            why: "一个简单句通常只含一个变位动词；若使用情态动词或完成时，实义动词应以原形/分词置于句末。"
          });
        }
        return out;
      }
    },
    {
      id: "negation",
      name: "nicht / kein 的选择",
      weigh: 1,
      run(s) {
        const out = [];
        const m = s.match(/\b(ich|er|sie|wir|man)\s+(habe|hat|haben|bin|ist|sind)\s+nicht\s+(ein|eine|einen|einem|einer)\b/i);
        if (m) {
          out.push({
            type: "否定",
            wrong: m[0],
            fix: m[0].replace(/\bnicht\s+(ein|eine|einen|einem|einer)\b/i, "kein$1sub").replace(/keinein/, "kein").replace(/keineine/, "keine").replace(/keineinen/, "keinen"),
            why: "否定带不定冠词的名词时使用 kein（随性数格变化），而不是 nicht。"
          });
        }
        return out;
      }
    },
    {
      id: "wordorder-tmp",
      name: "状语顺序 TMP",
      weigh: 1,
      run(s) {
        const out = [];
        const place = /\b(in|an|auf|bei|zur?|nach)\s+(der|dem|den|die|das)\b/i;
        const manner = /\bmit (dem|der|meiner|meinem)\b/i;
        const time = /\b(jeden tag|jede woche|heute|gestern|morgen|immer|oft|nie|jedes jahr)\b/i;
        if (place.test(s) && time.test(s) && !manner.test(s)) {
          const pi = s.search(place), ti = s.search(time);
          if (pi > 0 && ti > 0 && pi < ti) {
            out.push({
              type: "语序",
              wrong: s.slice(pi, Math.max(pi + 20, ti + 12)),
              fix: "建议调整为：时间 → 方式 → 地点",
              why: "多个状语并列时遵循 TMP 原则：Time（时间）先于 Manner（方式）先于 Place（地点）。"
            });
          }
        }
        return out;
      }
    }
  ]
};
