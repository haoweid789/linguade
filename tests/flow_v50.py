"""flow_v50 · P1 修复回归（2026-11-18）

覆盖：
  1. H6：save() 写失败可感知 —— Store.saveFailed()、横幅出现、updatedAt 不被刷新
  2. H8：云快照默认不上传对话/作文/生词本；打开「同步学习内容」后才上传
"""
import json

from conftest import SEED, goto


def _seed(page, patch):
    page.evaluate("""(p) => {
      const S = window.LD.Store.s;
      Object.assign(S, p);
      window.LD.Store.save();
    }""", patch)


def test_snapshot_excludes_private_content_by_default(page):
    """默认（cfg.syncContent 未开）：对话全文 / 作文 / 面试 / 口语文本不上云（H8）。"""
    _seed(page, {
        "chats": {"aps": [{"sid": "s1", "role": "user", "text": "私密对话"}]},
        "writingDrafts": {"w1": "私密作文草稿"},
        "writingHist": [{"task": "w1", "total": 80, "text": "私密作文正文", "t": 1}],
        "wordbank": [{"id": "b1", "de": "Haus", "ctx": "私密原句"}],
        "interviews": [{"id": "i1", "items": [{"q": "问题", "a": "回答"}]}],
        "speeches": [{"de": "口语原文", "hyp": "识别文本", "t": 1}],
    })
    cloud = page.evaluate("() => window.LD.Store.snapshot()")
    for key in ("chats", "writingDrafts", "writingHist", "wordbank", "interviews", "speeches"):
        assert key not in cloud, "默认快照不应包含 %s（H8）" % key
    # 调度与统计仍在
    for key in ("cards", "fsrs", "log", "daily"):
        assert key in cloud, "快照应保留 %s（调度与统计不受隐私分级影响）" % key


def test_snapshot_includes_private_content_when_opted_in(page):
    """设置里打开「同步学习内容」后，对话/作文才随快照上云。"""
    page.evaluate("""() => {
      const S = window.LD.Store.s;
      S.cfg.syncContent = true;
      S.chats = {"aps": [{"sid": "s1", "role": "user", "text": "私密对话"}]};
      S.writingHist = [{"task": "w1", "total": 80, "text": "作文正文", "t": 1}];
      window.LD.Store.save();
    }""")
    cloud = page.evaluate("() => window.LD.Store.snapshot()")
    assert "chats" in cloud and cloud["chats"]["aps"][0]["text"] == "私密对话"
    assert "writingHist" in cloud
    # 关掉后立即回到默认行为
    page.evaluate("""() => {
      window.LD.Store.s.cfg.syncContent = false;
      window.LD.Store.save();
    }""")
    cloud = page.evaluate("() => window.LD.Store.snapshot()")
    assert "chats" not in cloud and "writingHist" not in cloud


def test_save_failure_is_visible_and_keeps_timestamp(page):
    """写失败：save() 返回 false、saveFailed() 置位、updatedAt 不被推进、横幅出现（H6）。"""
    before = page.evaluate("() => window.LD.Store.s.updatedAt")
    page.evaluate("""() => {
      const real = window.Storage.prototype.setItem;
      window.__realSetItem = real;
      window.Storage.prototype.setItem = function (k, v) {
        if (k === 'lingguang.v1') { throw new Error('QuotaExceededError'); }
        return real.call(this, k, v);
      };
      window.__saveOk = window.LD.Store.save();
    }""")
    ok = page.evaluate("() => window.__saveOk")
    assert ok is False, "save() 应返回 false"

    failed = page.evaluate("() => window.LD.Store.saveFailed()")
    assert failed is True, "saveFailed() 应置位"

    after = page.evaluate("() => window.LD.Store.s.updatedAt")
    assert after == before, "写失败时 updatedAt 不得被推进（否则恢复流程用不上旧副本）"

    banner = page.locator("#saveFailBanner")
    assert banner.count() == 1
    assert banner.is_visible(), "存储写满横幅应出现"

    # 还原 setItem 后横幅应消失
    page.evaluate("""() => {
      window.Storage.prototype.setItem = window.__realSetItem;
      window.LD.Store.save();
    }""")
    assert page.evaluate("() => window.LD.Store.saveFailed()") is False
    assert not page.locator("#saveFailBanner").is_visible(), "写成功后横幅应隐藏"


def test_new_words_still_schedulable_after_fsrs_change(page):
    """FSRS 换成官方 19 参数后，整链路（评分 → due → 队列）仍可用。"""
    goto(page, "vocab")
    r = page.evaluate("""() => {
      const E = window.LD.Engine, S = window.LD.Store;
      E.rate('Haus', 2);
      const c = S.s.fsrs['Haus'];
      return { due: c.due, stability: c.stability, difficulty: c.difficulty,
               inQueue: typeof E.dueCount() === 'number' };
    }""")
    assert r["stability"] > 0 and r["difficulty"] > 0
    assert r["due"] > 0
    assert r["inQueue"] is True