# 开发工具使用记录

本项目使用华为云码道（CodeArts）作为主要开发环境。本文件记录其使用方式，并列出仓库内可核验的过程材料。描述限于可核验事实，未做独立测量的项目不填写量化数字。

## 一、使用方式

开发工具用于以下工作环节：

1. **规格整理**：将需求整理为结构化规格，写明目标、范围、改动文件与验收条件。见 `docs/Spec/UPGRADE-PLAN-2026-11.md`。
2. **跨文件改动**：基于代码库索引定位调用链，集中处理涉及多个模块的改动。
3. **测试配套**：实现与 pytest 用例依据同一份规格编写，见 `tests/`。
4. **代码审查**：对代码做安全审查并形成分级问题清单，见 `docs/reports/whisper-poc-结论.md`。

## 二、过程材料

| 类型 | 位置 | 内容 |
|---|---|---|
| 界面截图 | `docs/screenshots/codearts-skill-install.png` | auto-deploy Skill 安装界面与功能说明 |
| 操作截图 | `docs/screenshots/codearts-deploy-dialogue.png` | 部署流程执行记录，含健康检查返回 200 |
| 运行日志摘要 | `docs/codearts-evidence/log-events.md` | 6 次会话的时间、版本与事件类型；完整日志含对话正文，留存本地 |
| 规格与报告 | `docs/Spec/`、`docs/reports/` | 规格文档与验证结论 |

截图中的项目名为部署工具链的演示用例；不代表本项目已完成公网部署验证。

## 三、云服务能力边界

- `backend/app/hwcloud.py`、`cache.py`、`config.py` 实现 AK/SK 签名、OCR、Redis 缓存与 RDS/Redis 连接配置，外部依赖均提供降级路径。
- 部署工具链以 Terraform 为执行层，先输出 plan 再 apply；凭据只从环境变量读取，不写入仓库文件。
- 仓库不包含生产环境连接串、口令或令牌；公网部署与真实云服务连通性未在本版本中做独立验证。
