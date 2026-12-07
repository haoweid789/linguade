#!/usr/bin/env node
/* 生成「题池审阅清单」：逐题列出维度、难度、题干、选项、答案、讲解与来源，供人工复核。
   用法：node tools/pool_review.mjs > <输出路径>.md
   题池唯一真源是 site/funnel-pool.js；本脚本只读不写题池。 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
global.window = {};
new Function(fs.readFileSync(path.join(ROOT, "site", "funnel-pool.js"), "utf8"))();
const POOL = global.window.LD_FUNNEL_POOL;

const LABEL = { vocab: "词汇", kasus: "格与冠词", verb: "动词与时态", order: "语序", reading: "阅读", listening: "听力" };
const cell = s => String(s == null ? "" : s).replace(/\|/g, "\\|").replace(/\n/g, " ");
const by = {};
POOL.forEach(q => { const k = q.dim + ":" + q.lv; by[k] = (by[k] || 0) + 1; });

const out = [];
out.push("# 题池审阅清单（2026-12-07 灵光整改方案落地）");
out.push("");
out.push("由 `node tools/pool_review.mjs` 从 `site/funnel-pool.js` 生成，共 **" + POOL.length + "** 题。");
out.push("每次摸底按维度与难度分层抽 3/3/3/2/2/2 = 15 题；题池里每维每难度 ≥3 题，保证二次摸底排除上次题目后仍有题可抽。");
out.push("");
out.push("**请凯逐题复核：题干德语是否正确、答案是否唯一、讲解是否准确。** 开发只做了研发自检（结构校验 + 自动化测试），没有母语者或教师复核。");
out.push("");
out.push("## 分布");
out.push("");
out.push("| 维度 | A1 | A2 | B1 | 合计 |");
out.push("|---|---|---|---|---|");
["vocab", "kasus", "verb", "order", "reading", "listening"].forEach(d => {
  const a1 = by[d + ":A1"] || 0, a2 = by[d + ":A2"] || 0, b1 = by[d + ":B1"] || 0;
  out.push("| " + LABEL[d] + " | " + (a1 || "—") + " | " + (a2 || "—") + " | " + (b1 || "—") + " | " + (a1 + a2 + b1) + " |");
});
out.push("");
["vocab", "kasus", "verb", "order", "reading", "listening"].forEach(dim => {
  out.push("## " + LABEL[dim]);
  out.push("");
  out.push("| 题号 | 难度 | 题型 | 题干 / 句子 | 选项 | 答案 | 讲解 | 来源 |");
  out.push("|---|---|---|---|---|---|---|---|");
  POOL.filter(q => q.dim === dim).forEach(q => {
    let stem, opts, ans;
    if (q.kind === "token") {
      stem = "点出有错的词：`" + q.tokens.join(" ") + "`";
      opts = q.tokens.map((t, i) => (i + 1) + ". " + t).join(" / ");
      ans = q.tokens[q.bad[0]] + "（改为：" + q.fix + "）";
    } else if (q.kind === "audio") {
      stem = q.q + "（录音 " + q.audio + "）";
      opts = q.opts.join(" / ");
      ans = q.opts[q.a];
    } else {
      stem = q.q;
      opts = q.opts.join(" / ");
      ans = q.opts[q.a];
    }
    out.push("| " + [q.id, q.lv, q.kind === "token" ? "5 秒找错" : q.kind === "audio" ? "听力" : "选择", cell(stem), cell(opts), cell(ans), cell(q.why), cell(q.src || "")].join(" | ") + " |");
  });
  out.push("");
});
out.push("## 听力录音清单（Tatoeba CC BY 4.0，逐条署名朗读者）");
out.push("");
out.push("| 题号 | 朗读者 | 许可 | 出处 | 本地文件 |");
out.push("|---|---|---|---|---|");
POOL.filter(q => q.kind === "audio").forEach(q => {
  const who = (q.attrib.match(/朗读 ([^ ·]+)/) || [])[1] || "";
  out.push("| " + [q.id, who, "CC BY 4.0", "https://tatoeba.org/en/sentences/show/" + q.id, "site/" + q.audio].join(" | ") + " |");
});
out.push("");
out.push("说明：录音的朗读者与许可取自 mp3 自带 ID3 标签与 Tatoeba 贡献者页（2026-12-07 实查）；句子文本作者与录音朗读者不是同一人，署名以录音为准。");
process.stdout.write(out.join("\n") + "\n");
