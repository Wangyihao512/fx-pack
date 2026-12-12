using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEngine;

namespace LayaImport
{
    /// <summary>
    /// 圣树唤歌 (LayaAir) 图集 -> Unity Sprite / AnimationClip / ParticleSystem
    ///
    /// 输入：由 tools/export_sshg.py 导出的 atlas_frames.json + 图集 PNG
    /// 输出：Sprite 资产、帧动画 Clip、可直接播放的场景
    ///
    /// LayaAir atlas 与 Cocos/TexturePacker 的差异：
    ///   * 帧表坐标原点同样是左上角，需翻转 y
    ///   * 每帧带 ox/oy 偏移（相对锚点的位移），映射为 Sprite pivot
    ///   * 帧名常带路径前缀（effects/skill/xxx/00001），需按目录归组为动画
    /// </summary>
    public static class LayaAtlasImporter
    {
        public const string SrcDir = "D:/work/game-unpack-analyze/sshg_out";
        public const string OutDir = "Assets/LayaGenerated";
        public const string ScenePath = "Assets/LayaGenerated/Laya_Fx.unity";

        [Serializable]
        public class Frame
        {
            public string name;
            public int x, y, w, h;
            public float ox, oy;
        }

        [Serializable]
        public class AtlasMeta
        {
            public string atlas;
            public string texture;
            public string sheet;
            public int[] tex_size;
            public List<Frame> frames;
        }

        [Serializable]
        public class MetaList
        {
            public List<AtlasMeta> items;
        }

        // ---------------- JSON 极简解析（避免依赖 Newtonsoft） ----------------
        static AtlasMeta[] LoadMeta(string jsonPath)
        {
            var txt = File.ReadAllText(jsonPath);
            var ml = JsonUtility.FromJson<MetaList>(txt);
            if (ml?.items != null) return ml.items.ToArray();
            // 兼容裸数组
            var wrapped = "{\"items\":" + txt + "}";
            ml = JsonUtility.FromJson<MetaList>(wrapped);
            return ml?.items?.ToArray() ?? new AtlasMeta[0];
        }

        // ---------------- 1. 导入图集 -> Sprite ----------------
        [MenuItem("Laya/1 Build Sprites")]
        public static void BuildSprites()
        {
            Directory.CreateDirectory(OutDir);
            AssetDatabase.Refresh();

            var metas = LoadMeta(Path.Combine(SrcDir, "atlas_meta_wrapped.json"));
            Debug.Log($"[Laya] atlases in meta: {metas.Length}");

            int total = 0, sheets = 0;
            foreach (var m in metas)
            {
                var pngSrc = Path.Combine(SrcDir, m.sheet);
                if (!File.Exists(pngSrc)) continue;

                // 拷进工程
                var dstDir = Path.Combine(OutDir, "Sheets");
                Directory.CreateDirectory(dstDir);
                var dst = Path.Combine(dstDir, m.sheet);
                if (!File.Exists(dst)) File.Copy(pngSrc, dst);

                var assetPath = dst.Replace('\\', '/');
                var ti = AssetImporter.GetAtPath(assetPath) as TextureImporter;
                if (ti == null) continue;
                ti.textureType = TextureImporterType.Sprite;
                ti.spriteImportMode = SpriteImportMode.Single;
                ti.mipmapEnabled = false;
                ti.alphaIsTransparency = true;
                ti.isReadable = true;
                ti.npotScale = TextureImporterNPOTScale.None;
                ti.filterMode = FilterMode.Bilinear;
                ti.textureCompression = TextureImporterCompression.Uncompressed;
                ti.maxTextureSize = 8192;
                ti.SaveAndReimport();

                var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(assetPath);
                if (tex == null) continue;

                var baseName = Path.GetFileNameWithoutExtension(m.sheet);
                var sprDir = Path.Combine(OutDir, "Sprites");
                Directory.CreateDirectory(sprDir);
                int made = 0;
                foreach (var fr in m.frames)
                {
                    if (fr.w <= 0 || fr.h <= 0) continue;
                    if (fr.x + fr.w > tex.width || fr.y + fr.h > tex.height) continue;

                    float w = Mathf.Min(fr.w, tex.width - fr.x);
                    float h = Mathf.Min(fr.h, tex.height - fr.y);
                    // LayaAir 左上原点 -> Unity 左下
                    var rect = new Rect(fr.x, tex.height - fr.y - h, w, h);

                    // ox/oy 是相对帧中心的偏移（像素），换算为 pivot
                    var pivot = new Vector2(0.5f - fr.ox / Mathf.Max(1f, fr.w),
                                            0.5f + fr.oy / Mathf.Max(1f, fr.h));

                    var sp = Sprite.Create(tex, rect, pivot, 100f, 0, SpriteMeshType.FullRect,
                                           new Vector4(0, 0, fr.w, fr.h));
                    sp.name = Sanitize(fr.name);
                    var outPath = $"{OutDir}/Sprites/{baseName}__{sp.name}.asset";
                    AssetDatabase.CreateAsset(sp, outPath);
                    made++;
                }
                total += made;
                sheets++;
                if (sheets % 50 == 0) Debug.Log($"[Laya] ...{sheets} sheets, {total} sprites");
            }
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log($"[Laya] TOTAL sheets={sheets} sprites={total}");
        }

