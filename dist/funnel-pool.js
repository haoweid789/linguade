/* 灵光 Lingguang · 起点摸底题池（整改方案 4.7）
   六维：词汇 / 格与冠词 / 动词与时态 / 语序 / 阅读 / 听力，每次抽 3/3/3/2/2/2 = 15 题。
   难度分层固定：词汇·格与冠词·动词与时态 = A1+A2+B1；语序·阅读 = A2+B1；听力 = A1+A2。
   每题只标一个正确答案；kind:"token" 是第 1 题的「5 秒找错」，只在动词与时态 · A2 里出。
   听力只用 Tatoeba CC BY 4.0 录音（录音的朗读者与许可，不是句子作者的），逐题署名；
   录音文件在 site/audio/，编号即 Tatoeba 句子 id。题池审阅清单见
   docs/Spec/2026-12-07-灵光整改方案落地/题池审阅清单.md（由本文件生成，凯复核用）。 */
(function () {
  "use strict";
  const P = (window.LD_FUNNEL_POOL = window.LD_FUNNEL_POOL || []);
  const A = (id, dim, lv, q, opts, a, why, src) => P.push({ id: id, dim: dim, lv: lv, kind: "mcq", q: q, opts: opts, a: a, why: why, src: src });
  const T = (id, lv, tokens, bad, fix, why, src) => P.push({ id: id, dim: "verb", lv: lv, kind: "token", tag: "5 秒找错", prompt: "点一下你认为有错的那个词", tokens: tokens, bad: bad, fix: fix, why: why, src: src });
  const L = (id, lv, audio, by, q, opts, a, why) => P.push({
    id: id, dim: "listening", lv: lv, kind: "audio", audio: "audio/" + id + ".mp3",
    attrib: "录音：Tatoeba #" + id + " · 朗读 " + by + " · CC BY 4.0", q: q, opts: opts, a: a, why: why,
    src: "Tatoeba #" + id + "（https://tatoeba.org/en/sentences/show/" + id + "），录音 CC BY 4.0，朗读者 " + by
  });

  /* ---------------- 词汇 · 9 题 ---------------- */
  A("v-a1-1", "vocab", "A1", "「报名、登记」对应的德语名词是？",
    ["die Anmeldung", "der Antrag", "die Ankunft", "die Abmeldung"], 0,
    "anmelden = 报名、登记，名词 die Anmeldung。der Antrag 是（书面）申请，die Ankunft 是到达，die Abmeldung 是注销。", "新写");
  A("v-a1-2", "vocab", "A1", "「预约的时间、约好的会面」对应的德语词是？",
    ["der Termin", "die Frist", "die Uhrzeit", "der Zeitplan"], 0,
    "der Termin = 约定的时间 / 会面；die Frist 是期限，die Uhrzeit 是钟点，der Zeitplan 是时间表。", "新写");
  A("v-a1-3", "vocab", "A1", "「（租住的）公寓、住房」对应的德语词是？",
    ["die Wohnung", "das Wohnheim", "das Gebäude", "der Raum"], 0,
    "die Wohnung 指一套住房 / 公寓；das Wohnheim 是学生宿舍，das Gebäude 是建筑物，der Raum 是房间或空间。", "新写");
  A("v-a2-1", "vocab", "A2", "德国大学每学期都要交的「学期注册费」（含学生公交票）是？",
    ["der Semesterbeitrag", "die Studiengebühr", "das Schulgeld", "der Studienkredit"], 0,
    "der Semesterbeitrag 是每学期固定缴纳的注册费，通常含学期票；die Studiengebühr 指学费（德国公立大学一般不收），das Schulgeld 是（中小学）学费，der Studienkredit 是助学贷款。", "新写");
  A("v-a2-2", "vocab", "A2", "留学生入学必须有的「医疗保险」是？",
    ["die Krankenversicherung", "die Krankenkasse", "das Gesundheitsamt", "die Krankenakte"], 0,
    "die Krankenversicherung = 医疗保险（合同 / 险种）；die Krankenkasse 是承保机构，das Gesundheitsamt 是卫生局，die Krankenakte 是病历。", "新写");
  A("v-a2-3", "vocab", "A2", "「边读书边做的兼职」对应的德语词是？",
    ["der Nebenjob", "die Ausbildung", "das Praktikum", "der Ferienjob"], 0,
    "der Nebenjob = 主业（学业）之外的兼职；die Ausbildung 是职业培训，das Praktikum 是实习，der Ferienjob 只在假期。", "新写");
  A("v-b1-1", "vocab", "B1", "「录取通知书」对应的德语词是？",
    ["der Zulassungsbescheid", "die Zulassung", "die Bewerbung", "das Visum"], 0,
    "Zulassungsbescheid = 录取通知书（Bescheid = 正式通知 / 决定）；Zulassung 是录取本身，Bewerbung 是申请，Visum 是签证。", "原 f11");
  A("v-b1-2", "vocab", "B1", "留德签证要求的「保证金账户」是？",
    ["das Sperrkonto", "die Sperrung", "der Sperrmüll", "das Kontobuch"], 0,
    "Sperrkonto 是留德签证要求的保证金账户，APS / 签证高频词。die Sperrung 是封锁，der Sperrmüll 是大件垃圾，das Kontobuch 是存折。", "原 f7");
  A("v-b1-3", "vocab", "B1", "「申请截止日期」的正确说法是？",
    ["die Bewerbungsfrist", "der Bewerbungstermin", "die Bewerbungzeit", "das Bewerbungsdatum"], 0,
    "Frist 表示期限、截止日：die Bewerbungsfrist。合成词中间要有连接字母 -s-，Bewerbungzeit 拼写错误。", "原 f6");

  /* ---------------- 格与冠词 · 9 题 ---------------- */
  A("k-a1-1", "kasus", "A1", "Ich sehe ___ Mann dort.",
    ["den", "der", "dem", "des"], 0,
    "阳性名词作第四格宾语，der 变 den：Ich sehe den Mann.", "placement A1 AKKUSATIV");
  A("k-a1-2", "kasus", "A1", "Ich habe ___ Zeit.",
    ["keine", "kein", "keinen", "nicht"], 0,
    "Zeit 是阴性名词，第四格否定用 keine；nicht 否定动词或整句，不否定名词。", "placement A1 NEGATION");
  A("k-a1-3", "kasus", "A1", "___ Buch dort ist neu.",
    ["Das", "Der", "Die", "Den"], 0,
    "Buch 是中性名词，作主语用第一格 das；den 是第四格。", "新写");
  A("k-a2-1", "kasus", "A2", "Ich gebe ___ Kind ein Buch.",
    ["dem", "den", "des", "das"], 0,
    "间接宾语用第三格：中性 das Kind 的第三格是 dem Kind。", "placement A2 DATIV");
  A("k-a2-2", "kasus", "A2", "Während ___ Semesters arbeitet er viel.",
    ["des", "dem", "den", "der"], 0,
    "während 支配第二格：während des Semesters。", "新写");
  A("k-a2-3", "kasus", "A2", "「注册入学」的正确名词形式是？",
    ["die Immatrikulation", "der Immatrikulation", "die Immatrikulate", "das Immatrikulation"], 0,
    "-tion 结尾的外来名词是阴性：die Immatrikulation。", "原 f5");
  A("k-b1-1", "kasus", "B1", "Wegen ___ Wetters bleiben wir zu Hause.",
    ["des", "dem", "den", "der"], 0,
    "wegen 支配第二格：wegen des Wetters（口语里也有 wegen dem，但标准书面语用第二格）。", "新写");
  A("k-b1-2", "kasus", "B1", "Ich helfe ___ alten Frau.",
    ["der", "die", "den", "dem"], 0,
    "helfen 支配第三格；Frau 是阴性，第三格是 der。", "新写");
  A("k-b1-3", "kasus", "B1", "Der Mann, ___ dort steht, ist mein Lehrer.",
    ["der", "den", "dem", "das"], 0,
    "关系代词在从句里作主语（第一格），阳性用 der。", "placement B1 RELATIVSATZ");

  /* ---------------- 动词与时态 · 14 题（含 5 句「5 秒找错」） ---------------- */
  A("vb-a1-1", "verb", "A1", "Gestern ___ ich ins Kino gegangen.",
    ["bin", "habe", "war", "hatte"], 0,
    "gehen 表位移，完成时用 sein：Gestern bin ich ins Kino gegangen.", "placement A1 PERFEKT");
  A("vb-a1-2", "verb", "A1", "Du ___ jeden Tag Deutsch.",
    ["lernst", "lernen", "lern", "lernte"], 0,
    "第二人称单数 du 的词尾是 -st：du lernst。（顺带复习变位，属 A1 基础）", "placement A1 PRAESENS");
  A("vb-a1-3", "verb", "A1", "Wir ___ Hunger.",
    ["haben", "habt", "habe", "hat"], 0,
    "主语 wir 对应 haben；habt 是 ihr 的变位。", "新写");
  A("vb-a2-1", "verb", "A2", "Ich ___ dich gestern angerufen.",
    ["habe", "bin", "hatte", "werde"], 0,
    "anrufen 不表位移，完成时助动词用 haben：Ich habe dich angerufen.", "新写");
  A("vb-a2-2", "verb", "A2", "Wir ___ letztes Jahr nach Italien gefahren.",
    ["sind", "haben", "waren", "hatten"], 0,
    "fahren 表位移，完成时用 sein：Wir sind nach Italien gefahren.", "新写");
  A("vb-a2-3", "verb", "A2", "Als Kind ___ ich nicht schwimmen.",
    ["konnte", "kann", "gekonnt", "könnte"], 0,
    "情态动词的过去时用 Präteritum：ich konnte；könnte 是第二虚拟式。", "新写");
  T("vb-t1", "A2", ["Ich", "habe", "nach", "Berlin", "gefahren."], [1],
    "Ich bin nach Berlin gefahren.",
    "fahren 表示位置移动，完成时助动词用 sein（bin），不用 haben。", "原 f1");
  T("vb-t2", "A2", ["Sie", "hat", "nach", "Wien", "geflogen."], [1],
    "Sie ist nach Wien geflogen.",
    "fliegen 表位置移动，完成时助动词用 sein：Sie ist nach Wien geflogen.", "新写");
  T("vb-t3", "A2", ["Die", "Kinder", "sind", "im", "Hof", "gespielt."], [2],
    "Die Kinder haben im Hof gespielt.",
    "spielen 不表位置移动，完成时助动词用 haben：haben gespielt。", "新写");
  T("vb-t4", "A2", ["Ich", "bin", "ihn", "gestern", "getroffen."], [1],
    "Ich habe ihn gestern getroffen.",
    "treffen 不表位置移动，完成时助动词用 haben：Ich habe ihn getroffen。", "新写");
  T("vb-t5", "A2", ["Er", "hat", "zu", "Hause", "geblieben."], [1],
    "Er ist zu Hause geblieben.",
    "bleiben 表示位置状态的持续，完成时用 sein：Er ist zu Hause geblieben。", "新写");
  A("vb-b1-1", "verb", "B1", "Das Haus wird gerade ___.",
    ["renoviert", "renovieren", "renovierend", "renovierte"], 0,
    "werden + 第二分词构成被动语态现在时：wird renoviert。", "placement B1 PASSIV");
  A("vb-b1-2", "verb", "B1", "「（委婉地）您能帮我一下吗？」用第二虚拟式：___ Sie mir bitte helfen?",
    ["Könnten", "Können", "Könnt", "Kannst"], 0,
    "第二虚拟式 Könnten 表委婉请求；直陈式 Können 语气生硬。", "placement B1 KONJUNKTIV II");
  A("vb-b1-3", "verb", "B1", "Ich trinke ___ Kaffee.",
    ["kalten", "kalter", "kaltes", "kaltem"], 0,
    "无冠词的阳性第四格用强变化 -en：kalten Kaffee。", "placement B1 形容词变格");

  /* ---------------- 语序 · 8 题 ---------------- */
  A("o-a2-1", "order", "A2", "哪一句的语序是正确的？",
    ["Weil ich keine Zeit habe.", "Weil ich habe keine Zeit.", "Weil keine Zeit ich habe.", "Weil keine Zeit habe ich."], 0,
    "weil 引导的从句里，变位动词必须放在句末：…, weil ich keine Zeit habe.", "原 f2");
  A("o-a2-2", "order", "A2", "哪一句的语序是正确的？",
    ["Gestern habe ich einen Film gesehen.", "Gestern ich habe einen Film gesehen.", "Gestern habe einen Film ich gesehen.", "Gestern gesehen ich habe einen Film."], 0,
    "陈述句里变位动词占第二位：Gestern（第一位）+ habe（第二位）+ ich …。", "新写");
  A("o-a2-3", "order", "A2", "哪一句的语序是正确的？",
    ["Ich stehe jeden Tag um sieben Uhr auf.", "Ich aufstehe jeden Tag um sieben Uhr.", "Ich stehe auf jeden Tag um sieben Uhr.", "Ich jeden Tag stehe um sieben Uhr auf."], 0,
    "可分动词 aufstehen 在陈述句里：变位部分（stehe）占第二位，前缀（auf）放句末。", "新写");
  A("o-a2-4", "order", "A2", "哪一句的语序是正确的？",
    ["Ich muss heute länger arbeiten.", "Ich muss heute länger arbeite.", "Ich heute muss länger arbeiten.", "Ich muss arbeiten heute länger."], 0,
    "情态动词 muss 占第二位，实义动词以不定式放在句末：… länger arbeiten.", "新写");
  A("o-b1-1", "order", "B1", "哪一句的语序是正确的？",
    ["Obwohl es regnete, gingen wir spazieren.", "Obwohl es regnete, wir gingen spazieren.", "Obwohl regnete es, gingen wir spazieren.", "Obwohl es regnete, wir spazieren gingen."], 0,
    "让步从句 obwohl 里变位动词后置（regnete）；主句在前置从句之后，变位动词紧跟从句：gingen wir …。", "新写");
  A("o-b1-2", "order", "B1", "Ich weiß nicht, ___ er heute kommt.",
    ["ob", "wenn", "dass", "als"], 0,
    "是非型间接疑问用 ob 引导；wenn 表条件，dass 表陈述内容。", "placement B2 INDIREKTE FRAGE（降为 B1 语序题）");
  A("o-b1-3", "order", "B1", "Es regnet, ___ bleiben wir zu Hause.",
    ["deshalb", "denn", "aber", "oder"], 0,
    "deshalb 是副词，后接动词第二位（deshalb bleiben wir）；denn 是连词，语序为 denn + 主语 + 动词。", "placement B1 KONNEKTOREN");
  A("o-b1-4", "order", "B1", "Wenn ich Zeit ___, komme ich mit.",
    ["habe", "hab", "hat", "hätte"], 0,
    "wenn 从句里变位动词放在句末，主语 ich 对应 habe。", "新写");

  /* ---------------- 阅读 · 8 题 ---------------- */
  A("r-a2-1", "reading", "A2", "Die Anmeldung ist nur bis zum 15. März möglich. —— 最晚什么时候可以报名？",
    ["3 月 15 日", "3 月 1 日", "随时都可以", "3 月 25 日"], 0,
    "bis zum 15. März = 截止到 3 月 15 日；nur … möglich 表示仅此之前有效。", "原 f9");
  A("r-a2-2", "reading", "A2", "„Bitte bringen Sie zur Immatrikulation Ihren Pass und das Foto mit.“ —— 办理注册时需要带什么？",
    ["护照和照片", "只需要护照", "只需要照片", "什么都不用带"], 0,
    "und 连接两样东西：Pass（护照）和 Foto（照片）都要带。", "原 f13");
  A("r-a2-3", "reading", "A2", "Dieses Modul ist eine Pflichtveranstaltung. —— 句意是？",
    ["这门课是必修课", "这门课可以自行选择", "这门课已经取消", "这门课需要补考"], 0,
    "Pflicht = 义务、必修；Wahl = 选择。Pflichtfach 必修课 / Wahlfach 选修课。", "原 f8");
  A("r-a2-4", "reading", "A2", "„Das Tutorium findet ab dem 20. Oktober jeden Mittwoch statt.“ —— 辅导课什么时候上？",
    ["10 月 20 日起，每周三", "10 月 20 日只上一次", "每周三，10 月 20 日结束", "10 月 20 日之前，每周三"], 0,
    "ab dem 20. Oktober = 从 10 月 20 日起；jeden Mittwoch = 每周三。", "新写");
  A("r-b1-1", "reading", "B1", "„Die Vorlesung fällt am Freitag aus, weil der Dozent krank ist.“ —— 这句话的意思是？",
    ["周五停课，因为老师生病了", "周五的课改到下周", "周五的课提前到上午", "周五的课由助教代上"], 0,
    "ausfallen = 取消（课程）；weil 表明原因：老师生病。改期是 verschieben，提前是 vorverlegen，都没出现。", "原 f12");
  A("r-b1-2", "reading", "B1", "„Die Studentin hat ihre Arbeit abgegeben, obwohl sie krank war.“ —— 谁生病了？",
    ["这名女学生", "她的导师", "她的同学", "文中没有说"], 0,
    "sie 指代前面的 die Studentin；obwohl 表让步：尽管生病，她还是交了作业。", "新写");
  A("r-b1-3", "reading", "B1", "„Wer sich nicht fristgerecht zurückmeldet, verliert seinen Studienplatz.“ —— 不及时返校注册会怎样？",
    ["失去学籍", "只需补交罚款", "自动休学一学期", "改到下一个专业"], 0,
    "verlieren = 失去；Studienplatz = 学习位置（学籍）。fristgerecht = 按规定期限。", "新写");
  A("r-b1-4", "reading", "B1", "„Der Kurs ist ausgebucht; Sie können sich aber auf die Warteliste setzen lassen.“ —— 现在可以做什么？",
    ["进入候补名单", "直接缴费上课", "换一个专业", "下学期才能报名"], 0,
    "ausgebucht = 名额已满；Warteliste = 候补名单，sich setzen lassen = 让人把自己列入。", "新写");

  /* ---------------- 听力 · 8 题（Tatoeba CC BY 4.0 录音，逐题署名朗读者） ---------------- */
  L("1446818", "A1", "audio/1446818.mp3", "MisterTrouser", "听录音，选出你听到的问题",
    ["Wo ist mein Bruder?", "Wer ist mein Bruder?", "Wie ist mein Bruder?", "Wo war mein Bruder?"], 0,
    "录音问的是 Wo ist mein Bruder?（我弟弟在哪儿？）。Wo 问地点；Wer 问人，Wie 问状态，war 是过去时。");
  L("800186", "A1", "audio/800186.mp3", "Miguel Burghardt", "听录音，Tom 在做什么？",
    ["打高尔夫", "打网球", "踢足球", "打牌"], 0,
    "录音是 Er spielt Golf.（他打高尔夫）。spielen 与运动名词的搭配要注意。");
  L("343522", "A1", "audio/343522.mp3", "MisterTrouser", "听录音，说话人在吃什么？",
    ["米饭", "鱼", "面包", "奶酪"], 0,
    "录音是 Ich esse Reis.（我吃米饭）。Reis 与 Fisch / Brot / Käse 发音完全不同。");
  L("3019951", "A1", "audio/3019951.mp3", "Miguel Burghardt", "听录音，Tom 在哪里？",
    ["楼上", "楼下", "外面", "家里"], 0,
    "录音是 Tom ist oben.（Tom 在楼上）。oben 与 unten / draußen / zu Hause 相对。");
  L("2999534", "A2", "audio/2999534.mp3", "Miguel Burghardt", "听录音，说话人必须做什么？",
    ["吃饭", "睡觉", "出发", "付钱"], 0,
    "录音是 Wir müssen essen.（我们必须吃饭）。müssen 表必须，essen 是吃。");
  L("1906966", "A2", "audio/1906966.mp3", "Miguel Burghardt", "听录音，这个问题在问什么？",
    ["Tom 来自哪里", "Tom 要去哪里", "Tom 是谁", "Tom 什么时候来"], 0,
    "录音问的是 Woher kommt Tom?（Tom 来自哪里）。woher 问来源，wohin 才问去向。");
  L("3769865", "A2", "audio/3769865.mp3", "Miguel Burghardt", "听录音，Tom 当时怎么了？",
    ["想家", "感冒了", "迟到了", "生气了"], 0,
    "录音是 Tom hatte Heimweh.（Tom 当时很想家）。Heimweh = 乡愁、想家；hatte 是 haben 的过去时。");
  L("7277211", "A2", "audio/7277211.mp3", "MisterTrouser", "听录音，说话人将要做什么？",
    ["大叫", "大笑", "逃跑", "睡觉"], 0,
    "录音是 Ich werde schreien.（我要大叫）。werden + 不定式表将来；schreien = 尖叫。");
  /* 规则标签（2026-12-08）：结果页按规则聚合错题、生成「今日 3 件事」；每题的规则见 RULES。 */
  const RULES = {
    "v-a1-1": "报名与登记词汇",
    "v-a1-2": "预约与时间词汇",
    "v-a1-3": "住房词汇",
    "v-a2-1": "学期注册费词汇",
    "v-a2-2": "医疗保险词汇",
    "v-a2-3": "兼职与打工词汇",
    "v-b1-1": "录取与通知词汇",
    "v-b1-2": "签证与保证金词汇",
    "v-b1-3": "申请与截止日期词汇",
    "k-a1-1": "第四格冠词",
    "k-a1-2": "否定冠词 keine",
    "k-a1-3": "第一格冠词",
    "k-a2-1": "第三格冠词",
    "k-a2-2": "第二格介词（während）",
    "k-a2-3": "外来名词词性（-tion）",
    "k-b1-1": "第二格介词（wegen）",
    "k-b1-2": "第三格动词（helfen）",
    "k-b1-3": "关系代词格",
    "vb-a1-1": "完成时助动词 sein / haben",
    "vb-a1-2": "动词现在时变位",
    "vb-a1-3": "动词现在时变位",
    "vb-a2-1": "完成时助动词 sein / haben",
    "vb-a2-2": "完成时助动词 sein / haben",
    "vb-a2-3": "情态动词过去时",
    "vb-t1": "完成时助动词 sein / haben",
    "vb-t2": "完成时助动词 sein / haben",
    "vb-t3": "完成时助动词 sein / haben",
    "vb-t4": "完成时助动词 sein / haben",
    "vb-t5": "完成时助动词 sein / haben",
    "vb-b1-1": "被动语态（werden + 分词）",
    "vb-b1-2": "第二虚拟式",
    "vb-b1-3": "形容词变格",
    "o-a2-1": "从句动词句末",
    "o-a2-2": "陈述句动词第二位",
    "o-a2-3": "可分动词",
    "o-a2-4": "情态动词 + 不定式句末",
    "o-b1-1": "让步从句语序",
    "o-b1-2": "间接疑问（ob）",
    "o-b1-3": "连词与副词的位置",
    "o-b1-4": "条件从句语序",
    "r-a2-1": "细节定位（时间）",
    "r-a2-2": "细节定位（列举）",
    "r-a2-3": "词义推断（Pflicht）",
    "r-a2-4": "细节定位（时间）",
    "r-b1-1": "词义推断（ausfallen）",
    "r-b1-2": "代词指代与让步",
    "r-b1-3": "长句理解（条件 + 后果）",
    "r-b1-4": "词义推断（ausgebucht）",
    "1446818": "疑问词听辨（Wo / Wer / Wie）",
    "800186": "日常动作听辨",
    "343522": "食物词听辨",
    "3019951": "方位词听辨",
    "2999534": "情态动词听辨",
    "1906966": "疑问词听辨（Woher / Wohin）",
    "3769865": "状态词听辨",
    "7277211": "将来时听辨"
  };
  P.forEach(q => { q.rule = RULES[q.id] || ""; });

})();
