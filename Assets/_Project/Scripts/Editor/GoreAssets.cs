using System.Collections.Generic;
using System.IO;
using Alcax.FX;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering.Universal;
using static Alcax.EditorTools.BuildUtil;

namespace Alcax.EditorTools
{
    /// <summary>
    /// Blood decals, generated: splats (a drop's landing: a noisy blob with satellite droplets and a darker drying
    /// rim), directional spatter (exit-wound spray, streaks along +Y), the pool under a body, and a drag smear; each a
    /// colour map with alpha plus a normal map from its thickness, on the URP decal shader. Also turns on URP's decal
    /// renderer feature. Writes Resources/GoreSettings. Menu: Alcax > Art > Build Gore Assets.
    /// </summary>
    public static class GoreAssets
    {
        const string TexDir = Root + "/Art/Textures/Gore", MatDir = Root + "/Art/Materials/Gore";
        static readonly Color Fresh = new Color(0.34f, 0.018f, 0.022f), Dried = new Color(0.17f, 0.012f, 0.012f);

        [MenuItem("Alcax/Art/Build Gore Assets")]
        public static string Build()
        {
            EnsureFolder(TexDir); EnsureFolder(MatDir); EnsureFolder(Root + "/Resources");
            var splats = new List<Material>(); var sprays = new List<Material>();
            for (int i = 0; i < 4; i++) splats.Add(Make("Splat" + i, 256, 256, (x, y) => Splat(x, y, 11 + i * 7, i)));
            for (int i = 0; i < 3; i++) sprays.Add(Make("Spray" + i, 512, 512, (x, y) => Spray(x, y, 101 + i * 13)));
            var pool = Make("Pool", 512, 512, (x, y) => Pool(x, y, 7));
            var smear = Make("Smear", 256, 512, (x, y) => Smear(x, y, 5));

            var s = LoadOrCreate<GoreSettings>(Root + "/Resources/GoreSettings.asset");
            s.splats = splats.ToArray(); s.sprays = sprays.ToArray(); s.pool = pool; s.smear = smear;
            EditorUtility.SetDirty(s);
            string feat = EnsureDecalFeature("Assets/Settings/PC_Renderer.asset");
            AssetDatabase.SaveAssets();
            return $"gore: {splats.Count} splats, {sprays.Count} sprays, pool, smear; {feat}";
        }

        static T LoadOrCreate<T>(string path) where T : ScriptableObject
        {
            var a = AssetDatabase.LoadAssetAtPath<T>(path);
            if (a == null) { a = ScriptableObject.CreateInstance<T>(); AssetDatabase.CreateAsset(a, path); }
            return a;
        }

        // ---------- the shapes: thickness 0..1 at (u, v) in 0..1 ----------

        delegate float Field(float u, float v);

        static float Splat(float u, float v, int seed, int variant)
        {
            float dx = u - 0.5f, dy = v - 0.5f, r = Mathf.Sqrt(dx * dx + dy * dy), a = Mathf.Atan2(dy, dx);
            // A main drop with a ragged edge (bigger drops splash more), and satellites thrown off it
            float size = 0.16f + variant * 0.035f;
            float edge = size * (1f + 0.28f * (Mathf.PerlinNoise(seed + Mathf.Cos(a) * 1.6f, seed + Mathf.Sin(a) * 1.6f) - 0.5f) * 2f
                + 0.08f * Mathf.Sin(a * (5 + variant) + seed));
            float h = Mathf.Clamp01(1f - r / Mathf.Max(0.01f, edge)) * 1.4f;
            var rnd = new System.Random(seed);
            int n = 8 + variant * 5;
            for (int i = 0; i < n; i++)
            {
                float ang = (float)rnd.NextDouble() * Mathf.PI * 2f, dist = size * (1.15f + (float)rnd.NextDouble() * 1.4f);
                float rad = 0.006f + (float)rnd.NextDouble() * 0.022f * (1f - dist);
                float cx = 0.5f + Mathf.Cos(ang) * dist, cy = 0.5f + Mathf.Sin(ang) * dist;
                float d = Mathf.Sqrt((u - cx) * (u - cx) + (v - cy) * (v - cy));
                h = Mathf.Max(h, Mathf.Clamp01(1f - d / rad));
                // a thin tail back toward the main drop on some
                if (i % 4 == 0 && dist < 0.4f)
                {
                    // only between the drop's edge and the satellite (not a line across the whole image)
                    float along = (u - 0.5f) * Mathf.Cos(ang) + (v - 0.5f) * Mathf.Sin(ang);
                    float across = Mathf.Abs(-(u - 0.5f) * Mathf.Sin(ang) + (v - 0.5f) * Mathf.Cos(ang));
                    float a0 = size * 0.85f;
                    if (along > a0 && along < dist)
                    {
                        float t = (along - a0) / (dist - a0);
                        h = Mathf.Max(h, Mathf.Clamp01(1f - across / (rad * 0.4f * (0.35f + t))) * 0.8f);
                    }
                }
            }
            return h;
        }

