# -*- coding: utf-8 -*-
"""起点摸底题池（site/funnel-pool.js）的机器复核。

放的是「机器能查的」部分：结构唯一性、分层配额、听力署名与录音包一致、
从 src/data/placement-grammar.js 改编的题目是否保持原题干 / 选项 / 答案。
德语正确性与「答案是否唯一」的人工判断记录在
docs/Spec/2026-12-07-灵光整改方案落地/题池复核结论-2026-12-08.md。
"""
import json
import pathlib
import re
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
POOL_JS = ROOT / "site" / "funnel-pool.js"
AUDIO_PACK = ROOT / "dist" / "content-pack-audio.json"

DIMS = {"vocab", "kasus", "verb", "order", "reading", "listening"}
# 题面在改编时做过的一处有意修改（其余 placement 题目必须逐字保持）
STEM_OVERRIDES = {"vb-b1-2": "___ Sie mir bitte helfen?"}
# 有意下调难度的改编（原题 B2 语法点，这里只考其中的语序规则）
DOWNGRADED = {"o-b1-2"}


def _node(code):
    r = subprocess.run(["node", "-e", code], cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def pool():
    return _node(
        'globalThis.window=globalThis;window.LD_FUNNEL_POOL=[];'
        'new Function(require("fs").readFileSync("site/funnel-pool.js","utf-8"))();'
        'console.log(JSON.stringify(window.LD_FUNNEL_POOL));'
    )


def test_pool_items_are_well_formed():
    items = pool()
    assert len(items) == 56
    ids = [x["id"] for x in items]
    assert len(ids) == len(set(ids)), "题号重复"
    stems = [(x.get("q") or " ".join(x.get("tokens") or []), tuple(x.get("opts") or [])) for x in items]
    assert len(stems) == len(set(stems)), "题干与选项完全重复"
    for x in items:
        assert x["dim"] in DIMS, x["id"]
        assert x["why"].strip(), "%s 缺讲解" % x["id"]
        if x["kind"] == "token":
            assert x["dim"] == "verb" and x["lv"] == "A2", "%s 的 5 秒找错只能放在动词与时态 · A2" % x["id"]
            n = len(x["tokens"])
            assert x["bad"] and all(0 <= i < n for i in x["bad"]), x["id"]
            assert x["fix"].split() != x["tokens"], x["id"]
            continue
        opts = x["opts"]
        assert len(opts) >= 3 and len(opts) == len(set(opts)), "%s 选项重复" % x["id"]
        assert 0 <= x["a"] < len(opts), x["id"]
        assert x["kind"] in ("mcq", "audio"), x["id"]


def test_pool_keeps_stratified_quota():
    """每维每难度 ≥3 题：二次摸底排除上次题目后仍抽得满 3/3/3/2/2/2。"""
    items = pool()
    need = {"vocab": ("A1", "A2", "B1"), "kasus": ("A1", "A2", "B1"), "verb": ("A1", "A2", "B1"),
            "order": ("A2", "B1"), "reading": ("A2", "B1"), "listening": ("A1", "A2")}
    count = {}
    for x in items:
        count[(x["dim"], x["lv"])] = count.get((x["dim"], x["lv"]), 0) + 1
    for dim, lvs in need.items():
        for lv in lvs:
            assert count.get((dim, lv), 0) >= 3, "%s/%s 只有 %d 题" % (dim, lv, count.get((dim, lv), 0))


def test_listening_attribution_matches_audio_pack():
    """听力题署名 = 录音里的朗读者真名 + CC BY 4.0，与内容包一致；录音文件在 site/audio。"""
    pack = {x["id"]: x for x in json.loads(AUDIO_PACK.read_text(encoding="utf-8"))["items"]}
    listened = [x for x in pool() if x["kind"] == "audio"]
    assert len(listened) == 8
    for x in listened:
        rec = pack.get(x["id"])
        assert rec, "内容包里没有录音 %s" % x["id"]
        assert rec["audioLicense"] == "CC BY 4.0" and rec["nonCommercial"] is False
        assert x["attrib"] == "录音：Tatoeba #%s · 朗读 %s · CC BY 4.0" % (x["id"], rec["audioBy"]), x["id"]
        assert (ROOT / "site" / x["audio"]).exists(), "缺少录音文件 %s" % x["audio"]


def test_placement_adaptations_keep_stem_and_answer():
    """从 placement-grammar.js 改编的题：题干（除已记录的一处）、选项、答案与原题一致。"""
    data = _node(
        'globalThis.window=globalThis;window.LD_FUNNEL_POOL=[];'
        'new Function(require("fs").readFileSync("site/funnel-pool.js","utf-8"))();'
        'new Function(require("fs").readFileSync("src/data/placement-grammar.js","utf-8"))();'
        'console.log(JSON.stringify({pool:window.LD_FUNNEL_POOL.filter(x=>x.src&&x.src.indexOf("placement")===0),'
        'orig:window.LD_PLACEMENT_GRAMMAR}));'
    )
    used = []
    for x in data["pool"]:
        want = STEM_OVERRIDES.get(x["id"])
        src = next((o for o in data["orig"] if o["q"] == (want or x["q"])), None)
        assert src is not None, "%s 在 placement 题库里找不到对应题干" % x["id"]
        assert x["opts"] == src["opts"], "%s 的选项被改过" % x["id"]
        assert x["a"] == src["a"], "%s 的答案被改过" % x["id"]
        if x["id"] in DOWNGRADED:
            assert src["lv"] == "B2" and x["lv"] == "B1", "%s 应是从 B2 降为 B1 的语序题" % x["id"]
        else:
            assert x["lv"] == src["lv"], "%s 的难度标签与原题不一致" % x["id"]
        used.append(src["q"])
    assert len(data["pool"]) == 11
    assert len(data["orig"]) == 30
    assert len(used) == len(set(used)), "两道题改编自同一道原题"
