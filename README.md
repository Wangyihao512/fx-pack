# FX Pack — 两款手游特效资源解包合集

《王国保卫战4：复仇》+《圣树唤歌》特效/动画资源，含 Unity 可直接运行的转换管线。

**19690 文件 / 752.5 MB**

| 模块 | 文件数 | 体积 |
|---|---:|---:|
| `kr4/` 王国保卫战4 | 1103 | 211.4 MB |
| `sshg/` 圣树唤歌 | 18561 | 535.6 MB |
| `tools/` 转换脚本 | 16 | 0.1 MB |
| `unity/` Unity 导入脚本 | 2 | — |
| `preview/` 预览图 | 3 | 3.5 MB |

---

## 一、核心结论

| | 王国保卫战4 (KR4) | 圣树唤歌 (SSHG) |
|---|---|---|
| 引擎 | Cocos2d-x (`libcocos2dcpp.so`) | LayaAir (`liblayaair.so` + V8) |
| 包体 | XAPK 840MB → `kr4_assets.apk` 820MB | APK 427MB |
| 资源加密 | **无**，zip stored 未压缩 | **无**，但格式私有 |
| 纹理 | **PNG 图集**（标准 TexturePacker） | **KTX 容器 + ETC2A8** |
| 动画 | **XML plist**（帧号区间） | **LayaAir 二进制 atlas** |
| Unity 可用 | ✅ 原生可读 | ✅ 已攻克，见下文 |

---

## 二、★ 重大发现：圣树唤歌 KTX 不是 ASTC，是 ETC2A8

这是本项目最关键的一处踩坑，**头部每一个字段都在骗人**。

### 误导链

KTX 1.1 头部：

```
glType           = 0
glFormat         = 0
glInternalFormat = 0x9278   ← OpenGL 规范里这是 GL_COMPRESSED_RGBA_ASTC_4x4_KHR
width/height     = 2048×2048
imageSize        = 4194304  ← 恰好 = ceil(2048/4)² × 16，ASTC 4x4 的块大小
kvBytes          = 32       ← "KTXOrientation\0S=r,T=d,R=i"
```

**尺寸校验完全吻合**，按 ASTC 4×4 解码能跑通，但结果是有轮廓的黑白噪点、背景全品红——看起来像"数据被加扰"。为此我尝试了块字节反转、字序反转、位反转、tile 重排、stride 扫描、ETC2/BC1/BC3/BC7 全套穷举，全部失败。

### 真相

载荷是 **ETC2A8**：每 4×4 块 = 8 字节 ETC2 RGB + 8 字节 Alpha = 16 字节。

```
2048×2048 → 512×512 块 × 16B = 4194304   ← 与 ASTC 4x4 完全相同！
625×157   → 157×40   块 × 16B = 100480    ← 同样相同
```

**ASTC 4×4 与 ETC2A8 的块大小都是 16 字节，所以 `imageSize` 校验根本无法区分两者。** 这是根本原因。

### 一行修复

```python
# ❌ 按 ASTC 解码 → 黑白噪点 + 品红背景
raw = texture2ddecoder.decode_astc(data, w, h, 4, 4)

# ✅ 按 ETC2A8 解码 → 完美彩色立绘
raw = texture2ddecoder.decode_etc2a8(data, w, h)
```

同一文件（2048×2048）双路对比：

| 格式 | 结果 |
|---|---|
| ASTC 4x4 | 品红背景 68%，主体黑白噪点剪影，零彩色 |
| **ETC2A8** | **4 张完整彩色角色立绘，透明通道正确** |

---

## 三、目录结构

