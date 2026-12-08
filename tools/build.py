"""Lingguang 构建脚本

1) 同步 index.html 的模块脚本段：扫描 src/modules/*.js，按模块自带的 order 排序自动生成
   （因此新增模块只需写一个模块文件，脚本引用与排序全自动）
2) 从 Logo 唯一真源 site/assets/logo.svg 生成全部派生图标（深色描边版 / PWA 图标 / deploy 副本）
3) 把多文件前端内联为单文件 dist/index.html（零外部请求，可 file:// 离线打开；Logo 内联为 data: URI）
4) 校验产物不含任何外部资源引用

用法：python tools/build.py
"""
import re
import os
import io
import glob
import json
import base64
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, "index.html")
DIST = os.path.join(ROOT, "dist", "index.html")
MOD_DIR = os.path.join(ROOT, "src", "modules")
SITE = os.path.join(ROOT, "site")
SITE_FILES = ["landing.html", "diagnostic.html", "result.html", "methodology.html",
              "funnel.js", "funnel.css", "manifest.webmanifest", "robots.txt",
              "sitemap.xml", "icon.svg", "icon-maskable.svg", "funnel-pool.js",
              "assets/logo.svg", "assets/logo-on-dark.svg", "assets/sandbox-curves.svg",
              "assets/apple-touch-icon.png", "404.html", "og-image.png"]

# Logo 唯一真源（规范见 README「Logo 规范」）：其余图标文件都由 logo_derivatives() 生成，不手写
LOGO_SRC = os.path.join(SITE, "assets", "logo.svg")
LOGO_RECT = '<rect width="64" height="64" rx="14" fill="#2C3A55"/>'
LOGO_RECT_ON_DARK = ('<rect x="1" y="1" width="62" height="62" rx="13" fill="#2C3A55" '
                     'stroke="#E8ECF4" stroke-width="2"/>')

# 单文件体积红线（v5 排印三栈 +121KB 后仍须留有余量）
# 3.23 已将 2.6MB 废止：SW 外壳缓存上线后，回访用户不再重复下载，
# 红线的意义从「单文件硬上限」转为「回访缓存失效检测」——超限仍提醒有效的体积()
SIZE_CAP = 2.6 * 1024 * 1024

FONT_URL = re.compile(r'url\("assets/fonts/([^"]+\.woff2)"\)')

MOD_BLOCK = re.compile(r"(<!--modules:start-->)([\s\S]*?)(<!--modules:end-->)")
PACK_BLOCK = re.compile(r"(<!--content-packs:start-->)([\s\S]*?)(<!--content-packs:end-->)")

# 德中双语句对只在接了大模型时用作 grounding，且体积最大；
# 不进单文件正文（部署形态走 HTTP 取文件），避免离线首屏拖一条 15–19s 的长尾。
INLINE_SKIP_KINDS = {"pairs"}


def read(p):
    return io.open(p, encoding="utf-8").read()


def write(p, s):
    io.open(p, "w", encoding="utf-8").write(s)


def module_scripts():
    """扫描 src/modules，按模块文件中的 order 字段升序生成 script 标签行"""
    items = []
    for f in os.listdir(MOD_DIR):
        if not f.endswith(".js"):
            continue
        txt = read(os.path.join(MOD_DIR, f))
        m = re.search(r"Object\.assign\(Mod,\s*\{[^}]*?\border:\s*(\d+)", txt)
        items.append((int(m.group(1)) if m else 999, f[:-3]))
    items.sort()
    return "\n".join('<script src="src/modules/%s.js"></script>' % n for _, n in items)


def sync_module_scripts(html):
    """保持 index.html 的模块脚本段与 src/modules 目录一致（幂等），并回写 index.html"""
    block = module_scripts()
    if not MOD_BLOCK.search(html):
        print("警告：index.html 缺少 <!--modules:start-->/<!--modules:end--> 标记，跳过模块脚本同步")
        return html
    new = MOD_BLOCK.sub(lambda m: m.group(1) + "\n" + block + "\n" + m.group(3), html)
    if new != html:
        write(INDEX, new)
        print("已同步 index.html 的模块脚本段（%d 个模块）" % block.count("<script"))
    return new


