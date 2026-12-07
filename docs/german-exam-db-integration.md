# german_exam.db 接入报告

> 生成时间：2026-11-02 · 源库 `D:/111/121/german-db/german_exam.db`（134 MB）· 目标 `D:/111/华为ict/lingguang`
> 结论：**不能直接接**。已按网站「离线优先、静态词库」的架构做构建期 ETL，接入后词库 2000 → **5908** 条，并新增语法速查与考试结构数据。

---

## 一、为什么不能直接接

| 维度 | 源库 `german_exam.db` | 网站现状 | 直接接的后果 |
|---|---|---|---|
| 形态 | 服务端 SQLite，134 MB（含 28 万条 kaikki 词典、54 万条释义、15,554 条例句） | 前端 `window.LD_LEX` 静态数组，单文件可 `file://` 离线打开 | 浏览器无法直接读 SQLite；把 134 MB 塞进前端不现实 |
| 词条字段 | `entries` / `v_word`：`lemma, pos(德语全称), article, level_code, bedeutung_zh…` | 7 字段：`[de, art, zh, pos(短码), lvl, ex, exzh]` | 字段顺序、词性编码、等级字段都不兼容 |
| 词性 | `Substantiv / Verb / Adjektiv / Adverb / …`，派生词条还有 spaCy 错标（150 条形容词标成 Adverb） | `n / v / adj / adv / conj / prep / phrase…` | 词性显示错误，新词队列与薄弱项统计失真 |
| 中文 | 两版机翻：`zh`（裸词形直译）与 `zh_gloss`（英文首义直译），有重复义项、语法说明、错义 | 红线：中文释义非空、不能是语法说明 | 会把「naiv→绿色的」「Messe→公平的」「März→行进」这类错义带进学习队列 |
| 词条质量 | 含符号、词缀、专名、复数/分词变体、多词表达、无冠词名词 | 每词必须有可学词形与冠词（名词） | 符号/变体混进词库，卡片不可学 |
| 去重 | 同形词 77 组（Bank 两个义项、sie 5 条…） | 词库按小写唯一，查词/进度以 `de` 为键 | 重复词条会拆散复习进度 |
| 例句 | 15,554 条 Tatoeba，但含暴力/敏感内容，长度不一 | 例句须含词形、中文齐全、长度合适 | 直接取第一条会出现「Ich werde ihn erschießen.」这类不适合学习卡的例句 |
| 体积/带宽 | 源库 134 MB | 前端主包已 1.8 MB（gzip ~667 KB） | 不能把源库或全量词典层塞进主包 |

**结论**：源库适合做「构建期内容源」，不适合做「运行时数据库」。本次把它 ETL 成网站现有的静态数据格式，保留离线能力与既有学习进度键。

---

## 二、接入了什么

### 2.1 词库（主要收益）

新增 `src/data/lexicon-10.js`，在既有 2000 词之后追加 **3908 条**唯一新词：

| 指标 | 数值 |
|---|---|
| 源词条 | 5,422 |
| 网站已有（跳过） | 1,335 |
| 通过过滤 | 3,949 |
| 去重后入库 | **3,908** |
| 有合格例句 | **3,908（100%）** —— 本词条句 3,766 / 全局句库 45 / 人工补写 97 |
| 无例句 | 0 |
| 总计（含原 2000） | **5,908** |

分级（全库 / 本次新增）：

| 等级 | 全库 | 本次新增 |
|---|---:|---:|
| A1 | 649 | 527 |
| A2 | 616 | 397 |
| B1 | 2,128 | 1,309 |
| B2 | 944 | 396 |
| C1 | 762 | 633 |
| C2 | 809 | 646 |

来源拆分：官方词表（DWDS/Goethe A1–B1）**2,233** 条；词频派生 B2–C2（非官方 CEFR）**1,675** 条。

### 2.2 语法速查

