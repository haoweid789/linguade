# -*- coding: utf-8 -*-
"""flow_v55 · 功能闭环回归（2026-11-21）

覆盖 3.30.0 接线：
  1. 错题闭环：真题库有答案键的题答错 → 错题本新增「真题」条目；无键题答错不进
  2. 轮次云同步：roundSave → 去抖 2.5s 后 POST /api/sync/round
  3. 轮次云同步：pullRoundFromCloud 只采纳比本机新的服务端轮次
"""
import json

from conftest import goto, view_html

# ---------- 真题库 mock ----------

DETAIL_MD = """## 【试卷】x.pdf

1. Das Hotel liegt direkt am Strand.
  □ Richtig □ Falsch

2. Ich ______ müde.

## 【答案】a

Aufgabe 1    +
"""

DETAIL_JSON = {"ok": True, "id": "DE-0001", "cat": "01_歌德学院", "exam": "Goethe B1", "level": "B1",
               "title": "Modellsatz", "items": 66, "pages": 52, "org": "Goethe-Institut",
               "url": "https://www.goethe.de/x.pdf", "rights": "© Goethe-Institut", "text": DETAIL_MD}

INDEX_JSON = {"ok": True, "count": 1, "cats": ["01_歌德学院"],
              "items": [{"id": "DE-0001", "cat": "01_歌德学院", "exam": "Goethe B1", "level": "B1",
                         "title": "Modellsatz", "items": 66, "pages": 52, "org": "Goethe-Institut",
                         "file": "01_歌德学院/DE-0001.md", "chars": 1000}]}


def _mock_backend(page, posts=None):
    def handler(route):
        url = route.request.url
        if url.endswith("/api/exam-text"):
            route.fulfill(status=200, json=INDEX_JSON)
        elif "/api/exam-text/DE-0001" in url:
            route.fulfill(status=200, json=DETAIL_JSON)
        elif "/api/sync/round" in url:
            if posts is not None and route.request.method == "POST":
                posts.append(json.loads(route.request.post_data or "{}"))
            route.fulfill(status=200, json={"ok": True, "open_id": "x", "round_id": "r1"})
        else:
            route.fulfill(status=404, json={"detail": "not found"})
    page.route("**/api/**", handler)


def test_examtext_wrong_answer_enters_wrongbook(page):
    """Q1（有答案键）答错进错题本；Q2（无键）不产生错题条目。"""
    _mock_backend(page)
    page.evaluate("() => { window.LD.Store.s.cfg.backend = 'http://127.0.0.1:1'; }")
    goto(page, "examtext")
    page.wait_for_timeout(800)
    page.locator("#exList [data-open]").first.click()
    page.wait_for_timeout(1200)
    assert "题目练习" in view_html(page)
    # Q1：故意点错（答案 + → richtig；点 Falsch）
    page.locator("#exOpts [data-i]").nth(1).click()
    page.wait_for_timeout(400)
    assert "✕" in view_html(page), "应显示答错反馈"
    wrong = page.evaluate("() => window.LD.Store.s.wrong")
    assert len(wrong) == 1, "有答案键的错题应进错题本：%s" % wrong
    assert wrong[0]["module"] == "真题库"
    assert "第 1 题" in wrong[0]["wrong"]
    assert "richtig" in wrong[0]["right"].lower()
    # Q2 无键：填空任意作答（判分口径 fold 相等或包含）——输入正确答案才算对，输入别的判错但不进错题本
    page.locator("#exNext").click()
    page.wait_for_timeout(300)
    page.fill("#exGap", "xyz-falsch")
    page.locator("#exGapBtn").click()
    page.wait_for_timeout(300)
    wrong2 = page.evaluate("() => window.LD.Store.s.wrong")
    assert len(wrong2) == 1, "无答案键的题不得进错题本：%s" % wrong2


def test_round_save_pushes_to_cloud(page):
    """roundSave 后 2.5s 去抖推送一次 /api/sync/round，载荷带 open_id/round_id/payload。"""
    posts = []
    _mock_backend(page, posts)
    page.evaluate("""() => {
      window.LD.Store.s.cfg.backend = 'http://127.0.0.1:1';
      window.LD.Store.s.open_id = 'ld-test-device-0001';
      window.LD.Store.roundBegin('task-r1', 'vocab', { idx: 0 });
      window.LD.Store.roundSave({ idx: 1 });
    }""")
    page.wait_for_timeout(3200)   # 去抖 2.5s + 余量
    assert len(posts) == 1, "去抖后应恰好推送一次：%d" % len(posts)
    body = posts[0]
    assert body["open_id"] == "ld-test-device-0001"
    assert body["round_id"] == "task-r1"
    assert body["module"] == "vocab"
    assert body["payload"]["idx"] == 1


def test_pull_round_adopts_only_newer_server_state(page):
    """服务端轮次比本机新 → 采纳；比本机旧 → 保留本机。"""
    _mock_backend(page)
    page.evaluate("""() => {
      window.LD.Store.s.cfg.backend = 'http://127.0.0.1:1';
      window.LD.Store.s.open_id = 'ld-test-device-0001';
      window.LD.Store.roundBegin('local-r1', 'vocab', { idx: 2 });
      window.LD.Store.roundSave({ idx: 2 });
    }""")
    # 服务端 at 更新 → 采纳
    page.evaluate("""() => {
      const oldFetch = window.fetch;
      window.__origFetch = oldFetch;
      window.fetch = (url, opt) => {
        if (String(url).includes('/api/sync/round?')) {
          return Promise.resolve(new Response(JSON.stringify({
            ok: true, open_id: 'x', round_id: 'cloud-r1', module: 'vocab',
            payload: { roundId: 'cloud-r1', module: 'vocab', at: Date.now() + 60000, idx: 9,
                       queue: ['Haus','Buch','Zeit','Wort','Tag','Nacht','Kind','Frau','Mann','Auto'] }
          }), { status: 200 }));
        }
        return oldFetch(url, opt);
      };
    }""")
    got = page.evaluate("() => window.LD.Store.pullRoundFromCloud('vocab')")
    assert got and got["idx"] == 9, "服务端更新时应采纳云端轮次：%s" % got
    # 本机更新 → 不采纳
    page.evaluate("""() => {
      window.LD.Store.roundBegin('local-r2', 'vocab', { idx: 5, at: Date.now() + 120000 });
      window.fetch = window.__origFetch;
      window.fetch = (url, opt) => {
        if (String(url).includes('/api/sync/round?')) {
          return Promise.resolve(new Response(JSON.stringify({
            ok: true, open_id: 'x', round_id: 'cloud-old', module: 'vocab',
            payload: { roundId: 'cloud-old', module: 'vocab', at: 1, idx: 0 }
          }), { status: 200 }));
        }
        return window.__origFetch(url, opt);
      };
    }""")
    got2 = page.evaluate("() => window.LD.Store.pullRoundFromCloud('vocab')")
    assert got2["roundId"] == "local-r2", "本机更新时应保留本机：%s" % got2
