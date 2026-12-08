# -*- coding: utf-8 -*-
"""站点规模数字的单一真源与同步 / 校验。

真源：tools/stats.json（modules / words / audio / tests / tracking / updated）。
用法：
  python tools/stats.py            # 把真源同步进 site/landing.html、site/methodology.html、index.html、README.md
  python tools/stats.py --check    # 只校验：页面数字、tests 收集数与真源一致，不写文件

说明：
  - tests 必须等于 `pytest tests --collect-only` 的收集数；加删用例后改 stats.json 的 tests 再同步。
  - build.py 会先跑一次 sync；check.py 会跑 verify，页面数字被手改就会失败。
"""
import io
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "stats.json")


def load():
    with io.open(SRC, encoding="utf-8") as f:
        return json.load(f)


def thousands(n):
    return "{:,}".format(n)


def formatter(kind):
    return thousands if kind == "comma" else str


# (文件, 勾住数字的正则, 数字键, 格式)。正则里必须只有一个数字组，sync 用它原样替换。
SLOTS = [
    # (文件, 形状, 正则, 数字键, 格式)
    # 形状：single=只有一个数字位（3 组）；double=data-n 与显示文本两处（5 组）；pair=两个数字（5 组）
    ("site/landing.html", "double", r'(<b data-n=")(\d+)(">)([\d,]+)(</b><span>个学习模块</span>)', "modules", "plain"),
    ("site/landing.html", "double", r'(<b data-n=")(\d+)(">)([\d,]+)(</b><span>个词条（A1–C2）</span>)', "words", "comma"),
    ("site/landing.html", "double", r'(<b data-n=")(\d+)(">)([\d,]+)(</b><span>段真人录音（逐条署名与许可）</span>)', "audio", "plain"),
    ("site/landing.html", "double", r'(<b data-n=")(\d+)(">)([\d,]+)(</b><span>项自动化测试</span>)', "tests", "plain"),
    ("site/landing.html", "single", r'(测试托底 · )(\d+)( 项自动化测试)', "tests", "plain"),
    ("site/landing.html", "pair", r'(语料授权清楚 · )([\d,]+)( 词条 · )(\d+)( 段真人录音)', "words+audio", "pair"),
    ("site/methodology.html", "single", r'(<tr><td>学习模块</td><td><b>)([\d,]+)(</b>)', "modules", "comma"),
    ("site/methodology.html", "single", r'(<tr><td>词条</td><td><b>)([\d,]+)(</b>)', "words", "comma"),
    ("site/methodology.html", "single", r'(<tr><td>真人录音</td><td><b>)([\d,]+)(</b>)', "audio", "comma"),
    ("site/methodology.html", "single", r'(<tr><td>自动化测试</td><td><b>)([\d,]+)(</b>)', "tests", "comma"),
    ("site/methodology.html", "single", r'(<tr><td>追踪脚本 / 外部请求</td><td><b>)([\d,]+)(</b>)', "tracking", "comma"),
    ("site/methodology.html", "single", r'(<p>)([\d,]+)( 条 A1–C2 词条)', "words", "comma"),
    ("index.html", "single", r'(AI 多模态德语学习系统，)(\d+)( 个自适应学习模块)', "modules", "plain"),
    ("README.md", "single", r'(词库 11 册（A1–C2，)(\d+)( 词条)', "words", "plain"),
    ("README.md", "single", r'(## 四、功能模块总览（)(\d+)( 个功能模块)', "modules", "plain"),
    ("README.md", "single", r'(内置 \*\*)(\d+)( 词条\*\*)', "words", "plain"),
]


# 按 id 的文本插槽（标签内只有纯文本）：
#   首屏示例卡的题数、完成度证明条（版本 / 测试数 / 题池 / 追踪 / 最后更新）
SPANS = [
    ("quizQuestions", "quiz_questions", "plain"),
    ("proofVersion", "version", "text"),
    ("proofTests", "tests", "comma"),
    ("proofPool", "pool", "plain"),
    ("proofTracking", "tracking", "plain"),
    ("proofUpdated", "updated", "text"),
]
SPAN_FILES = ("site/landing.html",)


def _span_re(i):
    return re.compile(r'(<(span|b)\b[^>]*\bid="%s"[^>]*>)([^<]*)(</\2>)' % re.escape(i))


def _span_value(stats, key, fmt):
    if fmt == "text":
        return str(stats[key])
    n = stats[key]
    return thousands(n) if fmt == "comma" else str(n)


def sync_spans(texts, stats):
    changed = []
    for rel in SPAN_FILES:
        text = texts[rel]
        new = text
        for i, key, fmt in SPANS:
            new = _span_re(i).sub(lambda m: m.group(1) + _span_value(stats, key, fmt) + m.group(4), new)
        if new != text:
            texts[rel] = new
            changed.append(rel)
    return changed


