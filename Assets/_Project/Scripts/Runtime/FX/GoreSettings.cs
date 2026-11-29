using UnityEngine;

namespace Alcax.FX
{
    /// <summary>
    /// The blood decal materials (URP decals), built by GoreAssets (Alcax > Art > Build Gore Assets) into
    /// Resources/GoreSettings so Gore finds them on any map.
    /// </summary>
    public class GoreSettings : ScriptableObject
    {
        [Tooltip("Round drops and small splats (where a droplet lands)")]
        public Material[] splats;
        [Tooltip("Directional spatter (an exit wound on the wall behind): the streaks run along the decal's +Y")]
        public Material[] sprays;
        [Tooltip("The pool that spreads under a body")]
        public Material pool;
        [Tooltip("A drag smear (runs along +Y)")]
        public Material smear;

        static GoreSettings cached;
        public static GoreSettings Load() => cached != null ? cached : cached = Resources.Load<GoreSettings>("GoreSettings");
    }
}
