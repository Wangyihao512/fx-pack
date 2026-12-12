"""Fetch only the zip central directory of a remote file via HTTP Range, then
optionally download selected entries by range. Saves bandwidth on huge XAPKs."""
import struct, sys, urllib.request, os, json

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

def size_of(url):
    req = urllib.request.Request(url, headers=UA, method='HEAD')
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers['Content-Length'])

def get_range(url, start, end):
    req = urllib.request.Request(url, headers={**UA, 'Range': f'bytes={start}-{end}'})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()

def fetch(url, start, end, out):
    data = get_range(url, start, end)
    with open(out, 'wb') as f:
        f.write(data)
    return len(data)

def parse_cd(url, total):
    tail_len = min(1024 * 1024, total)
    tail = get_range(url, total - tail_len, total - 1)
    i = tail.rfind(b'PK\x05\x06')
    if i < 0:
        raise SystemExit('no EOCD')
    (sig, disk, cd_disk, n_disk, n_total, cd_size, cd_off, clen) = struct.unpack('<IHHHHIIH', tail[i:i+22])
    print(f'EOCD: entries={n_total} cd_size={cd_size} cd_off={cd_off} comment={clen}')
    # zip64?
    if cd_off == 0xFFFFFFFF or cd_size == 0xFFFFFFFF:
        j = tail.rfind(b'PK\x06\x06')
        if j >= 0:
            (_, sz_eocd64, _, _, _, _, _, _, n_total, cd_size, cd_off) = struct.unpack('<IQHHIIQQQQ', tail[j:j+56])
            print(f'ZIP64: entries={n_total} cd_size={cd_size} cd_off={cd_off}')
    cd = get_range(url, cd_off, cd_off + cd_size - 1)
    entries = []
    p = 0
    while p < len(cd) - 4 and cd[p:p+4] == b'PK\x01\x02':
        (sig, vmade, vneed, flags, method, mtime, mdate, crc, csize, usize,
         nlen, elen, clen2, dstart, iattr, eattr, lho) = struct.unpack('<IHHHHHHIIIHHHHHII', cd[p:p+46])
        name = cd[p+46:p+46+nlen].decode('utf-8', 'replace')
        extra = cd[p+46+nlen:p+46+nlen+elen]
        # zip64 extra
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
        entries.append(dict(name=name, method=method, csize=csize, usize=usize,
                            lho=lho, nlen=nlen, elen=elen))
        p += 46 + nlen + elen + clen2
    return entries

def extract_entry(url, e, outdir):
    # local header: read 30+nlen+elen bytes to find data offset
    lh = get_range(url, e['lho'], e['lho'] + 29)
    (sig, ver, flags, method, t, d, crc, csize, usize, nlen, elen) = struct.unpack('<IHHHHHIIIHH', lh)
    data_off = e['lho'] + 30 + nlen + elen
    out = os.path.join(outdir, os.path.basename(e['name']))
    got = fetch(url, data_off, data_off + e['csize'] - 1, out)
    print(f"  {e['name']} -> {out} ({got} bytes compressed, usize={e['usize']}, method={e['method']})")
    return out

if __name__ == '__main__':
    url = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else 'list'
    total = size_of(url)
    print('remote size', total)
    ents = parse_cd(url, total)
    print('entries parsed:', len(ents))
    for e in sorted(ents, key=lambda x: -x['usize'])[:40]:
        print(f"  {e['usize']:>12}  {e['csize']:>12}  m{e['method']}  {e['name']}")
    if mode == 'extract':
        outdir = sys.argv[3]
        os.makedirs(outdir, exist_ok=True)
        want = sys.argv[4:] if len(sys.argv) > 4 else []
        for e in ents:
            if any(w in e['name'] for w in want):
                extract_entry(url, e, outdir)
    with open('cdump.json', 'w', encoding='utf-8') as f:
        json.dump(ents, f, ensure_ascii=False, indent=1)
