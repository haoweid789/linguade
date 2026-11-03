# -*- coding: utf-8 -*-
import re
from pathlib import Path
import docx
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

SRC = Path(r"C:\Users\qw123\Desktop\【赛题1-模板1】创新赛-作品信息收集表-学校-队名-队长姓名-手机号 （初赛阶段）(3).docx")
OUT = Path(r"C:\Users\qw123\Desktop\【赛题1-模板1】创新赛-作品信息收集表-学校-队名-队长姓名-手机号 （初赛阶段）-已填写.docx")
BASE = Path(__file__).resolve().parent

FONT = "微软雅黑"
BODY = 10.5
HEAD = 11
DARK = RGBColor(0x1F, 0x29, 0x37)
GRAY = RGBColor(0x6B, 0x72, 0x80)
BLUE = RGBColor(0x1D, 0x4E, 0xD8)

def set_font(run, size=BODY, bold=False, color=DARK):
    run.font.name = FONT
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), FONT)
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = color

def reset_cell(cell):
    tc = cell._tc
    for child in list(tc):
        if child.tag == qn("w:p"):
            tc.remove(child)
    return cell.add_paragraph()

def para(cell, text="", size=BODY, bold=False, color=DARK, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
         indent=True, before=0, after=2, line=1.3):
    p = cell.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = align
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    pf.first_line_indent = Pt(size * 2) if indent else Pt(0)
    if text:
        set_font(p.add_run(text), size, bold, color)
    return p

def heading(cell, text, size=HEAD, before=6, after=3):
    return para(cell, text, size=size, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT,
                indent=False, before=before, after=after, line=1.2)

def bullet(cell, text, size=BODY):
    p = cell.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.space_before = Pt(0); pf.space_after = Pt(2); pf.line_spacing = 1.3
    pf.left_indent = Pt(0); pf.first_line_indent = Pt(0)
    set_font(p.add_run(text), size, False, DARK)
    return p

def picture(cell, path, width_in, caption=None):
    p = cell.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(path), width=Inches(width_in))
    if caption:
        c = cell.add_paragraph()
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.paragraph_format.space_before = Pt(0)
        c.paragraph_format.space_after = Pt(6)
        set_font(c.add_run(caption), 9, False, GRAY)

d = docx.Document(str(SRC))
t = d.tables[0]

# 作品名称
cell = t.rows[10].cells[1]
reset_cell(cell)
para(cell, "LinguaDE · AI 多模态双语留学自适应学习陪伴系统", size=12, bold=True,
     align=WD_ALIGN_PARAGRAPH.LEFT, indent=False, after=2)

# 应用领域
cell = t.rows[11].cells[1]
reset_cell(cell)
para(cell, "教育行业（语言学习与留学备考）：面向 TestDaF / DSH / Telc / 歌德考试的留德学生，覆盖听说读写、语法、口语发音与考试模考；亦可用于日常德语与职场德语场景。",
     size=10.5, align=WD_ALIGN_PARAGRAPH.LEFT, indent=False, after=2)

# 作品介绍
cell = t.rows[13].cells[1]
reset_cell(cell)
heading(cell, "1、方案的背景和价值", before=0)
s1 = (BASE / "s1.txt").read_text(encoding="utf-8").strip().split("\n")
for part in s1:
    para(cell, part.strip())
heading(cell, "2、华为云产品在开发全链路中的使用价值", before=8)
s2 = (BASE / "s2.txt").read_text(encoding="utf-8").strip().split("\n")
for part in s2:
    part = part.strip()
    m = re.match(r"^(（\d+）[^：]+：)(.*)$", part)
    p = cell.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.space_before = Pt(0); pf.space_after = Pt(2); pf.line_spacing = 1.3
    pf.first_line_indent = Pt(BODY * 2)
    if m:
        set_font(p.add_run(m.group(1)), BODY, True, DARK)
        set_font(p.add_run(m.group(2)), BODY, False, DARK)
    else:
        set_font(p.add_run(part), BODY, False, DARK)

# 技术方案介绍
cell = t.rows[14].cells[1]
reset_cell(cell)
heading(cell, "一、整体技术方案", before=0)
para(cell, "系统采用“离线优先、云端可选”的分层架构，前端、后端与云 AI 解耦，任一云服务不可用都不影响核心学习流程。")
para(cell, "① 前端：零运行时依赖的单文件 SPA（约 850KB），19 个功能模块由统一注册表装配，学习档案写入 localStorage 并以 IndexedDB 镜像/快照；支持 PWA、移动端抽屉导航与 file:// 离线运行。")
para(cell, "② 可选后端：FastAPI 提供账号、内容、AI 代理、OCR、ASR、音素评估、知识追踪与快照同步；默认 SQLite，可切换华为云 RDS for PostgreSQL，缓存可接华为云 Redis。")
para(cell, "③ 云 AI 层（可选）：已适配华为云 MaaS / ModelArts Studio 文本与视觉大模型（OpenAI 兼容、SSE 流式）、昇腾 AI 云服务 Whisper 语音识别与华为云 OCR 手写识别（AK/SK，SDK-HMAC-SHA256 签名），按配置启用。")
para(cell, "数据流：入学诊断 → 六维能力画像 → 自适应计划 → 听说读写/语法训练 → 错题与生词沉淀 → 学情分析 → 计划再生成。AI 请求按“后端 → 浏览器直连 → 本地规则”三层降级，离线时明确提示而不伪造结果。")
picture(cell, BASE / "architecture.png", 5.45, "图 1  LinguaDE 技术架构")

