using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace KR4Import
{
    /// <summary>
    /// KR4（Cocos2d-x + TexturePacker plist）资源在 Unity 中重建验证。
    /// 目标：证明解包出的特效资源可在 Unity 正常播放。
    /// 全部走 batchmode，无需人工交互。
    /// </summary>
    public static class KR4ImportProbe
    {
        const string ArtDir = "Assets/KR4Art";
        const string DataDir = "Assets/KR4Data";
        const string OutDir = "Assets/KR4Generated";
        const string ScenePath = "Assets/KR4Generated/KR4_Fx.unity";

        // ---------------- plist 解析 ----------------
        public class Node
        {
            public string Type;
            public Dictionary<string, Node> Dict;
            public List<Node> Arr;
            public string Str;
            public double Num;

            public Node this[string k] => Dict != null && Dict.TryGetValue(k, out var n) ? n : null;
            public int Count => Arr?.Count ?? 0;
            public string S => Str;
            public double D => Num;
            public bool B => Type == "true";
        }

        static readonly Regex Tok = new Regex(@"<(/?)(\w+)([^>]*)>|([^<]+)", RegexOptions.Compiled);

        public static Node ParsePlist(string xml)
        {
            var tokens = new List<(bool isTag, bool closing, bool selfClose, string val)>();
            foreach (Match m in Tok.Matches(xml))
            {
                if (m.Groups[4].Success)
                {
                    var t = m.Groups[4].Value;
                    if (t.Trim().Length == 0) continue;
                    tokens.Add((false, false, false, t));
                }
                else
                {
                    var attrs = m.Groups[3].Value.TrimEnd();
                    // 注意：正则里的 /? 即使匹配空串也会让 Group.Success 为 true，必须比较实际值
                    tokens.Add((true, m.Groups[1].Value == "/", attrs.EndsWith("/"), m.Groups[2].Value));
                }
            }

            int i = 0;
            return ParseValue();

            Node ParseValue()
            {
                while (i < tokens.Count)
                {
                    var (isTag, closing, selfClose, val) = tokens[i];
                    if (!isTag) { i++; continue; }
                    if (closing) return null;
                    if (val == "plist") { i++; continue; }
                    if (val == "dict")
                    {
                        i++;
                        var d = new Node { Type = "dict", Dict = new Dictionary<string, Node>() };
                        if (selfClose) return d;
                        while (i < tokens.Count)
                        {
                            if (tokens[i].isTag && tokens[i].closing && tokens[i].val == "dict") { i++; break; }
                            if (tokens[i].isTag && !tokens[i].closing && tokens[i].val == "key")
                            {
                                i++;
                                string key = "";
                                while (i < tokens.Count && !tokens[i].isTag) { key += tokens[i].val; i++; }
                                if (i < tokens.Count && tokens[i].closing && tokens[i].val == "key") i++;
                                var v = ParseValue();
                                if (v != null) d.Dict[key.Trim()] = v;
                            }
                            else i++;
                        }
                        return d;
                    }
                    if (val == "array")
                    {
                        i++;
                        var a = new Node { Type = "array", Arr = new List<Node>() };
                        if (selfClose) return a;
                        while (i < tokens.Count)
                        {
                            if (tokens[i].isTag && tokens[i].closing && tokens[i].val == "array") { i++; break; }
                            var before = i;
                            var v = ParseValue();
                            if (v != null) a.Arr.Add(v);
                            if (i == before) i++;
                        }
                        return a;
                    }
                    if (val == "string")
                    {
                        i++;
                        if (selfClose) return new Node { Type = "string", Str = "" };
                        string s = "";
                        while (i < tokens.Count && !tokens[i].isTag) { s += tokens[i].val; i++; }
                        if (i < tokens.Count && tokens[i].closing && tokens[i].val == "string") i++;
                        return new Node { Type = "string", Str = s };
                    }
                    if (val == "integer" || val == "real")
                    {
                        var type = val; i++;
                        if (selfClose) return new Node { Type = type, Num = 0 };
                        string s = "";
                        while (i < tokens.Count && !tokens[i].isTag) { s += tokens[i].val; i++; }
                        if (i < tokens.Count && tokens[i].closing && tokens[i].val == type) i++;
                        double dv = 0;
                        double.TryParse(s.Trim(), System.Globalization.NumberStyles.Float,
                            System.Globalization.CultureInfo.InvariantCulture, out dv);
                        return new Node { Type = type, Num = dv };
                    }
                    if (val == "true") { i++; return new Node { Type = "true" }; }
                    if (val == "false") { i++; return new Node { Type = "false" }; }
                    i++;
                }
                return null;
            }
        }

        static float[] Nums(string s) => Regex.Matches(s ?? "", @"-?\d+(?:\.\d+)?")
            .Cast<Match>().Select(m => float.Parse(m.Value, System.Globalization.CultureInfo.InvariantCulture)).ToArray();

        static Rect Rect4(string s, Rect fallback)
        {
            var n = Nums(s);
            return n.Length >= 4 ? new Rect(n[0], n[1], n[2], n[3]) : fallback;
        }

        static Vector2 Vec2(string s)
        {
            var n = Nums(s);
            return n.Length >= 2 ? new Vector2(n[0], n[1]) : Vector2.zero;
        }

        // ---------------- 1. 图集 -> Sprite ----------------
        [MenuItem("KR4/1 Build Atlas Sprites")]
        public static void BuildAtlas()
        {
            Directory.CreateDirectory(OutDir);
            AssetDatabase.Refresh();
            int totalSprites = 0;

            foreach (var png in Directory.GetFiles(ArtDir, "*.png"))
            {
                var pngPath = png.Replace('\\', '/');
                var plistPath = Path.ChangeExtension(png, ".plist").Replace('\\', '/');
                if (!File.Exists(plistPath)) { Debug.LogWarning($"[KR4] missing plist: {pngPath}"); continue; }

                ConfigureTexture(pngPath);
                var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(pngPath);
                if (tex == null) { Debug.LogError($"[KR4] texture load failed: {pngPath}"); continue; }

                var doc = ParsePlist(File.ReadAllText(plistPath));
                var frames = doc?["frames"];
                if (frames?.Dict == null) { Debug.LogError($"[KR4] no frames: {plistPath}"); continue; }

                var atlas = Path.GetFileNameWithoutExtension(png);
                int made = 0;
                foreach (var kv in frames.Dict)
                {
                    var fi = kv.Value;
                    var texRect = Rect4(fi["textureRect"]?.S, new Rect(0, 0, tex.width, tex.height));
                    var sprSize = Rect4(fi["spriteSize"]?.S, texRect);
                    var srcSize = Rect4(fi["spriteSourceSize"]?.S, sprSize);
                    var offset = Vec2(fi["spriteOffset"]?.S);

                    float w = sprSize.width > 0 ? sprSize.width : texRect.width;
                    float h = sprSize.height > 0 ? sprSize.height : texRect.height;
                    // 部分帧的 textureRect 会越出图集边界几像素（TexturePacker 边缘吸附），裁剪到合法范围
                    if (w > tex.width) w = tex.width;
                    if (h > tex.height) h = tex.height;
                    float rx = Mathf.Clamp(texRect.x, 0, Mathf.Max(0, tex.width - w));
                    float ry = Mathf.Clamp(texRect.y, 0, Mathf.Max(0, tex.height - h));
                    // TexturePacker 用左上原点，Unity 用左下
                    var r = new Rect(rx, tex.height - ry - h, w, h);

                    float srcW = srcSize.width > 0 ? srcSize.width : w;
                    float srcH = srcSize.height > 0 ? srcSize.height : h;
                    // 让 offset 决定 pivot，保证裁剪后画面位置与 Cocos 一致
                    var pivot = new Vector2(0.5f - offset.x / Mathf.Max(1f, srcW),
                                            0.5f - offset.y / Mathf.Max(1f, srcH));

                    var sprite = Sprite.Create(tex, r, pivot, 100f, 0, SpriteMeshType.FullRect,
                        new Vector4(0, 0, srcW, srcH));
                    sprite.name = Path.GetFileNameWithoutExtension(kv.Key);
                    var outPath = $"{OutDir}/{atlas}__{sprite.name}.asset";
                    AssetDatabase.CreateAsset(sprite, outPath);
                    made++;
                }
                totalSprites += made;
                Debug.Log($"[KR4] atlas {atlas}: {made} sprites (tex {tex.width}x{tex.height})");
            }
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log($"[KR4] TOTAL sprites = {totalSprites}");
        }

        static void ConfigureTexture(string texPath)
        {
            var ti = AssetImporter.GetAtPath(texPath) as TextureImporter;
            if (ti == null) return;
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
        }

        // ---------------- 2. 帧动画 plist -> AnimationClip ----------------
        [MenuItem("KR4/2 Build Frame Animations")]
        public static void BuildAnimations()
        {
            var byPrefix = new Dictionary<string, SortedDictionary<int, Sprite>>();
            foreach (var guid in AssetDatabase.FindAssets("t:Sprite", new[] { OutDir }))
            {
                var sp = AssetDatabase.LoadAssetAtPath<Sprite>(AssetDatabase.GUIDToAssetPath(guid));
                if (sp == null) continue;
                var m = Regex.Match(sp.name, @"^(.*?)_(\d+)$");
                if (!m.Success) continue;
                var pre = m.Groups[1].Value;
                int idx = int.Parse(m.Groups[2].Value);
                if (!byPrefix.TryGetValue(pre, out var table))
                    byPrefix[pre] = table = new SortedDictionary<int, Sprite>();
                table[idx] = sp;
            }
            Debug.Log($"[KR4] sprite prefixes = {byPrefix.Count}");

            Directory.CreateDirectory(OutDir + "/Anim");
            int clips = 0;
            foreach (var pl in Directory.GetFiles(DataDir, "*.plist"))
            {
                var doc = ParsePlist(File.ReadAllText(pl));
                var anims = doc?["animations"];
                if (anims?.Dict == null) continue;

                foreach (var kv in anims.Dict)
                {
                    var prefix = kv.Value["prefix"]?.S;
                    int from = (int)(kv.Value["fromIndex"]?.D ?? 1);
                    int to = (int)(kv.Value["toIndex"]?.D ?? 1);
                    if (prefix == null) continue;

                    // plist 里的 prefix 不带图集名，需按后缀匹配 atlas__prefix
                    SortedDictionary<int, Sprite> table = null;
                    if (!byPrefix.TryGetValue(prefix, out table))
                    {
                        var hit = byPrefix.Keys.FirstOrDefault(k =>
                            k.EndsWith("__" + prefix, System.StringComparison.OrdinalIgnoreCase));
                        if (hit != null) table = byPrefix[hit];
                    }
                    if (table == null) continue;

                    var frames = new List<Sprite>();
                    for (int k = from; k <= to; k++) if (table.TryGetValue(k, out var s2)) frames.Add(s2);
                    if (frames.Count == 0) continue;

                    MakeClip($"{Path.GetFileNameWithoutExtension(pl)}__{kv.Key}", frames);
                    clips++;
                    Debug.Log($"[KR4] clip {kv.Key}: {frames.Count} frames (prefix '{prefix}', {from}..{to})");
                }
            }
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log($"[KR4] TOTAL clips = {clips}");
        }

        static void MakeClip(string name, List<Sprite> frames)
        {
            var clip = new AnimationClip { frameRate = 30 };
            var binding = new EditorCurveBinding
            {
                type = typeof(SpriteRenderer),
                path = "",
                propertyName = "m_Sprite"
            };
            var keys = new ObjectReferenceKeyframe[frames.Count];
            for (int i = 0; i < frames.Count; i++)
                keys[i] = new ObjectReferenceKeyframe { time = i / 30f, value = frames[i] };
            AnimationUtility.SetObjectReferenceCurve(clip, binding, keys);
            AssetDatabase.CreateAsset(clip, $"{OutDir}/Anim/{name}.anim");
        }

        // ---------------- 3. 粒子 + 场景 ----------------
        [MenuItem("KR4/3 Build Particle And Scene")]
        public static void BuildParticleAndScene()
        {
            Directory.CreateDirectory(OutDir + "/Prefabs");
            var scene = EditorSceneManager.NewScene(NewSceneSetup.DefaultGameObjects, NewSceneMode.Single);

            // 帧动画播放器
            var clipPath = $"{OutDir}/Anim/explosion_normal__explosion_run.anim";
            var clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(clipPath);
            var player = new GameObject("KR4_Anim_explosion_normal");
            player.transform.position = new Vector3(-2, 0, 0);
            var sr = player.AddComponent<SpriteRenderer>();
            if (clip != null)
            {
                var keys = AnimationUtility.GetObjectReferenceCurve(clip,
                    new EditorCurveBinding { type = typeof(SpriteRenderer), path = "", propertyName = "m_Sprite" });
                if (keys != null && keys.Length > 0) sr.sprite = keys[0].value as Sprite;
                var an = player.AddComponent<Animation>();
                an.AddClip(clip, "run");
                an.clip = clip;
                an.wrapMode = WrapMode.Loop;
                an.Play("run");
                Debug.Log($"[KR4] anim player ready: {clip.name}, frames={keys?.Length}");
            }
            else Debug.LogWarning($"[KR4] clip missing: {clipPath}");

            // 粒子系统（ccbi 风格 plist 参数直读）
            var fx = Path.Combine(DataDir, "particle_fullads_explosion.plist");
            if (File.Exists(fx))
            {
                var n = ParsePlist(File.ReadAllText(fx));
                var go = new GameObject("KR4_Particle_explosion");
                go.transform.position = new Vector3(2, 0, 0);
                var ps = go.AddComponent<ParticleSystem>();

                var main = ps.main;
                main.duration = Mathf.Max(0.1f, (float)(n["duration"]?.D ?? 1));
                main.loop = true;
                main.startLifetime = Mathf.Max(0.05f, (float)(n["particleLifespan"]?.D ?? 1));
                main.startSpeed = (float)(n["speed"]?.D ?? 1);
                main.startSize = Mathf.Max(0.05f, (float)(n["startParticleSize"]?.D ?? 1) / 100f);
                main.startRotation = (float)(n["rotationStart"]?.D ?? 0) * Mathf.Deg2Rad;
                main.startColor = new Color(
                    (float)(n["startColorRed"]?.D ?? 1),
                    (float)(n["startColorGreen"]?.D ?? 1),
                    (float)(n["startColorBlue"]?.D ?? 1),
                    (float)(n["startColorAlpha"]?.D ?? 1));
                main.maxParticles = Mathf.Max(1, (int)(n["maxParticles"]?.D ?? 100));
                main.simulationSpace = ParticleSystemSimulationSpace.World;
                main.gravityModifier = (float)(n["gravityy"]?.D ?? 0) / 9.81f;

                var em = ps.emission;
                float life = main.startLifetime.constantMax;
                em.rateOverTime = main.maxParticles / Mathf.Max(0.1f, life);

                var shape = ps.shape;
                shape.shapeType = ParticleSystemShapeType.Sphere;
                shape.radius = 0.05f;

                var col = ps.colorOverLifetime;
                col.enabled = true;
                var grad = new Gradient();
                grad.SetKeys(
                    new[]
                    {
                        new GradientColorKey(new Color((float)(n["startColorRed"]?.D ?? 1),
                            (float)(n["startColorGreen"]?.D ?? 1),
                            (float)(n["startColorBlue"]?.D ?? 1)), 0f),
                        new GradientColorKey(new Color((float)(n["finishColorRed"]?.D ?? 1),
                            (float)(n["finishColorGreen"]?.D ?? 1),
                            (float)(n["finishColorBlue"]?.D ?? 1)), 1f)
                    },
                    new[]
                    {
                        new GradientAlphaKey((float)(n["startColorAlpha"]?.D ?? 1), 0f),
                        new GradientAlphaKey((float)(n["finishColorAlpha"]?.D ?? 0), 1f)
                    });
                col.color = new ParticleSystem.MinMaxGradient(grad);

                var sz = ps.sizeOverLifetime;
                sz.enabled = true;
                float startSize = (float)(n["startParticleSize"]?.D ?? 1);
                float endSize = (float)(n["finishParticleSize"]?.D ?? 0);
                sz.size = new ParticleSystem.MinMaxCurve(1f,
                    AnimationCurve.Linear(0f, 1f, 1f, Mathf.Max(0.01f, endSize / Mathf.Max(1f, startSize))));

                var rend = go.GetComponent<ParticleSystemRenderer>();
                rend.renderMode = ParticleSystemRenderMode.Billboard;
                var shader = Shader.Find("Particles/Standard Unlit") ?? Shader.Find("Sprites/Default");
                if (shader != null) rend.material = new Material(shader);
                // 用图集里的粒子贴图当材质贴图
                var particleTex = AssetDatabase.LoadAssetAtPath<Texture2D>($"{ArtDir}/kr4_common_effects.png");
                if (particleTex != null && rend.sharedMaterial != null)
                    rend.sharedMaterial.mainTexture = particleTex;

                PrefabUtility.SaveAsPrefabAsset(go, $"{OutDir}/Prefabs/KR4_Particle_explosion.prefab");
                Debug.Log($"[KR4] particle ok: max={main.maxParticles} life={main.startLifetime} size={main.startSize}");
            }

            var cam = Camera.main;
            if (cam != null)
            {
                cam.orthographic = true;
                cam.orthographicSize = 3f;
                cam.transform.position = new Vector3(0, 0, -10);
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.backgroundColor = new Color(0.08f, 0.09f, 0.12f);
            }

            EditorSceneManager.SaveScene(scene, ScenePath);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log($"[KR4] scene saved: {ScenePath}");
        }
    }
}
