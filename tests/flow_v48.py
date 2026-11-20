"""flow_v48 · 竞品借鉴整合：全真模考按考试组卷 + 官方真题资源定位

覆盖：五考试可选；切考试后时长来自 exam-plan；非 TestDaF 走百分制报告且无 TDN；
资料库按考试族自动定位；默认 TestDaF 的 TDN 口径与历史写入不变。
"""
from conftest import goto


def test_mockexam_exam_selector(page, errors):
    """组卷选择器列出五个受支持考试，默认 TestDaF"""
    goto(page, "mockexam")
    sel = page.locator("#mxExam")
    assert sel.count() == 1
    opts = sel.locator("option").evaluate_all("els => els.map(e => e.value)")
    assert opts == ["TESTDAF", "GOETHE_B1", "GOETHE_B2", "TELC_B1", "OSD"]
    assert sel.input_value() == "TESTDAF"
    assert errors == []


def test_mockexam_testdaf_timing_from_plan(page, errors):
    """TestDaF 时长取自 exam-plan（口语 35′，修正旧硬编码 30′）"""
    goto(page, "mockexam")
    mins = page.locator(".mx-section em").all_inner_texts()
    assert mins == ["60 分钟", "40 分钟", "60 分钟", "35 分钟"], mins
    assert errors == []


def test_mockexam_goethe_b1_timing_and_report(page, errors):
    """切 GOETHE_B1：时长 65/40/60/15，报告百分制、不出现 TDN，官方及格口径可见"""
    goto(page, "mockexam")
    page.locator("#mxExam").select_option("GOETHE_B1")
    page.wait_for_timeout(200)

    mins = page.locator(".mx-section em").all_inner_texts()
    assert mins == ["65 分钟", "40 分钟", "60 分钟", "15 分钟"], mins

    # 官方资料区自动定位到歌德学院
    focus = page.locator('.er-chip[data-cat="歌德学院"]')
    assert "on" in (focus.get_attribute("class") or "")
    assert "当前组卷考试" in page.locator("#mxResDetails > .hint").first.inner_text()

    page.locator("#mxStart").click()
    page.wait_for_timeout(200)
    for _ in range(4):
        page.locator("#mxSkip").click()
        page.wait_for_timeout(180)

    view = page.locator("#view").inner_text()
    assert "模考报告" in view
    assert "平均" in view and "TDN" not in view, view[:400]
    assert "官方及格口径" in view

    rec = page.evaluate("() => window.LD.Store.s.mockexams[0]")
    assert rec["examId"] == "GOETHE_B1"
    assert rec["overall"] >= 0
    assert errors == []


def test_mockexam_testdaf_default_tdn_unchanged(page, errors):
    """默认 TestDaF 仍输出 TDN 报告、历史带 examId 且 TDN 字段保留"""
    goto(page, "mockexam")
    page.locator("#mxStart").click()
    page.wait_for_timeout(200)
    for _ in range(4):
        page.locator("#mxSkip").click()
        page.wait_for_timeout(180)

    view = page.locator("#view").inner_text()
    assert "模考报告" in view and "TDN" in view
    rec = page.evaluate("() => window.LD.Store.s.mockexams[0]")
    assert rec["examId"] == "TESTDAF"
    assert set(["lesen", "hoeren", "schreiben", "sprechen"]).issubset(rec["tdn"].keys())
    assert errors == []
