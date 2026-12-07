/* Lingguang 扩展语料 · 行业德语场景 + 方言口音知识卡
   在 corpus.js 之后加载：向 LD_SCENES 追加行业场景，并提供 LD_DIALECTS 知识卡。 */

/* ============ 1. 行业德语场景（追加到「德语对话室」） ============ */
(function () {
  const EXT = [
    {
      id: "it",
      name: "IT / 软件行业",
      desc: "技术岗面试：项目经历、技术栈与协作流程",
      starter: "Willkommen! Erzählen Sie mir kurz von Ihrem letzten Projekt.",
      sys: "你是德国 IT 公司的技术面试官，用德语提问项目经验、技术栈与团队协作，难度 B1–B2，必要时用中文补充说明。",
      replies: [
        { m: /(projekt|entwickelt|gebaut|software)/i, r: "Welche Technologien haben Sie in diesem Projekt eingesetzt und warum?", t: "技术栈名称用德语或通用英文术语，注意复数。" },
        { m: /(agil|scrum|team|zusammen)/i, r: "Wie war die Zusammenarbeit im Team organisiert?", t: "用「zuerst … danach …」描述流程与分工。" },
        { m: /(fehler|problem|bug|störung)/i, r: "Wie sind Sie mit einem kritischen Fehler im Produktivsystem umgegangen?", t: "强调定位过程与复盘（Post-Mortem），而非单纯追责。" }
      ],
      fallback: [
        "Können Sie das technisch genauer erklären?",
        "Wie würden Sie diese Aufgabe heute anders lösen?",
        "Welche Rolle haben Sie im Team übernommen?"
      ]
    },
    {
      id: "maschinenbau",
      name: "机械 / 车辆工程",
      desc: "专业方向面试：课程、实践与德国工业",
      starter: "Guten Tag. Welche Bereiche des Maschinenbaus interessieren Sie am meisten?",
      sys: "你是德国机械工程系教师或企业工程师，用德语就专业课程、实践经历与行业理解提问，难度 B1–B2。",
      replies: [
        { m: /(konstruktion|statik|werkstoff|mechanik)/i, r: "Beschreiben Sie eine Konstruktionsaufgabe, die Sie gelöst haben.", t: "按「目标—约束—方案—验证」四步组织回答。" },
        { m: /(praktikum|praxis|werkstatt|fertigung)/i, r: "Was haben Sie während Ihres Praktikums konkret gemacht?", t: "动词用过去时或完成时，注意从句语序。" },
        { m: /(auto|fahrzeug|mobilität|industrie)/i, r: "Wie schätzen Sie die Zukunft der deutschen Automobilindustrie ein?", t: "观点题：先给立场，再用两条理由支撑。" }
      ],
      fallback: [
        "Welche Vorlesung war für Sie am wichtigsten?",
        "Wie würden Sie ein Bauteil dimensionieren?",
        "Was erwarten Sie von einem deutschen Ingenieurstudium?"
      ]
    }
  ];
  window.LD_SCENES = (window.LD_SCENES || []).concat(EXT);
})();

/* ============ 2. 方言与口音适应知识卡（发音专项使用） ============ */
window.LD_DIALECTS = [
  { k: "bayern", nm: "巴伐利亚口音", ex: "Ich sage dir das gleich.", feat: "词尾 -en 弱化为 -a（sagen → saga）；ch 更靠后；元音更圆更长。" },
  { k: "schwaben", nm: "施瓦本口音", ex: "Wir haben das schon gemacht.", feat: "st / sp 读作 scht / schp（ist → ischt）；-en 也常弱化。" },
  { k: "sachsen", nm: "萨克森口音", ex: "Können wir kurz Kaffee trinken?", feat: "k / t 变软（Kaffee → Gaffee）；元音央化，语调起伏大。" },
  { k: "oesterreich", nm: "奥地利德语", ex: "Ich melde mich dann bei Ihnen.", feat: "词尾 -ig 读作 -ik；部分词汇与德国不同（如 Jause、Sackerl）。" },
  { k: "schweiz", nm: "瑞士德语", ex: "Ich komme aus der Schweiz.", feat: "书面语仍是标准德语，口语差异极大（Schwyzerdütsch）；-ch 在词尾读擦音。" },
  { k: "hochdeutsch", nm: "标准德语（考试基准）", ex: "Guten Tag, wie geht es Ihnen?", feat: "以《杜登》发音词典为准。TestDaF / DSH / Telc 均以标准德语为评分基准。" }
];