        static string Sanitize(string s)
        {
            return Regex.Replace(s, @"[^\w.\-]", "_");
        }

        // ---------------- 2. 帧序列 -> AnimationClip ----------------
        [MenuItem("Laya/2 Build Animations")]
        public static void BuildAnimations()
        {
            // 收集所有 sprite，按「去掉末尾数字」归组
            var byPrefix = new Dictionary<string, SortedDictionary<int, Sprite>>();
            foreach (var guid in AssetDatabase.FindAssets("t:Sprite", new[] { OutDir }))
            {
                var sp = AssetDatabase.LoadAssetAtPath<Sprite>(AssetDatabase.GUIDToAssetPath(guid));
                if (sp == null) continue;
                var m = Regex.Match(sp.name, @"^(.*?)[_\-]?(\d+)$");
                if (!m.Success) continue;
                var pre = m.Groups[1].Value;
                int idx = int.Parse(m.Groups[2].Value);
                if (!byPrefix.TryGetValue(pre, out var t))
                    byPrefix[pre] = t = new SortedDictionary<int, Sprite>();
                t[idx] = sp;
            }
            Debug.Log($"[Laya] prefixes={byPrefix.Count}");

            Directory.CreateDirectory($"{OutDir}/Anim");
            int clips = 0;
            foreach (var kv in byPrefix)
            {
                if (kv.Value.Count < 2) continue;   // 单帧不算动画
                var frames = kv.Value.Values.ToList();
                MakeClip(kv.Key, frames);
                clips++;
            }
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log($"[Laya] TOTAL clips={clips}");
        }

        static void MakeClip(string name, List<Sprite> frames)
        {
            var clip = new AnimationClip { frameRate = 24 };
            var binding = new EditorCurveBinding
            {
                type = typeof(SpriteRenderer),
                path = "",
                propertyName = "m_Sprite"
            };
            var keys = new ObjectReferenceKeyframe[frames.Count];
            for (int i = 0; i < frames.Count; i++)
                keys[i] = new ObjectReferenceKeyframe { time = i / 24f, value = frames[i] };
            AnimationUtility.SetObjectReferenceCurve(clip, binding, keys);

            var safe = Sanitize(name);
            if (safe.Length > 120) safe = safe.Substring(safe.Length - 120);
            AssetDatabase.CreateAsset(clip, $"{OutDir}/Anim/{safe}.anim");
        }