def verify_spans(texts, stats):
    bad = []
    for rel in SPAN_FILES:
        text = texts[rel]
        for i, key, fmt in SPANS:
            found = _span_re(i).findall(text)
            if not found:
                bad.append("%s 缺少 #%s 数字位" % (rel, i))
                continue
            want = _span_value(stats, key, fmt)
            for _tag, _id, got, _end in found:
                if got.strip() != want:
                    bad.append("%s 的 #%s 写成 %s，真源是 %s" % (rel, i, got.strip(), want))
    return bad


def _value(stats, key, kind):
    if kind == "pair":
        return [thousands(stats["words"]), str(stats["audio"])]
    n = stats[key]
    return thousands(n) if kind == "comma" else str(n)


def sync():
    stats = load()
    changed = []
    files = sorted({x[0] for x in SLOTS} | set(SPAN_FILES))
    texts = {}
    for rel in files:
        texts[rel] = io.open(os.path.join(ROOT, *rel.split("/")), encoding="utf-8", newline="").read()
    span_changed = set(sync_spans(texts, stats))
    for rel in files:
        text = texts[rel]
        new = text
        for f, shape, pattern, key, kind in SLOTS:
            if f != rel:
                continue
            if shape == "pair":
                want = (thousands(stats["words"]), str(stats["audio"]))
                new = re.sub(pattern, lambda m: m.group(1) + want[0] + m.group(3) + want[1] + m.group(5), new)
            else:
                want = _value(stats, key, kind)
                if shape == "double":
                    attr = str(stats[key])
                    text = thousands(stats[key]) if kind == "comma" else attr
                    new = re.sub(pattern, lambda m: m.group(1) + attr + m.group(3) + text + m.group(5), new)
                else:
                    new = re.sub(pattern, lambda m: m.group(1) + want + m.group(3), new)
        if new != text:
            io.open(os.path.join(ROOT, *rel.split("/")), "w", encoding="utf-8", newline="").write(new)
            changed.append(rel)
    for rel in sorted(span_changed - set(changed)):
        io.open(os.path.join(ROOT, *rel.split("/")), "w", encoding="utf-8", newline="").write(texts[rel])
        changed.append(rel)
    return changed


def _mismatches(text, rel, stats):
    bad = []
    for f, shape, pattern, key, kind in SLOTS:
        if f != rel:
            continue
        found = list(re.finditer(pattern, text))
        if not found:
            bad.append("%s 缺少「%s」数字位" % (rel, key))
            continue
        for m in found:
            if shape == "pair":
                got = (m.group(2), m.group(4))
                want = (thousands(stats["words"]), str(stats["audio"]))
            elif shape == "double":
                want = (str(stats[key]), thousands(stats[key]) if kind == "comma" else str(stats[key]))
                got = (m.group(2), m.group(4))
                if got != want:
                    bad.append("%s 的 %s 显示为 %s / %s，真源是 %s" % (rel, key, got[0], got[1], want))
                continue
            else:
                got = m.group(2)
                want = _value(stats, key, kind)
            if got != want:
                bad.append("%s 的 %s 写成 %s，真源是 %s" % (rel, key, got, want))
    return bad


def verify_pages():
    stats = load()
    bad = []
    for rel in sorted({x[0] for x in SLOTS}):
        path = os.path.join(ROOT, *rel.split("/"))
        if not os.path.exists(path):
            bad.append("缺少文件 %s" % rel)
            continue
        bad += _mismatches(io.open(path, encoding="utf-8").read(), rel, stats)
    texts = {}
    for rel in SPAN_FILES:
        path = os.path.join(ROOT, *rel.split("/"))
        if os.path.exists(path):
            texts[rel] = io.open(path, encoding="utf-8").read()
    bad += verify_spans(texts, stats)
    return bad


def collected_count():
    """真实 pytest 收集数（只收集，不执行）。"""
    py = sys.executable
    r = subprocess.run([py, "-m", "pytest", "tests", "--collect-only", "-q",
                        "-o", "addopts=", "-p", "no:cacheprovider"],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    m = re.search(r"(\d+) tests? collected", r.stdout or "")
    return int(m.group(1)) if m else None


def verify_tests():
    n = collected_count()
    stats = load()
    if n is None:
        return ["无法取得 pytest 收集数（--collect-only 没有输出）"]
    if n != stats["tests"]:
        return ["tools/stats.json 的 tests=%d，实际收集 %d（改真源后同步页面）" % (stats["tests"], n)]
    return []


def main(argv):
    if "--check" in argv:
        bad = verify_pages() + verify_tests()
        for x in bad:
            print("  - " + x)
        print("stats 校验%s" % ("未通过" if bad else "通过：页面数字与 tests 收集数都与真源一致"))
        return 1 if bad else 0
    changed = sync()
    print("已按 tools/stats.json 同步：%s" % (", ".join(changed) if changed else "无变化"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
