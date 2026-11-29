using System.Collections.Generic;
using Alcax.FX;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using static Alcax.EditorTools.BuildUtil;

namespace Alcax.EditorTools
{
    /// <summary>
    /// Bakes the Atrium once per time of day (Night, Dusk, then Day so the scene ends on Day) and keeps a copy of each
    /// bake's lightmaps, light probes, ambient probe, and reflection cubemaps in its TimeOfDayProfile
    /// (Lighting/Atrium/&lt;preset&gt;). TimeOfDay swaps them at runtime. About three bakes' worth of time.
    /// </summary>
    public static class AtriumLighting
    {
        static readonly TimePreset[] AllOrder = { TimePreset.Night, TimePreset.Dusk, TimePreset.Day };
        static readonly TimePreset[] QuickOrder = { TimePreset.Day };
        static readonly TimePreset[] NightOrder = { TimePreset.Night };
        static TimePreset[] Order = AllOrder;
        static bool capture;
        static int step = -1;
        public static bool Running => step >= 0;

/// <summary>One bake (Day). Dusk and Night reuse it and only change the sun, sky, fog, and exposure; the
        /// per-time copies are removed so nothing stale is swapped in.</summary>
        public static void BakeQuick()
        {
            if (Lightmapping.isRunning) { Debug.LogWarning("[AtriumLighting] a bake is already running"); return; }
            var set = Object.FindAnyObjectByType<TimeOfDaySet>();
            if (set != null && set.profiles != null)
                foreach (var p in set.profiles)
                {
                    if (p == null) continue;
                    p.lightmapColor = null; p.lightmapDir = null; p.probes = null; p.reflections = null; p.ambientProbe = null;
                    EditorUtility.SetDirty(p);
                }
            if (AssetDatabase.IsValidFolder($"{Root}/Lighting/Atrium")) AssetDatabase.DeleteAsset($"{Root}/Lighting/Atrium");
            Order = QuickOrder; capture = false; step = 0;
            Next();
        }

        /// <summary>
        /// Night only (one bake; for testing interior lights, which carry the room at night): bakes the Night preset into
        /// the scene and its Night profile. Day and Dusk keep whatever they had (with no copy of their own, they show
        /// this bake until a Day or all-times bake).
        /// </summary>
        [MenuItem("Alcax/Bake Atrium Lighting (Night Only)")]
        public static void BakeNight() => BakeNight(false);

        /// <summary>Night, plus the lights-off bakes for switched rooms: only needed when a room's lighting changes.</summary>
        [MenuItem("Alcax/Bake Atrium Lighting (Night + Lights-Off Variants)")]
        public static void BakeNightWithVariants() => BakeNight(true);

        /// <summary>
        /// Switched rooms have a second bake with their main lights off (swapped in by their LightSwitch). It takes as
        /// long as the night bake itself, so it's redone only when asked (or when a room has none yet); otherwise the
        /// existing one is reused (stale only if that room's lights or walls changed).
        /// </summary>
        public static void BakeNight(bool variants)
        {
            if (Lightmapping.isRunning) { Debug.LogWarning("[AtriumLighting] a bake is already running"); return; }
            Order = NightOrder; capture = true; step = 0;
            var sw = Object.FindAnyObjectByType<Alcax.Items.LightSwitch>();
            var old = sw != null ? AssetDatabase.LoadAssetAtPath<LightmapVariant>(VariantPath("Room1202", TimePreset.Night)) : null;
            bool stale = sw != null && (old == null || !old.Ready || old.geometryKey != GeometryKey());
            offPass = sw != null && (variants || stale);
            if (sw != null) Debug.Log(offPass ? $"[AtriumLighting] baking the lights-off variant too ({(variants ? "asked" : old == null ? "none yet" : "the lightmapped geometry changed")})"
                                              : "[AtriumLighting] reusing the lights-off bake (same geometry; Alcax > Bake Atrium Lighting (Night + Lights-Off Variants) to redo it)");
            Next();
        }

        /// <summary>A fingerprint of everything lightmapped in the open scene: count, sizes, places, and lightmap scales.</summary>
        static string GeometryKey()
        {
            long h = 17; int n = 0;
            foreach (var r in Object.FindObjectsByType<MeshRenderer>(FindObjectsInactive.Exclude))
            {
                if (!GameObjectUtility.GetStaticEditorFlags(r.gameObject).HasFlag(StaticEditorFlags.ContributeGI)) continue;
                var b = r.bounds;
                var so = new SerializedObject(r);
                var sc = so.FindProperty("m_ScaleInLightmap");
                long k = Mathf.RoundToInt(b.center.x * 100f) * 73856093L ^ Mathf.RoundToInt(b.center.y * 100f) * 19349663L ^ Mathf.RoundToInt(b.center.z * 100f) * 83492791L
                         ^ Mathf.RoundToInt(b.size.sqrMagnitude * 1000f) * 2654435761L ^ Mathf.RoundToInt((sc != null ? sc.floatValue : 1f) * 100f);
                h += k; n++;
            }
            return n + ":" + h;
        }

