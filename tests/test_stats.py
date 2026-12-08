# -*- coding: utf-8 -*-
"""站点规模数字的单一真源（tools/stats.json）守护。

页面（落地页 / 方法页 / index / README）里的 21 / 6423 / 80 / 660 / 0 必须与真源一致；
真源里的 tests 必须等于 pytest 实际收集数——加删用例后要改真源再同步页面。
"""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _stats():
    if str(ROOT / "tools") not in sys.path:
        sys.path.insert(0, str(ROOT / "tools"))
    spec = importlib.util.spec_from_file_location("stats_guard", ROOT / "tools" / "stats.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_pages_match_stats_source():
    """页面数字与 tools/stats.json 一致（手改页面数字会红）"""
    stats = _stats()
    bad = stats.verify_pages()
    assert not bad, "页面数字与真源不一致：\n  - " + "\n  - ".join(bad)


def test_stats_tests_equals_collected():
    """真源里的 tests 必须等于 pytest 实际收集数"""
    stats = _stats()
    bad = stats.verify_tests()
    assert not bad, "\n  - ".join(bad)
