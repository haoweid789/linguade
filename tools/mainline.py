#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""全站主线三句话：单一文案源 + 五处引用。

真源是 tools/mainline.json。四处页面用标记块引用（build 写入、check 逐字校验），
第五处是社交分享图 tools/og_image.py 的文案（同一份数据渲染）。

  - 页面标记：<!-- mainline:compact --> … <!-- /mainline:compact -->
              <!-- mainline:steps --> … <!-- /mainline:steps -->
  - 用法：python tools/build.py（同步）、python tools/check.py（校验）
"""
import html
import io
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "mainline.json")

# 五处引用：四处页面标记块 + og_image.py（见 og_image.py 的 mainline_lines()）
TARGETS = [
    ("site/landing.html", "compact"),
    ("site/landing.html", "steps"),
    ("site/result.html", "compact"),
    ("site/methodology.html", "compact"),
]

MARK_RE = r"<!-- mainline:%s -->(.*?)<!-- /mainline:%s -->"


def load():
    with io.open(SRC, encoding="utf-8") as f:
        return json.load(f)


def sentences(data=None):
    data = data or load()
    return ["%s：%s" % (s["tag"], s["text"]) for s in data["steps"]]


def _esc(t):
    return html.escape(t, quote=False)


def compact_html(data=None):
    data = data or load()
    items = "".join(
        '<li><b>%s</b><span>%s</span></li>' % (_esc(s["tag"]), _esc(s["text"]))
        for s in data["steps"]
    )
    return '<ol class="mainline" aria-label="灵光的主线">%s</ol>' % items


def steps_html(data=None):
    data = data or load()
    return "".join(
        '<div class="step rv"><h3>%s · %s</h3><p>%s</p></div>'
        % (_esc(s["tag"]), _esc(s["text"]), _esc(s["detail"]))
        for s in data["steps"]
    )


def render(mode, data=None):
    if mode == "compact":
        return compact_html(data)
    if mode == "steps":
        return steps_html(data)
    raise ValueError("未知的 mainline 模式：%s" % mode)


def _read(path):
    with io.open(path, encoding="utf-8", newline="") as f:
        return f.read().replace("\r\n", "\n")


def _write(path, text):
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def sync(root=ROOT):
    """把真源写进四处标记块，返回被改动的文件列表。"""
    data = load()
    changed = []
    for rel, mode in TARGETS:
        path = os.path.join(root, rel)
        text = _read(path)
        pat = re.compile(MARK_RE % (mode, mode), re.S)
        if not pat.search(text):
            raise SystemExit("缺少 mainline 标记块：%s (%s)" % (rel, mode))
        new = pat.sub(lambda m: "<!-- mainline:%s -->%s<!-- /mainline:%s -->" % (mode, render(mode, data), mode), text, count=1)
        if new != text:
            _write(path, new)
            if rel not in changed:
                changed.append(rel)
    return changed


def verify(root=ROOT):
    """校验四处标记块与真源逐字一致、每句在页面里只出现一次；og_image 文案同源。"""
    data = load()
    errs = []
    for rel, mode in TARGETS:
        path = os.path.join(root, rel)
        text = _read(path)
        pat = re.compile(MARK_RE % (mode, mode), re.S)
        found = pat.findall(text)
        if len(found) != 1:
            errs.append("%s 的 mainline:%s 标记块应为 1 处，实际 %d 处" % (rel, mode, len(found)))
            continue
        want = render(mode, data)
        if found[0] != want:
            errs.append("%s 的 mainline:%s 内容与 tools/mainline.json 不一致（改真源后跑 python tools/build.py）" % (rel, mode))
    # 每句在页面里只能由标记块提供：出现次数应等于该页标记块数，避免另写一份
    per_page = {}
    for rel, _ in TARGETS:
        per_page[rel] = per_page.get(rel, 0) + 1
    for rel in sorted(per_page):
        text = _read(os.path.join(root, rel))
        for s in data["steps"]:
            n = text.count(s["text"])
            if n != per_page[rel]:
                errs.append("%s 里「%s」出现 %d 次（应恰好 %d 次，且全部来自 mainline 标记块）" % (rel, s["text"], n, per_page[rel]))
    # 第五处：社交分享图
    try:
        import og_image
        page = og_image.html()
    except Exception as e:  # pragma: no cover - 生成器坏了要直接暴露
        errs.append("tools/og_image.py 无法渲染文案：%s" % e)
    else:
        for s in data["steps"]:
            if s["text"] not in page:
                errs.append("tools/og_image.py 的分享图文案缺少「%s」" % s["text"])
    return errs