新增 `src/data/grammar-exam.js`：**71 个语法点**（A1 16 / A2 14 / B1 15 / B2 12 / C1 8 / C2 6），含中文讲解、结构公式、德中例句。已接入「句法纠错」模块右侧的**语法速查卡**，可按等级筛选、点击展开。

### 2.3 考试结构

新增 `src/data/exam-plan.js`：**12 个考试 / 48 条模块**（Goethe A1–C2、telc B1–C1、TestDaF、DTZ、ÖSD），含模块、部分、时长、题量、题型说明与及格标准。已接入「全真模考」首页的**考试结构速查**折叠表。

### 2.4 未接入的部分

- `dict_entry` / `dict_gloss` / `dict_example`（28 万条 kaikki 词典）：体积 90 MB+，未进前端；本次只取考试词条绑定的词形与 IPA/复数/变位信息，未展示。
- `zh_en`（CC-CEDICT 反查）、`frequency`、`derived_vocab`：仅用于本次 ETL 的择优/去重，不发货。
- `entries_excluded`（309 条符号/缩略符）与 `derived_vocab` 的原始证据：保留在源库，便于回溯。

---

## 三、ETL 规则（`tools/import_german_exam_db.py`）

### 3.1 字段映射

| 源字段 | 目标字段 | 处理 |
|---|---|---|
| `v_word.lemma` | `LD_LEX[0]` | 去首尾空格、合并多空格 |
| `v_word.article` | `[1]` | 名词取 `der/die/das`；复数名词/语言名补 `die/das`；非名词 `-` |
| `v_word.bedeutung_zh` / `bedeutung_zh_gloss` | `[2]` | 清洗 + 择优（见 3.3） |
| `v_word.pos` / `entry_dict.dict_id → dict_entry.pos` | `[3]` | 德语全称 → 短码；`word_only` 匹配用 kaikki 词性修正 spaCy 错标 |
| `v_word.level_code` | `[4]` | 原样；B2–C2 标注「词频派生，非官方」 |
| `sentences` | `[5]` / `[6]` | 见 3.4 |
| `reg` 判定 | `[9]` | 命中粗口/口语表时写 `vulgar` / `colloquial`，粗口不进新词队列 |

### 3.2 过滤

丢弃统计（源 5,422）：

| 原因 | 条数 |
|---|---:|
| 网站已有（小写同名） | 1,335 |
| 专名（Eigenname/姓名） | 88 |
| 词缀/符号/比较级/最高级 | 34 |
| 名词无冠词（且非复数/语言名） | 16 |
| 多词表达（不在固定短语白名单） | 13 |
| 词形变体（form-of / 复数 / 分词） | 23 |
| 空词性 | 2 |
| 人工覆盖表指定丢弃 | 1 |

### 3.3 中文释义清洗

1. **去重义项**：按 `，,、;；/` 拆分，去重，最多保留 2 个义项、总长 ≤ 24 字。
2. **去语法说明**：含「过去分词/第一人称/单数/相当于/姓氏/女性等同/替代形式…」的候选直接判无效。
3. **A/B 择优**（保守）：
   - A（裸词形直译）默认优先，因为通常是最高频义项；
   - A 无中文/含拉丁字母 → 用 B；
   - A 以「的」结尾但词性是名词/动词/副词 → 用 B；
   - A 是单字而 B 是 2–8 字完整词 → 用 B；
   - A 的 CC-CEDICT 语义分 < 1.5、B ≥ 1.5 且 B ≤ 8 字 → 用 B；
   - 其余保留 A。
4. **人工覆盖表** `tools/data/exam_vocab_overrides.json`：对机翻明显错义/缺中文的词逐条给定中文（本次 **581 条**，优先覆盖 A1–C2 高频词），可继续追加；重跑不会丢失。
5. **简繁统一**：OpenCC `t2s` 转换（未装 OpenCC 时跳过并保留原文）。

> 说明：B1–C2 仍有机器释义未逐条人工复核，词库卡与文件头统一标注「机器对齐 · 待抽检」；复核清单见 `docs/exam-vocab-review.csv`。

### 3.4 例句筛选

