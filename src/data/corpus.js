/* Lingguang 语料库 · 对话场景 / 语法纠错句库 / APS 与入学面试题库 */

/* ============ 1. 对话场景 ============ */
window.LD_SCENES = [
  {
    id: "aps",
    name: "APS 审核面谈",
    desc: "审核官就你的大学课程与专业基础提问",
    starter: "Guten Tag! Bitte stellen Sie sich kurz vor.",
    sys: "你是德国 APS 审核官，用德语向一名中国理工科学生提问。每次只问一个问题，句子简短，难度 B1。若学生的回答有语法错误，先用德语重复正确说法，再用中文解释错误。",
    replies: [
      { m: /(informatik|programmier|software)/i,
        r: "Welche Programmiersprachen beherrschen Sie besonders gut? Und warum gerade diese?",
        t: "围绕熟悉的方向追问，回答时给出具体项目经历。" },
      { m: /(maschinenbau|mechanik|konstruktion)/i,
        r: "Beschreiben Sie ein Projekt, in dem Sie Statik oder Konstruktion angewendet haben.",
        t: "用「项目背景—我的任务—方法—结果」四步回答。" },
      { m: /(ich studiere|mein studiengang|mein fach)/i,
        r: "Was gefällt Ihnen an Ihrem Studiengang am besten, und was würden Sie ändern?",
        t: "使用 Meinung + Begründung 的结构。" },
      { m: /(deutschland|warum deutschland)/i,
        r: "Warum möchten Sie ausgerechnet in Deutschland studieren und nicht in Ihrem Heimatland?",
        t: "避免空泛赞美，给出学术层面的具体理由。" },
      { m: /(uni|universität|hochschule)/i,
        r: "Welche Universität haben Sie sich ausgesucht und für welchen Studiengang?",
        t: "院校与专业名称要说准确。" },
      { m: /(finanz|geld|stipendium|kosten)/i,
        r: "Wie finanzieren Sie Ihr Studium in Deutschland?",
        t: "APS 高频问题，说明资金来源与年度金额。" }
    ],
    fallback: [
      "Können Sie das bitte an einem konkreten Beispiel erklären?",
      "Welche Note haben Sie in diesem Fach erreicht?",
      "Was war das wichtigste Ergebnis Ihrer Arbeit?",
      "Wie lange haben Sie für dieses Projekt gebraucht?"
    ]
  },
  {
    id: "zulassung",
    name: "入学语言班的面试",
    desc: "语言中心评估你的德语口语水平",
    starter: "Erzählen Sie doch etwas über sich und Ihre bisherigen Sprachkenntnisse.",
    sys: "你是德国大学语言中心的教师，用德语进行入学口试，难度 A2–B1，语速慢，句子简短，并温柔地纠正学生的语法错误。",
    replies: [
      { m: /(ich heiße|mein name|ich heiße)/i,
        r: "Freut mich, Sie kennenzulernen. Wo wohnen Sie zurzeit?",
        t: "个人信息类问题的标准回答。" },
      { m: /(wohne| wohnung|zimmer)/i,
        r: "Gefällt Ihnen Ihre Wohnung? Was ist besonders gut daran?",
        t: "描述住处时用 weil 从句说明理由。" },
      { m: /(hobby|freizeit|gern)/i,
        r: "Was machen Sie in Ihrer Freizeit am liebsten?",
        t: " hobbies + Frequenzangaben(oft/manchmal/jede Woche)。" },
      { m: /(arbeit|job|beruf)/i,
        r: "Haben Sie schon berufliche Erfahrungen gesammelt?",
        t: "职业经历用完成时表达。" },
      { m: /(lern|deutsch|studier)/i,
        r: "Wie lange lernen Sie schon Deutsch und wie üben Sie?",
        t: "seit + Dativ 表示持续。" }
    ],
    fallback: [
      "Können Sie das mit eigenen Worten noch einmal sagen?",
      "Wie war Ihr erster Eindruck von Deutschland?",
      "Was möchten Sie in den nächsten sechs Monaten erreichen?",
      "Haben Sie dazu eine Frage an mich?"
    ]
  },
  {
    id: "uni",
    name: "大学注册与秘书处",
    desc: "办理注册、咨询课程与考试安排",
    starter: "Guten Tag, was kann ich für Sie tun?",
    sys: "你是大学秘书处的工作人员，用语正式（Sie），帮助学生办理注册、咨询选课与考试事宜。",
    replies: [
      { m: /(immatrikul|einschreib|anmeld)/i,
        r: "Haben Sie alle Unterlagen dabei: Zulassungsbescheid, Pass und Versicherungsnachweis?",
        t: "行政场景常用名词要记牢。" },
      { m: /(kurs|seminar|vorlesung|modul)/i,
        r: "Welches Modul möchten Sie belegen? Ich schaue kurz in das System.",
        t: "belegen = 选课。" },
      { m: /(prüfung|klausur|termin)/i,
        r: "Die Prüfung findet am 14. Februar statt. Haben Sie sich schon angemeldet?",
        t: "stattfinden 与 sich anmelden 是高频搭配。" },
      { m: /(bescheinigung|dokument|nachweis)/i,
        r: "Die Bescheinigung können Sie online herunterladen oder hier abholen.",
        t: "" }
    ],
    fallback: [
      "Haben Sie dazu eine E-Mail bekommen?",
      "Möchten Sie einen Termin vereinbaren?",
      "Kann ich Ihnen sonst noch weiterhelfen?",
      "Bitte füllen Sie dieses Formular aus."
    ]
  },
  {
    id: "wohnung",
    name: "租房与房东面谈",
    desc: "看房、谈租金、签合同",
    starter: "Guten Tag! Schön, dass Sie kommen. Die Wohnung liegt im dritten Stock.",
    sys: "你是德国房东，用日常德语向留学生介绍房源，语速适中，偶尔使用口语表达。",
    replies: [
      { m: /(miete|warm|kalt| teuer)/i,
        r: "Die Kaltmiete beträgt 620 Euro, die Nebenkosten etwa 180 Euro.",
        t: "Kaltmiete 冷租 / Warmmiete 暖租。" },
      { m: /(wohnheim|studentenwohnheim)/i,
        r: "Ein Platz im Wohnheim kostet meist zwischen 250 und 400 Euro.",
        t: "" },
      { m: /(vertrag|kaution|unterschreib)/i,
        r: "Der Mietvertrag beginnt am ersten des Monats. Die Kaution beträgt drei Monatsmieten.",
        t: "" },
      { m: /(internet|heizung|möbel)/i,
        r: "Das WLAN ist bereits installiert, die Möbel können Sie übernehmen.",
        t: "" }
    ],
    fallback: [
      "Haben Sie Fragen zur Wohnung?",
      "Ab wann möchten Sie einziehen?",
      "Wie lange möchten Sie hier wohnen bleiben?",
      "Kommen Sie, ich zeige Ihnen die Küche."
    ]
  },
  {
    id: "campus",
    name: "校园与同学闲聊",
    desc: "课后交流、结伴学习、社团活动",
    starter: "Hi! Kommst du mit zur Mensa?",
    sys: "你是德国大学生，用非正式德语（du）和新同学聊天，句子短、口语化，出现错误时顺手纠正。",
    replies: [
      { m: /(ja|klar|okay| gerne)/i,
        r: "Super! Was isst du heute? Ich nehme meistens die Nudeln.",
        t: "" },
      { m: /(lerne|bibliothek|prüfung|stress)/i,
        r: "Wir können nach dem Essen zusammen in die Bibliothek gehen.",
        t: "" },
      { m: /(wo kommst|china|heimat)/i,
        r: "Cool! Wie lange bist du schon hier?",
        t: "seit / schon / noch 是闲聊高频词。" },
      { m: /(kaffee|pause|müde)/i,
        r: "Lass uns einen Kaffee trinken, ich bin auch total müde.",
        t: "" }
    ],
    fallback: [
      "Und, was machst du am Wochenende?",
      "Hast du Lust auf eine Lerngruppe?",
      " Wie findest du die Vorlesung eigentlich?",
      "Wir treffen uns oft donnerstags, komm doch mit!"
    ]
  }
];

