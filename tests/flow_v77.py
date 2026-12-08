# -*- coding: utf-8 -*-
"""2026-12-08 收尾：落地页两处增补（写/说/拍、算法沙盘）回归。

  - 「写 / 说 / 拍」区块：三种输入的具体能力（规则归因 / 音素对齐 / 拍照转录进错题本）与离线降级说明
  - 「算法沙盘」区块：四曲线图由 src/engine.js 的 sandboxSim 实测生成，数字与快照一致且未过期
  - 两处不引入任何外部请求；窄屏 320px 无横向溢出
"""
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
LANDING = ROOT / "site" / "landing.html"
METRICS = ROOT / "site" / "assets" / "sandbox-curves.json"


def _html():
    return LANDING.read_text(encoding="utf-8")


def _block(anchor):
    html = _html()
    start = html.index(anchor)
    nxt = html.find("<section", start + 10)
    return html[start:] if nxt < 0 else html[start:nxt]


def test_input_section_describes_three_modes():
    """「写 / 说 / 拍」三条能力都写全，且如实说明说/拍依赖后端"""
    blk = _block('id="input"')
    for kw in ("句子错在哪条规则", "哪个音发错了", "纸上练习也能进系统"):
        assert kw in blk, "缺少能力标题：%s" % kw
    for kw in ("完成时助动词", "音素对齐", "错题本", "识别转录"):
        assert kw in blk, "缺少具体机制：%s" % kw
    assert "不作官方判分" in blk, "音素对齐必须写明是辅助反馈，不是官方判分"
    assert "离线" in blk and "不可用" in blk, "必须写明后端不可用时的降级提示"


def test_sandbox_numbers_match_engine_snapshot():
    """沙盘区块的数字来自 sandboxSim 快照，且快照与当前引擎一致（不许手改图 / 手写数字）"""
    r = subprocess.run(["node", "tools/sandbox_curves.mjs", "--check"], cwd=str(ROOT),
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, "曲线与引擎不一致：%s%s" % (r.stdout, r.stderr)

    metrics = json.loads(METRICS.read_text(encoding="utf-8"))["metrics"]
    rows = re.findall(r'<div class="sbx-row">(.*?)</div>', _html(), re.S)
    labels = {"hlr": "HLR", "sm2": "SM-2", "leitner": "Leitner", "fsrs": "DSR"}
    for key, label in labels.items():
        row = next((x for x in rows if label in re.sub(r"<[^>]+>", " ", x)), None)
        assert row is not None, "落地页缺少 %s 的实测行" % label
        text = re.sub(r"<[^>]+>", " ", row)
        m = metrics[key]
        assert "保持率 %d%%" % m["avgRetention"] in text, "%s 保持率与快照不符" % label
        assert "遗忘事故 %d%%" % m["lapseRate"] in text, "%s 遗忘事故与快照不符" % label
        assert "复习 {:,} 次".format(m["total"]) in text, "%s 复习量与快照不符" % label


def test_landing_new_sections_use_local_assets_only():
    """新增区块只用本地资源：不引入 http(s) 请求，曲线图在 dist 中与 site 一致"""
    html = _html()
    tags = re.findall(r"<(?:img|script|link)[^>]*>", html)
    refs = []
    for tag in tags:
        if 'rel="canonical"' in tag:
            continue
        m = re.search(r'(?:src|href)="([^"]+)"', tag)
        if m:
            refs.append(m.group(1))
    remote = [r for r in refs if re.match(r"https?://|//", r)]
    assert not remote, "落地页出现外部资源引用：%s" % remote
    assert 'src="assets/sandbox-curves.svg"' in html
    site_svg = ROOT / "site" / "assets" / "sandbox-curves.svg"
    dist_svg = ROOT / "dist" / "assets" / "sandbox-curves.svg"
    assert dist_svg.exists(), "dist 缺少沙盘曲线图（先跑 tools/build.py）"
    assert site_svg.read_bytes() == dist_svg.read_bytes(), "dist 的曲线图不是最新构建"


def test_landing_new_sections_fit_320px(page, site_url):
    """320px 窄屏：两区块无横向溢出，图片不超出容器，小卡片竖排"""
    page.set_viewport_size({"width": 320, "height": 720})
    page.goto(site_url + "/site/landing.html", wait_until="load")
    page.evaluate("document.querySelectorAll('.rv').forEach(e=>e.classList.add('in'))")
    page.wait_for_timeout(200)
    overflow = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert overflow <= 0, "320px 出现横向溢出：%d px" % overflow
    widths = page.evaluate("""() => [...document.querySelectorAll('#input .inp')].map(c => {
        const r = c.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.width)];
    })""")
    assert len(widths) == 3 and all(w[1] <= 320 for w in widths), widths
    img = page.evaluate("""() => { const i = document.querySelector('#sandbox .sbx-fig img'); const r = i.getBoundingClientRect();
        const p = i.parentElement.getBoundingClientRect(); return [Math.round(r.width), Math.round(p.width)]; }""")
    assert img[0] > 0 and img[0] <= img[1], "沙盘曲线图在窄屏超出容器：%s" % img