- 必须包含词条的屈折形式（名词复数/格、动词变位、形容词词尾等）；
- 中文译文非空；
- 德语长度 14–150 字符；
- 命中暴力/色情/辱骂等敏感词表的句子跳过；
- 同一词条多条合格句时取最短的一条；
- 找不到合格句就留空，不伪造。

### 3.5 去重与合并

- 先与网站原有 `lexicon-1..9.js` 做小写同名去重（1,335 条跳过，绝不覆盖人工词条）；
- 源库内部同形词按「官方词表 > 低等级 > 有冠词 > 有例句 > 有词频」保留一条；
- 最终 `lexicon-10.js` 无小写重复、无空中文。

---

## 四、许可与署名

| 数据 | 来源 | 许可 | 处理 |
|---|---|---|---|
| A1–B1 词表 | Goethe-Zertifikat 词表（DWDS 机器可读整理版） | 词表原始版权归 Goethe-Institut；本项目只使用词条事实与词性 | 文件头署名 DWDS/Goethe |
| B2–C2 词条 | 本项目按 Tatoeba 语料词频派生 | 非官方词表，CC BY 2.0 FR（语料） | 文件头与卡片标注「词频派生，非官方」 |
| 例句 | Tatoeba 德中句对 | **CC BY 2.0 FR** | 文件头署名；保留 `source` 可追溯 |
| 词形/英文释义 | kaikki.org / English Wiktionary German extract | **CC BY-SA 3.0** | 文件头声明衍生共享 |
| 中文 | Google Translate 机翻 + 人工覆盖表 | 机翻输出，无额外版权主张 | 标注「机器对齐 · 待抽检」 |

> 本次分析阶段参考过 HanDeDict（CC BY-SA 2.0）做候选核对，但**最终词库未采用其释义**，因此不新增该来源的署名义务。

---

## 五、产物与体积

| 文件 | 内容 | 体积 |
|---|---|---:|
| `src/data/lexicon-10.js` | 3,908 条新词（7 字段，部分带语域） | 432 KB |
| `src/data/grammar-exam.js` | 71 个语法点 | 23 KB |
| `src/data/exam-plan.js` | 12 考试 / 48 模块 | 15 KB |
| `docs/exam-vocab-review.csv` | 逐条复核表（A/B/自动选择/来源/词频） | 约 520 KB |
| `dist/index.html` | 构建后单文件 | 2,264 KB（本地 gzip 866 KB；线上实测 880,865 B） |

体积影响：gzip 约 **+199 KB**（667 → 866 KB，本地 level 6）。这是一次性首屏成本，之后由浏览器缓存；若后续面向弱网/2G 优化，建议把 `lexicon-10.js` 改为按等级拆分的可选内容包（IndexedDB/HTTP 按需导入），主包只留 A1 种子。

---

## 六、复跑与验证

```bash
# 1) 重新生成三个数据文件 + 复核表
python tools/import_german_exam_db.py --db D:/111/121/german-db/german_exam.db

# 2) 只做产物自检（不写文件）
python tools/import_german_exam_db.py --selftest

# 2b) 漂移检测：源库重新生成到临时目录，与仓库里已发货的四个产物逐字节比较
python tools/import_german_exam_db.py --check-drift

# 3) 词库体检（分级/例句/繁体/重复/词形）
python tools/lexicon_audit.py

# 4) 构建 + 装配 + 内容红线
python tools/build.py
node tools/smoke.mjs
python tools/test_content.py

# 5) 全量回归（需项目 venv）
.venv/Scripts/python.exe -m pytest tests -q
```

本次验证结果：

