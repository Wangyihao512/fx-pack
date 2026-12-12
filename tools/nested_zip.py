"""Nested range reader: treat a stored entry inside a remote zip as a virtual
file, and parse its own central directory without downloading it."""
import struct, sys, os, json
import range_zip as rz

def resolve(url):
    total = rz.size_of(url)
    ents = rz.parse_cd(url, total)
    return total, ents

def entry_data_offset(url, e):
    lh = rz.get_range(url, e['lho'], e['lho'] + 29)
    (sig, ver, flags, method, t, d, crc, csize, usize, nlen, elen) = struct.unpack('<IHHHHHIIIHH', lh)
    return e['lho'] + 30 + nlen + elen

def parse_inner(url, base, size, label):
    tail_len = min(1024 * 1024, size)
    tail = rz.get_range(url, base + size - tail_len, base + size - 1)
    i = tail.rfind(b'PK\x05\x06')
    if i < 0:
        print(f'{label}: no EOCD (not a plain zip / encrypted?)')
        return None
    (sig, disk, cd_disk, n_disk, n_total, cd_size, cd_off, clen) = struct.unpack('<IHHHHIIH', tail[i:i+22])
    print(f'{label}: entries={n_total} cd_size={cd_size} cd_off={cd_off}')
    if cd_off == 0xFFFFFFFF or cd_size == 0xFFFFFFFF:
        j = tail.rfind(b'PK\x06\x06')
        if j >= 0:
            (_, sz64, _, _, _, _, _, _, n_total, cd_size, cd_off) = struct.unpack('<IQHHIIQQQQ', tail[j:j+56])
            print(f'{label} ZIP64: entries={n_total} cd_size={cd_size} cd_off={cd_off}')
    cd = rz.get_range(url, base + cd_off, base + cd_off + cd_size - 1)
    entries = []
    p = 0
    while p < len(cd) - 4 and cd[p:p+4] == b'PK\x01\x02':
        (sig, vmade, vneed, flags, method, mtime, mdate, crc, csize, usize,
         nlen, elen, clen2, dstart, iattr, eattr, lho) = struct.unpack('<IHHHHHHIIIHHHHHII', cd[p:p+46])
        name = cd[p+46:p+46+nlen].decode('utf-8', 'replace')
        extra = cd[p+46+nlen:p+46+nlen+elen]
        if csize == 0xFFFFFFFF or usize == 0xFFFFFFFF or lho == 0xFFFFFFFF:
            q = 0
            while q < len(extra) - 4:
                hid, hsz = struct.unpack('<HH', extra[q:q+4])
                if hid == 1:
                    vals = extra[q+4:q+4+hsz]
                    idx = 0
                    if usize == 0xFFFFFFFF:
                        usize = struct.unpack('<Q', vals[idx:idx+8])[0]; idx += 8
                    if csize == 0xFFFFFFFF:
                        csize = struct.unpack('<Q', vals[idx:idx+8])[0]; idx += 8
                    if lho == 0xFFFFFFFF:
                        lho = struct.unpack('<Q', vals[idx:idx+8])[0]; idx += 8
                q += 4 + hsz
        entries.append(dict(name=name, method=method, csize=csize, usize=usize, lho=lho, nlen=nlen, elen=elen))
        p += 46 + nlen + elen + clen2
    print(f'{label}: parsed {len(entries)}')
    return entries

if __name__ == '__main__':
    url = sys.argv[1]
    inner_name = sys.argv[2]
    total, ents = resolve(url)
    tgt = next(e for e in ents if e['name'] == inner_name)
    base = entry_data_offset(url, tgt)
    print(f'{inner_name}: base={base} size={tgt["usize"]}')
    inner = parse_inner(url, base, tgt['usize'], inner_name)
    if inner:
        import collections
        top = collections.Counter(e['name'].split('/')[0] for e in inner)
        print('top:', top.most_common(20))
        print('-- largest 50 --')
        for e in sorted(inner, key=lambda x: -x['usize'])[:50]:
            print(f"  {e['usize']:>12} {e['csize']:>12} m{e['method']} {e['name']}")
        json.dump(inner, open('inner.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