        static float Spray(float u, float v, int seed)
        {
            // Spatter thrown up the surface from v = 0.08: dense and fine near the source, larger elongated drops
            // further out, a few long runs
            var rnd = new System.Random(seed);
            float h = 0f;
            for (int i = 0; i < 320; i++)
            {
                // Most drops are fine and close to the source; a few big ones fly far. Each is a teardrop: its round head
                // toward the source, a thin tail pointing the way it flew, longer the further it went
                float t = Mathf.Pow((float)rnd.NextDouble(), 1.35f);
                float spread = 0.03f + t * 0.42f;
                float cx = 0.5f + ((float)rnd.NextDouble() - 0.5f) * 2f * spread, cy = 0.1f + t * 0.84f;
                double s = rnd.NextDouble();
                float rad = (0.0016f + (float)(s * s * s) * 0.012f) * (1f - 0.3f * t);
                float stretch = 1.2f + t * 4f;
                float ddy = (v - cy) / (rad * stretch);
                if (ddy < -1f || ddy > 1f) continue;
                float width = rad * Mathf.Lerp(1f, 0.25f, Mathf.Clamp01((ddy + 0.6f) * 0.7f));   // (the tail points the way it flew: away from the source)
                float ddx = (u - cx) / width;
                h = Mathf.Max(h, Mathf.Clamp01(1f - Mathf.Sqrt(ddx * ddx + ddy * ddy)));
            }
            // the impact core: a ragged blot where the bulk of it hit
            float cdx = (u - 0.5f), cdy = (v - 0.11f) * 1.3f, r = Mathf.Sqrt(cdx * cdx + cdy * cdy), ang = Mathf.Atan2(cdy, cdx);
            float edge = 0.045f * (1f + 0.5f * (Mathf.PerlinNoise(seed + Mathf.Cos(ang) * 2f, seed + Mathf.Sin(ang) * 2f) - 0.5f) * 2f);
            return Mathf.Max(h, Mathf.Clamp01((1f - r / edge) * 2f));
        }

        static float Pool(float u, float v, int seed)
        {
            float dx = u - 0.5f, dy = v - 0.5f, r = Mathf.Sqrt(dx * dx + dy * dy), a = Mathf.Atan2(dy, dx);
            float edge = 0.4f * (1f + 0.22f * (Mathf.PerlinNoise(seed + Mathf.Cos(a) * 1.2f, seed + Mathf.Sin(a) * 1.2f) - 0.5f) * 2f
                + 0.06f * (Mathf.PerlinNoise(seed + Mathf.Cos(a) * 4f, seed + Mathf.Sin(a) * 4f) - 0.5f));
            return Mathf.Clamp01((1f - r / edge) * 3f);
        }

        static float Smear(float u, float v, int seed)
        {
            // Dragged: streaks along the drag (v), broken, fading at both ends and at the sides
            float stripes = Mathf.PerlinNoise(u * 22f + seed, v * 1.5f) * 0.7f + Mathf.PerlinNoise(u * 60f, v * 3f + seed) * 0.5f;
            float side = Mathf.Clamp01(1f - Mathf.Abs(u - 0.5f) * 2.4f);
            float ends = Mathf.Clamp01(v * 6f) * Mathf.Clamp01((1f - v) * 3f);
            return Mathf.Clamp01((stripes - 0.45f) * 2.2f) * side * ends;
        }

        // ---------- textures and the material ----------

