# -*- coding: utf-8 -*-
"""算法取名与调度口径的全站一致性（2026-12-08 P1-3）。

事实（来自代码）：
  - 生产默认调度是 FSRS-5（src/core/srs.js，19 参数默认档），HLR 做濒危兜底，SM-2 旧卡只读兼容；
  - 算法沙盘对照的四套是 HLR / SM-2 / Leitner / DSR（教学简化），DSR 不是 FSRS；
  - BKT 只做知识追踪，不决定复习间隔。
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_algorithm_copy_is_consistent_across_site_and_readme():
    landing = _read("site/landing.html")
    assert "FSRS-5 / HLR / BKT" in landing, "落地页信任条应写 FSRS-5 / HLR / BKT"
    assert "看算法细节与语料许可（FSRS-5 / HLR / BKT）" in landing

    meth = _read("site/methodology.html")
    assert "生产默认调度是 FSRS-5" in meth
    assert "BKT 是知识追踪，只决定「练什么」，不决定复习间隔" in meth
    assert "DSR（沙盘对照）" in meth and "不是本项目的 FSRS-5" in meth
    assert "SM-2 的旧卡片只读兼容" in meth

    sandbox = _read("src/modules/sandbox.js")
    assert "生产默认调度是 FSRS-5" in sandbox
    assert "教学简化对照" in sandbox

    readme = _read("README.md")
    assert "**调度口径**" in readme and "DSR 教学简化实现，不是 FSRS" in readme
    assert "HLR / SM-2 / Leitner / DSR（教学简化）" in readme

    srs = _read("src/core/srs.js")
    assert "FSRS-5" in srs and "19 参数默认档" in srs
