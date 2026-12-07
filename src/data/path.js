/* Lingguang · 学习路径（9 单元）
   每个单元 = 任务清单 + 检查点 + 语法讲解 + 本单元词表 + 学完验收。
   内容全部映射到现有词库 / 语法 / 阅读 / 听力 / 口语 / 面试 / 模考；不新写课程。
   CEFR 仅作内容分级参考，不是官方认证。 */
window.LD_PATH = [
  {
    id: "a1-1", level: "A1", nm: "A1 · 发音与问候", theme: "发音 / 问候 / 自我介绍",
    desc: "先把德语发音、问候和 10 个高频词打牢，能开口做最简单的自我介绍。",
    canDo: "能用 3 句话完成姓名、来自哪里、住在哪里的自我介绍。",
    grammar: [
      "德语名词首字母大写；der / die / das 是名词的语法性别，不等于自然性别。",
      "ch 有两种读音：i / e 后读 [ç]（ich），a / o / u 后读 [x]（Buch）。",
      "自我介绍常用：Ich heiße … / Ich komme aus … / Ich wohne in …"
    ],
    keywords: ["heißen", "kommen", "wohnen", "Name", "Land", "Sprache", "Tag", "Hallo", "ich", "gut"],
    tasks: [
      { type: "speaking", label: "完成 1 次口语测评", route: "speech", target: 1 },
      { type: "vocab", level: "A1", label: "练 10 个 A1 词", route: "vocab", target: 10 },
      { type: "grammar", label: "完成 3 句句法纠错", route: "grammar", target: 3 }
    ],
    checkpoint: { level: "A1", count: 10, pass: 70 }
  },
  {
    id: "a1-2", level: "A1", nm: "A1 · 日常生活", theme: "时间 / 家庭 / 饮食",
    desc: "围绕一天的生活安排，练习时间表达、家庭与饮食类高频词。",
    canDo: "能描述一天的作息，说清时间、家庭与饮食安排。",
    grammar: [
      "时间表达：um 8 Uhr / am Montag / im Januar。",
      "可分离动词：aufstehen → Ich stehe um 7 Uhr auf，前缀跑到句末。",
      "否定：nicht 否定动词或形容词；kein 否定带不定冠词的名词。"
    ],
    keywords: ["Zeit", "Tag", "Morgen", "Abend", "Nacht", "Woche", "Monat", "Jahr", "Familie", "Essen"],
    tasks: [
      { type: "vocab", level: "A1", label: "再练 10 个 A1 词", route: "vocab", target: 10 },
      { type: "listening", label: "完成 3 次听力训练", route: "listening", target: 3 },
      { type: "reading", label: "完成 1 篇 A1/A2 阅读", route: "reading", target: 1 }
    ],
    checkpoint: { level: "A1", count: 10, pass: 70 }
  },
  {
    id: "a1-3", level: "A1", nm: "A1 · 校园与时间", theme: "课程 / 注册 / 预约",
    desc: "把校园场景的高频词与基本句型串起来，能处理注册和预约类对话。",
    canDo: "能预约时间、询问课程与注册信息。",
    grammar: [
      "情态动词 können / müssen / wollen 放第二位，实义动词放句末。",
      "预约句型：Ich möchte einen Termin machen. / Wann haben Sie Zeit?",
      "校园高频：die Vorlesung / die Prüfung / die Anmeldung / der Hörsaal。"
    ],
    keywords: ["Vorlesung", "Prüfung", "Anmeldung", "Universität", "Student", "Kurs", "Termin", "Studium", "Bibliothek", "Hörsaal"],
    tasks: [
      { type: "vocab", level: "A1", label: "再练 10 个 A1 词", route: "vocab", target: 10 },
      { type: "special.grammar", label: "完成 5 题专项训练", route: "special", target: 5 },
      { type: "chat", label: "完成 1 轮校园场景对话", route: "chat", target: 1 }
    ],
    checkpoint: { level: "A1", count: 10, pass: 70 }
  },
  {
    id: "a2-1", level: "A2", nm: "A2 · 完成时与情态", theme: "过去时 / 情态动词 / 从句入门",
    desc: "从 A1 的现在时过渡到完成时与情态动词，开始说清楚“发生了什么”。",
    canDo: "能讲述过去发生的事，并用情态动词表达意愿与必要。",
    grammar: [
      "完成时：haben / sein + 过去分词；位移动词和状态变化多用 sein。",
      "情态动词过去时：konnte / musste / wollte，动词原形仍放句末。",
      "从句入门：weil / dass 引导从句，变位动词放句末。"
    ],
    keywords: ["gestern", "erzählen", "wollen", "müssen", "können", "weil", "dass", "haben", "sein", "werden"],
    tasks: [
      { type: "grammar", label: "完成 3 句句法纠错", route: "grammar", target: 3 },
      { type: "vocab", level: "A2", label: "练 10 个 A2 词", route: "vocab", target: 10 },
      { type: "special.grammar", label: "完成 5 题专项训练", route: "special", target: 5 }
    ],
    checkpoint: { level: "A2", count: 10, pass: 70 }
  },
  {
    id: "a2-2", level: "A2", nm: "A2 · 租房与注册", theme: "租房 / 保险 / 大学事务",
    desc: "用德语处理留德最常见的两类事务：找房与大学注册。",
    canDo: "能看懂租房广告，完成看房与注册的基本对话。",
    grammar: [
      "租房词：die Miete / die Kaution / die Nebenkosten / der Vertrag。",
      "介词：in + 第三格表静态位置，in + 第四格表移动方向。",
      "礼貌请求：Könnten Sie …? / Ich hätte gern …"
    ],
    keywords: ["Wohnung", "Miete", "Kaution", "Vertrag", "Anmeldung", "Versicherung", "Zimmer", "Küche", "Bad", "Haus"],
    tasks: [
      { type: "reading", label: "完成 1 篇租房/注册类阅读", route: "reading", target: 1 },
      { type: "listening", label: "完成 3 次听力训练", route: "listening", target: 3 },
      { type: "chat", label: "完成 1 轮租房/注册对话", route: "chat", target: 1 }
    ],
    checkpoint: { level: "A2", count: 10, pass: 70 }
  },
  {
    id: "a2-3", level: "A2", nm: "A2 · 写作短消息", theme: "邮件 / 请假 / 预约",
    desc: "能写简短邮件与消息，把任务要点写全、语气写对。",
    canDo: "能写 80–120 词的请假、预约或询问邮件。",
    grammar: [
      "邮件结构：称呼 → 事由 → 请求 → 结尾，四段就够。",
      "正式称呼：Sehr geehrte Damen und Herren；熟人可用 Hallo …",
      "请求句型：Ich möchte Sie bitten, … / Könnten Sie bitte …?"
    ],
    keywords: ["Brief", "Nachricht", "Termin", "Anfrage", "Antwort", "bitte", "danke", "Grund", "Absage", "Einladung"],
    tasks: [
      { type: "writing", label: "完成 1 次写作批改", route: "writing", target: 1 },
      { type: "vocab", level: "A2", label: "再练 10 个 A2 词", route: "vocab", target: 10 },
      { type: "grammar", label: "完成 3 句句法纠错", route: "grammar", target: 3 }
    ],
    checkpoint: { level: "A2", count: 10, pass: 70 }
  },
  {
    id: "b1-1", level: "B1", nm: "B1 · 从句与语序", theme: "weil / dass / obwohl / 语序",
    desc: "攻克德语从句语序与连接词，让表达从“能说”变成“说得有逻辑”。",
    canDo: "能用从句与连接词表达原因、让步与结果。",
    grammar: [
      "weil / dass / obwohl 从句：变位动词放在从句末尾。",
      "从句在前时，主句动词提前：Weil es regnet, bleibe ich zu Hause.",
      "连接副词 deshalb / trotzdem / dann 引起主句倒装。"
    ],
    keywords: ["weil", "dass", "obwohl", "deshalb", "trotzdem", "denn", "aber", "wenn", "als", "damit"],
    tasks: [
      { type: "grammar", label: "完成 3 句句法纠错", route: "grammar", target: 3 },
      { type: "special.grammar", label: "完成 5 题专项训练", route: "special", target: 5 },
      { type: "vocab", level: "B1", label: "练 10 个 B1 词", route: "vocab", target: 10 }
    ],
    checkpoint: { level: "B1", count: 10, pass: 70 }
  },
  {
    id: "b1-2", level: "B1", nm: "B1 · 学术阅读", theme: "长句 / 学术词汇 / 阅读策略",
    desc: "用长句拆解与学术高频词，把阅读从“逐词翻译”练到“抓结构”。",
    canDo: "能读懂 300–500 词的学术短文并抓住论点与论据。",
    grammar: [
      "长句先找变位动词，再找主语与宾语，最后看从句修饰谁。",
      "学术高频：die Studie / der Zusammenhang / die Entwicklung / die Forschung。",
      "阅读策略：先读标题与小标题，再定位关键词和转折词。"
    ],
    keywords: ["Studie", "Forschung", "Entwicklung", "Zusammenhang", "Ergebnis", "Methode", "Quelle", "Bedeutung", "Bereich", "Grund"],
    tasks: [
      { type: "reading", label: "完成 1 篇 B1 阅读", route: "reading", target: 1 },
      { type: "vocab", level: "B1", label: "再练 10 个 B1 词", route: "vocab", target: 10 },
      { type: "special.grammar", label: "完成 5 题专项训练", route: "special", target: 5 }
    ],
    checkpoint: { level: "B1", count: 10, pass: 70 }
  },
  {
    id: "b1-3", level: "B1", nm: "B1 · APS 与模考", theme: "APS 面谈 / 全真模考 / 口语",
    desc: "把前面的词汇与语法收束到留德场景：APS 面谈、全真模考与口语测评。",
    canDo: "能完成一次 APS 面谈与一套 TestDaF 全真模考。",
    grammar: [
      "APS 面谈结构：自我介绍 → 专业课程 → 留学动机 → 未来规划。",
      "TestDaF 节奏：阅读 60 分钟 / 听力 40 分钟 / 写作 60 分钟 / 口语约 15 分钟。",
      "口语表达：Meiner Meinung nach … / Ein wichtiger Grund ist …"
    ],
    keywords: ["Bewerbung", "Studium", "Motivation", "Erfahrung", "Plan", "Ziel", "Prüfung", "Ergebnis", "Zukunft", "Beruf"],
    tasks: [
      { type: "interview", label: "完成 1 次 APS 模拟面谈", route: "interview", target: 1 },
      { type: "mockexam", label: "完成 1 次全真模考", route: "mockexam", target: 1 },
      { type: "speaking", label: "完成 1 次口语测评", route: "speech", target: 1 }
    ],
    checkpoint: { level: "B1", count: 10, pass: 70 }
  }
];
