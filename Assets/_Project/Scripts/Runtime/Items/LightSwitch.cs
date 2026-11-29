using System.Collections.Generic;
using Alcax.Audio;
using Alcax.Core;
using Alcax.FX;
using UnityEngine;

namespace Alcax.Items
{
    /// <summary>
    /// A wall switch for a group of lights (a room's main lights: ceiling panels, coves, pendants). E toggles them.
    /// Real-time lights in the group are switched directly; baked ones by swapping in the group's "off" bake
    /// (LightmapVariant) for the current time of day, or back to the normal bake. Glowing fixture parts go dark too.
    /// </summary>
    public class LightSwitch : Interactable
    {
        [SerializeField] string group = "Room1202";
        [SerializeField] string thing = "Lights";
        [SerializeField] LightmapVariant[] offBakes;   // one per time of day that has one
        [Tooltip("Materials that glow with these lights (cove strips): their emission dims when off")]
        [SerializeField] Material[] glowMaterials;
        [SerializeField] Transform rocker;              // the switch's moving part (tilts)

        bool on = true;
        readonly Dictionary<Material, Color> glowOn = new Dictionary<Material, Color>();
        static readonly int EmissionId = Shader.PropertyToID("_EmissionColor");

        public bool On => on;
        public override string Label => (on ? "TURN OFF " : "TURN ON ") + thing.ToUpperInvariant();

        void Awake()
        {
            if (glowMaterials != null) foreach (var m in glowMaterials) if (m != null && m.HasProperty(EmissionId)) glowOn[m] = m.GetColor(EmissionId);
        }

        protected override void OnEnable() { base.OnEnable(); TimeOfDay.Applied += Reapply; }
        protected override void OnDisable() { base.OnDisable(); TimeOfDay.Applied -= Reapply; Restore(); }

        public override void Interact(GameObject who)
        {
            on = !on;
            SoundManager.PlayAt(Sfx.Pickup, transform.position, 0.3f, 0.2f);
            if (rocker != null) rocker.localRotation = Quaternion.Euler(on ? -8f : 8f, 0f, 0f);
            Apply();
        }

        void Apply()
        {
            foreach (var s in FindObjectsByType<SwitchableLight>())
            {
                if (s.group != group) continue;
                var l = s.GetComponent<Light>();
                if (l != null && l.lightmapBakeType != LightmapBakeType.Baked) l.enabled = on;
                if (s.glow != null)
                    foreach (var r in s.glow)
                        if (r != null) { var mpb = new MaterialPropertyBlock(); r.GetPropertyBlock(mpb); mpb.SetColor(EmissionId, on ? (r.sharedMaterial != null && r.sharedMaterial.HasProperty(EmissionId) ? r.sharedMaterial.GetColor(EmissionId) : Color.black) : Color.black); r.SetPropertyBlock(mpb); }
            }
            foreach (var kv in glowOn) kv.Key.SetColor(EmissionId, on ? kv.Value : Color.black);
            if (on) TimeOfDay.ApplyCurrent();   // (the normal bake for this time of day)
            else ApplyOffBake();
        }

        void Reapply() { if (!on) ApplyOffBake(); }

        void ApplyOffBake()
        {
            LightmapVariant v = null;
            if (offBakes != null) foreach (var b in offBakes) if (b != null && b.Ready && b.preset == TimeOfDay.Current) v = b;
            if (v == null) return;   // (no off bake for this time: only the real-time lights change)
            var maps = new LightmapData[v.lightmapColor.Length];
            for (int i = 0; i < maps.Length; i++)
                maps[i] = new LightmapData { lightmapColor = v.lightmapColor[i], lightmapDir = v.lightmapDir != null && i < v.lightmapDir.Length ? v.lightmapDir[i] : null };
            LightmapSettings.lightmaps = maps;
            if (v.probes != null) LightmapSettings.lightProbes = v.probes;
            var set = TimeOfDaySet.Instance;
            if (set != null && set.probes != null && v.reflections != null)
                for (int i = 0; i < set.probes.Length && i < v.reflections.Length; i++)
                    if (set.probes[i] != null && v.reflections[i] != null) set.probes[i].bakedTexture = v.reflections[i];
        }

        // Shared materials keep what play does to them: put the glow back when the switch goes away
        void Restore() { foreach (var kv in glowOn) if (kv.Key != null) kv.Key.SetColor(EmissionId, kv.Value); }
    }
}
