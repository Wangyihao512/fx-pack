# -*- coding: utf-8 -*-
"""KR4 资源完整性校验：plist XML 解析 + png Pillow 打开。只读，不修改任何文件。"""
import json
import os
import plistlib
import sys
import traceback

from lxml import etree
from PIL import Image

ROOT = r"D:\fx-pack\kr4"
OUT = os.path.join(ROOT, "_verify_report.json")

plist_ok = 0
plist_bad = []
png_ok = 0
png_bad = []
others = []


def walk():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames.sort()
        for fn in sorted(filenames):
            yield os.path.join(dirpath, fn)


def rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


for path in walk():
    low = path.lower()
    if low.endswith(".plist"):
        try:
            with open(path, "rb") as f:
                raw = f.read()
            # 1) lxml 严格解析，校验 XML 结构合法
            parser = etree.XMLParser(resolve_entities=False, no_network=True)
            etree.fromstring(raw, parser)
            # 2) plistlib 语义解析，校验是真正的 plist
            plistlib.loads(raw)
            plist_ok += 1
        except Exception as e:
            plist_bad.append({
                "path": rel(path),
                "error": "%s: %s" % (type(e).__name__, e),
                "size": os.path.getsize(path),
            })
    elif low.endswith(".png"):
        try:
            with Image.open(path) as im:
                im.verify()
            with Image.open(path) as im:
                w, h = im.size
                mode = im.mode
            if w <= 0 or h <= 0:
                raise ValueError("bad size %dx%d" % (w, h))
            png_ok += 1
        except Exception as e:
            png_bad.append({
                "path": rel(path),
                "error": "%s: %s" % (type(e).__name__, e),
                "size": os.path.getsize(path),
            })
    else:
        others.append(rel(path))

report = {
    "root": ROOT,
    "plist": {"ok": plist_ok, "broken": len(plist_bad), "broken_list": plist_bad},
    "png": {"ok": png_ok, "broken": len(png_bad), "broken_list": png_bad},
    "other_files": others,
}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)

print("plist ok=%d broken=%d" % (plist_ok, len(plist_bad)))
print("png   ok=%d broken=%d" % (png_ok, len(png_bad)))
print("other files=%d" % len(others))
if plist_bad:
    print("--- broken plist ---")
    for b in plist_bad[:50]:
        print("  %s | %s" % (b["path"], b["error"]))
if png_bad:
    print("--- broken png ---")
    for b in png_bad[:50]:
        print("  %s | %s" % (b["path"], b["error"]))
print("report ->", OUT)