        static bool offPass;
        static readonly List<(Light light, bool was)> switchedOff = new List<(Light, bool)>();
        static readonly List<(Material mat, Color was)> glowOff = new List<(Material, Color)>();

        /// <summary>The "off" bake's lightmaps, probes, and reflections for a switched group (one per group and time).</summary>
        public static string VariantPath(string group, TimePreset t) => $"{Root}/Lighting/Variants/LV_{group}_{t}.asset";

        static void SwitchGroupsOff(bool off)
        {
            if (off)
            {
                switchedOff.Clear(); glowOff.Clear();
                foreach (var s in Object.FindObjectsByType<SwitchableLight>())
                {
                    var l = s.GetComponent<Light>();
                    if (l != null) { switchedOff.Add((l, l.enabled)); l.enabled = false; }
                }
                foreach (var sw in Object.FindObjectsByType<Alcax.Items.LightSwitch>())
                {
                    var mats = new SerializedObject(sw).FindProperty("glowMaterials");
                    for (int i = 0; mats != null && i < mats.arraySize; i++)
                        if (mats.GetArrayElementAtIndex(i).objectReferenceValue is Material m && m.HasProperty("_EmissionColor"))
                        { glowOff.Add((m, m.GetColor("_EmissionColor"))); m.SetColor("_EmissionColor", Color.black); }
                }
            }
            else
            {
                foreach (var (l, was) in switchedOff) if (l != null) l.enabled = was;
                foreach (var (m, was) in glowOff) if (m != null) m.SetColor("_EmissionColor", was);
                switchedOff.Clear(); glowOff.Clear();
            }
        }

        static void CaptureVariant(TimeOfDaySet set, TimePreset t)
        {
            foreach (var sw in Object.FindObjectsByType<Alcax.Items.LightSwitch>())
            {
                var so = new SerializedObject(sw);
                string group = so.FindProperty("group").stringValue;
                string path = VariantPath(group, t), dir = $"{Root}/Lighting/Variants/{group}_{t}";
                EnsureFolder($"{Root}/Lighting/Variants");
                if (AssetDatabase.IsValidFolder(dir)) AssetDatabase.DeleteAsset(dir);
                EnsureFolder(dir);
                var v = AssetDatabase.LoadAssetAtPath<LightmapVariant>(path);
                if (v == null) { v = ScriptableObject.CreateInstance<LightmapVariant>(); AssetDatabase.CreateAsset(v, path); }
                v.group = group; v.preset = t; v.geometryKey = GeometryKey();
                var colors = new List<Texture2D>(); var dirs = new List<Texture2D>(); int i = 0;
                foreach (var lm in LightmapSettings.lightmaps) { colors.Add(CopyTex(lm.lightmapColor, $"{dir}/LM_{i}_color")); dirs.Add(CopyTex(lm.lightmapDir, $"{dir}/LM_{i}_dir")); i++; }
                v.lightmapColor = colors.ToArray(); v.lightmapDir = dirs.ToArray();
                if (LightmapSettings.lightProbes != null) { var pr = Object.Instantiate(LightmapSettings.lightProbes); pr.name = "Probes_" + group; AssetDatabase.CreateAsset(pr, $"{dir}/Probes.asset"); v.probes = pr; }
                var refl = new Texture[set.probes != null ? set.probes.Length : 0];
                for (int k = 0; k < refl.Length; k++) if (set.probes[k] != null && set.probes[k].bakedTexture != null) refl[k] = CopyTex(set.probes[k].bakedTexture, $"{dir}/Reflection_{k}");
                v.reflections = refl;
                EditorUtility.SetDirty(v);
                // the switch finds its off bake by time
                var arr = so.FindProperty("offBakes");
                bool has = false;
                for (int k = 0; k < arr.arraySize; k++) if (arr.GetArrayElementAtIndex(k).objectReferenceValue == v) has = true;
                if (!has) { arr.InsertArrayElementAtIndex(arr.arraySize); arr.GetArrayElementAtIndex(arr.arraySize - 1).objectReferenceValue = v; so.ApplyModifiedPropertiesWithoutUndo(); }
                Debug.Log($"[AtriumLighting] {group} lights-off bake for {t} saved");
            }
            AssetDatabase.SaveAssets();
        }

        /// <summary>One bake per time of day (a few minutes): Night and Dusk get their own lightmaps.</summary>
        [MenuItem("Alcax/Bake Atrium Lighting (All Times)")]
        public static void BakeAll()
        {
            if (Lightmapping.isRunning) { Debug.LogWarning("[AtriumLighting] a bake is already running"); return; }
            Order = AllOrder; capture = true; step = 0;
            Next();
        }

