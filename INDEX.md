# FX Pack 索引

两款手游特效资源解包合集。**19685 文件 / 750.6 MB**

## 总览

| 游戏 | 引擎 | 文件数 | 体积 | 图集 | 动画/帧 |
|---|---|---:|---:|---:|---:|
| 王国保卫战4：复仇 | Cocos2d-x | 1103 | 211.4 MB | 71 组 | 957 plist |
| 圣树唤歌 | LayaAir | 18561 | 535.6 MB | 476 | 18081 帧 |

---

## 王国保卫战4 (kr4/)

```
kr4/
├─ animations/          957 个帧动画描述 plist
│  ├─ Races/       317  各防御塔特效
│  ├─ Enemies/     248  敌人特效
│  ├─ Heroes/      190  英雄技能
│  ├─ Specials/     61  特殊单位
│  ├─ Levels/       43  关卡内特效
│  ├─ Items/        34  道具特效
│  ├─ Reinforcement/31  援军特效
│  ├─ Fx/           20  通用特效（爆炸/冰冻/毒/传送/烟雾）
│  ├─ Powers/        9  大招（死亡射线/灵魂冲击/奥术新星）
│  └─ (root)         4  防御点/机械/射线
├─ atlases/             71 组图集（png + plist）
│  └─ HD/Gameplay/
│     ├─ Enemies/       28 文件
│     ├─ Heroes/        32
│     ├─ Items/         20
│     ├─ Powers/         4
│     ├─ Reinforcement/ 12
│     ├─ Common/         2
│     └─ Races/         46  分 13 个种族子目录
├─ particles/           2 粒子 plist
├─ _index.json          资源索引 + 清理记录
└─ _non_fx_list.json    非特效清单
```

**格式**：TexturePacker plist（XML）+ PNG 图集 + Cocos2d 粒子 plist
**特点**：全部明文，Unity 原生可读

---

## 圣树唤歌 (sshg/)

```
sshg/
├─ atlases/             476 个图集 PNG（ETC2A8 解码后）
├─ frames_sorted/       18081 个特效帧，按语义分类
│  ├─ skill/        5117  技能特效
│  ├─ uniqueskill/  2213  大招/绝技
│  ├─ attack/       1171  攻击
│  ├─ effect/       1051  通用特效
│  ├─ misc/         8200  未归类
│  ├─ hit/           235  受击
│  ├─ buff/           52  增益
│  └─ particle/       42  粒子
└─ meta/
   ├─ atlas_frames.json        帧表（22106 帧坐标）
   ├─ atlas_meta_wrapped.json  Unity JsonUtility 兼容
   └─ _removed_ui.json         已删 UI 图集记录
```

**格式**：KTX 1.1 容器 + **ETC2A8** 块数据 + LayaAir 二进制 atlas
**关键**：`glInternalFormat=0x9278` 会误导成 ASTC 4×4，但载荷实为 ETC2A8（块大小同为 16 字节，imageSize 校验无法区分）

---

## 预览图

- `preview/kr4_atlas_sheet.png` — KR4 图集 40 格缩略
- `preview/sshg_atlas_sheet.png` — SSHG 图集 40 格缩略
- `preview/sshg_fx_categories.png` — SSHG 特效 4 类各 10 张抽样

---

## 工具 (tools/)

| 脚本 | 用途 |
|---|---|
| `laya.py` | **核心**：KTX(ETC2A8) 解码 + LayaAir atlas 解析 |
| `export_sshg.py` | SSHG 图集批量导出 |
| `slice_sshg.py` | SSHG 按帧表切图 |
| `kr4_fetch.py` | KR4 按需 HTTP Range 下载（不下载整包） |
| `classify_sshg.py` | 无扩展名资源类型识别 |
| `range_zip.py` | HTTP Range 远程读 zip 中央目录 |
| `nested_zip.py` | 嵌套 zip 解析（XAPK 内 assets.apk） |

---

## Unity 脚本 (unity/Editor/)

| 脚本 | 产出（实测） |
|---|---|
| `KR4ImportProbe.cs` | 490 Sprite / 17 AnimationClip / 粒子系统 |
| `LayaAtlasImporter.cs` | 22106 Sprite / 2332 AnimationClip |

用法见 `README.md` 第四节。

---

## 清单

`manifest.csv` — 19664 行全量清单（game, category, path, bytes），UTF-8 BOM，Excel 直接可开。
