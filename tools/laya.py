"""圣树唤歌 (LayaAir) 资源解码器
=================================
实测结论（2026-12-11 验证）：
  * .ktx 文件 = KTX 1.1 容器 + **ETC2A8** 块数据（16 字节/块，非 ASTC！）
    - glInternalFormat = 0x9278 会误导成 ASTC_4x4，但载荷实际是 ETC2 RGB8 + Alpha8
    - texture2ddecoder.decode_etc2a8 直接吃完整载荷即可，无需平面重排
  * .atlas 文件 = LayaAir 自定义二进制，含帧表 + 动画数据 + 节点树
"""
import struct
import numpy as np
import texture2ddecoder as t
from PIL import Image

KTX_ID = b'\xabKTX 11\xbb\r\n\x1a\n'


# ---------------------------------------------------------------- KTX / ETC2A8
def read_ktx(path_or_bytes):
    """解析 KTX 1.1 头，返回 (w, h, payload, internal_format)"""
    b = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else open(path_or_bytes, 'rb').read()
    if b[:12] != KTX_ID:
        return None
    f = struct.unpack_from('<13I', b, 12)
    internal = f[4]
    w, h = f[6], f[7]
    kvb = f[12]
    off = 12 + 52 + kvb
    sz = struct.unpack_from('<I', b, off)[0]
    return dict(w=w, h=h, data=b[off + 4: off + 4 + sz],
                internal=internal, glType=f[1], glFormat=f[3], mips=f[11])


def decode_ktx(path_or_bytes, force_format=None):
    """解码成 PIL.Image (RGBA)。实测 ETC2A8 是圣树唤歌的唯一格式。"""
    info = read_ktx(path_or_bytes)
    if info is None:
        return None
    w, h, data = info['w'], info['h'], info['data']
    fmt = force_format or 'etc2a8'

    decoders = {
        'etc2a8': lambda: t.decode_etc2a8(data, w, h),
        'etc2a1': lambda: t.decode_etc2a1(data, w, h),
        'etc2': lambda: t.decode_etc2(data, w, h),
        'etc1': lambda: t.decode_etc1(data, w, h),
        'astc4x4': lambda: t.decode_astc(data, w, h, 4, 4),
        'bc7': lambda: t.decode_bc7(data, w, h),
        'bc3': lambda: t.decode_bc3(data, w, h),
    }
    fn = decoders.get(fmt)
    if fn is None:
        raise ValueError(f'unknown format {fmt}')
    raw = fn()
    im = Image.frombytes('RGBA', (w, h), raw, 'raw', 'BGRA')
    im.info['ktx_format'] = fmt
    im.info['ktx_internal'] = info['internal']
    return im


def is_ktx(path_or_bytes):
    b = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else open(path_or_bytes, 'rb').read(12)
    return b[:12] == KTX_ID


# ---------------------------------------------------------------- LayaAir atlas
def parse_laya_atlas(path_or_bytes):
    """解析 LayaAir 二进制 .atlas。
    返回 dict(version, texture, frames=[{name,x,y,w,h,ox,oy}], animations={name:[frame,...]}, paths=[...])
    """
    b = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else open(path_or_bytes, 'rb').read()
    if not b or b[0] != 1:
        return None
    p = 1
    nlen = struct.unpack_from('<H', b, p)[0]; p += 2
    tex = b[p:p + nlen].decode('utf-8', 'replace'); p += nlen
    cnt = struct.unpack_from('<H', b, p)[0]; p += 2

    frames = []
    for _ in range(cnt):
        if p + 2 > len(b):
            break
        nlen = struct.unpack_from('<H', b, p)[0]; p += 2
        name = b[p:p + nlen].decode('utf-8', 'replace').rstrip('\x00'); p += nlen
        # 记录布局：3×f32(12) + 4×u32 矩形(16) + 2×f32 偏移(8) + u32 标志(4) = 40
        if p + 40 > len(b):
            break
        ax, ay, az = struct.unpack_from('<3f', b, p)
        x, y, w, h = struct.unpack_from('<4I', b, p + 12)
        ox, oy = struct.unpack_from('<2f', b, p + 28)
        flags = struct.unpack_from('<I', b, p + 36)[0]
        p += 40
        frames.append(dict(name=name, x=x, y=y, w=w, h=h, ox=ox, oy=oy,
                           anchor=(ax, ay, az), flags=flags))

    # 尾部：动画与路径信息（尽力解析）
    tail = b[p:]
    animations = {}
    paths = []
    try:
        # 提取所有可打印的 ascii 路径（effects/... 之类）
        cur = b''
        for ch in tail:
            if 32 <= ch < 127:
                cur += bytes([ch])
            else:
                if len(cur) >= 6 and (b'/' in cur or cur.endswith(b'.png')):
                    paths.append(cur.decode('ascii'))
                cur = b''
        if len(cur) >= 6:
            paths.append(cur.decode('ascii'))
    except Exception:
        pass

    return dict(version=b[0], texture=tex, frames=frames,
                animations=animations, paths=paths, raw_tail=tail)


def is_laya_atlas(path_or_bytes):
    b = path_or_bytes if isinstance(path_or_bytes, (bytes, bytearray)) else open(path_or_bytes, 'rb').read(8)
    if len(b) < 4 or b[0] != 1:
        return False
    nlen = struct.unpack_from('<H', b, 1)[0]
    if not (3 <= nlen <= 64) or len(b) < 3 + nlen:
        return False
    try:
        name = b[3:3 + nlen].decode('ascii')
    except Exception:
        return False
    return name.lower().endswith(('.png', '.jpg', '.webp'))


# ---------------------------------------------------------------- 图集切图
def slice_atlas(image, frames):
    """按帧表切出子图，返回 {name: PIL.Image}"""
    out = {}
    W, H = image.size
    for fr in frames:
        x, y, w, h = fr['x'], fr['y'], fr['w'], fr['h']
        if w <= 0 or h <= 0:
            continue
        x2, y2 = min(x + w, W), min(y + h, H)
        if x >= W or y >= H:
            continue
        out[fr['name']] = image.crop((x, y, x2, y2))
    return out