/* ============ 2. 语法纠错 · 内置练习句库 ============ */
window.LD_GRAMMAR_LIBRARY = [
  {
    wrong: "Ich habe gestern ins Kino gegangen.",
    right: "Ich bin gestern ins Kino gegangen.",
    issues: [{ type: "助动词", why: "gehen 表示位置移动，完成时用 sein 作助动词，不用 haben。" }]
  },
  {
    wrong: "Weil ich habe keine Zeit, kann ich nicht kommen.",
    right: "Weil ich keine Zeit habe, kann ich nicht kommen.",
    issues: [{ type: "语序", why: "weil 引导从句，变位动词必须放在从句末尾（动词尾语序）。" }]
  },
  {
    wrong: "Ich muss jeden tag Deutsch lernen.",
    right: "Ich muss jeden Tag Deutsch lernen.",
    issues: [{ type: "大小写", why: "德语中所有名词首字母必须大写，Tag 是名词。" }]
  },
  {
    wrong: "Ich bin gekommen gestern.",
    right: "Ich bin gestern gekommen.",
    issues: [{ type: "语序", why: "时间状语 gestern 放在句中，第二分词固定置于句末构成动词框架。" }]
  },
  {
    wrong: "Er spielt sehr gut Klavier, aber er singt nicht gut.",
    right: "Er spielt sehr gut Klavier, aber er singt nicht gut.",
    issues: []
  },
  {
    wrong: "Ich wohne in ein kleines Zimmer.",
    right: "Ich wohne in einem kleinen Zimmer.",
    issues: [{ type: "格", why: "in 表示静态位置时支配第三格：in einem kleinen Zimmer（中性名词第三格 + 形容词弱变化词尾 -en）。" }]
  },
  {
    wrong: "Das Buch von mein Freund ist neu.",
    right: "Das Buch meines Freundes ist neu.",
    issues: [{ type: "格", why: "von + 第三格应避免用于所属关系，正式德语用第二格 meines Freundes。" }]
  },
  {
    wrong: "Ich interessiere für Musik.",
    right: "Ich interessiere mich für Musik.",
    issues: [{ type: "反身", why: "sich interessieren für 是真反身动词，反身代词 mich 不可省略。" }]
  },
  {
    wrong: "Ich fahre mit dem Bus zur Universität jeden Tag.",
    right: "Ich fahre jeden Tag mit dem Bus zur Universität.",
    issues: [{ type: "语序", why: "多个状语同时出现遵循 TMP 原则：时间(Time) → 方式(Manner) → 地点(Place)。" }]
  },
  {
    wrong: "Sie hat ein Brief geschrieben.",
    right: "Sie hat einen Brief geschrieben.",
    issues: [{ type: "格", why: "Brief 是阳性名词，第四格 einen Brief。" }]
  },
  {
    wrong: "Ich kann nicht kommen, weil ich bin krank.",
    right: "Ich kann nicht kommen, weil ich krank bin.",
    issues: [{ type: "语序", why: "weil 从句中变位动词 bin 置于句末。" }]
  },
  {
    wrong: "Wie viel kostet das Buch? - Es kostet fünfzig Euro.",
    right: "Wie viel kostet das Buch? – Es kostet fünfzig Euro.",
    issues: []
  },
  {
    wrong: "Ich studiere an der Universität München seit zwei Jahren.",
    right: "Ich studiere seit zwei Jahren an der Universität München.",
    issues: [{ type: "语序", why: "seit 引导的时间状语通常前置靠近动词，地点状语后置。" }]
  },
  {
    wrong: "Mein Traum ist, in Deutschland zu studieren.",
    right: "Mein Traum ist es, in Deutschland zu studieren.",
    issues: [{ type: "占位", why: "主语从句提前时，主句需用占位词 es 补位。" }]
  },
  {
    wrong: "Ich habe meine Hausaufgabe vergessen zu machen.",
    right: "Ich habe vergessen, meine Hausaufgabe zu machen.",
    issues: [{ type: "句式", why: "vergessen 后接带 zu 不定式结构时，宾语通常移入不定式短语。" }]
  },
  {
    wrong: "Das ist die Frau, die ich gestern habe getroffen.",
    right: "Das ist die Frau, die ich gestern getroffen habe.",
    issues: [{ type: "语序", why: "关系从句中haben 置于分词之后，句末。" }]
  },
  {
    wrong: "Ich bin mehr interessiert an Geschichte als Physik.",
    right: "Ich bin mehr an Geschichte interessiert als an Physik.",
    issues: [{ type: "搭配", why: "interessiert an + D 固定搭配，an 不可省略。" }]
  },
  {
    wrong: "Wenn ich werde Zeit haben, besuche ich dich.",
    right: "Wenn ich Zeit habe, besuche ich dich.",
    issues: [{ type: "时态", why: "德语将来情况常用现在时表达，不必使用 werden。" }]
  },
  {
    wrong: "Der Studentin hat eine Frage.",
    right: "Die Studentin hat eine Frage.",
    issues: [{ type: "冠词", why: "Studentin 为阴性名词，主语用定冠词 die。" }]
  },
  {
    wrong: "Ich danke dir für deine Hilfe sehr.",
    right: "Ich danke dir sehr für deine Hilfe.",
    issues: [{ type: "语序", why: "程度副词 sehr 应紧邻动词区块，位于介词短语之前。" }]
  }
];