        static Material Make(string name, int w, int h, Field field)
        {
            var heights = new float[w * h];
            for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) heights[y * w + x] = field((x + 0.5f) / w, (y + 0.5f) / h);
            var col = new Texture2D(w, h, TextureFormat.RGBA32, true);
            var nrm = new Texture2D(w, h, TextureFormat.RGBA32, true, true);
            for (int y = 0; y < h; y++)
                for (int x = 0; x < w; x++)
                {
                    float t = heights[y * w + x];
                    float alpha = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01((t - 0.02f) / 0.12f));
                    // Thin blood is darker at the drying rim, thicker blood a deep fresh red
                    float rim = 1f - Mathf.Clamp01((t - 0.1f) / 0.35f);
                    var c = Color.Lerp(Fresh, Dried, rim * 0.75f);
                    c.a = alpha * 0.96f;
                    col.SetPixel(x, y, c);
                    float hx = heights[y * w + Mathf.Min(x + 1, w - 1)] - heights[y * w + Mathf.Max(x - 1, 0)];
                    float hy = heights[Mathf.Min(y + 1, h - 1) * w + x] - heights[Mathf.Max(y - 1, 0) * w + x];
                    var n = new Vector3(-hx * 3f, -hy * 3f, 1f).normalized;
                    nrm.SetPixel(x, y, new Color(n.x * 0.5f + 0.5f, n.y * 0.5f + 0.5f, n.z * 0.5f + 0.5f, 1f));
                }
            string cp = $"{TexDir}/T_Blood{name}.png", np = $"{TexDir}/T_Blood{name}_Normal.png";
            File.WriteAllBytes(cp, col.EncodeToPNG()); File.WriteAllBytes(np, nrm.EncodeToPNG());
            Object.DestroyImmediate(col); Object.DestroyImmediate(nrm);
            AssetDatabase.ImportAsset(cp); AssetDatabase.ImportAsset(np);
            var ci = (TextureImporter)AssetImporter.GetAtPath(cp);
            ci.alphaIsTransparency = true; ci.wrapMode = TextureWrapMode.Clamp; ci.sRGBTexture = true; ci.SaveAndReimport();
            var ni = (TextureImporter)AssetImporter.GetAtPath(np);
            ni.textureType = TextureImporterType.NormalMap; ni.wrapMode = TextureWrapMode.Clamp; ni.SaveAndReimport();

            string mp = $"{MatDir}/M_Blood{name}.mat";
            var m = AssetDatabase.LoadAssetAtPath<Material>(mp);
            var shader = Shader.Find("Shader Graphs/Decal");
            if (m == null) { m = new Material(shader); AssetDatabase.CreateAsset(m, mp); }
            else m.shader = shader;
            m.SetTexture("Base_Map", AssetDatabase.LoadAssetAtPath<Texture2D>(cp));
            m.SetTexture("Normal_Map", AssetDatabase.LoadAssetAtPath<Texture2D>(np));
            m.SetFloat("Normal_Blend", 0.7f);
            m.enableInstancing = true;
            EditorUtility.SetDirty(m);
            return m;
        }

        /// <summary>Adds URP's decal renderer feature to a renderer, once.</summary>
        static string EnsureDecalFeature(string rendererPath)
        {
            var data = AssetDatabase.LoadAssetAtPath<UniversalRendererData>(rendererPath);
            if (data == null) return "no renderer at " + rendererPath;
            foreach (var f in data.rendererFeatures) if (f is DecalRendererFeature) return "decal feature already on";
            var feat = ScriptableObject.CreateInstance<DecalRendererFeature>();
            feat.name = "Decal";
            AssetDatabase.AddObjectToAsset(feat, data);
            data.rendererFeatures.Add(feat);
            AssetDatabase.TryGetGUIDAndLocalFileIdentifier(feat, out _, out long id);
            var so = new SerializedObject(data);
            var map = so.FindProperty("m_RendererFeatureMap");
            map.arraySize++;
            map.GetArrayElementAtIndex(map.arraySize - 1).longValue = id;
            so.ApplyModifiedPropertiesWithoutUndo();
            data.SetDirty();
            EditorUtility.SetDirty(data);
            return "decal feature added";
        }
    }
}
