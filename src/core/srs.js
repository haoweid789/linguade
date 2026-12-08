/* Lingguang · B2 FSRS 调度器（src/core/srs.js）
 * FSRS-5 数学（open-spaced-repetition 公开公式自研实现，MIT；不引 npm——前端无构建链）。
 * rating 4 档与现有词卡评分按钮对齐：0 again / 1 hard / 2 good / 3 easy
 *   —— 内部映射到官方 Grade G = rating + 1（1 Again / 2 Hard / 3 Good / 4 Easy）。
 * 19 参数默认档案 = FSRS-5 官方默认值（open-spaced-repetition wiki《The Algorithm》）。
 * 调度为纯函数：next(card, rating, now, opts) 不改 state，由调用方落盘。
 *
 * 2026-11-18 修复 H7：此前实现自称"FSRS-4.5 21 参数"，但 4.5 只有 17 个参数（21 是 FSRS-6），
 * 且稳定度增长用 w17（官方语义是"同日复习"参数）、难度均值回归到常数 5、目标保持率写死 0.9。
 * 现按 FSRS-5 官方公式实现：初始 S/D、成功/遗忘两支稳定度、难度线性阻尼 + 均值回归到 D0(4)、
 * 同日复习分支，并把 cfg.retention 透传进间隔计算。 */
