"""建立统一仓库结构：两款游戏特效资源合并到一个目录。
结构：
  fx-pack/
    README.md
    kr4/                   王国保卫战4
      animations/          1145 个帧动画描述 plist
      atlases/             142 组图集 png + plist
      particles/           粒子 plist
      preview/             预览图
    sshg/                  圣树唤歌
      atlases/             481 个图集 PNG
      frames/              18081 个特效帧 PNG（按图集分目录）
      meta/                atlas_frames.json
    unity/                 Unity 工程（可复用的导入脚本 + 场景）
    tools/                 转换脚本
"""
import os, sys, json, shutil, re, collections

ROOT = r'D:\fx-pack'
KR4 = r'D:\work\game-unpack-analyze\kr4_out'
SSHG = r'D:\work\game-unpack-analyze\sshg_out'
TOOLS = r'D:\work\game-unpack-analyze\tools'
PROJ = r'D:\work\game-unpack-analyze\UnityProbe'


def size_of(d):
    if not os.path.exists(d):
        return 0
    return sum(os.path.getsize(os.path.join(dp, f))
               for dp, _, fs in os.walk(d) for f in fs)


def main():
    if os.path.exists(ROOT):
        shutil.rmtree(ROOT, ignore_errors=True)
    os.makedirs(ROOT)

    # ---------- KR4 ----------
    print('copying KR4 ...')
    kr4dst = os.path.join(ROOT, 'kr4')
    for sub, dst in (('Animations', 'animations'),
                     ('Sprites', 'atlases'),
                     ('Settings', 'particles')):
        src = os.path.join(KR4, sub)
        if os.path.exists(src):
            shutil.copytree(src, os.path.join(kr4dst, dst))
    # 只保留粒子相关 settings
    pdir = os.path.join(kr4dst, 'particles')
    if os.path.exists(pdir):
        for f in os.listdir(pdir):
            if 'particle' not in f.lower():
                os.remove(os.path.join(pdir, f))
    print(f'  KR4 -> {size_of(kr4dst)/1048576:.1f} MB')

    # ---------- SSHG ----------
    print('copying SSHG ...')
    sshgdst = os.path.join(ROOT, 'sshg')
    os.makedirs(sshgdst)
    shutil.copytree(os.path.join(SSHG, 'frames'), os.path.join(sshgdst, 'frames'))
    # 图集整图
    adir = os.path.join(sshgdst, 'atlases')
    os.makedirs(adir)
    for f in os.listdir(SSHG):
        if f.endswith('.png'):
            shutil.copy2(os.path.join(SSHG, f), adir)
    # 元数据
    mdir = os.path.join(sshgdst, 'meta')
    os.makedirs(mdir)
    for f in ('atlas_frames.json', 'atlas_meta_wrapped.json'):
        p = os.path.join(SSHG, f)
        if os.path.exists(p):
            shutil.copy2(p, mdir)
    print(f'  SSHG -> {size_of(sshgdst)/1048576:.1f} MB')

    # ---------- tools ----------
    print('copying tools ...')
    tdir = os.path.join(ROOT, 'tools')
    os.makedirs(tdir)
    for f in os.listdir(TOOLS):
        if f.endswith('.py'):
            shutil.copy2(os.path.join(TOOLS, f), tdir)
    for f in ('range_zip.py', 'nested_zip.py', 'ktx_decode.py'):
        p = os.path.join(r'D:\work\game-unpack-analyze', f)
        if os.path.exists(p):
            shutil.copy2(p, tdir)

    # ---------- unity 脚本 ----------
    print('copying unity scripts ...')
    udir = os.path.join(ROOT, 'unity', 'Editor')
    os.makedirs(udir)
    for f in ('KR4ImportProbe.cs', 'LayaAtlasImporter.cs'):
        p = os.path.join(PROJ, 'Assets', 'Editor', f)
        if os.path.exists(p):
            shutil.copy2(p, udir)

    # ---------- 统计 ----------
    stats = collections.OrderedDict()
    for name in ('kr4', 'sshg', 'tools', 'unity'):
        d = os.path.join(ROOT, name)
        n = sum(len(fs) for _, _, fs in os.walk(d))
        stats[name] = dict(files=n, mb=round(size_of(d) / 1048576, 1))
    json.dump(stats, open(os.path.join(ROOT, 'stats.json'), 'w'), indent=1)
    print('\n=== stats ===')
    for k, v in stats.items():
        print(f'  {k:<8} {v["files"]:>6} files  {v["mb"]:>8.1f} MB')
    print(f'  TOTAL    {sum(v["files"] for v in stats.values()):>6} files  '
          f'{sum(v["mb"] for v in stats.values()):>8.1f} MB')


if __name__ == '__main__':
    main()
