# CodeArts 代码智能体使用说明与证据索引

本文件说明华为云码道（CodeArts）代码智能体在项目研发过程中的使用方式，并列出可核验的过程证据。表述以仓库内可核验事实为限；未做独立测量的项目不填写量化数字。

## 一、使用方式

码道智能体在研发流程的四个节点上参与工作：

1. **规格先行**：迭代开始时由智能体将需求整理为结构化规格，写明目标、范围、改动文件与验收条件，再进入编码。仓库 `docs/Spec/UPGRADE-PLAN-2026-11.md` 为其中一份规格记录。
2. **仓库级改造**：跨文件、跨模块的改动由智能体基于代码库索引定位调用链后集中完成，减少人工逐文件检索。
3. **自测同源**：实现与 pytest 用例使用同一份规格生成，`tests/` 目录中的用例与实现同源。
4. **审查与修复**：由智能体对代码做安全审查并输出分级问题清单，再按清单逐项修复。`docs/reports/whisper-poc-结论.md` 为其中一份验证记录。

## 二、证据构成

| 证据类型 | 位置 | 内容 |
|---|---|---|
| IDE 界面截图 | `docs/screenshots/codearts-skill-install.png` | 码道 IDE 中 auto-deploy Skill 安装成功界面，显示 Skill 功能说明与六步部署流程 |
| 智能体对话截图 | `docs/screenshots/codearts-deploy-dialogue.png` | 智能体按 analyze → plan → provision → upload → start → verify 顺序执行部署，并显示健康检查返回 200 |
| IDE 运行日志摘要 | `docs/codearts-evidence/log-events.md` | 6 次运行会话的时间、版本与关键服务事件；完整日志保留在开发机本地，因含对话正文不公开 |
| 规格与报告 | `docs/Spec/`、`docs/reports/` | 规格文档与验证结论 |

截图中出现的项目名为部署工具链的演示用例，用于展示智能体驱动的操作流程；不代表本项目已完成公网部署验证。

## 三、与云服务能力的边界

- 仓库内的 `backend/app/hwcloud.py`、`cache.py`、`config.py` 实现了 AK/SK 签名、OCR、Redis 缓存与 RDS/Redis 连接配置，相关外部依赖均提供降级路径。
- 部署工具链以 Terraform 为执行层，先输出 plan 再 apply，凭据只从环境变量读取，不写入仓库文件。
- 当前仓库不包含生产环境连接串、口令或令牌；公网部署与真实云服务连通性未在本版本中做独立验证。
