"""圣树唤歌：按帧表切图，输出单帧 PNG（只导出特效相关图集）。"""
import os, sys, json, re, collections
sys.path.insert(0, os.path.dirname(__file__))
import laya
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

FX_KEYWORDS = ('effect', 'skill', 'buff', 'hit', 'hurt', 'attack', 'boom', 'explode',
               'fire', 'ice', 'thunder', 'light', 'magic', 'slash', 'trail', 'flash',
               'aura', 'glow', 'spark', 'smoke', 'blood', 'shield', 'heal', 'summon',
               'bullet', 'missile', 'arrow', 'impact', 'wave', 'ring', 'circle')


def is_fx(frame_names):
    low = ' '.join(frame_names).lower()
    return any(k in low for k in FX_KEYWORDS)


def main():
    outdir = sys.argv[1]
    frames_dir = os.path.join(outdir, 'frames')
    os.makedirs(frames_dir, exist_ok=True)
    meta = json.load(open(os.path.join(outdir, 'atlas_frames.json'), encoding='utf-8'))

    total = 0
    fx_atlases = 0
    for m in meta:
        sheet_path = os.path.join(outdir, m['sheet'])
        if not os.path.exists(sheet_path):
            continue
        names = [f['name'] for f in m['frames']]
        if not is_fx(names):
            continue
        fx_atlases += 1
        sheet = Image.open(sheet_path).convert('RGBA')
        base = os.path.splitext(m['sheet'])[0]
        d = os.path.join(frames_dir, base)
        os.makedirs(d, exist_ok=True)
        for fr in m['frames']:
            x, y, w, h = fr['x'], fr['y'], fr['w'], fr['h']
            if w <= 0 or h <= 0 or x + w > sheet.width or y + h > sheet.height:
                continue
            crop = sheet.crop((x, y, x + w, y + h))
            safe = re.sub(r'[^\w.\-]', '_', fr['name'])
            crop.save(os.path.join(d, f'{safe}.png'))
            total += 1
        if fx_atlases % 50 == 0:
            print(f'  ...{fx_atlases} fx atlases, {total} frames')

    print(f'fx atlases={fx_atlases}  frames={total}')


if __name__ == '__main__':
    main()
