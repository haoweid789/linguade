/* 生成落地页「算法沙盘」区块的四曲线图（真实数据，不手绘）
   直接加载 src/engine.js 的 sandboxSim，在种子 42 / 60 天 / 每天 5 个新词 / 普通学习者 /
   DSR 目标保持率 90% 下跑一遍，把每日全库平均记忆保持率写成自包含 SVG + 指标快照。

   用法：
     node tools/sandbox_curves.mjs           # 重新生成 site/assets/sandbox-curves.{svg,json}
     node tools/sandbox_curves.mjs --check   # 只校验：不一致则退出码 1（check.py / pytest 用）
*/
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const SVG_OUT = path.join(ROOT, "site", "assets", "sandbox-curves.svg");
const JSON_OUT = path.join(ROOT, "site", "assets", "sandbox-curves.json");

const CFG = { seed: 42, days: 60, newPerDay: 5, speed: "mid", retention: 0.9 };
const SERIES = [
  { k: "hlr", short: "HLR", key: "retHlr", color: "#2c3a55" },
  { k: "sm2", short: "SM-2", key: "retSm2", color: "#b08430" },
  { k: "leitner", short: "Leitner", key: "retLeitner", color: "#a84a44" },
  { k: "fsrs", short: "DSR", key: "retFsrs", color: "#2f6d52" }
];

function define(name, value) {
  Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
}

function loadEngine() {
  define("window", globalThis);
  globalThis.window.LD = globalThis.window.LD || {};
  define("localStorage", { getItem: () => null, setItem: () => {}, removeItem: () => {} });
  define("document", {
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener: () => {},
    createElement: () => ({})
  });
  define("navigator", { onLine: true });
  const code = fs.readFileSync(path.join(ROOT, "src", "engine.js"), "utf-8");
  new Function(code)();
  return globalThis.window.LD.Engine;
}

function compute() {
  const Engine = loadEngine();
  const sim = Engine.sandboxSim(CFG);
  const series = sim.series.map(s => ({ day: s.day, hlr: s.retHlr, sm2: s.retSm2, leitner: s.retLeitner, fsrs: s.retFsrs }));
  const worlds = {};
  for (const s of SERIES) {
    const w = sim.worlds[s.k];
    worlds[s.k] = { total: w.total, avgDaily: w.avgDaily, peak: w.peak, avgRetention: w.avgRetention, lapseRate: w.lapseRate };
  }
  return { cfg: CFG, series, worlds };
}

function buildSvg(data) {
  const W = 720, H = 300;
  const pad = { l: 46, r: 18, t: 18, b: 38 };
  const pw = W - pad.l - pad.r;
  const ph = H - pad.t - pad.b;
  const x = d => pad.l + (d - 1) / (CFG.days - 1) * pw;
  const y = v => pad.t + (100 - v) / 100 * ph;
  const parts = [];
  parts.push(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-labelledby="sbxTitle sbxDesc">`);
  parts.push(`<title id="sbxTitle">四套复习调度算法的记忆保持率对比（60 天）</title>`);
  parts.push(`<desc id="sbxDesc">同一个虚拟学生、同一批词条、同一随机序列（种子 42），HLR 半衰期模型、SM-2、Leitner 五盒与 DSR 简化实现同时运行 60 天的每日全库平均记忆保持率。数据由 src/engine.js 的 sandboxSim 生成。</desc>`);
  parts.push(`<rect width="${W}" height="${H}" fill="#ffffff"/>`);
  for (const v of [0, 25, 50, 75, 100]) {
    parts.push(`<line x1="${pad.l}" y1="${y(v).toFixed(1)}" x2="${pad.l + pw}" y2="${y(v).toFixed(1)}" stroke="#e4e6ec" stroke-width="1"/>`);
    parts.push(`<text x="${pad.l - 8}" y="${(y(v) + 4).toFixed(1)}" text-anchor="end" font-size="11" fill="#7a8090">${v}%</text>`);
  }
  for (const d of [1, 15, 30, 45, 60]) {
    parts.push(`<text x="${x(d).toFixed(1)}" y="${H - 14}" text-anchor="middle" font-size="11" fill="#7a8090">D${d}</text>`);
  }
  parts.push(`<line x1="${pad.l}" y1="${pad.t}" x2="${pad.l}" y2="${pad.t + ph}" stroke="#c9cdd8" stroke-width="1"/>`);
  parts.push(`<line x1="${pad.l}" y1="${pad.t + ph}" x2="${pad.l + pw}" y2="${pad.t + ph}" stroke="#c9cdd8" stroke-width="1"/>`);
  for (const s of SERIES) {
    const pts = data.series.map(p => `${x(p.day).toFixed(1)},${y(p[s.k]).toFixed(1)}`).join(" ");
    parts.push(`<polyline points="${pts}" fill="none" stroke="${s.color}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>`);
    const last = data.series[data.series.length - 1];
    parts.push(`<circle cx="${x(last.day).toFixed(1)}" cy="${y(last[s.k]).toFixed(1)}" r="3.4" fill="${s.color}"/>`);
  }
  parts.push(`</svg>`);
  return parts.join("\n") + "\n";
}

function buildJson(data) {
  const payload = {
    note: "由 tools/sandbox_curves.mjs 从 src/engine.js 的 sandboxSim 生成，勿手改",
    cfg: { seed: CFG.seed, days: CFG.days, newPerDay: CFG.newPerDay, speed: CFG.speed, retention: CFG.retention },
    metrics: data.worlds,
    series: data.series
  };
  return JSON.stringify(payload, null, 1) + "\n";
}

const data = compute();
const svg = buildSvg(data);
const json = buildJson(data);
const check = process.argv.includes("--check");

if (check) {
  const bad = [];
  for (const [p, want] of [[SVG_OUT, svg], [JSON_OUT, json]]) {
    if (!fs.existsSync(p)) bad.push("缺少 " + path.relative(ROOT, p));
    else if (fs.readFileSync(p, "utf-8").replace(/\r\n/g, "\n") !== want) bad.push(path.relative(ROOT, p) + " 与 sandboxSim 实测不一致");
  }
  if (bad.length) {
    console.error("沙盘曲线校验未通过：\n  - " + bad.join("\n  - "));
    process.exit(1);
  }
  const w = data.worlds;
  console.log(
    "沙盘曲线一致（种子 %d · %d 天）：HLR 保持率 %d%% / SM-2 %d%% / Leitner %d%% / DSR %d%%",
    CFG.seed, CFG.days, w.hlr.avgRetention, w.sm2.avgRetention, w.leitner.avgRetention, w.fsrs.avgRetention
  );
} else {
  fs.mkdirSync(path.dirname(SVG_OUT), { recursive: true });
  fs.writeFileSync(SVG_OUT, svg);
  fs.writeFileSync(JSON_OUT, json);
  console.log("已生成 %s（%d 点）与 %s", path.relative(ROOT, SVG_OUT), data.series.length, path.relative(ROOT, JSON_OUT));
}