- `import_german_exam_db.py --selftest`：PASS（3,908 词 / 语法 / 考试结构）
- `import_german_exam_db.py --check-drift`：lexicon-10 / grammar-exam / exam-plan / 复核表 全部「一致」（退出码 0）
- `lexicon_govern.py --write`：连续三次复跑 `lexicon-9.js` SHA-256 不变（`1ad72fb0…`），例句通道幂等
- `lexicon_audit.py`：全库 5,908 词、0 重复、0 繁体、机器例句字面含词形 98%
- `test_content.py`：词库 5,908 词，零缺释义、等级合法、语域红线通过
- `build.py`：2,259 KB，零外部引用
- `smoke.mjs`：19 模块、注册表自检 0 异常
- `pytest tests`：**137 项全绿**（含新增 `flow_v22` 3 项）

新增回归 `tests/flow_v22.py`：
1. 词库合并/去重/等级/例句/机器标识/查词命中（Uhr、März、Wagen、Stimme）；
2. 语法速查卡（71 点、等级筛选、展开讲解）；
3. 模考考试结构表（Goethe B1 / TestDaF 切换）。

---

## 七、线上部署（2026-11-03）

- 上传 `dist/index.html`（2,318,670 B）、`deploy/sw.js`、`backend/app/main.py` 到 `root@YOUR_SERVER_IP:/opt/auto-deploy/lingguang`，上传前后 SHA-256 一致；旧文件已按时间戳备份（最近一次 `dist/index.html.bak-20261103-112648`）。
- `docker compose up -d --build frontend backend` 重建并启动成功；`/api/health` 返回 `ok:true`，首页 HTTP 200，gzip 实测 **880,865 B**，`sw.js` 为 `lingguang-v5`。
- 用演示账号在真实浏览器验证：`LD_LEX` **5,908** / `LD_LEX_MACHINE_FROM_10` 2000 / 机器标识 5,336 / 语法点 71 / 考试 12 / 模块 48；`Uhr→钟；表`、`März→三月`、`Zündholz→火柴`、`ob→是否`、`Steward→乘务员；空乘`、`kontaktieren→联系` 均已命中；语法速查卡与考试结构表可用；**0 控制台错误**。
- 部署前全量回归 `pytest tests` **137 项全绿**。

### 7.1 第二轮：例句补齐 210 → 0（2026-11-03）

- 上传 `dist/index.html`（**2,341,019 B**，SHA-256 `ad58ad88a95174be0965fa8a88e6c370dfb10a3d8e1cd9291040a496e419d5b2`，本地/线上一致）、`deploy/sw.js`（`lingguang-v6`）、`backend/app/main.py`（3.17.1）；旧文件备份 `dist/index.html.bak-20261103-132441`。
- `docker compose up -d --build frontend backend` 成功，两容器 Up；`/api/health` `ok:true`，首页 HTTP 200，gzip 实测 **892,017 B**（+11 KB）。
- 演示账号真实浏览器只读验收：`LD_LEX` 5,908，lexicon-10 切片 3,908 条 **有例句 3,908 / 缺中文 0 / 短句 0**；`Matura`、`Krieg`（人工补写）、`abfahren`（可分动词句末前缀）、`Café`（借词分词）、`Junggeselle→单身汉`、`polnisch→波兰的` 全部命中；词库卡片展开显示德中例句，无「暂无可靠例句」占位；**0 控制台错误**，学习记录卡片数前后不变。
- 部署前全量回归 `pytest tests` **137 项全绿**（`flow_v22` 词库用例已改为 100% 例句硬断言）。

### 7.2 第三轮：开放词典词库例句补齐 + 漂移自检（2026-11-03）

- 上传 `dist/index.html`（**2,407,347 B**，SHA-256 `2e2cb355b331c33ee2907d601c450a0bd41478526cb6fd3ac881a46a5904dab3`，本地/线上一致）、`deploy/sw.js`（`lingguang-v8`）、`backend/app/main.py`（3.17.2，容器内已核对）；备份 `dist/index.html.bak-20261103-164506`。
- 首页 HTTP 200，gzip 实测 **924,570 B**；`/api/health` `ok:true`。
- 线上只读验收（停在登录页，不写学习数据）：`LD_LEX` 5,908、lexicon-9 切片 1,428、lexicon-10 切片 3,908、缺例句 0、缺例句中文 0、机器标识 5,336；`Zvieri`·`Eisen`·`Knast`·`ändern`·`wehen` 逐条命中；0 控制台错误。
- `import_german_exam_db.py --check-drift`：四个产物与源库重新生成的结果逐字节一致；`lexicon_govern.py --write` 连续三次复跑产物哈希不变。

