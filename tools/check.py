"""Lingguang · 工程一致性校验（零依赖，仅用标准库）

检查项：
  1) 每个模块文件都含 window.LD.define("<文件名>", ...) 且带元数据 group / order
  2) index.html 的模块脚本段与 src/modules 目录一一对应，且顺序与 order 排序一致
  3) index.html 与 dist/index.html 无「外部资源引用」，且 <script> 开闭配对
  4) Logo 单一真源：派生图标与 site/assets/logo.svg 推导结果一致，金点在右上，页面不再内联手写 Logo

用法：python tools/check.py   （返回码 0 通过 / 1 失败）
"""
import os
import re
import sys
import io
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD_DIR = os.path.join(ROOT, "src", "modules")
INDEX = os.path.join(ROOT, "index.html")
MOD_BLOCK = re.compile(r"<!--modules:start-->([\s\S]*?)<!--modules:end-->")

# 以协议、协议相对或根路径开头即视为外部资源；data: 是内联内容，不产生网络请求
EXTERNAL_RE = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//|/)")


def read(p):
    return io.open(p, encoding="utf-8").read()


def module_files():
    return sorted(f[:-3] for f in os.listdir(MOD_DIR) if f.endswith(".js"))


def meta_body(name):
    m = re.search(r"Object\.assign\(Mod,\s*\{([^}]*)\}\)", read(os.path.join(MOD_DIR, name + ".js")))
    return m.group(1) if m else None


def order_of(name):
    body = meta_body(name)
    m = re.search(r"\border:\s*(\d+)", body) if body else None
    return int(m.group(1)) if m else None


def index_module_order():
    html = read(INDEX)
    blk = MOD_BLOCK.search(html)
    body = blk.group(1) if blk else html
    return re.findall(r'src="src/modules/([\w.-]+)\.js"', body)


def external_refs(html):
    refs = re.findall(r'<(?:script|link|img)\b[^>]*\b(?:src|href)="([^"]+)"', html)
    return sorted({r for r in refs if EXTERNAL_RE.match(r) and not r.startswith("data:")})


SITE_PAGES = ("landing.html", "diagnostic.html", "result.html", "methodology.html")


SANDBOX_ALGO_LABELS = (("hlr", "HLR"), ("sm2", "SM-2"), ("leitner", "Leitner"), ("fsrs", "DSR"))


def _pairs(errs):
    site = os.path.join(ROOT, "site", "assets", "sandbox-curves.json")
    if not os.path.exists(site):
        errs.append("缺少 site/assets/sandbox-curves.json（先跑 node tools/sandbox_curves.mjs）")
        return {}
    try:
        return json.loads(read(site))["metrics"]
    except (ValueError, KeyError):
        errs.append("site/assets/sandbox-curves.json 结构不对（应有 metrics）")
        return {}


def check_landing(errs):
    """第八节之外的两处增补（2026-12-08）：写/说/拍区块、算法沙盘区块 + 曲线图。"""
    html = read(os.path.join(ROOT, "site", "landing.html"))
    for anchor, needs in (('id="input"', ("写", "说", "拍", "音素", "错题本")),
                          ('id="sandbox"', ("assets/sandbox-curves.svg", "sandboxSim"))):
        if anchor not in html:
            errs.append("site/landing.html 缺少 %s 区块" % anchor)
            continue
        block = html[html.index(anchor):]
        nxt = block.find("<section", 10)
        if nxt > 0:
            block = block[:nxt]
        for need in needs:
            if need not in block:
                errs.append("site/landing.html 的 %s 区块缺少「%s」" % (anchor, need))

    metrics = _pairs(errs)
    rows = re.findall(r'<div class="sbx-row">(.*?)</div>', html, re.S)
    for key, label in SANDBOX_ALGO_LABELS:
        m = metrics.get(key)
        row = next((r for r in rows if label in re.sub(r"<[^>]+>", " ", r)), None)
        if m is None or row is None:
            errs.append("落地页沙盘缺少 %s 的一行实测数字" % label)
            continue
        text = re.sub(r"<[^>]+>", " ", row)
        for want in ("保持率 %d%%" % m["avgRetention"], "遗忘事故 %d%%" % m["lapseRate"],
                     "复习 {:,} 次".format(m["total"])):
            if want not in text:
                errs.append("落地页沙盘 %s 行与实测不符，应含「%s」" % (label, want))

    for rel in ("assets/sandbox-curves.svg", "assets/sandbox-curves.json"):
        a = os.path.join(ROOT, "site", *rel.split("/"))
        if not os.path.exists(a):
            errs.append("缺少 site/%s" % rel)
            continue
        if rel.endswith(".svg"):
            b = os.path.join(ROOT, "dist", *rel.split("/"))
            if not os.path.exists(b) or read(a) != read(b):
                errs.append("dist/%s 与 site/%s 不一致（先跑 tools/build.py）" % (rel, rel))
            svg = read(a)
            if svg.count("<polyline") != 4:
                errs.append("site/assets/sandbox-curves.svg 应有 4 条曲线，实际 %d" % svg.count("<polyline"))


