using UnityEngine;

namespace Alcax.FX
{
    /// <summary>
    /// A second bake of a time of day with one group of lights switched off (a room's main lights): its lightmaps,
    /// light probes, and reflection cubemaps, swapped in by that group's LightSwitch. Baked by AtriumLighting
    /// alongside the normal bake.
    /// </summary>
    public class LightmapVariant : ScriptableObject
    {
        public string group = "Room1202";
        public TimePreset preset = TimePreset.Night;
        public Texture2D[] lightmapColor, lightmapDir;
        public LightProbes probes;
        public Texture[] reflections;
        [Tooltip("Fingerprint of the lightmapped geometry it was baked with (a different layout packs lightmaps differently: then it must be re-baked)")]
        public string geometryKey;
        public bool Ready => lightmapColor != null && lightmapColor.Length > 0;
    }
}
