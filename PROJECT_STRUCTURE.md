# 项目结构说明

本文档记录本仓库的目录层级、页面入口、核心配置，以及样式、脚本与资源之间的引用关系。描述限于可观察的代码结构，不含功能评价。

## 1. 运行形态

项目提供两种运行形态，二者共用同一套源码：

| 形态 | 入口文件 | 加载方式 |
| --- | --- | --- |
| 源码版 | `index.html` | 通过相对路径依次加载 `src/**` 下的样式与脚本；需经 HTTP 静态服务访问 |
| 单文件版 | `dist/index.html` | 由构建脚本将样式、脚本、字体与内容数据内联至单个 HTML；可直接以 `file://` 打开 |

后端为可选组件，位于 `backend/`，提供 FastAPI 应用；前端在未连接后端时仍可独立运行。

## 2. 页面入口

`index.html` 是源码版入口，包含应用外壳（顶部导航、侧栏、内容区、移动端标签栏）与脚本装载序列。

脚本装载顺序（由 `index.html` 中的 `<script>` 标签决定）：

1. `src/data/*.js` — 静态数据：词库分片、语法速查、考试结构、语料、规则、时间轴、学习路径。
2. `src/core/*.js`（基础层）— 事件总线 `bus.js`、模块注册表 `registry.js`、调度 `srs.js`、题型 `exercise.js`、测评 `placement.js`、报告 `report.js`。
3. 全局实例 — `store.js`（状态与持久化）、`engine.js`（调度引擎）、`phonetics.js`、`llm.js`、`charts.js`。
4. `src/core/*.js`（辅助层）— `ui.js`、`lex.js`、`wordlink.js`、`timeline.js`、`content-packs.js`、`path.js`、`aigen.js`、`router.js`。
5. `src/adapters/*.js` — 后端、语音识别、图像输入适配层。
6. `src/modules/*.js` — 功能模块，位于 `<!--modules:start-->` 与 `<!--modules:end-->` 标记之间，由 `tools/build.py` 按模块元数据自动生成顺序。
7. `src/core/examparse.js`、`examtext.js`、`src/auth.js` — 解析、文本处理与账号门禁。
8. `src/main.js` — 启动器，绑定外壳事件、渲染导航、进入初始路由。

导航菜单由 `src/core/router.js` 读取模块注册表后动态渲染，不硬编码于 HTML。

## 3. 目录层级

```
.
├── index.html              页面入口（源码版）
├── dist/
│   ├── index.html          单文件构建产物
│   └── audio/              音频资源
├── src/                    前端源码
│   ├── styles.css          全局样式
│   ├── main.js             启动器
│   ├── store.js            状态与持久化
│   ├── engine.js           调度引擎
│   ├── llm.js / charts.js / phonetics.js / auth.js
│   ├── core/               基础与辅助模块（事件、路由、注册表、调度器等）
│   ├── modules/            功能模块（21 个）
│   ├── data/               静态数据（词库分片、语法、考试、语料等）
│   ├── adapters/           外部能力适配层
│   └── assets/fonts/       字体文件
├── backend/                可选后端
│   ├── app/                FastAPI 应用（入口 main.py）
│   ├── scripts/            数据导入与初始化脚本
│   └── requirements.txt    Python 依赖
├── deploy/                 部署配置与容器定义
├── tools/                  构建、校验、内容处理脚本
├── README.md               项目说明
├── CHANGELOG.md            变更记录
├── docker-compose.yml      容器编排配置
└── PROJECT_STRUCTURE.md    本文件
```

## 4. 核心配置

| 文件 | 作用 |
| --- | --- |
| `docker-compose.yml` | 前端静态服务与后端服务的容器编排 |
| `deploy/Dockerfile.backend` / `deploy/Dockerfile.frontend` | 镜像定义 |
| `deploy/nginx.http.conf` / `deploy/nginx.https.conf` | Web 服务器配置模板 |
| `deploy/env.example` | 环境变量示例 |
| `backend/requirements.txt` | 后端依赖声明 |
| `backend/app/config.py` | 后端配置读取 |
| `pytest.ini` | 测试配置 |
| `.gitignore` | 版本控制排除规则（含凭据、数据库、提交材料、运维脚本） |

## 5. 样式与脚本引用关系

- **样式**：`index.html` 通过 `<link rel="stylesheet" href="src/styles.css">` 引入全局样式；构建时该样式被内联进 `dist/index.html`。
- **脚本**：全部为普通 `<script src>` 同步加载，不使用 ES Module 打包器；各模块通过全局命名空间 `window.LD` 暴露接口并相互调用。
- **字体**：`src/styles.css` 以 `url("assets/fonts/*.woff2")` 引用字体；构建脚本将字体转为 base64 内联。
- **内容数据**：`src/data/*.js` 以全局变量形式提供静态数据；`src/core/content-packs.js` 负责内容包发现，构建时注入清单以避免运行期 404。
- **后端接口**：`src/adapters/backend.js` 统一封装对同源 `/api` 的请求；`src/auth.js` 依据后端可达性决定是否启用账号门禁。

## 6. 构建与校验

`tools/` 下脚本提供以下操作（详见 `README.md` 质量门章节）：

- `tools/build.py` — 同步模块脚本清单，生成单文件 `dist/index.html`。
- `tools/check.py` — 校验模块注册、元数据、脚本引用与外链闭合。
- `tools/smoke.mjs` — 在 Node 环境中按序执行内联脚本，检查装配结果。
- `tools/content_pipeline.py` 等 — 外部语料与内容数据处理。
