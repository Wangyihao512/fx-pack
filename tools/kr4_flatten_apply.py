# -*- coding: utf-8 -*-
"""KR4 扁平化执行器：shutil.move，移动前打印计划，移动后清理空目录。
不删除任何 .plist / .png，只删除移动后变空的目录。"""
import json
import os
import shutil
import sys

ROOT = r"D:\fx-pack\kr4"
ATL = os.path.join(ROOT, "atlases")
ANI = os.path.join(ROOT, "animations")
HD = os.path.join(ATL, "HD")
LOG = os.path.join(ROOT, "_flatten_log.json")


def rel(p, base):
    return os.path.relpath(p, base).replace("\\", "/")


def walk_files(base):
    out = []
    for dp, dn, fns in os.walk(base):
        dn.sort()
        for fn in sorted(fns):
            out.append(os.path.join(dp, fn))
    return out


moved = []
skipped = []

# ---------- [1] atlases: HD/** -> atlases/ ----------
print("=" * 70)
print("[1] atlases 扁平化  HD\\**  ->  atlases\\")
print("=" * 70)
hd_files = walk_files(HD) if os.path.isdir(HD) else []
print("计划移动 %d 个文件" % len(hd_files))
for p in hd_files:
    dst = os.path.join(ATL, os.path.basename(p))
    src_rel = rel(p, ATL)
    if os.path.exists(dst):
        skipped.append({"src": src_rel, "dst": os.path.basename(p), "reason": "dst exists"})
        print("  SKIP  %s (目标已存在)" % src_rel)
        continue
    print("  MOVE  %-56s -> %s" % (src_rel, os.path.basename(p)))
    shutil.move(p, dst)
    moved.append({"from": "atlases/" + src_rel, "to": "atlases/" + os.path.basename(p)})

print("")
print("=" * 70)
print("[2] animations 扁平化  目录层 > 2 压平到 2 层")
print("=" * 70)
ani_files = walk_files(ANI)
plan = []
for p in ani_files:
    r = rel(p, ANI)
    parts = r.split("/")
    if len(parts) - 1 > 2:
        new_rel = "/".join(parts[:2] + [parts[-1]])
        plan.append((p, r, new_rel))

print("计划压平 %d 个文件" % len(plan))
for p, old, new in plan:
    dst = os.path.join(ANI, *new.split("/"))
    if os.path.exists(dst):
        skipped.append({"src": "animations/" + old, "dst": "animations/" + new, "reason": "dst exists"})
        print("  SKIP  %s (目标已存在)" % old)
        continue
    print("  MOVE  %-62s -> %s" % (old, new))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.move(p, dst)
    moved.append({"from": "animations/" + old, "to": "animations/" + new})

# ---------- [3] 删除空目录 ----------
print("")
print("=" * 70)
print("[3] 清理空目录")
print("=" * 70)
removed_dirs = []
# 自底向上删空目录
for base in (ATL, ANI):
    for dp, dn, fns in os.walk(base, topdown=False):
        if dp == base:
            continue
        try:
            if not os.listdir(dp):
                print("  RMDIR %s" % rel(dp, ROOT))
                os.rmdir(dp)
                removed_dirs.append(rel(dp, ROOT))
        except OSError as e:
            print("  KEEP  %s (%s)" % (rel(dp, ROOT), e))

# 特别确认 HD 已消失
print("")
print("HD 目录仍存在? %s" % os.path.isdir(HD))

log = {
    "moved_count": len(moved),
    "moved": moved,
    "skipped": skipped,
    "removed_dirs": removed_dirs,
}
with open(LOG, "w", encoding="utf-8") as f:
    json.dump(log, f, ensure_ascii=False, indent=2)

print("")
print("移动 %d 个文件, 跳过 %d, 删除空目录 %d" % (len(moved), len(skipped), len(removed_dirs)))
print("log ->", LOG)
