# FX Pack — 两款手游特效资源解包合集

《王国保卫战4：复仇》+《圣树唤歌》全量特效资源，含 Unity 直接可用的重建管线。

**20008 文件 / 962.6 MB**

---

## 一、结论：两款引擎与格式对照

| | 王国保卫战4 (KR4) | 圣树唤歌 (SSHG) |
|---|---|---|
| 引擎 | Cocos2d-x (`libcocos2dcpp.so`) | LayaAir (`liblayaair.so` + V8) |
| 包体 | XAPK 840MB → `kr4_assets.apk` 820MB | APK 427MB，单包 |
| 资源加密 | **无**，zip stored 未压缩 | **无**，但格式私有 |
| 纹理 | **PNG 图集**（标准） | **KTX 容器 + ETC2A8** |
| 动画 | **TexturePacker plist**（XML） | **LayaAir 二进制 atlas** |
| Unity 可用 | ✅ 原生可读 | ✅ 需转换（已提供） |

---

## 二、重大发现：圣树唤歌 KTX 不是 ASTC

这是整个项目最关键的一处踩坑，记录下来避免后来者重复。

### 误导点

KTX 1.1 头部字段：

```
glType          = 0
glFormat        = 0
glInternalFormat = 0x9278   ← 这个值在 OpenGL 规范里是 GL_COMPRESSED_RGBA_ASTC_4x4_KHR
width/height    = 2048×2048
imageSize       = 4194304   ← 恰好等于 ceil(2048/4)² × 16，ASTC 4x4 的块大小
```

**头部每一个字段都在暗示 ASTC 4x4**，而且尺寸校验完全吻合。按 ASTC 解码，能得到有轮廓但全是黑白噪点、背景品红的图像——看起来像是「数据被加扰」。

### 真相

载荷实际是 **ETC2A8**：每 4×4 块 8 字节 RGB（ETC2）+ 8 字节 Alpha，共 16 字节。

```
2048×2048 → 512×512 块 × 16 字节 = 4194304  ← 与 ASTC 4x4 完全相同！
625×157   → 157×40   块 × 16 字节 = 100480   ← 同样相同
```

**ASTC 4x4 和 ETC2A8 的块大小都是 16 字节，所以 imageSize 校验完全无法区分两者。** 这是根本原因。

### 验证

```python
# 错误的做法：按 ASTC 解码
raw = texture2ddecoder.decode_astc(data, w, h, 4, 4)   # → 黑白噪点 + 品红背景

# 正确的做法：按 ETC2A8 解码
raw = texture2ddecoder.decode_etc2a8(data, w, h)       # → 完美彩色立绘
```

解码结果对比（同一文件 `168567e0`，2048×2048）：

| 格式 | 结果 |
|---|---|
| ASTC 4x4 | 品红背景 68%，主体黑白噪点剪影，无彩色 |
| **ETC2A8** | **4 张完整彩色角色立绘，透明通道正确** |

---

## 三、目录结构

```
fx-pack/
├─ kr4/                          王国保卫战4
│  ├─ animations/                1145 个帧动画描述 plist（68 MB）
│  │  ├─ Fx/                     20  通用特效：爆炸/冰冻/毒/传送/烟雾
│  │  ├─ Powers/                 9   大招：死亡射线/灵魂冲击/奥术新星
│  │  ├─ Heroes/                 190 英雄技能
│  │  ├─ Enemies/                248 敌人特效
│  │  ├─ Races/                  317 各防御塔
│  │  ├─ Specials/               61  特殊单位
│  │  ├─ Items/ Levels/ Map/ ...
│  ├─ atlases/                   142 组图集（png + plist，357 MB）
│  └─ particles/                 2   粒子 plist
│
├─ sshg/                         圣树唤歌
│  ├─ atlases/                   481 个图集 PNG（129 MB）
│  ├─ frames/                    18081 个特效帧 PNG（408 MB）
│  │  └─ <图集名>__<哈希>/        按图集分目录
│  └─ meta/
│     ├─ atlas_frames.json       帧表（22106 帧坐标）
│     └─ atlas_meta_wrapped.json Unity JsonUtility 兼容格式
│
├─ unity/Editor/                 Unity 导入脚本
│  ├─ KR4ImportProbe.cs          KR4 三步重建管线
│  └─ LayaAtlasImporter.cs       SSHG 三步重建管线
│
└─ tools/                        转换脚本
   ├─ laya.py                    ★ KTX(ETC2A8) + LayaAir atlas 解析核心
   ├─ export_sshg.py             SSHG 图集导出
   ├─ slice_sshg.py              SSHG 切帧
   ├─ kr4_fetch.py               KR4 按需 Range 下载
   ├─ classify_sshg.py           资源类型识别
   ├─ range_zip.py               HTTP Range 远程读 zip
   └─ nested_zip.py              嵌套 zip 解析（XAPK）
```

---

## 四、Unity 重建管线

### KR4（Cocos2d-x）

```csharp
// 图集 -> Sprite（TexturePacker 左上原点 -> Unity 左下）
var r = new Rect(texRect.x, tex.height - texRect.y - h, w, h);
var pivot = new Vector2(0.5f - offset.x/srcW, 0.5f - offset.y/srcH);
Sprite.Create(tex, r, pivot, 100f, 0, SpriteMeshType.FullRect,
              new Vector4(0, 0, srcW, srcH));
```

实测：490 Sprite / 17 AnimationClip / 粒子系统，逐帧截图验证通过。

### SSHG（LayaAir）

