using Alcax.Audio;
using Alcax.Core;
using UnityEngine;

namespace Alcax.Items
{
    /// <summary>
    /// A lamp with its own switch (a bedside lamp): E turns its light and its glow on and off. The light is real-time
    /// (a moved or switched light can't be baked), so it follows the lamp if it's knocked over or carried.
    /// </summary>
    public class LampSwitch : Interactable
    {
        [SerializeField] Light lampLight;
        [SerializeField] Renderer[] glow;
        [SerializeField] bool on = true;

        static readonly int EmissionId = Shader.PropertyToID("_EmissionColor");

        public override string Label => on ? "LAMP OFF" : "LAMP ON";
        public override Vector3 FocusPoint => lampLight != null ? lampLight.transform.position : transform.position;

        void Start() => Apply();

        public override void Interact(GameObject who)
        {
            on = !on;
            SoundManager.PlayAt(Sfx.Pickup, FocusPoint, 0.25f, 0.2f);
            Apply();
        }

        void Apply()
        {
            if (lampLight != null) lampLight.enabled = on;
            if (glow == null) return;
            foreach (var r in glow)
            {
                if (r == null) continue;
                var mats = r.sharedMaterials;
                var mpb = new MaterialPropertyBlock();
                for (int i = 0; i < mats.Length; i++)
                {
                    if (mats[i] == null || !mats[i].HasProperty(EmissionId) || !mats[i].IsKeywordEnabled("_EMISSION")) continue;
                    r.GetPropertyBlock(mpb, i);
                    mpb.SetColor(EmissionId, on ? mats[i].GetColor(EmissionId) : Color.black);
                    r.SetPropertyBlock(mpb, i);
                }
            }
        }
    }
}
