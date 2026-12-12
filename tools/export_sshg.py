"""圣树唤歌特效导出主程序。
1. 解析全部 atlas，按帧坐标上界匹配 KTX 纹理
2. ETC2A8 解码纹理
3. 按帧表切图，输出 PNG + 元数据 JSON
"""
import os, sys, json, collections, shutil
sys.path.insert(0, os.path.dirname(__file__))
import laya
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def load_inventory(inv_path):
    inv = json.load(open(inv_path, encoding='utf-8'))
    return inv


def main():
    cache = sys.argv[1]
    outdir = sys.argv[2]
    inv_path = sys.argv[3]
    os.makedirs(outdir, exist_ok=True)

    inv = load_inventory(inv_path)
    atlases = [f for f in inv if f['kind'] == 'atlas']
    ktxs = [f for f in inv if f['kind'] == 'ktx']
    print(f'atlas={len(atlases)} ktx={len(ktxs)}')

    # KTX 尺寸索引
    by_size = collections.defaultdict(list)
    for k in ktxs:
        by_size[(k['w'], k['h'])].append(k['file'])

    def find_tex(need_w, need_h):
        """找能容纳 need 的最小纹理"""
        best = None
        for (w, h), files in by_size.items():
            if w >= need_w and h >= need_h:
                waste = w * h - need_w * need_h
                if best is None or waste < best[0]:
                    best = (waste, w, h, files)
        return best

    # 1. 先做配对
    pairs = []
    for a in atlases:
        p = os.path.join(cache, a['file'].split('\\')[-1])
        try:
            info = laya.parse_laya_atlas(open(p, 'rb').read())
        except Exception:
            continue
        if not info or not info['frames']:
            continue
        mx = max(fr['x'] + fr['w'] for fr in info['frames'])
        my = max(fr['y'] + fr['h'] for fr in info['frames'])
        cand = find_tex(mx, my)
        if cand is None:
            continue
        waste, w, h, files = cand
        pairs.append(dict(atlas=a['file'], info=info, need=(mx, my),
                          tex_size=(w, h), tex_candidates=files))

    print(f'paired {len(pairs)}/{len(atlases)}')

    # 2. 建立「纹理 -> atlas 列表」反查，同一纹理可服务多个 atlas 时取最贴合
    tex_to_atlas = collections.defaultdict(list)
    for i, pr in enumerate(pairs):
        for f in pr['tex_candidates']:
            tex_to_atlas[f].append(i)

    # 3. 解码纹理（每个只解一次），切图
    decoded = {}
    meta = []
    ok = fail = 0

    for pr in pairs:
        # 选一个候选纹理：优先选只被少数 atlas 用到的
        cands = sorted(pr['tex_candidates'], key=lambda f: len(tex_to_atlas[f]))
        tex_file = None
        for f in cands:
            if f in decoded or True:
                tex_file = f
                break
        if tex_file is None:
            continue

        if tex_file not in decoded:
            try:
                decoded[tex_file] = laya.decode_ktx(os.path.join(cache, tex_file.split('\\')[-1]))
            except Exception as e:
                decoded[tex_file] = None
        tex = decoded[tex_file]
        if tex is None:
            fail += 1
            continue

        info = pr['info']
        atlas_id = os.path.splitext(os.path.basename(pr['atlas']))[0]
        safe_tex = os.path.splitext(info['texture'])[0].replace('/', '_').replace('\\', '_')

        # 输出整张图集
        sheet_name = f'{safe_tex}__{atlas_id}.png'
        tex.save(os.path.join(outdir, sheet_name))

        # 切帧
        frames_meta = []
        for fr in info['frames']:
            x, y, w, h = fr['x'], fr['y'], fr['w'], fr['h']
            if w <= 0 or h <= 0 or x + w > tex.width or y + h > tex.height:
                continue
            frames_meta.append(dict(name=fr['name'], x=x, y=y, w=w, h=h,
                                    ox=fr['ox'], oy=fr['oy']))
        meta.append(dict(atlas=atlas_id, texture=info['texture'],
                         sheet=sheet_name, tex_size=[tex.width, tex.height],
                         frames=frames_meta))
        ok += 1

        if ok % 50 == 0:
            print(f'  ...{ok} atlases done')

    json.dump(meta, open(os.path.join(outdir, 'atlas_frames.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(f'done ok={ok} fail={fail}  frames_total={sum(len(m["frames"]) for m in meta)}')


if __name__ == '__main__':
    main()