```csharp
// 图集 -> Sprite（LayaAir 同样左上原点，额外带 ox/oy 偏移）
var rect = new Rect(fr.x, tex.height - fr.y - h, w, h);
var pivot = new Vector2(0.5f - fr.ox/fr.w, 0.5f + fr.oy/fr.h);
```

实测：**481 图集 / 22106 Sprite / 2332 AnimationClip**，零报错。

### 执行

```powershell
$u = "C:\Program Files\Unity\Hub\Editor\2022.3.62f3c1\Editor\Unity.exe"
$p = "<你的工程路径>"

# KR4
& $u -batchmode -nographics -quit -projectPath $p -executeMethod KR4Import.KR4ImportProbe.BuildAtlas
& $u -batchmode -nographics -quit -projectPath $p -executeMethod KR4Import.KR4ImportProbe.BuildAnimations
& $u -batchmode -nographics -quit -projectPath $p -executeMethod KR4Import.KR4ImportProbe.BuildParticleAndScene

# SSHG
& $u -batchmode -nographics -quit -projectPath $p -executeMethod LayaImport.LayaAtlasImporter.BuildSprites
& $u -batchmode -nographics -quit -projectPath $p -executeMethod LayaImport.LayaAtlasImporter.BuildAnimations
& $u -batchmode -nographics -quit -projectPath $p -executeMethod LayaImport.LayaAtlasImporter.BuildScene
```

---

## 五、格式规范

### KR4 帧动画 plist

```xml
<key>explosion_run</key>
<dict>
  <key>prefix</key><string>explosion_normal</string>
  <key>fromIndex</key><integer>1</integer>
  <key>toIndex</key><integer>21</integer>
</dict>
```

多图层版本额外带 `layerStart` / `layerEnd`。

### KR4 图集 plist

标准 TexturePacker format 3：

```xml
<key>explosion_normal_0008.png</key>
<dict>
  <key>spriteOffset</key><string>{0,0}</string>
  <key>spriteSize</key><string>{136,184}</string>
  <key>textureRect</key><string>{{397,887},{136,184}}</string>
  <key>textureRotated</key><false/>
</dict>
```

> 注意：有 5 帧 `textureRect` 会越出图集边界几像素（TexturePacker 边缘吸附），需 clamp。

### KR4 粒子 plist

标准 Cocos2d 粒子，40+ 字段：

```
angle / angleVariance / blendFuncSource(770) / blendFuncDestination(1)
duration / emitterType / maxParticles(400) / particleLifespan(0.2)
speed(250) / speedVariance(150) / radialAcceleration(-150)
startParticleSize(40) / finishParticleSize(10)
startColorRGBA / finishColorRGBA / rotationStart / gravityx,y
```

### SSHG KTX

```
12B  identifier: AB 4B 54 58 20 31 31 BB 0D 0A 1A 0A
13×u32 头部: endianness, glType=0, glTypeSize, glFormat=0,
             glInternalFormat=0x9278, glBaseInternalFormat=6408,
             w, h, depth, arrays, faces, mips, kvBytes
kvBytes  "KTXOrientation\0S=r,T=d,R=i"
u32     imageSize
bytes   ETC2A8 块数据（16 字节/4×4 块）
```

### SSHG LayaAir atlas

```
u8    version = 1
u16   textureNameLen
char  textureName          "glitter.png"
u16   frameCount
循环 frameCount 次:
  u16   nameLen
  char  name               "effects/skill/dianji/dianji_039"
  f32×3 anchor             通常 (0, x, y)
  u32×4 rect               x, y, w, h
  f32×2 offset             ox, oy
  u32   flags              0xFFFFFFFF
尾部: 动画名表 + 时间轴 + 节点树（本项目未使用）
```

---

## 六、资源获取方式（无需下载整包）

KR4 的 `kr4_assets.apk` 内 2749 个条目**全部 `method 0`（未压缩）**，可以直接 HTTP Range 抓单个文件：

```python
# tools/range_zip.py + tools/nested_zip.py
total, ents = nz.resolve(xapk_url)                    # 读中央目录
tgt = next(e for e in ents if e['name'] == 'kr4_assets.apk')
base = nz.entry_data_offset(xapk_url, tgt)            # 计算嵌套偏移
inner = nz.parse_inner(xapk_url, base, tgt['usize'])  # 解析内层 zip
# 然后按 lho + 30 + nlen + elen 计算绝对偏移，Range 取
```

整个 1431 个特效文件仅传输 425.8 MB，避免下载 840MB 整包。

---

## 七、踩坑记录

| 问题 | 原因 | 解法 |
|---|---|---|
| SSHG KTX 解出黑白噪点 | 误判为 ASTC 4x4 | 实为 ETC2A8，块大小同为 16B |
| Unity `Could not create sprite` | TexturePacker 帧越界 | `Mathf.Clamp` 裁剪到图集边界 |
| Unity JsonUtility 返回空 | 不支持顶层数组 | 包一层 `{"items":[...]}` |
| `AssetDatabase.CreateAsset` 失败 | 目标目录不存在 | 先 `Directory.CreateDirectory` |
| Unity `TextureFormat` 无 `ASTC_5x4` 等 | 枚举只到 4x4/5x5/6x6/8x8/10x10/12x12 | 就近映射 |
| LayaAir atlas 帧坐标巨大 | 40 字节结构偏移算错 | 3f + 4u32 + 2f + u32 = 40 |

---

## 八、许可

资源版权归原厂商所有（Ironhide Game Studio / 上海歆瑷网络科技）。本项目仅用于技术研究与格式分析，请勿用于商业用途或二次分发。