```
fx-pack/
├─ kr4/                          王国保卫战4（Cocos2d-x）
│  ├─ animations/                957 个帧动画描述 plist
│  │  ├─ Races/        317       各防御塔特效
│  │  ├─ Enemies/      248       敌人特效
│  │  ├─ Heroes/       190       英雄技能
│  │  ├─ Specials/      61       特殊单位
│  │  ├─ Levels/        43       关卡内特效（已过滤掉布局数据）
│  │  ├─ Items/         34       道具特效
│  │  ├─ Reinforcement/ 31       援军特效
│  │  ├─ Fx/            20       通用特效：爆炸/冰冻/毒/传送/烟雾
│  │  ├─ Powers/         9       大招：死亡射线/灵魂冲击/奥术新星
│  │  └─ (root)          4       防御点/机械/射线
│  ├─ atlases/                   71 组图集（png + plist，共 142 文件）
│  │  └─ HD/Gameplay/            Enemies/Heroes/Items/Powers/Reinforcement/Races
│  ├─ particles/                 2 粒子 plist
│  ├─ _index.json                资源索引
│  └─ _non_fx_list.json          非特效清单（已删项记录）
│
├─ sshg/                         圣树唤歌（LayaAir）
│  ├─ atlases/                   476 个图集 PNG
│  ├─ frames_sorted/             18081 个特效帧，按语义分类
│  │  ├─ skill/        5117      技能特效
│  │  ├─ uniqueskill/  2213      大招/绝技
│  │  ├─ attack/       1171      攻击
│  │  ├─ effect/       1051      通用特效
│  │  ├─ misc/         8200      未归类
│  │  ├─ hit/           235      受击
│  │  ├─ buff/           52      增益
│  │  └─ particle/       42      粒子
│  └─ meta/
│     ├─ atlas_frames.json       帧表（22106 帧坐标）
│     └─ atlas_meta_wrapped.json Unity JsonUtility 兼容格式
│
├─ unity/Editor/                 Unity 导入脚本
│  ├─ KR4ImportProbe.cs          KR4 三步重建管线
│  └─ LayaAtlasImporter.cs       SSHG 三步重建管线
│
├─ preview/                      预览图与验证证据
│  ├─ kr4_atlas_sheet.png        40 格图集缩略
│  ├─ sshg_atlas_sheet.png       40 格图集缩略
│  ├─ sshg_fx_categories.png     4×10 分类抽样
│  ├─ PROOF_kr4_unity_playback.png   KR4 特效 Unity 逐帧渲染证据
│  └─ PROOF_sshg_unity_playback.png  SSHG 特效 Unity 逐帧渲染证据
│
├─ tools/                        转换脚本
│  ├─ laya.py                    ★ KTX(ETC2A8) + LayaAir atlas 解析核心
│  ├─ export_sshg.py             SSHG 图集导出
│  ├─ slice_sshg.py              SSHG 切帧
│  ├─ kr4_fetch.py               KR4 按需 Range 下载
│  ├─ classify_sshg.py           资源类型识别
│  ├─ range_zip.py               HTTP Range 远程读 zip
│  └─ nested_zip.py              嵌套 zip 解析（XAPK）
│
├─ INDEX.md                      详细索引
├─ manifest.csv                  全量清单（19700 行，Excel 可开）
└─ stats.json
```

---

## 四、Unity 重建管线（实测通过）

### KR4（Cocos2d-x）

```csharp
// TexturePacker 左上原点 → Unity 左下
var r = new Rect(texRect.x, tex.height - texRect.y - h, w, h);
// spriteOffset 决定 pivot
var pivot = new Vector2(0.5f - offset.x/srcW, 0.5f - offset.y/srcH);
Sprite.Create(tex, r, pivot, 100f, 0, SpriteMeshType.FullRect,
              new Vector4(0, 0, srcW, srcH));
```

实测：**490 Sprite / 17 AnimationClip / 粒子系统**，逐帧截图验证通过。

### SSHG（LayaAir）

```csharp
// LayaAir 同样左上原点，额外带 ox/oy 偏移
var rect = new Rect(fr.x, tex.height - fr.y - h, w, h);
var pivot = new Vector2(0.5f - fr.ox/fr.w, 0.5f + fr.oy/fr.h);
```

实测：**481 图集 / 22106 Sprite / 2332 AnimationClip**，零报错。

### 实测验证证据

| 证据图 | 内容 |
|---|---|
| `preview/PROOF_kr4_unity_playback.png` | 上排 6 帧：火球起爆→火团膨胀→黑烟翻滚→余烬消散；下排 3 帧：粒子系统烟雾扩散 |
| `preview/PROOF_sshg_unity_playback.png` | Abraham `effect_jian` 技能 15 帧完整序列，叶片旋转与轨迹连贯 |

### 执行