def inline_fonts(css):
    """把 styles.css 里的 woff2 引用替换为 base64 data:（file:// 零外部请求的关键一步）"""
    def datauri(m):
        fp = os.path.join(ROOT, "src", "assets", "fonts", m.group(1))
        if not os.path.exists(fp):
            print("警告：字体文件缺失，保留原样 ->", m.group(1))
            return m.group(0)
        with open(fp, "rb") as f:
            return 'url("data:font/woff2;base64,%s")' % base64.b64encode(f.read()).decode("ascii")
    return FONT_URL.sub(datauri, css)


def inline_css(m):
    p = os.path.join(ROOT, m.group(1))
    if not os.path.exists(p):
        return m.group(0)
    return "<style>\n" + inline_fonts(read(p)) + "\n</style>"


def inline_js(m):
    p = os.path.join(ROOT, m.group(1))
    if not os.path.exists(p):
        return m.group(0)
    js = read(p).replace("</script>", "<\\/script>")
    return "<script>\n" + js + "\n</script>"


def content_packs():
    """扫描 dist 里真实存在的内容包，生成前端可见清单（只列存在文件，避免探测 404）"""
    labels = {"reading": "阅读短文", "speech": "跟读句", "lexicon": "词库册", "pairs": "德中双语", "grammar": "语法讲解"}
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "dist", "content-pack-*.json"))):
        try:
            with io.open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue
        kind = data.get("pack") or ""
        count = data.get("count")
        if count is None and isinstance(data.get("items"), list):
            count = len(data["items"])
        out.append({
            "file": os.path.basename(path),
            "kind": kind,
            "label": data.get("label") or labels.get(kind, kind or os.path.basename(path)),
            "count": count if isinstance(count, int) else 0,
            "license": data.get("license") or "",
            "source": data.get("source") or "",
            "withAudio": data.get("withAudio") if isinstance(data.get("withAudio"), int) else 0,
            "generatedAt": data.get("generatedAt") or "",
            "inline": kind not in INLINE_SKIP_KINDS,
            # 主包 / 可选包分层（B4）：合成音频包不进单文件体积，按需在手机端下载
            "tier": data.get("tier") or ("optional" if kind == "audio" else "main"),
        })
    return out


def inline_pack_data():
    """把内容包压成 key=文件名 的对象，供单文件版零请求导入（体积换离线体验）。"""
    out = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "dist", "content-pack-*.json"))):
        try:
            with io.open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue
        if data.get("pack") in INLINE_SKIP_KINDS:
            continue
        out[os.path.basename(path)] = data
    return out


def inject_content_packs(html):
    """把内容包清单与正文注入 dist（source index 保留空标记，开发/测试不会触发探测）"""
    packs = content_packs()
    if not packs:
        return PACK_BLOCK.sub(lambda m: m.group(1) + m.group(3), html)
    inline = inline_pack_data()
    for p in packs:
        if bool(inline.get(p["file"])) != p["inline"]:
            raise SystemExit("内容包内联标记与正文不一致：" + p["file"])
    payload = json.dumps(inline, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    block = ("<script>window.LD_CONTENT_PACKS = %s;window.LD_CONTENT_PACKS_INLINE = %s;</script>"
             % (json.dumps(packs, ensure_ascii=False), payload))
    return PACK_BLOCK.sub(lambda m: m.group(1) + block + m.group(3), html)


def logo_derivatives():
    """由 Logo 真源推导全部派生文件：{相对工程根的路径: 内容}。check.py 用同一函数做一致性校验。

    - logo-on-dark.svg：深色背景用的浅色描边版（方块内缩 1 个单位，描边不被画布裁掉）
    - icon.svg：PWA 图标，与真源同内容
    - icon-maskable.svg：满幅底色 + 图形缩到 70%，金点仍在右上且落在 maskable 安全区内
    - deploy/ 下两份副本：Dockerfile.frontend 会用它们覆盖 dist 同名文件，必须同源
    """
    src = read(LOGO_SRC)
    if LOGO_RECT not in src:
        raise SystemExit("site/assets/logo.svg 缺少规范底块：" + LOGO_RECT)
    inner = "\n".join(l for l in src.splitlines()
                      if l.strip().startswith(("<text", "<circle")))
    maskable = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">\n'
                '  <rect width="64" height="64" fill="#2C3A55"/>\n'
                '  <g transform="translate(9.6 9.6) scale(0.7)">\n' + inner + '\n  </g>\n</svg>\n')
    return {
        "site/assets/logo-on-dark.svg": src.replace(LOGO_RECT, LOGO_RECT_ON_DARK),
        "site/icon.svg": src,
        "site/icon-maskable.svg": maskable,
        "deploy/icon.svg": src,
        "deploy/icon-maskable.svg": maskable,
    }


