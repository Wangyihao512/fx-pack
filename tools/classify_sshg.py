"""圣树唤歌资源分类器：把 3240 个无扩展名缓存文件识别出真实类型。"""
import os, sys, struct, json, collections

sys.path.insert(0, os.path.dirname(__file__))
import laya

KTX_ID = b'\xabKTX 11\xbb\r\n\x1a\n'


def classify(path):
    with open(path, 'rb') as f:
        head = f.read(64)
    size = os.path.getsize(path)

    if head[:12] == KTX_ID:
        try:
            with open(path, 'rb') as f:
                info = laya.read_ktx(f.read())
            return dict(kind='ktx', w=info['w'], h=info['h'], fmt='etc2a8',
                        internal=info['internal'], size=size)
        except Exception as e:
            return dict(kind='ktx_broken', err=str(e), size=size)

    if head[:4] == b'PK\x03\x04':
        return dict(kind='zip', size=size)
    if head[:4] == b'OggS':
        return dict(kind='ogg', size=size)
    if head[:3] == b'ID3' or head[:2] == b'\xff\xfb':
        return dict(kind='mp3', size=size)
    if head[:4] == b'RIFF':
        return dict(kind='wav', size=size)
    if head[:4] == b'\x89PNG':
        return dict(kind='png', size=size)
    if head[:3] == b'\xff\xd8\xff':
        return dict(kind='jpg', size=size)

    if laya.is_laya_atlas(head + b'\x00' * 32):
        try:
            with open(path, 'rb') as f:
                a = laya.parse_laya_atlas(f.read())
            return dict(kind='atlas', texture=a['texture'], frames=len(a['frames']),
                        paths=a['paths'][:5], size=size)
        except Exception as e:
            return dict(kind='atlas_broken', err=str(e), size=size)

    # JSON / XML / 文本
    try:
        txt = head.decode('utf-8')
        if txt.lstrip().startswith(('{', '[')):
            return dict(kind='json', size=size)
        if txt.lstrip().startswith('<'):
            return dict(kind='xml', size=size)
    except Exception:
        pass

    return dict(kind='bin', head=head[:8].hex(), size=size)


def main():
    root = sys.argv[1]
    out = sys.argv[2]
    files = []
    for dirpath, _, names in os.walk(root):
        for n in names:
            p = os.path.join(dirpath, n)
            rel = os.path.relpath(p, root)
            r = classify(p)
            r['file'] = rel
            files.append(r)

    json.dump(files, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    tally = collections.Counter(f['kind'] for f in files)
    print(f'total {len(files)}')
    for k, v in tally.most_common():
        sz = sum(f['size'] for f in files if f['kind'] == k)
        print(f'  {k:<14} {v:>5}  {sz/1048576:>8.1f} MB')

    atlases = [f for f in files if f['kind'] == 'atlas']
    print(f'\natlas 样本:')
    for a in atlases[:5]:
        print(f"  {a['file']:<18} tex={a['texture']:<24} frames={a['frames']}")


if __name__ == '__main__':
    main()
