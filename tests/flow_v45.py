"""flow_v45 · 单词轮次进度与退出回滚

覆盖：
  1. 自由练习中途退出 → 重进回到第 N 张（以前自由练习完全不落盘）
  2. 轮次带快照：放弃本轮并回滚后，cards 档案与做题前逐字节一致
  3. 无进度时退出面板只给「继续 / 直接离开」，不出现回滚按钮
  4. 保存并退出保留轮次，下次进入继续
  5. 轮次状态不上云（snapshot() 剔除 vocabRound），但保留在本机档案里
"""
from conftest import goto


def _cards(page):
    return page.evaluate("() => JSON.stringify(window.LD.Store.s.cards)")


def _round(page):
    return page.evaluate("() => window.LD.Store.s.vocabRound")


def test_free_practice_resumes_after_leaving(page):
    goto(page, "vocab")
    total = int(page.locator("#leftHint").inner_text().split("/")[1])
    assert total >= 3

    for _ in range(3):
        page.locator("#flipBtn").click()
        page.locator('.rate-btn[data-v="2"]').click()
        page.wait_for_timeout(60)
    assert "已学 3" in page.locator("#leftHint").inner_text()

    rnd = _round(page)
    assert rnd and rnd["idx"] == 3 and rnd["roundId"], "评分后必须写入轮次"
    assert rnd["snapshot"], "首张卡之前应建立快照"

    page.evaluate("() => window.LD.router.go('home')")
    page.wait_for_timeout(300)
    goto(page, "vocab")
    assert "已学 3" in page.locator("#leftHint").inner_text(), "离开后重进应恢复上次进度"
    assert page.locator("#resumeRound").count() == 1, "续做提示应出现"


def test_rollback_restores_card_archive(page):
    goto(page, "vocab")
    before = _cards(page)

    for _ in range(3):
        page.locator("#flipBtn").click()
        page.locator('.rate-btn[data-v="0"]').click()
        page.wait_for_timeout(60)
    assert "已学 3" in page.locator("#leftHint").inner_text()
    assert _cards(page) != before, "评分后档案应已改变"

    page.locator("#exitRound").click()
    page.wait_for_timeout(150)
    assert page.locator("#exitRollback").count() == 1, "本轮有快照时应给回滚按钮"
    page.locator("#exitRollback").click()
    page.wait_for_timeout(350)

    assert "已学 0" in page.locator("#leftHint").inner_text(), "回滚后进度归零"
    assert _round(page) is None, "回滚后轮次状态应清空"
    assert _cards(page) == before, "回滚后卡片档案应与做题前逐字节一致"


def test_exit_panel_without_progress_has_no_rollback(page):
    goto(page, "vocab")
    page.locator("#exitRound").click()
    page.wait_for_timeout(150)
    assert page.locator("#exitRollback").count() == 0, "没有作答记录时不该出现回滚"
    assert page.locator("#exitStay").count() == 1
    assert page.locator("#exitLeave").count() == 1
    page.locator("#exitStay").click()
    page.wait_for_timeout(120)


def test_save_and_exit_keeps_round(page):
    goto(page, "vocab")
    for _ in range(2):
        page.locator("#flipBtn").click()
        page.locator('.rate-btn[data-v="3"]').click()
        page.wait_for_timeout(60)

    page.locator("#exitRound").click()
    page.wait_for_timeout(150)
    page.locator("#exitSave").click()
    page.wait_for_timeout(300)

    rnd = _round(page)
    assert rnd and rnd["idx"] == 2, "保存并退出必须保留轮次进度"

    page.evaluate("() => window.LD.router.go('home')")
    page.wait_for_timeout(250)
    goto(page, "vocab")
    assert "已学 2" in page.locator("#leftHint").inner_text(), "下次进入应继续同一轮"


def test_round_excluded_from_cloud_snapshot_but_kept_local(page):
    goto(page, "vocab")
    page.locator("#flipBtn").click()
    page.locator('.rate-btn[data-v="2"]').click()
    page.wait_for_timeout(80)

    cloud = page.evaluate("() => window.LD.Store.snapshot()")
    assert "vocabRound" not in cloud, "轮次走 /api/sync/round，不该混进全量快照"

    raw = page.evaluate("() => JSON.parse(localStorage.getItem('lingguang.v1') || '{}')")
    assert raw.get("vocabRound"), "轮次要留在本机档案里，刷新才能续做"