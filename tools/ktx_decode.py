"""圣树唤歌(LayaAir) KTX1.1 / ASTC 纹理解码。
KTX1.1 header: 12B identifier + 13 * u32 fields + keyValueData + mip levels.
"""
import sys, os, struct
import texture2ddecoder
from PIL import Image

ASTC_BLOCK = {
    0x93B0: (4, 4), 0x93D0: (4, 4), 0x93B1: (5, 4), 0x93D1: (5, 4),
    0x93B2: (5, 5), 0x93D2: (5, 5), 0x93B3: (6, 5), 0x93D3: (6, 5),
    0x93B4: (6, 6), 0x93D4: (6, 6), 0x93B5: (8, 5), 0x93D5: (8, 5),
    0x93B6: (8, 6), 0x93D6: (8, 6), 0x93B7: (8, 8), 0x93D7: (8, 8),
    0x9278: (4, 4), 0x9279: (5, 4), 0x927A: (5, 5), 0x927B: (6, 5),
    0x927C: (6, 6), 0x927D: (8, 5), 0x927E: (8, 6), 0x927F: (8, 8),
}
GL_UNSIGNED_BYTE = 0x1401


def decode(path, out=None):
    b = open(path, 'rb').read()
    if b[:12] != b'\xabKTX 11\xbb\r\n\x1a\n':
        raise ValueError('not KTX 1.1')
    f = struct.unpack_from('<13I', b, 12)
    (endianness, glType, glTypeSize, glFormat, glInternalFormat, glBaseInternalFormat,
     pw, ph, pdepth, numArrays, numFaces, numMips, kvBytes) = f
    off = 12 + 13 * 4
    kv = b[off:off + kvBytes]
    off += kvBytes
    if numMips == 0:
        numMips = 1

    # 解析 key/value（KTXorientation / KTXswizzle 等）
    kvmap = {}
    p = 0
    while p + 4 <= len(kv):
        sz = struct.unpack_from('<I', kv, p)[0]; p += 4
        raw = kv[p:p + sz]; p += sz
        raw = raw.rstrip(b'\x00')
        if b'\x00' in raw:
            k, v = raw.split(b'\x00', 1)
            kvmap[k.decode('ascii', 'replace')] = v.decode('ascii', 'replace')
    if kvmap:
        print('   kv:', kvmap)

    levels = []
    w, h = pw, ph
    for _ in range(numMips):
        imgSize = struct.unpack_from('<I', b, off)[0]; off += 4
        data = b[off:off + imgSize]; off += imgSize
        levels.append((w, h, data))
        w = max(1, w // 2); h = max(1, h // 2)

    w, h, data = levels[0]
    block = ASTC_BLOCK.get(glInternalFormat)
    if block is None:
        raise ValueError(f'unsupported internal format {glInternalFormat:#x}')
    need = ((w + block[0] - 1) // block[0]) * ((h + block[1] - 1) // block[1]) * 16
    print(f'   {w}x{h} fmt={glInternalFormat:#x} block={block[0]}x{block[1]} '
          f'data={len(data)} need={need} mips={numMips}')
    if len(data) < need:
        raise ValueError(f'short data {len(data)} < {need}')

    # 压缩纹理：glType / glFormat 必须为 0
    if glType == 0 and glFormat == 0:
        rgba = texture2ddecoder.decode_astc(data[:need], w, h, block[0], block[1])
        im = Image.frombytes('RGBA', (w, h), rgba, 'raw', 'BGRA')
    else:
        raise ValueError(f'unexpected glType={glType:#x} glFormat={glFormat:#x}')

    sw = kvmap.get('KTXswizzle', 'rgba')
    if sw and sw != 'rgba':
        im = im.convert('RGBA')
    if out:
        im.save(out)
    return im


if __name__ == '__main__':
    for f in sys.argv[1:]:
        print('==', os.path.basename(f))
        out = os.path.splitext(f)[0] + '.png'
        try:
            im = decode(f, out)
            print('   ->', out, im.size)
        except Exception as e:
            print('   ERR', repr(e)[:200])
