# -*- coding: utf-8 -*-
"""KR4 扁平化计划生成器：只打印计划，不做任何移动。"""
import os
from collections import defaultdict

ROOT = r"D:\fx-pack\kr4"
ATL = os.path.join(ROOT, "atlases")
ANI = os.path.join(ROOT, "animations")
HD = os.path.join(ATL, "HD")


def rel(p, base):
    return os.path.relpath(p, base).replace("\\", "/")


def walk_files(base):
    out = []
    for dp, dn, fns in os.walk(base):
        dn.sort()
        for fn in sorted(fns):
            out.append(os.path.join(dp, fn))
    return out


print("=" * 70)
print("[1] atlases 扁平化: atlases\\HD\\**  ->  atlases\\")
print("=" * 70)

hd_files = walk_files(HD) if os.path.isdir(HD) else []
print("HD 下文件数: %d" % len(hd_files))

# 目标冲突检查
targets = defaultdict(list)
for p in hd_files:
    targets[os.path.basename(p)].append(rel(p, HD))
dups = {k: v for k, v in targets.items() if len(v) > 1}
print("目标目录中同名冲突: %d" % len(dups))
for k, v in list(dups.items())[:20]:
    print("  COLLIDE %s <- %s" % (k, v))

# 与 atlases 根已有文件冲突
root_existing = {os.path.basename(p) for p in walk_files(ATL) if os.path.dirname(p) == ATL}
clash = [k for k in targets if k in root_existing]
print("与 atlases 根已存在文件冲突: %d" % len(clash))
for c in clash[:20]:
    print("  CLASH", c)

print("")
print("移动计划（前 15 条 / 共 %d 条）:" % len(hd_files))
for p in hd_files[:15]:
    print("  %-58s -> %s" % (rel(p, ATL), os.path.basename(p)))

print("")
print("=" * 70)
print("[2] animations 扁平化: 嵌套深度 > 3 的压平到 2 层")
print("=" * 70)

ani_files = walk_files(ANI)
print("animations 总文件数: %d" % len(ani_files))

# 相对 animations 的路径段数（不含文件名）
plan = []
for p in ani_files:
    r = rel(p, ANI)
    parts = r.split("/")
    depth = len(parts) - 1  # 目录层数
    if depth > 2:
        new_rel = "/".join(parts[:2] + [parts[-1]])
        plan.append((r, new_rel, depth))

print("需要压平的文件数（目录层 > 2）: %d" % len(plan))
from collections import Counter
print("按深度分布:", dict(Counter(d for _, _, d in plan)))

# 冲突检查
tgt = defaultdict(list)
for old, new, _ in plan:
    tgt[new].append(old)
cd = {k: v for k, v in tgt.items() if len(v) > 1}
print("压平后同名冲突: %d" % len(cd))
for k, v in list(cd.items())[:20]:
    print("  COLLIDE %s <- %s" % (k, v))

# 与已存在的 2 层文件冲突
existing2 = set()
for p in ani_files:
    r = rel(p, ANI)
    if len(r.split("/")) - 1 <= 2:
        existing2.add(r)
clash2 = [k for k in tgt if k in existing2]
print("与已存在 2 层文件冲突: %d" % len(clash2))
for c in clash2[:20]:
    print("  CLASH", c)

print("")
print("移动计划（前 25 条）:")
for old, new, d in plan[:25]:
    print("  [d=%d] %-62s -> %s" % (d, old, new))