```powershell
$u = "C:\Program Files\Unity\Hub\Editor\2022.3.62f3c1\Editor\Unity.exe"
$p = "<工程路径>"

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

多图层版额外带 `layerStart` / `layerEnd`。

### KR4 图集 plist（TexturePacker format 3）

```xml
<key>explosion_normal_0008.png</key>
<dict>
  <key>spriteOffset</key><string>{0,0}</string>
  <key>spriteSize</key><string>{136,184}</string>
  <key>textureRect</key><string>{{397,887},{136,184}}</string>
  <key>textureRotated</key><false/>
</dict>
```

> 坑：有 5 帧 `textureRect` 越出图集边界几像素（TexturePacker 边缘吸附），需 clamp。

### KR4 粒子 plist（Cocos2d 标准，40+ 字段）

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
u32      imageSize
bytes    ETC2A8 块数据（16 字节/4×4 块）
```

### SSHG LayaAir atlas（自定义二进制）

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
尾部: 动画名表 + 时间轴 + 节点树
```

> 结构总长 40 字节（3f + 4u32 + 2f + u32），算错偏移会导致帧坐标变成天文数字。

---

## 六、按需下载（无需整包）

KR4 的 `kr4_assets.apk` 内 2749 个条目**全部 `method 0`（未压缩）**，可直接 HTTP Range 抓单文件：

```python
total, ents = nz.resolve(xapk_url)                    # 读中央目录
tgt = next(e for e in ents if e['name'] == 'kr4_assets.apk')
base = nz.entry_data_offset(xapk_url, tgt)            # 嵌套偏移
inner = nz.parse_inner(xapk_url, base, tgt['usize'])  # 解析内层 zip
# 按 lho + 30 + nlen + elen 算绝对偏移，Range 取
```

1431 个特效文件仅传输 425.8 MB，避免下载 840MB 整包。

---

## 七、踩坑记录

| 问题 | 原因 | 解法 |
|---|---|---|
| SSHG KTX 解出黑白噪点 | 误判为 ASTC 4x4 | **实为 ETC2A8，块大小同为 16B** |
| Unity `Could not create sprite` | TexturePacker 帧越界 | `Mathf.Clamp` 裁剪到边界 |
| Unity JsonUtility 返回空 | 不支持顶层数组 | 包一层 `{"items":[...]}` |
| `AssetDatabase.CreateAsset` 失败 | 目标目录不存在 | 先 `Directory.CreateDirectory` |
| Unity `TextureFormat` 无 `ASTC_5x4` | 枚举只有 4x4/5x5/6x6/8x8/10x10/12x12 | 就近映射 |
| LayaAir atlas 帧坐标巨大 | 40 字节结构偏移算错 | 3f + 4u32 + 2f + u32 = 40 |
| SSHG 分类 `ui` 误伤 799 帧 | 子串匹配 `datui`/`h_hutui` 含 `ui` | 用完整 token 边界匹配 |

---

## 八、清理说明

按要求「只保留模型/动画/特效」，已删除以下非特效资源（记录见 `kr4/_index.json` 的 `cleanup_log`）：

| 类别 | 数量 | 内容 |
|---|---:|---|
| animations/Comics | 11 | 漫画剧情 |
| animations/GUI | 8 | 界面 |
| animations/Map | 41 | 地图 |
| animations/MainMenu | 10 | 主菜单 |
| animations/Splash | 1 | 启动图 |
| animations/Tutorial | 1 | 教程 |
| animations/Levels（非特效） | 116 | 关卡布局数据 |
| atlases/HD/Gameplay/Comics | 24 | 漫画图 |
| atlases/HD/Gameplay/Gui | 8 | UI 图 |
| atlases/HD/Map | 26 | 地图图 |
| atlases/HD/MainScreen | 4 | 主菜单图 |
| atlases/HD/Splash | 4 | 启动图 |
| atlases/HD/Common | 4 | 通用 UI |
| atlases/Levels PNG | 36 | 关卡背景大图（64.1 MB） |
| atlases/Levels 悬空 plist | 36 | 对应 PNG 已删，悬空引用 |
| sshg UI 图集 | 5 | UI 类图集及帧 |

从 962.7 MB 精简到 752.5 MB。原始数据可用 `git checkout HEAD~1 -- kr4` 从首个提交恢复。

---

## 九、许可

资源版权归原厂商所有（Ironhide Game Studio / 上海歆瑷网络科技）。本项目仅用于技术研究与格式分析，请勿用于商业用途或二次分发。
