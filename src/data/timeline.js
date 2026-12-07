/* Lingguang · 留德时间轴（一般规划参考，不是官方日程）
   月份以目标入学学期为锚点的相对区间；具体以 APS / 大学 / 使领馆要求为准。
   任务里的 auto 只读取本地已有学习痕迹，不做外部判定。 */
window.LD_TIMELINE = [
  {
    id: "aps", nm: "APS 审核", months: "提前 12–9 个月",
    desc: "核对学历材料，准备 APS 面谈；这是留德第一道硬关卡。",
    tasks: [
      { text: "准备成绩单、课程描述等审核材料", module: "reading" },
      { text: "完成 1 次 APS 模拟面谈", module: "interview", auto: "interview:aps" },
      { text: "把专业高频词加入生词本", module: "vocab" }
    ],
    modules: [["interview", "模拟面谈"], ["vocab", "专业词汇"], ["grammar", "语法纠错"]]
  },
  {
    id: "language", nm: "语言考试", months: "提前 9–6 个月",
    desc: "确定 TestDaF / DSH / 歌德目标分数，按考试日倒排复习。",
    tasks: [
      { text: "设置考试日期与目标", module: "plan", auto: "examDate:set" },
      { text: "完成 1 次全真模考", module: "mockexam", auto: "mockexam:any" },
      { text: "完成 1 次口语测评并看音素诊断", module: "speech" }
    ],
    modules: [["mockexam", "全真模考"], ["speech", "口语测评"], ["listening", "听力训练"]]
  },
  {
    id: "apply", nm: "院校申请", months: "提前 6–3 个月",
    desc: "选校、准备 Uni-assist 材料与动机信，注意各校截止日期。",
    tasks: [
      { text: "列出 3–5 所目标院校与截止日期", module: "plan" },
      { text: "完成 1 封动机信并批改", module: "writing", auto: "writing:any" },
      { text: "精读 2 篇留德事务类阅读", module: "reading" }
    ],
    modules: [["writing", "写作批改"], ["reading", "阅读理解"], ["syntax", "句法透视"]]
  },
  {
    id: "visa", nm: "签证与保险", months: "提前 3–1 个月",
    desc: "准备冻结账户、医疗保险、递签预约与租房材料。",
    tasks: [
      { text: "确认冻结账户与保证金金额", module: "reading" },
      { text: "办理医疗保险并核对生效日期", module: "reading" },
      { text: "练一轮租房 / 注册场景对话", module: "chat", auto: "chat:wohnung" }
    ],
    modules: [["chat", "场景对话"], ["listening", "听力训练"], ["notebook", "生词本"]]
  },
  {
    id: "arrive", nm: "行前与入学", months: "行前 1 个月–入学",
    desc: "注册入学、找房、选课与适应校园德语。",
    tasks: [
      { text: "完成 1 次大学注册场景对话", module: "chat", auto: "chat:uni" },
      { text: "读 2 篇校园 / 租房类短文", module: "reading" },
      { text: "把行前高频词练到到期复习清空", module: "vocab" }
    ],
    modules: [["chat", "场景对话"], ["reading", "阅读理解"], ["vocab", "单词练习"]]
  }
];
