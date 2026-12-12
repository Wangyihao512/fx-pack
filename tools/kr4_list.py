"""KR4 特效导出：从 XAPK 内 kr4_assets.apk 抽取全部特效相关资源。
分类：
  Animations/**            -> 帧动画描述 plist
  Sprites/HD/**            -> 图集 png + plist
  Settings/particle*.plist -> 粒子
"""
import os, sys, json, zipfile, struct, collections, shutil

XAPK = r'D:\work\game-unpack-analyze\pkgs\kr4.apk'
# 已下载的 XAPK 直链太大，改为本地远程 range 抽取后落盘的结构
# 这里处理已保存的 inner 清单 + 按需下载


def list_inner(xapk_url, inner_name='kr4_assets.apk'):
    sys.path.insert(0, r'D:\work\game-unpack-analyze')
    import range_zip as rz
    import nested_zip as nz
    total, ents = nz.resolve(xapk_url)
    tgt = next(e for e in ents if e['name'] == inner_name)
    base = nz.entry_data_offset(xapk_url, tgt)
    inner = nz.parse_inner(xapk_url, base, tgt['usize'], inner_name)
    return xapk_url, base, inner


if __name__ == '__main__':
    url = open(r'D:\work\game-unpack-analyze\xapk_url.txt').read().strip()
    u, base, inner = list_inner(url)
    print(f'entries={len(inner)} base={base}')

    cats = collections.defaultdict(list)
    for e in inner:
        n = e['name']
        if n.startswith('assets/KR4/Animations/') and n.endswith('.plist'):
            cats['anim'].append(e)
        elif n.startswith('assets/KR4/Sprites/HD/') and n.endswith(('.png', '.plist')):
            cats['atlas'].append(e)
        elif n.startswith('assets/KR4/Settings/') and 'particle' in n and n.endswith('.plist'):
            cats['particle'].append(e)

    for k, v in cats.items():
        print(f'{k}: {len(v)} files, {sum(e["usize"] for e in v)/1048576:.1f} MB')

    json.dump({k: [dict(name=e['name'], usize=e['usize'], csize=e['csize'],
                        lho=e['lho'], nlen=e['nlen'], elen=e['elen'], method=e['method'])
                   for e in v] for k, v in cats.items()},
              open(r'D:\work\game-unpack-analyze\kr4_manifest.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print('manifest saved')