def check_logo(errs):
    """Logo 规范（README「Logo 规范」）：#2C3A55 圆角方块 + 白色 LG + #C9A05A 金点，圆心 (52,12)/64。"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build

    if not os.path.exists(build.LOGO_SRC):
        errs.append("缺少 Logo 真源 site/assets/logo.svg")
        return
    src = read(build.LOGO_SRC)
    for need in ('viewBox="0 0 64 64"', build.LOGO_RECT, '<circle cx="52" cy="12" r="5" fill="#C9A05A"/>', ">LG</text>"):
        if need not in src:
            errs.append("site/assets/logo.svg 不符合 Logo 规范，缺少：%s" % need)
    for rel, want in build.logo_derivatives().items():
        path = os.path.join(ROOT, *rel.split("/"))
        if not os.path.exists(path):
            errs.append("缺少 Logo 派生文件 %s（先跑 tools/build.py）" % rel)
        elif read(path) != want:
            errs.append("%s 与 Logo 真源不一致（不要手改，跑 tools/build.py 重新生成）" % rel)
    for rel in ("assets/logo.svg", "assets/logo-on-dark.svg", "icon.svg", "icon-maskable.svg"):
        a, b = os.path.join(ROOT, "site", *rel.split("/")), os.path.join(ROOT, "dist", *rel.split("/"))
        if not os.path.exists(b) or read(a) != read(b):
            errs.append("dist/%s 与 site/%s 不一致（先跑 tools/build.py）" % (rel, rel))
    for name in SITE_PAGES:
        html = read(os.path.join(ROOT, "site", name))
        if 'src="assets/logo.svg"' not in html or 'rel="icon" type="image/svg+xml" href="assets/logo.svg"' not in html:
            errs.append("site/%s 应通过 assets/logo.svg 引用 Logo 与 favicon" % name)
        if "<i>LG</i>" in html or "data:image/svg+xml" in html:
            errs.append("site/%s 仍有内联手写的 Logo / favicon" % name)
    html = read(INDEX)
    if html.count('"site/assets/logo.svg"') < 3 or "data:image/svg+xml" in html:
        errs.append("index.html 的 favicon / 登录门禁 / 顶栏 Logo 应引用 site/assets/logo.svg，不内联手写")


def check():
    errs = []
    files = module_files()

    # 1) 每个模块文件的注册与元数据
    for name in files:
        txt = read(os.path.join(MOD_DIR, name + ".js"))
        if not re.search(r'window\.LD\.define\(\s*"%s"' % re.escape(name), txt):
            errs.append("模块 %s 未用 window.LD.define(...) 注册" % name)
        body = meta_body(name)
        if not body:
            errs.append("模块 %s 缺少 Object.assign(Mod, {...}) 元数据" % name)
            continue
        if not re.search(r'\bgroup:\s*"', body):
            errs.append("模块 %s 缺少元数据 group" % name)
        if not re.search(r"\border:\s*\d+", body):
            errs.append("模块 %s 缺少元数据 order" % name)

    # 2) index.html 的模块脚本段
    idx = index_module_order()
    want = [n for _, n in sorted((order_of(n) if order_of(n) is not None else 999, n) for n in files)]
    if sorted(idx) != sorted(files):
        miss = sorted(set(files) - set(idx))
        extra = sorted(set(idx) - set(files))
        if miss:
            errs.append("index.html 缺少模块脚本引用：%s" % miss)
        if extra:
            errs.append("index.html 引用了不存在的模块脚本：%s" % extra)
    elif idx != want:
        errs.append("index.html 模块脚本顺序与 order 不一致：%s != %s" % (idx, want))

    # 3) 外链与脚本闭合
    for name in ("index.html", os.path.join("dist", "index.html")):
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            errs.append("缺少文件：%s" % name)
            continue
        html = read(path)
        refs = external_refs(html)
        if refs:
            errs.append("%s 存在外部资源引用：%s" % (name, refs))
        o, c = html.count("<script"), html.count("</script>")
        if o != c:
            errs.append("%s 的 <script> 开闭不配对：%d/%d" % (name, o, c))

    # 4) Logo 单一真源
    check_logo(errs)

    # 5) 落地页增补区块（写/说/拍、算法沙盘）
    check_landing(errs)

    # 6) 规模数字：页面与 tools/stats.json 一致、tests 与实际收集数一致
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import stats
    errs.extend(stats.verify_pages())
    errs.extend(stats.verify_tests())

    # 7) 主线三句话：四处标记块与真源逐字一致，og 分享图文案同源
    import mainline
    errs.extend(mainline.verify())

    print("模块文件 %d 个 · index 模块脚本 %d 个 · 顺序%s" % (
        len(files), len(idx), "一致" if idx == want else "不一致"))
    if errs:
        print("校验未通过：")
        for e in errs:
            print("  - " + e)
        return 1
    print("校验通过：模块注册 / 元数据 / index 脚本 / 外链 / 闭合 / Logo / 落地页增补 全部一致")
    return 0


if __name__ == "__main__":
    sys.exit(check())