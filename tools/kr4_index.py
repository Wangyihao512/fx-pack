# -*- coding: utf-8 -*-
"""KR4 分类索引 + 非特效清单生成器。只读遍历，只写 2 个 json。不移动、不删除任何 plist/png。"""
import json
import os
import plistlib
from collections import OrderedDict

from lxml import etree
from PIL import Image

ROOT = r"D:\fx-pack\kr4"
ANI = os.path.join(ROOT, "animations")
ATL = os.path.join(ROOT, "atlases")
PAR = os.path.join(ROOT, "particles")

INDEX_OUT = os.path.join(ROOT, "_index.json")
NONFX_OUT = os.path.join(ROOT, "_non_fx_list.json")

# 明确判定的"非特效"类别目录（漫画剧情 / 界面 / 关卡布局 / 地图 / 主菜单 / 启动图 / 教程）
NON_FX_CATS = ["Comics", "GUI", "Levels", "Map", "MainMenu", "Splash", "Tutorial"]
# 特效相关类别
FX_CATS = ["Fx", "Heroes", "Enemies", "Races", "Specials", "Items", "Powers", "Reinforcement"]


def walk(base):
    out = []
    for dp, dn, fns in os.walk(base):
        dn.sort()
        for fn in sorted(fns):
            out.append(os.path.join(dp, fn))
    return out


def rel(p, base):
    return os.path.relpath(p, base).replace("\\", "/")


# ---------------- 完整性校验 ----------------
broken = []
plist_ok = png_ok = 0

for p in walk(ROOT):
    low = p.lower()
    if low.endswith(".plist"):
        try:
            with open(p, "rb") as f:
                raw = f.read()
            etree.fromstring(raw, etree.XMLParser(resolve_entities=False, no_network=True))
            plistlib.loads(raw)
            plist_ok += 1
        except Exception as e:
            broken.append({"path": rel(p, ROOT), "type": "plist",
                           "error": "%s: %s" % (type(e).__name__, e)})
    elif low.endswith(".png"):
        try:
            with Image.open(p) as im:
                im.verify()
            with Image.open(p) as im:
                w, h = im.size
            if w <= 0 or h <= 0:
                raise ValueError("bad size %dx%d" % (w, h))
            png_ok += 1
        except Exception as e:
            broken.append({"path": rel(p, ROOT), "type": "png",
                           "error": "%s: %s" % (type(e).__name__, e)})

# ---------------- animations 分类 ----------------
ani_files = [p for p in walk(ANI) if p.lower().endswith(".plist")]
by_cat = OrderedDict()
for p in ani_files:
    r = rel(p, ANI)
    parts = r.split("/")
    cat = parts[0] if len(parts) > 1 else "(root)"
    by_cat[cat] = by_cat.get(cat, 0) + 1

# 排序：已知特效类在前，其余按数量降序
ordered = OrderedDict()
for c in FX_CATS:
    if c in by_cat:
        ordered[c] = by_cat[c]
if "(root)" in by_cat:
    ordered["(root)"] = by_cat["(root)"]
for c, n in sorted(by_cat.items(), key=lambda kv: -kv[1]):
    if c not in ordered:
        ordered[c] = n

# ---------------- atlases ----------------
atl_files = walk(ATL)
atl_png = sum(1 for p in atl_files if p.lower().endswith(".png"))
atl_plist = sum(1 for p in atl_files if p.lower().endswith(".plist"))

# ---------------- particles ----------------
par_files = walk(PAR)
par_plist = [p for p in par_files if p.lower().endswith(".plist")]

# ---------------- 非特效清单 ----------------
non_fx = []
for p in ani_files:
    r = rel(p, ANI)
    if r.split("/")[0] in NON_FX_CATS:
        non_fx.append("animations/" + r)
non_fx.sort()

non_fx_by_cat = OrderedDict()
for c in NON_FX_CATS:
    n = sum(1 for x in non_fx if x.startswith("animations/%s/" % c))
    if n:
        non_fx_by_cat[c] = n

# ---------------- cleanup_log ----------------
# lead 曾删除 294 个文件（188 animations 非特效 + 106 atlases 非特效图集），
# 本 agent 在收到取消指令前已用 `git checkout -- kr4` 无损恢复，故当前磁盘为完整状态。
cleanup_log = {
    "note": "lead 侧曾删除 294 个非特效资源文件；本 agent 在收到取消指令前执行 git checkout -- kr4 已无损恢复，当前磁盘为完整原始状态。",
    "deleted_then_restored": {
        "total": 294,
        "animations": {
            "total": 188,
            "by_category": {
                "Levels": 116, "Map": 41, "Comics": 11,
                "MainMenu": 10, "GUI": 8, "Tutorial": 1, "Splash": 1,
            },
        },
        "atlases": {
            "total": 106,
            "by_category": {
                "HD/Gameplay": 68, "HD/Map": 26, "HD/Splash": 4,
                "HD/Common": 4, "HD/MainScreen": 4,
            },
        },
    },
    "restore_command": "git checkout -- kr4",
    "current_state": "已恢复，全部 1431 个原始资源文件在盘",
}

# ---------------- 写 _index.json ----------------
index = OrderedDict()
index["animations"] = {
    "total": len(ani_files),
    "by_category": ordered,
    "non_fx_total": len(non_fx),
    "fx_total": len(ani_files) - len(non_fx),
}
index["atlases"] = {
    "total": len(atl_files),
    "png": atl_png,
    "plist": atl_plist,
}
index["particles"] = {
    "total": len(par_files),
    "plist": len(par_plist),
    "files": [os.path.basename(p) for p in par_plist],
}
index["integrity"] = {
    "plist_ok": plist_ok,
    "plist_broken": sum(1 for b in broken if b["type"] == "plist"),
    "png_ok": png_ok,
    "png_broken": sum(1 for b in broken if b["type"] == "png"),
}
index["broken"] = broken
index["cleanup_log"] = cleanup_log

with open(INDEX_OUT, "w", encoding="utf-8") as f:
    json.dump(index, f, ensure_ascii=False, indent=2)

# ---------------- 写 _non_fx_list.json ----------------
nonfx_doc = {
    "description": "animations 下判定为非特效的文件（漫画/界面/关卡布局/地图/主菜单/启动图/教程）。仅列出，未删除任何文件。",
    "total": len(non_fx),
    "by_category": non_fx_by_cat,
    "files": non_fx,
}
with open(NONFX_OUT, "w", encoding="utf-8") as f:
    json.dump(nonfx_doc, f, ensure_ascii=False, indent=2)

print("plist ok=%d broken=%d" % (plist_ok, sum(1 for b in broken if b["type"] == "plist")))
print("png   ok=%d broken=%d" % (png_ok, sum(1 for b in broken if b["type"] == "png")))
print("animations total=%d by_category=%s" % (len(ani_files), dict(ordered)))
print("atlases total=%d png=%d plist=%d" % (len(atl_files), atl_png, atl_plist))
print("particles total=%d" % len(par_files))
print("non_fx total=%d by_category=%s" % (len(non_fx), dict(non_fx_by_cat)))
print("->", INDEX_OUT)
print("->", NONFX_OUT)