(function () {
  const LD = (window.LD = window.LD || {});

  /* FSRS-5 默认参数（open-spaced-repetition/awesome-fsrs wiki，The Algorithm → FSRS-5） */
  const DEFAULT_W = [
    0.40255, 1.18385, 3.173, 15.69105, 7.1949, 0.5345, 1.4604, 0.0046, 1.54575,
    0.1192, 1.01925, 1.9395, 0.11, 0.29605, 2.2698, 0.2315, 2.9898,
    0.51655, 0.6621
  ];
  const DECAY = -0.5;                       /* FSRS-4.5 起固定的遗忘曲线形状（FSRS-5 沿用） */
  const FACTOR = Math.pow(0.9, 1 / DECAY) - 1;   /* = 19/81，保证 R(S,S)=0.9 */
  const DAY = 86400000;
  const S_MIN = 0.1, S_MAX = 36500, D_MIN = 1, D_MAX = 10;

  const KINDS = ["word", "sentence", "character", "grammar", "item", "group", "quick"];
  /* 粒度档案：首版全部用默认参数；可按粒度分别校准 */
  const kindProfiles = {};
  KINDS.forEach(k => { kindProfiles[k] = { w: DEFAULT_W.slice() }; });

  function profileOf(kind) {
    return kindProfiles[kind] || kindProfiles.word;
  }

  /* 初始档案：未练过的对象 */
  function initCard(kind) {
    return { kind: kind || "word", stability: 0, difficulty: 0, reps: 0, lapses: 0, last: 0, due: 0 };
  }

  /* 回忆概率：R = (1 + FACTOR·t/S)^DECAY
     t=0 → 1；t=S → 0.9（S 即 90% 保持率时刻） */
  function recall(stability, elapsedDays) {
    if (!stability || stability <= 0) return 0;
    const t = Math.max(0, elapsedDays);
    return Math.pow(1 + FACTOR * t / stability, DECAY);
  }

  /* 间隔（天）：由目标保持率 r 反推 I(r,S) = S/FACTOR · (r^(1/DECAY) − 1) */
  function interval(stability, desiredR) {
    if (!stability || stability <= 0) return 0.5;
    const R = Math.min(0.99, Math.max(0.5, desiredR == null ? 0.9 : desiredR));
    return Math.max(0.5, stability / FACTOR * (Math.pow(R, 1 / DECAY) - 1));
  }

  /* 初始难度 D0(G) = w4 − e^{w5·(G−1)} + 1（G = 1..4，越简单的评分起点难度越低） */
  function initialDifficulty(w, g) {
    return Math.min(D_MAX, Math.max(D_MIN, w[4] - Math.exp(w[5] * (g - 1)) + 1));
  }

  /* 首评初始化：rating 0..3 → (S0 = w[G−1], D0(G))。
     保留导出：tests/test_srs.py 断言 again < hard < good < easy。 */
  function initFromRating(w, rating) {
    const g = Math.max(1, Math.min(4, (rating | 0) + 1));
    const S0 = w[g - 1];
    return { S: Math.max(S_MIN, S0), D: initialDifficulty(w, g) };
  }

  /* 难度更新（FSRS-5）：ΔD = −w6·(G−3)；线性阻尼 D* = D + ΔD·(10−D)/9；
     均值回归 D' = w7·D0(4) + (1−w7)·D*。回归目标是 D0(4)（Easy 的初始难度），不是常数。 */
  function nextDifficulty(w, d, g) {
    const dd = -w[6] * (g - 3);
    const dStar = d + dd * (D_MAX - d) / 9;
    const d0Easy = initialDifficulty(w, 4);
    return Math.min(D_MAX, Math.max(D_MIN, w[7] * d0Easy + (1 - w[7]) * dStar));
  }

  /* 成功（G ≥ 2）后的稳定度：
     S' = S·(1 + e^{w8}·(11−D)·S^{−w9}·(e^{w10(1−R)}−1)·w15^{Hard}·w16^{Easy}) */
  function stabilityAfterSuccess(w, s, d, r, elapsedDays) {
    const recallNow = recall(s, elapsedDays);
    const hardFactor = r === 1 ? w[15] : 1;      /* Hard 增益打折 */
    const easyBonus = r === 3 ? w[16] : 1;       /* Easy 增益加成 */
    const sinc = Math.exp(w[8]) * (11 - d) * Math.pow(s, -w[9])
      * (Math.exp(w[10] * (1 - recallNow)) - 1) * hardFactor * easyBonus;
    return Math.min(S_MAX, Math.max(S_MIN, s * (1 + sinc)));
  }

  /* 遗忘（G = 1）后的稳定度：S' = min(w11·D^{−w12}·((S+1)^{w13}−1)·e^{w14(1−R)}, S)
     上限取当前 S（enableShortTerm 关闭时的 C = S），保证遗忘不会反而更牢。 */
  function stabilityAfterFailure(w, s, d, elapsedDays) {
    const recallNow = recall(s, elapsedDays);
    const sf = w[11] * Math.pow(d, -w[12]) * (Math.pow(s + 1, w[13]) - 1)
      * Math.exp(w[14] * (1 - recallNow));
    return Math.min(S_MAX, Math.max(S_MIN, Math.min(sf, s)));
  }

  /* 设计意图：Srs 是纯函数内核——只读卡片与评分算出新卡片，不碰 Store，持久化由调用方负责。 */
  /* 核心更新（纯函数）：card → rating → newCard
     opts.retention：目标保持率（0.5–0.99），缺省 0.9。 */
  function next(card, rating, now, opts) {
    const kind = card.kind || "word";
    const w = profileOf(kind).w;
    const t = now == null ? Date.now() : now;
    const c = Object.assign({}, card);
    const r = Math.max(0, Math.min(3, rating | 0));
    const g = r + 1;                          /* 官方 Grade：1 Again / 2 Hard / 3 Good / 4 Easy */
    const desiredR = Math.min(0.99, Math.max(0.5,
      (opts && Number.isFinite(+opts.retention) ? +opts.retention : 0.9)));

    if (!c.reps) {
      /* 首评：S0 = w[G−1]，D0(G)。不再叠加遗忘衰减（旧实现对新卡 Again 二次打折）。 */
      const init = initFromRating(w, r);
      c.stability = init.S;
      c.difficulty = init.D;
      if (r === 0) c.lapses = (c.lapses || 0) + 1;   /* 首评即 Again 也计一次遗忘 */
    } else {
      const elapsedDays = Math.max(0, (t - (c.last || t)) / DAY);
      const sameDay = elapsedDays < 1;

      /* 难度：每次复习都更新（与 py-fsrs / Anki 一致） */
      c.difficulty = nextDifficulty(w, c.difficulty, g);

      if (sameDay) {
        /* 同日复习（FSRS-5 short-term）：S' = S·e^{w17·(G−3+w18)}，只更新稳定度 */
        c.stability = Math.min(S_MAX, Math.max(S_MIN,
          c.stability * Math.exp(w[17] * (g - 3 + w[18]))));
      } else if (g === 1) {
        c.stability = stabilityAfterFailure(w, c.stability, c.difficulty, elapsedDays);
      } else {
        c.stability = stabilityAfterSuccess(w, c.stability, c.difficulty, r, elapsedDays);
      }
      /* lapses 统计非首评的 Again（首评即 Again 也计，见上面首评分支） */
      if (g === 1) c.lapses = (c.lapses || 0) + 1;
    }

    if (r === 0) {
      c.due = t + 60 * 1000;                  /* 当天重来（调度器约定：1 分钟后再现） */
    } else {
      const ivDays = interval(c.stability, desiredR);
      c.due = t + Math.min(365, ivDays) * DAY;   /* 间隔上限 365 天 */
    }
    c.reps = (c.reps || 0) + 1;
    c.last = t;
    c.kind = kind;
    return c;
  }

  /* 当前回忆概率（0–1）：未练过 → 0 */
  function cardRecall(card, now) {
    if (!card || !card.last || !card.stability) return 0;
    return recall(card.stability, Math.max(0, (now - card.last) / DAY));
  }

  const Srs = {
    RATING: { again: 0, hard: 1, good: 2, easy: 3 },
    DEFAULT_W, DECAY, FACTOR, KINDS, kindProfiles,
    profileOf, initCard, initFromRating, initialDifficulty, nextDifficulty,
    next, recall, interval, cardRecall,
  };
  LD.Srs = Srs;
})();