/* Lingguang · 真题文本切题器（src/core/examparse.js）
 * 输入：backend/data/exam-text 下某一套的 markdown 全文（pdftotext -layout 产物）
 * 输出：{ meta, sections, questions }
 *
 * 设计前提（重要，不要在 UI 上夸大）：
 *   原始文本是 PDF 文字层提取，**没有结构化题号语义**，表格题与双栏阅读会错位。
 *   因此这里做的是「保守启发式抽取」：
 *     - 能识别出选项 → mcq，可自动判分
 *     - 能识别出空格且无选项 → gap，可自动判分（忽略大小写/变元音写法）
 *     - 其余 → open，只能自评（对照【答案】）
 *   原文始终保留，任何抽取结果都可回原文核对。
 */
(function () {
  const LD = (window.LD = window.LD || {});

  const SECTION_RE = /^#{0,3}\s*【(试卷|答案|听力原文|评分标准|答题卡)】\s*(.*)$/;
  const SECTION_KEY = { "试卷": "exam", "答案": "answers", "听力原文": "audio", "评分标准": "rubric", "答题卡": "sheet" };

  /* 题号起始：1. / 1) / 1、/ Aufgabe 2 / Teil 3 / 裸题号「20 Ich könnte」（歌德/ECL 式，无标点） */
  const Q_START = [
    /^\s*(\d{1,2})\s*[.、)]\s*(\S.*)$/,
    /^\s*(\d{1,2})\s*[-–—]\s*(\S.*)$/,
    /^\s*(?:Aufgabe|Übung|Teil|Test)\s*(\d{1,2})\b[.、):]?\s*(.*)$/i,
  ];
  /* 裸题号：数字后至少两个空格（1 个空格是普通句子）。歌德/DSH 的 pdftotext 输出大量这种行 */
  const Q_START_BARE = /^\s*(\d{1,2})\s+(\S.*)$/;
  const OPT = /^\s*([a-eA-E])\s*[.)、]\s*(\S.*)$/;
  /* 词库行（ECL）：「A   interessante Tage」字母 + 两空格以上，无标点；允许前导缩进 */
  const BANK = /^\s*([A-M])\s{2,}(\S.*)$/;
  const BOX_GLOBAL = /[□☐■]\s*([A-Za-zÄÖÜäöüß][^□☐■]*)/g;
  const GAP = /_{3,}|＿{2,}|\.{5,}|（\s{2,}\s*）|\(\s{2,}\)/;
  /* ECL 行内空位：...[7]... */
  const SLOT = /\.{2,}\s*\[(\d{1,2})\]\s*\.{2,}/g;
  /* 判定「不是题」的文本（封面/说明/页眉/答题卡字母格） */
  const JUNK_BODY = /^(Nehmen Sie|Die Prüfung|Informationen|Hinweise|Testformat|Ablauf|Bewertung|Durchführung|Auflage|Herausgeber|Gestaltung|Druck|ISBN|Printed|Alle Rechte|Impressum|Antwortbogen|überarbeitete|Überarbeitete)/i;
  /* 答题卡字母格行：「1 B C D E F G H I」——全是 ≤2 字符的大写 token */
  const LETTER_GRID = /^[A-Z](\s+[A-Zb])+(\s+[A-Z])*$/;
  /* Beispiel 示例行（编号 0/1，不算题） */
  const BEISPIEL = /Beispiel/i;
  /* 裸题号守卫：这些词开头的行是表格/刻度，不是题 */
  const CONNECTOR = new Set(["und", "oder", "aber", "ca", "ca.", "min", "max", "bzw", "als", "wie", "zum", "zur"]);

  function parseMeta(text) {
    const meta = {};
    const lines = text.split(/\r?\n/).slice(0, 80);
    for (const line of lines) {
      const m = line.match(/^\|\s*([^|]+?)\s*\|\s*(.*?)\s*\|\s*$/);
      if (!m) continue;
      const k = m[1].trim(), v = m[2].trim();
      if (k && v && !/^[-—\s]*$/.test(v)) meta[k] = v;
    }
    return meta;
  }

  /* 无【答案】标记的试卷，答案区常以单独一行的标题开始 */
  const ANSWER_HEADING = /^\s*(L[öo]sungsschl[üu]ssel|L[öo]sungen|Aufl[öo]sungen|Answer\s*key|Answers)\s*[:：]?\s*$/i;

  function splitSections(text) {
    const lines = text.split(/\r?\n/);
    const sections = [];
    let cur = { key: "head", title: "文首", lines: [] };
    for (const line of lines) {
      const m = line.match(SECTION_RE);
      if (m) {
        if (cur.lines.length) sections.push(finish(cur));
        cur = { key: SECTION_KEY[m[1]] || "other", title: m[1] + (m[2] ? " · " + m[2].trim() : ""), lines: [] };
        continue;
      }
      if (ANSWER_HEADING.test(line)) {
        if (cur.lines.length) sections.push(finish(cur));
        cur = { key: "answers", title: line.trim(), lines: [] };
        continue;
      }
      cur.lines.push(line);
    }
    if (cur.lines.length) sections.push(finish(cur));
    return sections;
  }
  function finish(s) {
    return { key: s.key, title: s.title, text: s.lines.join("\n").replace(/\n{3,}/g, "\n\n").trim() };
  }

  /* 从答案区抽 {题号: 答案}
     真实格式很杂，实测常见的有：
       1. B   /  1 – B  /  1: B          （编号在前）
       Aufgabe 1    c                       （telc/歌德式，且**一行两列**：Hören 与 Lesen 并排）
       Aufgabe 1    +                       （+/- 表示 richtig/falsch）
     所以按「全局多次匹配」抽取，一行可以产出多对。
     统一把 + / – 映射成词，判分侧再归一。 */
  /* 答案 token：单字母（选择题）或整词（填空题，如 bin / Seeheim）或 +/-（判断正误）。
     实测 telc/歌德答案区是双栏「Aufgabe 1    c        Aufgabe 1    +」，
     所以按「全局多次匹配」抽，一行可产出多对。 */
  const ANS_TOKEN = /(?:Aufgabe|Übung|Teil|Test)\s*(\d{1,2})\s*[.):、]?\s*([A-Za-zÄÖÜäöüß]{1,24}|[+–—-])/gi;
  const ANS_PLAIN = /(?:^|\s)(\d{1,2})\s*[.):、]\s*([A-Za-zÄÖÜäöüß]{1,24}|[+–—-])(?=\s|$)/g;

  function normAnswer(tok) {
    const t = String(tok || "").trim();
    if (t === "+") return "richtig";
    if (t === "–" || t === "—" || t === "-") return "falsch";
    return t;
  }

  function parseAnswers(sections) {
    const out = {};
    const ans = sections.filter(s => s.key === "answers" || /Lösung|Lösungsschlüssel|答案|Answer/i.test(s.title));
    if (!ans.length) return out;
    for (const sec of ans) {
      for (const line of sec.text.split(/\r?\n/)) {
        if (!line.trim()) continue;
        for (const re of [ANS_TOKEN, ANS_PLAIN]) {
          re.lastIndex = 0;
          let m;
          while ((m = re.exec(line)) !== null) {
            const n = String(parseInt(m[1], 10));
            const v = normAnswer(m[2]);
            if (!v) continue;
            if (!(n in out)) out[n] = v;
          }
        }
      }
    }
    return out;
  }

  function parseQuestions(text, answers) {
    const lines = text.split(/\r?\n/);
    const qs = [];
    let cur = null;
    let bank = [];            /* ECL 词库（≥3 行连续的「A   xxx」），共享给行内空位题 */

    const push = () => {
      if (!cur) return;
      const body = cur.lines.join("\n").replace(/\n{3,}/g, "\n\n").trim();
      if (body.length < 12) return;
      /* 封面 / 版权 / 说明 / 目录 / 答题卡字母格 / Ja-Nein 表格行 不是题 */
      if (JUNK_BODY.test(body)) return;
      if (/^\s*\d+\s*$/.test(body)) return;
      if (LETTER_GRID.test(body)) return;
      const options = cur.opts.slice();
      /* ECL 行内空位题：词库挂为共享选项；普通空位题保持 gap */
      if (cur.slot && !options.length && bank.length >= 3) bank.forEach(b => options.push(b[1]));
      const hasGap = cur.slot || GAP.test(body);
      let type = "open";
      if (options.length >= 2) type = "mcq";
      else if (hasGap) type = "gap";
      const n = String(cur.n);
      if (qs.some(q => q.n === n)) return;   /* 目录/正文重复的题号只取第一次 */
      qs.push({
        n, text: body, options, type,
        answer: answers[n] || "",
        gradable: type !== "open",
        keyed: !!(answers[n] || ""),
        slot: !!cur.slot,
      });
    };

    /* 一行可能含多栏（pdftotext -layout 用 3+ 空格分栏）：拆成格逐个处理。
       正文句子内部几乎不会出现 3+ 连续空格，这个拆法对单栏文本无副作用。
       例外：DSH 式「1.⎵⎵⎵⎵题干」会把题号和题干拆开——纯题号格子要与下一格合并。 */
    const cellsOf = raw => {
      const trimmed = raw.replace(/\s+$/, "");
      if (!/\s{3,}/.test(trimmed)) return [trimmed];
      const cells = trimmed.split(/\s{3,}/).map(c => c.trim()).filter(c => c);
      const out = [];
      for (let i = 0; i < cells.length; i++) {
        if (/^\d{1,2}\s*[.、)]?$/.test(cells[i]) && i + 1 < cells.length) {
          out.push(cells[i] + " " + cells[i + 1]); i++;
        } else out.push(cells[i]);
      }
      return out;
    };

    for (const raw of lines) {
      const line = raw.replace(/\s+$/, "");

      /* ECL 词库行：≥3 行连续才认定，避免把「A  这类偶然行」当词库 */
      const bm = line.match(BANK);
      if (bm) {
        if (cur) cur.lines.push(line);
        bank.push([bm[1], bm[2].trim()]);
        continue;
      } else if (line.trim() && bank.length && bank.length < 3) {
        bank = [];           /* 凑不满 3 行就遇到非空行：不是词库，丢弃（空行不打断） */
      }

      /* ECL 行内空位：一个 [N] 一道题（编号去重），题干用整行原文 */
      const slots = [...line.matchAll(SLOT)];
      if (slots.length) {
        push();
        for (const sm of slots) {
          const n = String(parseInt(sm[1], 10));
          if (n === "0") continue;                 /* [0] 是 Beispiel */
          cur = { n, lines: [line.trim()], opts: [], slot: true };
          push();
        }
        cur = null;
        continue;
      }

      for (const cell of cellsOf(raw)) {
        let started = false, num = null, rest = "", pat = -1;
        for (let pi = 0; pi < Q_START.length; pi++) {
          const m = cell.match(Q_START[pi]);
          if (m && String(m[1]).length <= 2) { num = String(parseInt(m[1], 10)); rest = (m[2] || "").trim(); started = true; pat = pi; break; }
        }
        /* 破折号式「42 – 47,5 befriedigend」是评分刻度行不是题：rest 以数字开头一律拒 */
        if (started && pat === 1 && /^[0-9]/.test(rest)) started = false;
        if (!started) {
          /* 裸题号（歌德/telc 式「20 Ich könnte…」）。守卫：
             题干 ≥5 词 ≥20 字符含小写；不以数字/标点开头（排掉判分刻度、ISBN、时刻表）；
             首词不是连接词（排掉表格行「und 3 Lesen und Schreiben」）。 */
          const mb = cell.match(Q_START_BARE);
          if (mb && !BEISPIEL.test(mb[2]) && !LETTER_GRID.test(mb[2].trim())) {
            const t = mb[2].trim();
            const words = t.split(/\s+/);
            const first = words[0].toLowerCase();
            if (t.length >= 20 && words.length >= 5 && /[a-zäöüß]/.test(t)
              && !/^[0-9.,;%€]/.test(t) && !CONNECTOR.has(first)) {
              num = String(parseInt(mb[1], 10)); rest = t; started = true;
            }
          }
        }
        if (started) {
          /* 目录行（点线/下划线引导 + 行尾页码）、纯页码、Beispiel 行不算题 */
          if (/\.{4,}\s*\d{1,3}\s*$/.test(cell) || /_{4,}\s*\d{1,3}\s*$/.test(cell)
            || /^\s*\d{1,3}\s*$/.test(rest) || BEISPIEL.test(rest)) { push(); cur = null; continue; }
          push();
          cur = { n: num, lines: rest ? [rest] : [], opts: [] };
          continue;
        }
        if (!cur) continue;
        const om = cell.match(OPT);
        if (om) { cur.opts.push(om[2].trim()); cur.lines.push(cell); continue; }
        /* □ 行全局匹配：「□ Richtig □ Falsch」一行出两个选项 */
        BOX_GLOBAL.lastIndex = 0;
        let bm2, boxN = 0;
        while ((bm2 = BOX_GLOBAL.exec(cell)) !== null) { cur.opts.push(bm2[1].trim()); boxN++; }
        cur.lines.push(cell);
      }
    }
    push();
    /* ECL 词库出现在空位之后（正文在前、A–M 词库在后）：push 时还没收集到，
       这里统一后置挂载给没有选项的空位题 */
    if (bank.length >= 3) {
      qs.forEach(q => {
        if (q.slot && !q.options.length) bank.forEach(b => q.options.push(b[1]));
      });
    }
    return qs;
  }

  function parse(markdown) {
    const text = String(markdown || "");
    const meta = parseMeta(text);
    const sections = splitSections(text);
    const answers = parseAnswers(sections);
    /* 一套里可能有多个【试卷】段（每篇 PDF 一个，TestDaF/DSH 常见）。
       原来只取第一段 → 除封面外的题目全丢（实测 TestDaF 8 套切出 0 条）。这里全部拼起来再切。 */
    const examSecs = sections.filter(s => s.key === "exam");
    const examText = examSecs.length ? examSecs.map(s => s.text).join("\n\n") : text;
    const questions = parseQuestions(examText, answers);
    return { meta, sections: sections.map(s => ({ key: s.key, title: s.title, chars: s.text.length })), questions };
  }

  /* 判分：mcq 比选项字母/文本；gap 忽略大小写、变元音写法、多余空格 */
  function judge(q, given) {
    if (!q || !q.gradable) return { ok: null, reason: "open" };
    const g = fold(given);
    if (!g) return { ok: null, reason: "empty" };
    const a = fold(q.answer);
    if (!a) return { ok: null, reason: "no-answer-key" };
    if (q.type === "mcq") {
      /* 答案可能是字母也可能是选项原文 */
      const idx = "abcde".indexOf(a.charAt(0));
      if (idx >= 0 && q.options[idx] != null) {
        return { ok: idx === "abcde".indexOf(g.charAt(0)) || fold(q.options[idx]) === g, expected: q.options[idx] };
      }
      return { ok: g === a, expected: q.answer };
    }
    /* gap：答案可能是整句，抽取用户输入里对应部分 */
    if (q.text.indexOf(g) >= 0 || a.indexOf(g) >= 0) return { ok: true, expected: q.answer };
    return { ok: g === a, expected: q.answer };
  }

  function fold(s) {
    return String(s == null ? "" : s).toLowerCase()
      .replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss")
      .replace(/[.,;:!?"'()\[\]]/g, " ").replace(/\s+/g, " ").trim();
  }

  LD.ExamParse = { parse, judge, fold, parseQuestions, parseAnswers, splitSections, parseMeta };
})();