heading(cell, "二、关键技术模块介绍")
blocks = [
    ("模块1 自适应调度引擎：", "HLR 半衰期记忆模型（p=2^(-Δ/h)，答对半衰期边际递增、答错减半）、四参数 BKT 知识追踪、SM-2 间隔重复与 FSRS 目标保持率调度（70–97% 可调），并以考试日锚定的 fitToExam 压缩冲刺期间隔；算法沙盘用确定性虚拟学生同场驱动 HLR / SM-2 / Leitner / FSRS 四套调度器，结果可复现、可对比。"),
    ("模块2 多模态 AI 与语音诊断：", "文本纠错、德语对话、中译德、面试评估与拍照批改共用一套模型适配层，支持 OpenAI 兼容 / Azure OpenAI / 自定义地址三种接口；语音走华为云或后端 Whisper → 浏览器识别 → 本地录音三级通道；发音诊断用规则式 G2P（处理 ch 的 [ç]/[x]、词尾弱化、词首浊化等特例）+ 音素序列 Levenshtein 对齐 + 20 组最小对立对，指出“哪个音发错”；评分融合 WER、语速流利度与重音/语调。"),
    ("模块3 学习闭环与内容工程：", "10 题诊断、六维能力值、每日任务、弱点突破组卷、错题本、生词本、学情分析与全真模考串联成闭环；内容底座含 2000 词（A1–C2）、170 条纠错句、85 篇分级阅读、300 句跟读、160 条 Tatoeba 德中双语与 20 组最小对立对；Tatoeba / 维基百科 / 词库富化三条内容管线幂等可重跑，逐条保留许可与 provenance，机器对齐词条标注“待校对”。"),
    ("模块4 工程质量与云部署：", "模块注册表 + build.py 自动生成脚本段、导航与排序；check.py 一致性校验、smoke.mjs 装配冒烟、Playwright 100 项回归构成质量门；mock 后端使 e2e 不依赖云凭证；Docker Compose（nginx + uvicorn）与 Terraform 模板覆盖华为云 VPC / 子网 / 安全组 / EIP / ECS / 密钥对；/api/health 暴露后端、大模型、语音、Redis、音素与知识追踪实际生效通道。"),
]
for lead, body in blocks:
    p = cell.add_paragraph()
    pf = p.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.space_before = Pt(2); pf.space_after = Pt(3); pf.line_spacing = 1.3
    pf.first_line_indent = Pt(BODY * 2)
    set_font(p.add_run(lead), BODY, True, DARK)
    set_font(p.add_run(body), BODY, False, DARK)

heading(cell, "三、方案最终达到的效果（可量化指标）")
for line in [
    "· 功能规模：19 个功能模块（含入学诊断，18 个常驻入口）、18 条前端路由；约 850KB 单文件，file:// 下 0 控制台错误、0 外部请求。",
    "· 质量：100 项 Playwright e2e 回归全绿（flow / v06–v20），覆盖 AI 真实链路、拍照批改、音素诊断、移动端与全路由；build / check / smoke 质量门一键执行。",
    "· 内容：2000 词（A1–C2）、170 纠错句、85 篇阅读、300 句跟读、160 条 Tatoeba 双语、20 组最小对立对；内容管线幂等可重跑。",
    "· 算法验证：统一虚拟学生（seed 42、60 天、5 新词/日）下，HLR 平均记忆保持率 93%，SM-2 59%、Leitner 86%、FSRS 78%；四套调度器同场可复现。",
    "· 工程：三接口适配、三层 AI 降级、四条 AI 链路 + 图像链路；Docker Compose 双容器部署，Terraform 模板覆盖 6 类云资源，/api/health 健康检查。",
    "· 成本与可及性：核心功能零运行时依赖、可离线，单文件即可演示；云 AI 为可选增强，未配置时不中断学习流程。",
]:
    bullet(cell, line)

# 作品展示
cell = t.rows[15].cells[1]
reset_cell(cell)
para(cell, "1、在线体验（Docker Compose 演示环境）：http://YOUR_SERVER_IP/ （首次访问需注册；如提示邀请码，请向团队索取）。",
     align=WD_ALIGN_PARAGRAPH.LEFT, indent=False, after=2)
para(cell, "2、单文件演示版：dist/index.html（约 850KB，双击即用，离线可运行，无外部请求）。",
     align=WD_ALIGN_PARAGRAPH.LEFT, indent=False, after=2)
para(cell, "3、源码与文档：LinguaDE 工程（README、docs/、CHANGELOG）；内容许可与来源见 docs/knowledge-sources.md。",
     align=WD_ALIGN_PARAGRAPH.LEFT, indent=False, after=2)
para(cell, "4、质量证据：tests/ 下 100 项 Playwright 回归（flow / v06–v20）、OCR 评测报告、部署指南与 22 轮迭代报告。",
     align=WD_ALIGN_PARAGRAPH.LEFT, indent=False, after=2)
para(cell, "5、部署形态：Docker Compose（nginx + FastAPI）；华为云 ECS Terraform 模板与一键部署脚本已就绪。",
     align=WD_ALIGN_PARAGRAPH.LEFT, indent=False, after=2)
para(cell, "6、演示视频：随作品附件提交（3–5 分钟录屏，待补充）。",
     align=WD_ALIGN_PARAGRAPH.LEFT, indent=False, after=2)
picture(cell, BASE / "local-home.png", 5.0, "图 2  LinguaDE 首页（离线单文件版）")
picture(cell, BASE / "local-sandbox.png", 5.0, "图 3  算法沙盘：四套调度器同场对比（seed 42 / 60 天 / 5 新词/日）")

d.core_properties.title = "LinguaDE 作品信息收集表"
d.core_properties.author = "AgentPaly"
d.save(str(OUT))
print("saved:", OUT)