### 7.3 第四轮：三笔内容债清零 + 红线上移（2026-11-03）

- 上传 `dist/index.html`（**2,418,809 B**，SHA-256 `a5871bcf…`，已含 3.18.0 的前端整改）、`dist/content-pack-reading.json`（**583,670 B**，`065c0a08…`，85 篇 `titleZh` 全填）、`deploy/sw.js`（`lingguang-v9`）、`backend/app/main.py`（3.18.1）；备份沿用 `dist/index.html.bak-20261103-*`。
- 首页 HTTP 200，gzip **929,376 B**；`/api/health` `ok:true`；线上包与本地逐字节一致，85/85 篇带中文标题。
- 体检口径：`lexicon_audit.py` 接入源库词形表后，全库「字面不含词形」**50 → 0**；`review_worklist.py` 三项全零（缺例句 / 词形原形待补 / 阅读缺导语）。
- 治理复跑：`lexicon_govern.py --write` 幂等（同一输入两次写出逐字节一致）；分词标注 31 → 84；3 条错误复数标注判死；`dist/review-missing-forms.json` 待补 0 / 已复核 15（附理由）。
- 全量回归 `pytest tests` **151 项全绿**（3.17.x 的 137 + 3.18.0 的 `flow_v23` 14 项）。

### 7.4 第五轮：深结构匹配 + 阅读小标题双语（2026-11-03）

- 上传 `dist/index.html`（**2,467,844 B**，SHA-256 `ada5698d…`）、`content-pack-reading.json`（**625,774 B**，`d1c82bd4…`，86 篇 / 小标题中文 509/509）、`deploy/sw.js`（`lingguang-v10`）、后端 3.18.2；备份累计 10 份。
- 首页 200，gzip **946,553 B**；线上包与本地逐字节一致；`pytest tests` **190 项全绿**（含 37 项匹配器深结构单测）。

---

## 八、局限与后续建议

1. **中文质量**：A1–C2 高频错义已人工覆盖 **581 条**（生效 574：A1 134 / A2 79 / B1 162 / B2 44 / C1 75 / C2 80）；剩余约 400 条 A/B 差异条目仍在 `docs/exam-vocab-review.csv`，建议按 `freq` 列继续分批抽检，发现错义直接追加到覆盖表。
2. **等级口径**：A1–B1 为官方词表；B2–C2 为词频派生，不是官方 CEFR。页面已标注「非官方」，考试前请以官方词表为准。
3. **例句已全库补齐**（考试词库 210 → 0、开放词典词库 739+408 → 0）：两个词库共用同一套三层选句（原句带中文且通过词形校验 → 德中句对池 → 人工覆盖表），可分动词要求前缀落在句末（er stellt ein），句中首字母大写的同形名词不算动词命中。人工表：考试词库 `tools/data/exam_example_overrides.json`（97 条）、开放词典词库 `tools/data/lexicon9_example_overrides.json`（262 条）。`--selftest` 与 `flow_v22` 都会把「缺例句 / 例句缺中文」判为失败。
4. **未展示 IPA/变位**：源库的 IPA、复数、Präteritum、Partizip II 已保留在源库；如要在词卡展示，可在 7 字段后追加 `[10]=ipa/[11]=forms`，或在后端加 `/api/content/dict` 查词接口。
5. **体积**：主包已 925 KB gzip。若后续做手机版/弱网优先，建议把考试词库改为按等级拆分的可选内容包，主包保留 A1 种子；这与 `docs/content-scaling-plan.md` 的「大语料不进主包」方向一致。
6. **源库仍是唯一事实源**：不要在网站仓库里手改 `lexicon-10.js`；改覆盖表后重跑导入脚本，保证可追溯。