def sync_logo():
    """把 Logo 派生文件写回 site/ 与 deploy/（幂等：内容一致则不动文件）。"""
    changed = []
    for rel, content in logo_derivatives().items():
        path = os.path.join(ROOT, *rel.split("/"))
        if os.path.exists(path) and read(path) == content:
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        write(path, content)
        changed.append(rel)
    if changed:
        print("已由 Logo 真源重新生成：" + ", ".join(changed))


def data_uri_svg(rel):
    with open(os.path.join(ROOT, *rel.split("/")), "rb") as f:
        raw = f.read().replace(b"\r\n", b"\n")
    return "data:image/svg+xml;base64," + base64.b64encode(raw).decode("ascii")


SITE_SVG_REF = re.compile(r'\b(src|href)="(site/[\w./-]+\.svg)"')
SITE_PAGE_REF = re.compile(r'\bhref="site/([\w.-]+\.html(?:#[\w-]*)?)"')


def inline_site_refs(html):
    """index.html 源码里对 site/ 的引用，在单文件产物中的两种处理：
    - Logo 等 svg（favicon / <img>）内联成 data: URI，保住 file:// 零外部请求；
    - 指向漏斗页的链接改写成同目录文件名（dist 里 index.html 与漏斗页平级）。"""
    html = SITE_SVG_REF.sub(lambda m: '%s="%s"' % (m.group(1), data_uri_svg(m.group(2))), html)
    return SITE_PAGE_REF.sub(lambda m: 'href="%s"' % m.group(1), html)


def copy_site():
    """把落地页 / 诊断漏斗 / PWA 外壳文件复制到 dist 根（与 index.html 同目录）。"""
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    missing = []
    for name in SITE_FILES:
        src = os.path.join(SITE, *name.split("/"))
        if not os.path.exists(src):
            missing.append(name)
            continue
        dst = os.path.join(ROOT, "dist", *name.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
    if missing:
        print("警告：site 文件缺失 ->", ", ".join(missing))
    else:
        print("已复制站点文件：%d 个（落地页 / 诊断 / 结果 / 方法 / PWA）" % len(SITE_FILES))


def sync_stats():
    """站点数字的单一真源：tools/stats.json → 页面。改数字只改真源，别手改页面。"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import stats
    changed = stats.sync()
    print("规模数字已按 tools/stats.json 同步：%s" % (", ".join(changed) if changed else "无变化"))


def sync_mainline():
    """主线三句话的单一真源：tools/mainline.json → 四处页面标记块。"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import mainline
    changed = mainline.sync()
    print("主线三句话已按 tools/mainline.json 同步：%s" % (", ".join(changed) if changed else "无变化"))


def main():
    sync_logo()
    sync_stats()
    sync_mainline()
    copy_site()
    html = read(INDEX)
    html = sync_module_scripts(html)
    html = inline_site_refs(html)

    # 兼容带任意属性（如 data-page-node-id）的 link / script 标签
    html = re.sub(r'<link\b[^>]*\bhref="([^"]+\.css)"[^>]*>', inline_css, html)
    html = re.sub(r'<script\b[^>]*\bsrc="([^"]+\.js)"[^>]*>\s*</script>', inline_js, html)
    html = inject_content_packs(html)

    write(DIST, html)
    size = os.path.getsize(DIST)
    print("打包完成:", DIST, f"{size/1024:.0f} KB")
    if size > SIZE_CAP:
        print("警告：单文件 %.2f MB 已超过 %.1f MB 上限（SW 外壳缓存后回访不再重复下载；只提醒新用户首屏可感知）"
              % (size / 1048576, SIZE_CAP / 1048576))

    # 校验：产物必须零外部资源引用（离线优先原则）
    # 注：运行时模板占位（如 <img src="${url}">）与 data: 内联内容不产生网络请求，不算外部引用
    refs = re.findall(r'<(?:script|link|img)\b[^>]*\b(?:src|href)="([^"]+)"', html)
    residual = sorted({r for r in refs if "${" not in r and not r.startswith("data:")})
    if residual:
        print("警告：产物仍存在外部资源引用 ->", ", ".join(residual))
    else:
        print("校验通过：产物无任何外部资源引用")


if __name__ == "__main__":
    main()
