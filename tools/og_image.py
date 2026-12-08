#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""生成社交分享图 site/og-image.png（1200×630）。

品牌名、Logo 与六维名称都从仓库现有真源取：
  - Logo：site/assets/logo-on-dark.svg（由 tools/build.py 从 site/assets/logo.svg 派生）
  - 文案：本文件内的常量（改品牌口径时与 site/landing.html 的 og:title 一起改）

用法：python tools/og_image.py            # 需要 playwright + chromium（tests/requirements-dev.txt 已含）
产物是位图，受本机中文字体影响；改完文案后重跑并把 site/og-image.png 一并提交，再跑 tools/build.py 复制进 dist。
"""
import io
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGO = os.path.join(ROOT, "site", "assets", "logo-on-dark.svg")
OUT = os.path.join(ROOT, "site", "og-image.png")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mainline  # noqa: E402  主线三句话的唯一真源（tools/mainline.json）

BRAND = "灵光 Lingguang"
TAGLINE = "德语备考自适应学习系统"
HOOK = "15 题，约 4 分钟，摸清你的德语起点"
EXAMS = "TestDaF · DSH · Telc · 歌德"
DIMS = ["词汇", "格与冠词", "动词与时态", "语序", "阅读", "听力"]
SAMPLE = [0.8, 0.6, 0.4, 0.5, 0.75, 0.5]      # 示意形状，不代表任何人的数据


def radar_svg():
    cx, cy, r = 190, 190, 120
    ang = lambda i: -math.pi / 2 + i * math.pi * 2 / len(DIMS)
    pt = lambda i, k: (cx + math.cos(ang(i)) * r * k, cy + math.sin(ang(i)) * r * k)
    poly = lambda k: " ".join("%.1f,%.1f" % pt(i, k) for i in range(len(DIMS)))
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 380 380" width="380" height="380">']
    for k in (0.25, 0.5, 0.75, 1):
        out.append('<polygon points="%s" fill="none" stroke="rgba(255,255,255,.16)" stroke-width="1"/>' % poly(k))
    for i in range(len(DIMS)):
        x, y = pt(i, 1)
        out.append('<line x1="%d" y1="%d" x2="%.1f" y2="%.1f" stroke="rgba(255,255,255,.2)" stroke-width="1"/>' % (cx, cy, x, y))
    shape = " ".join("%.1f,%.1f" % pt(i, v) for i, v in enumerate(SAMPLE))
    out.append('<polygon points="%s" fill="rgba(201,160,90,.22)" stroke="#C9A05A" stroke-width="2.5" stroke-linejoin="round"/>' % shape)
    for i, v in enumerate(SAMPLE):
        x, y = pt(i, v)
        out.append('<circle cx="%.1f" cy="%.1f" r="5" fill="#C9A05A"/>' % (x, y))
    for i, name in enumerate(DIMS):
        x, y = pt(i, 1.22)
        out.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="19" fill="#E9EDF4">%s</text>' % (x, y + 6, name))
    out.append("</svg>")
    return "".join(out)


def mainline_lines():
    """分享图上的三句主线：与页面同一份真源（tools/mainline.json）。"""
    return "".join(
        '<p class="ml"><b>%s</b>%s</p>' % (s["tag"], s["text"]) for s in mainline.load()["steps"]
    )


def html():
    logo = io.open(LOGO, encoding="utf-8").read()
    return """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>
*{box-sizing:border-box;margin:0}
body{width:1200px;height:630px;background:#2C3A55;color:#fff;overflow:hidden;
  font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC","Source Han Sans SC",sans-serif}
.wrap{display:flex;align-items:center;justify-content:space-between;height:100%%;padding:64px 72px;
  background:radial-gradient(900px 520px at 88%% 12%%,rgba(201,160,90,.16),transparent 62%%)}
.brand{display:flex;align-items:center;gap:22px}
.brand svg{width:92px;height:92px;display:block}
.brand b{font-size:58px;font-weight:700;letter-spacing:1px}
.tag{margin-top:26px;font-size:34px;color:#E9EDF4}
.hook{margin-top:34px;font-size:30px;color:#C9A05A;font-weight:700}
.ml{margin-top:12px;font-size:22px;color:#E9EDF4}
.ml b{color:#C9A05A;margin-right:12px;font-weight:700}
.exams{margin-top:18px;font-size:24px;color:rgba(255,255,255,.66)}
.right{flex:none;margin-right:-6px}
</style></head><body><div class="wrap">
<div><div class="brand">%s<b>%s</b></div><p class="tag">%s</p><p class="hook">%s</p>%s<p class="exams">%s</p></div>
<div class="right">%s</div>
</div></body></html>""" % (logo, BRAND, TAGLINE, HOOK, mainline_lines(), EXAMS, radar_svg())


def main():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1200, "height": 630}, device_scale_factor=1)
        page.set_content(html())
        page.wait_for_timeout(200)
        box = page.evaluate("() => ({ w: document.body.scrollWidth, h: document.body.scrollHeight })")
        if box["w"] > 1200 or box["h"] > 630:
            raise SystemExit("分享图内容溢出 1200x630：%s" % box)
        page.screenshot(path=OUT, clip={"x": 0, "y": 0, "width": 1200, "height": 630})
        browser.close()
    print("已生成", OUT, "%d KB" % (os.path.getsize(OUT) // 1024))


if __name__ == "__main__":
    main()