        static void Next()
        {
            var set = Object.FindAnyObjectByType<TimeOfDaySet>();
            if (set == null) { Debug.LogError("[AtriumLighting] no TimeOfDaySet in the scene"); step = -1; return; }
            if (step >= Order.Length) { Finish(); return; }
            var prof = set.Get(Order[step]);
            if (prof == null) { step++; Next(); return; }
            ApplyForBake(set, prof);
            if (offPass) SwitchGroupsOff(true);
            Debug.Log($"[AtriumLighting] baking {Order[step]}{(offPass ? " with the switched lights off" : "")} ({step + 1}/{Order.Length})...");
            Lightmapping.bakeCompleted -= Done;
            Lightmapping.bakeCompleted += Done;
            Lightmapping.BakeAsync();
        }

        static void Done()
        {
            Lightmapping.bakeCompleted -= Done;
            var set = Object.FindAnyObjectByType<TimeOfDaySet>();
            var prof = set != null ? set.Get(Order[step]) : null;
            if (offPass)
            {
                // That was the lights-off bake: keep it as the switch's variant, lights back on, same time again
                if (set != null) CaptureVariant(set, Order[step]);
                SwitchGroupsOff(false);
                offPass = false;
                EditorApplication.delayCall += Next;
                return;
            }
            if (prof != null && capture) Capture(set, prof);
            step++;
            EditorApplication.delayCall += Next;
        }

        static void Finish()
        {
            step = -1;
            EditorSceneManager.SaveScene(EditorSceneManager.GetActiveScene());
            AssetDatabase.SaveAssets();
            Debug.Log(Order == NightOrder ? "[AtriumLighting] Night baked; scene saved on Night." : capture ? "[AtriumLighting] Day, Dusk, and Night baked; scene saved on Day." : "[AtriumLighting] Day baked (Dusk and Night reuse it); scene saved.");
        }

        /// <summary>Set the scene's sun, sky, and environment to a preset (what the bake sees).</summary>
        public static void ApplyForBake(TimeOfDaySet set, TimeOfDayProfile p)
        {
            if (set.sun != null)
            {
                set.sun.color = p.sunColor;
                set.sun.intensity = p.sunIntensity;
                set.sun.transform.rotation = Quaternion.LookRotation(-p.toSun.normalized);
            }
            var sky = RenderSettings.skybox;
            if (sky != null)
            {
                sky.SetColor("_Zenith", p.zenith); sky.SetColor("_Haze", p.haze); sky.SetColor("_Ground", p.ground);
                sky.SetColor("_SunColor", p.skySun); sky.SetVector("_SunDir", p.skySunDir.normalized); sky.SetFloat("_Exposure", p.skyExposure);
                EditorUtility.SetDirty(sky);
            }
            RenderSettings.ambientIntensity = p.ambientIntensity;
            RenderSettings.reflectionIntensity = p.reflectionIntensity;
            RenderSettings.fogColor = p.fogColor;
            RenderSettings.fogDensity = p.fogDensity;
        }

        static void Capture(TimeOfDaySet set, TimeOfDayProfile p)
        {
            string dir = $"{Root}/Lighting/Atrium/{p.preset}";
            if (AssetDatabase.IsValidFolder(dir)) AssetDatabase.DeleteAsset(dir);
            EnsureFolder(dir);
            var colors = new List<Texture2D>(); var dirs = new List<Texture2D>();
            int i = 0;
            foreach (var lm in LightmapSettings.lightmaps)
            {
                colors.Add(CopyTex(lm.lightmapColor, $"{dir}/LM_{i}_color"));
                dirs.Add(CopyTex(lm.lightmapDir, $"{dir}/LM_{i}_dir"));
                i++;
            }
            p.lightmapColor = colors.ToArray();
            p.lightmapDir = dirs.ToArray();
            if (LightmapSettings.lightProbes != null)
            {
                var probes = Object.Instantiate(LightmapSettings.lightProbes);
                probes.name = "Probes_" + p.preset;
                AssetDatabase.CreateAsset(probes, $"{dir}/Probes.asset");
                p.probes = probes;
            }
            var refl = new Texture[set.probes != null ? set.probes.Length : 0];
            for (int k = 0; k < refl.Length; k++)
                if (set.probes[k] != null && set.probes[k].bakedTexture != null) refl[k] = CopyTex(set.probes[k].bakedTexture, $"{dir}/Reflection_{k}");
            p.reflections = refl;
            var sh = RenderSettings.ambientProbe;
            var amb = new float[27];
            for (int c = 0; c < 3; c++) for (int k = 0; k < 9; k++) amb[c * 9 + k] = sh[c, k];
            p.ambientProbe = amb;
            EditorUtility.SetDirty(p);
            AssetDatabase.SaveAssets();
        }

        static T CopyTex<T>(T tex, string pathNoExt) where T : Texture
        {
            if (tex == null) return null;
            string src = AssetDatabase.GetAssetPath(tex);
            if (string.IsNullOrEmpty(src)) return null;
            string dst = pathNoExt + System.IO.Path.GetExtension(src);
            AssetDatabase.CopyAsset(src, dst);
            return AssetDatabase.LoadAssetAtPath<T>(dst);
        }
    }
}
