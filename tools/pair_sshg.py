"""圣树唤歌资源导出：atlas <-> KTX 配对，切图并输出 PNG。"""
import os, sys, json, struct, collections, shutil
sys.path.insert(0, os.path.dirname(__file__))
import laya
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def build_texture_index(cache_dir):
    """扫描所有 KTX，按 (w,h) 建索引，用于与 atlas 配对。"""
    idx = collections.defaultdict(list)
    for dirpath, _, names in os.walk(cache_dir):
        for n in names:
            p = os.path.join(dirpath, n)
            try:
                with open(p, 'rb') as f:
                    head = f.read(12)
                if head != laya.KTX_ID:
                    continue
                with open(p, 'rb') as f:
                    info = laya.read_ktx(f.read())
                idx[(info['w'], info['h'])].append((p, info))
            except Exception:
                pass
    return idx


def main():
    cache = sys.argv[1]
    outdir = sys.argv[2]
    inventory = json.load(open(sys.argv[3], encoding='utf-8'))
    os.makedirs(outdir, exist_ok=True)

    atlases = [f for f in inventory if f['kind'] == 'atlas']
    ktxs = [f for f in inventory if f['kind'] == 'ktx']
    print(f'atlas={len(atlases)}  ktx={len(ktxs)}')

    # atlas 声明的纹理尺寸 = 帧矩形最大值上界，需与 KTX 尺寸匹配
    # 策略：按文件名哈希无关联，改按「帧坐标能装进纹理」+ 纹理唯一性配对
    ktx_by_size = collections.defaultdict(list)
    for k in ktxs:
        ktx_by_size[(k['w'], k['h'])].append(k)

    manifest = []
    decoded_cache = {}

    for a in atlases:
        p = os.path.join(cache, a['file'])
        try:
            info = laya.parse_laya_atlas(open(p, 'rb').read())
        except Exception:
            continue
        if not info or not info['frames']:
            continue

        maxx = max(fr['x'] + fr['w'] for fr in info['frames'])
        maxy = max(fr['y'] + fr['h'] for fr in info['frames'])

        # 候选：尺寸能容纳所有帧
        cands = []
        for (w, h), lst in ktx_by_size.items():
            if w >= maxx and h >= maxy:
                cands.append(((w - maxx) + (h - maxy), w, h, lst))
        if not cands:
            continue
        cands.sort()
        _, w, h, lst = cands[0]

        entry = dict(atlas=a['file'], texture_name=info['texture'],
                     frames=len(info['frames']), need=(maxx, maxy),
                     tex_size=(w, h), candidates=len(lst))
        manifest.append(entry)

    json.dump(manifest, open(os.path.join(outdir, 'pairing.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(f'paired {len(manifest)} / {len(atlases)}')
    for m in manifest[:10]:
        print(f"  {m['atlas']:<18} tex={m['texture_name']:<26} frames={m['frames']:>3} "
              f"need={m['need']} tex={m['tex_size']} cands={m['candidates']}")


if __name__ == '__main__':
    main()