/* ============ 3. APS / 入学面试题库 ============ */
window.LD_INTERVIEW_BANK = [
  {
    id: "i01", cat: "自我介绍", role: "aps",
    q: "Bitte stellen Sie sich kurz vor.",
    zh: "请简短地介绍一下你自己。",
    hint: "控制在 60 秒内：姓名、学校、专业、年级、德语水平、来德目的。",
    sample: "Guten Tag. Mein Name ist Li Ming. Ich studiere Maschinenbau an der Universität Shanghai und bin im achten Semester. Ich habe zwei Jahre Deutsch gelernt und möchte in Deutschland meinen Master machen.",
    points: ["姓名与身份清晰", "专业名称准确", "学习阶段明确", "目的陈述简洁"]
  },
  {
    id: "i02", cat: "动机", role: "aps",
    q: "Warum möchten Sie in Deutschland studieren?",
    zh: "为什么想去德国读书？",
    hint: "避免空泛赞美，给出学术层面的具体理由：某位教授、某个实验室、某种培养模式。",
    sample: "Ich habe mich für Deutschland entschieden, weil die dortige Ausbildung sehr praxisnah ist. Besonders interessiert mich die Forschungsgruppe für Leichtbau an Ihrer Hochschule.",
    points: ["具体而非空泛", "使用了 weil 从句", "与自身方向关联", "提到了学校资源"]
  },
  {
    id: "i03", cat: "专业基础", role: "aps",
    q: "Erklären Sie bitte ein Fach aus Ihrem Studium genauer.",
    zh: "请详细解释你学过的一门课程。",
    hint: "选一门你确实学得扎实的课，讲清内容、方法、你的作业或实验。",
    sample: "Ich wähle das Fach Technische Mechanik. Es geht um Kräfte und Momente an Bauteilen. In der Übung haben wir einen Balken statisch berechnet.",
    points: ["课程名称准确", "内容描述完整", "举例具体", "术语使用正确"]
  },
  {
    id: "i04", cat: "专业基础", role: "aps",
    q: "Was war das Thema Ihrer Abschlussarbeit?",
    zh: "你的毕业论文题目是什么？",
    hint: "讲清问题、方法、结论三步，准备一个技术细节被追问。",
    sample: "Meine Arbeit beschäftigt sich mit der Optimierung eines Getriebes. Ich habe eine Methode zur Reduzierung der Vibration entwickelt und simuliert.",
    points: ["研究问题明确", "方法表述清楚", "结果可量化", "能应对追问"]
  },
  {
    id: "i05", cat: "资金", role: "aps",
    q: "Wie finanzieren Sie Ihr Studium?",
    zh: "你如何负担学习期间的开支？",
    hint: "给出明确金额与来源，通常需证明每年约 11,000 欧元以上的资金。",
    sample: "Meine Eltern unterstützen mich. Außerdem habe ich ein Sperrkonto mit etwa 12.000 Euro für das erste Jahr eingerichtet.",
    points: ["来源明确", "有具体数额", "覆盖第一年", "表述自信平稳"]
  },
  {
    id: "i06", cat: "规划", role: "aps",
    q: "Was möchten Sie nach dem Abschluss machen?",
    zh: "毕业后打算做什么？",
    hint: "APS 关注回国倾向，回答可强调在中国的相关行业计划。",
    sample: "Ich möchte nach dem Master nach China zurückkehren und in der Automobilindustrie arbeiten, am besten im Bereich Elektroantrieb.",
    points: ["方向具体", "与所学匹配", "不回避回国", "有时间线"]
  },
  {
    id: "i07", cat: "自我介绍", role: "zulassung",
    q: "Erzählen Sie etwas über sich und Ihre Sprachkenntnisse.",
    zh: "讲讲你自己和你的语言能力。",
    hint: "用 seit 表达学习时长，用 Frequenzangaben 说明练习频率。",
    sample: "Ich lerne seit zwei Jahren Deutsch. Ich übe jeden Tag eine halbe Stunde mit einer App und schaue deutsche Serien.",
    points: ["seit + Dativ", "有频率表达", "有练习方式", "发音清晰"]
  },
  {
    id: "i08", cat: "日常生活", role: "zulassung",
    q: "Wie stellen Sie sich den Alltag an einer deutschen Universität vor?",
    zh: "你想象中的德国大学生活是什么样的？",
    hint: "提到 Semesterbeitrag、Seminar 形式、小组合作与自主安排。",
    sample: "Ich glaube, man muss selbstständig planen. Die Seminare verlangen viel Vorbereitung, deshalb möchte ich mir einen festen Wochenplan aufbauen.",
    points: ["自主性认知", "提到研讨课", "有应对方案", "使用了 deshalb"]
  },
  {
    id: "i09", cat: "大学注册", role: "uni",
    q: "Welche Unterlagen brauchen Sie für die Immatrikulation?",
    zh: "注册入学需要哪些材料？",
    hint: "列举材料时注意第二格与复数形式。",
    sample: "Ich brauche den Zulassungsbescheid, meinen Pass, den Nachweis der Krankenversicherung und die beglaubigten Kopien meines Zeugnisses.",
    points: ["材料齐全", "名词性别正确", "第二格表达", "语域正式（Sie）"]
  },
  {
    id: "i10", cat: "住房", role: "wohnung",
    q: "Welche Fragen haben Sie noch zur Wohnung?",
    zh: "关于这套房你还有什么问题？",
    hint: "围绕 Nebenkosten、Kaution、Kündigungsfrist 提问。",
    sample: "Ist die Warmmiete inklusive Heizung? Und wie lange beträgt die Kündigungsfrist?",
    points: ["问到附加费用", "问到解约期限", "用语礼貌", "听懂回答"]
  },
  {
    id: "i11", cat: "压力管理", role: "zulassung",
    q: "Wie gehen Sie mit Stress während der Prüfungszeit um?",
    zh: "考试期间如何应对压力？",
    hint: "可用 Einerseits … andererseits 结构组织对比观点。",
    sample: "Einerseits plane ich frühzeitig, andererseits mache ich regelmäßig Sport, um einen Ausgleich zu schaffen.",
    points: ["使用对比连词", "有具体策略", "有 um … zu 结构", "表述连贯"]
  },
  {
    id: "i12", cat: "专业基础", role: "aps",
    q: "Nennen Sie eine aktuelle Entwicklung in Ihrem Fachgebiet.",
    zh: "说说你所在领域的一项最新发展。",
    hint: "选一件真正了解的事，说明原因与影响，避免背书式回答。",
    sample: "Ein wichtiges Thema ist die Wasserstofftechnologie. Sie gewinnt an Bedeutung, weil man CO₂-Emissionen senken möchte.",
    points: ["话题具体", "说明原因", "使用被动或 werden", "体现个人判断"]
  }
];
