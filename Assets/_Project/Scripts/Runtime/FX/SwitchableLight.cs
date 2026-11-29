using UnityEngine;

namespace Alcax.FX
{
    /// <summary>
    /// Marks a light (or a glowing fixture) as part of a switched group (a room's main lights). A LightSwitch with the
    /// same group turns real-time lights on and off directly; baked lights can't change at runtime, so for them the
    /// switch swaps in the group's "off" bake (a LightmapVariant) and the lightmaps the bake made with them on.
    /// </summary>
    public class SwitchableLight : MonoBehaviour
    {
        public string group = "Room1202";
        [Tooltip("Renderers whose emission goes dark with the light (the fixture's glowing part)")]
        public Renderer[] glow;
    }
}
