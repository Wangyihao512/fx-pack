"""KR4 批量下载：并发 HTTP Range 抽取嵌套 zip 内全部特效资源。"""
import os, sys, json, struct, time
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, r'D:\work\game-unpack-analyze')
import range_zip as rz
import nested_zip as nz

URL = open(r'D:\work\game-unpack-analyze\xapk_url.txt').read().strip()
MANIFEST = r'D:\work\game-unpack-analyze\kr4_manifest.json'
OUTROOT = r'D:\work\game-unpack-analyze\kr4_out'

_state = {}


def init():
    total, ents = nz.resolve(URL)
    tgt = next(e for e in ents if e['name'] == 'kr4_assets.apk')
    base = nz.entry_data_offset(URL, tgt)
    _state['base'] = base
    print(f'assets.apk base={base} size={tgt["usize"]}')


def fetch_one(e):
    """下载单个条目（stored 或 deflate）"""
    base = _state['base']
    lh = rz.get_range(URL, base + e['lho'], base + e['lho'] + 29)
    sig, ver, flags, method, t, d, crc, csize, usize, nlen, elen = struct.unpack('<IHHHHHIIIHH', lh)
    if sig != 0x04034b50:
        return None
    off = base + e['lho'] + 30 + nlen + elen
    for attempt in range(3):
        try:
            raw = rz.get_range(URL, off, off + e['csize'] - 1)
            if len(raw) != e['csize']:
                raise IOError('short read')
            if e['method'] == 8:
                import zlib
                raw = zlib.decompress(raw, -15)
            rel = e['name'].replace('assets/KR4/', '')
            out = os.path.join(OUTROOT, rel.replace('/', os.sep))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, 'wb') as f:
                f.write(raw)
            return rel
        except Exception:
            time.sleep(0.5 + attempt)
    return None


def main():
    init()
    man = json.load(open(MANIFEST, encoding='utf-8'))
    tasks = []
    for cat in ('anim', 'atlas', 'particle'):
        for e in man.get(cat, []):
            tasks.append((cat, e))
    print(f'total tasks={len(tasks)}')

    done = fail = 0
    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = {ex.submit(fetch_one, e): (cat, e) for cat, e in tasks}
        for fu in as_completed(futs):
            cat, e = futs[fu]
            r = fu.result()
            if r:
                done += 1
            else:
                fail += 1
            if (done + fail) % 100 == 0:
                print(f'  {done+fail}/{len(tasks)}  ok={done} fail={fail}', flush=True)
    print(f'FINISHED ok={done} fail={fail}')


if __name__ == '__main__':
    main()