        // ---------------- 3. 场景 + 播放验证 ----------------
        [MenuItem("Laya/3 Build Scene")]
        public static void BuildScene()
        {
            var scene = UnityEditor.SceneManagement.EditorSceneManager.NewScene(
                UnityEditor.SceneManagement.NewSceneSetup.DefaultGameObjects,
                UnityEditor.SceneManagement.NewSceneMode.Single);

            var clipGuids = AssetDatabase.FindAssets("t:AnimationClip", new[] { $"{OutDir}/Anim" });
            Debug.Log($"[Laya] clips available={clipGuids.Length}");

            float x = -3f;
            int placed = 0;
            foreach (var g in clipGuids.Take(4))
            {
                var path = AssetDatabase.GUIDToAssetPath(g);
                var clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(path);
                if (clip == null) continue;

                var go = new GameObject(Path.GetFileNameWithoutExtension(path));
                go.transform.position = new Vector3(x, 0, 0);
                var sr = go.AddComponent<SpriteRenderer>();
                var keys = AnimationUtility.GetObjectReferenceCurve(clip,
                    new EditorCurveBinding { type = typeof(SpriteRenderer), path = "", propertyName = "m_Sprite" });
                if (keys == null || keys.Length == 0) { UnityEngine.Object.DestroyImmediate(go); continue; }
                sr.sprite = keys[0].value as Sprite;
                if (sr.sprite != null)
                {
                    float hgt = sr.sprite.bounds.size.y;
                    if (hgt > 0.01f) go.transform.localScale = Vector3.one * (2.2f / hgt);
                }
                var an = go.AddComponent<Animation>();
                an.AddClip(clip, "run");
                an.clip = clip;
                an.wrapMode = WrapMode.Loop;
                an.Play("run");
                placed++;
                x += 2.2f;
                Debug.Log($"[Laya] placed {clip.name} frames={keys.Length}");
            }

            var cam = Camera.main;
            if (cam != null)
            {
                cam.orthographic = true;
                cam.orthographicSize = 3f;
                cam.transform.position = new Vector3(0, 0, -10);
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.backgroundColor = new Color(0.07f, 0.08f, 0.11f);
            }

            Directory.CreateDirectory(OutDir);
            UnityEditor.SceneManagement.EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.SaveAssets();
            Debug.Log($"[Laya] scene saved, placed={placed}");
        }

        // ---------------- 4. 逐帧渲染取证 ----------------
        public static void Capture()
        {
            const string outDir = "D:/work/game-unpack-analyze/capture_laya";
            Directory.CreateDirectory(outDir);
            UnityEditor.SceneManagement.EditorSceneManager.OpenScene(ScenePath);
            var cam = Camera.main;
            if (cam == null) { Debug.LogError("[LayaCap] no camera"); return; }

            const int W = 480, H = 480;
            var rt = new RenderTexture(W, H, 24, RenderTextureFormat.ARGB32);
            var tex = new Texture2D(W, H, TextureFormat.RGB24, false);
            cam.targetTexture = rt;
            cam.orthographicSize = 2.6f;

            var anims = UnityEngine.Object.FindObjectsOfType<Animation>();
            Debug.Log($"[LayaCap] animators={anims.Length}");
            if (anims.Length == 0) return;

            // 只拍第一个
            var an = anims[0];
            var clip = an.clip;
            var binding = new EditorCurveBinding { type = typeof(SpriteRenderer), path = "", propertyName = "m_Sprite" };
            var keys = AnimationUtility.GetObjectReferenceCurve(clip, binding);
            cam.transform.position = new Vector3(an.transform.position.x, 0, -10);
            Debug.Log($"[LayaCap] clip={clip.name} frames={keys.Length}");

            for (int i = 0; i < keys.Length; i++)
            {
                var sr = an.GetComponent<SpriteRenderer>();
                sr.sprite = keys[i].value as Sprite;
                cam.Render();
                RenderTexture.active = rt;
                tex.ReadPixels(new Rect(0, 0, W, H), 0, 0);
                tex.Apply();
                RenderTexture.active = null;
                File.WriteAllBytes($"{outDir}/f{i:00}.png", tex.EncodeToPNG());
            }
            Debug.Log($"[LayaCap] wrote {keys.Length} frames");
            cam.targetTexture = null;
        }
    }
}
