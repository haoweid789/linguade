# -*- coding: utf-8 -*-
"""第 6 项：全站主线三句话 —— 一份文案源，五处引用。

真源 tools/mainline.json；四处页面用标记块引用（build 写入 / check 逐字校验），
第五处是社交分享图 tools/og_image.py。手改任何一处都应被 check 抓住。
"""
import io
import json
import os
import shutil
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import mainline  # noqa: E402
import og_image  # noqa: E402

PAGES = ["site/landing.html", "site/result.html", "site/methodology.html"]


def _read(rel):
    with io.open(os.path.join(ROOT, rel), encoding="utf-8", newline="") as f:
        return f.read().replace("\r\n", "\n")


def test_verify_passes_on_repo():
    """四处标记块与真源一致，分享图文案同源"""
    assert mainline.verify(ROOT) == []


def test_source_has_three_ordered_steps():
    data = mainline.load()
    assert [s["tag"] for s in data["steps"]] == ["先摸底", "再归因", "后复习"]
    for s in data["steps"]:
        assert s["text"].strip() and s["detail"].strip()


def test_five_surfaces_carry_the_same_sentences():
    """Hero 下方 / 怎么开始 / 结果页顶部 / 方法页开头 / og 分享图，五处同一份文案"""
    sentences = mainline.sentences()
    landing = _read("site/landing.html")
    hero = landing[landing.index("<!-- mainline:compact -->"):landing.index("<!-- /mainline:compact -->")]
    for s in sentences:
        assert s.split("：", 1)[1] in hero, "Hero 下方缺少：%s" % s
    how = landing[landing.index("<!-- mainline:steps -->"):landing.index("<!-- /mainline:steps -->")]
    for s in mainline.load()["steps"]:
        assert s["text"] in how and s["detail"][:12] in how, "怎么开始 section 缺少：%s" % s["tag"]
    for rel in ("site/result.html", "site/methodology.html"):
        text = _read(rel)
        blk = text[text.index("<!-- mainline:compact -->"):text.index("<!-- /mainline:compact -->")]
        for s in sentences:
            assert s.split("：", 1)[1] in blk, "%s 缺少：%s" % (rel, s)
    page = og_image.html()
    for s in mainline.load()["steps"]:
        assert s["tag"] in page and s["text"] in page, "分享图缺少：%s" % s["tag"]


def test_check_catches_hand_edited_page(tmp_path, monkeypatch):
    """手改页面里的三句话 → check 必须报错（而不是静默通过）"""
    for rel in PAGES:
        dst = tmp_path / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(os.path.join(ROOT, rel), dst)
    shutil.copyfile(os.path.join(ROOT, "tools", "mainline.json"), tmp_path / "mainline.json")
    monkeypatch.setattr(mainline, "SRC", str(tmp_path / "mainline.json"))
    assert mainline.verify(str(tmp_path)) == []
    p = tmp_path / "site" / "result.html"
    text = p.read_text(encoding="utf-8")
    p.write_text(text.replace("错题落到具体规则，不只是给答案", "错题只给答案"), encoding="utf-8")
    errs = mainline.verify(str(tmp_path))
    assert any("result.html" in e for e in errs), errs


def test_build_sync_is_idempotent():
    """再跑一次同步不应产生任何改动（页面已与真源一致）"""
    assert mainline.sync(ROOT) == []
