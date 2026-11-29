using UnityEngine;

namespace Alcax.FX
{
    /// <summary>
    /// Air coming out of a vent: barely visible. Conditioned air has no steam, so it reads only as faint, slow wisps
    /// leaving each slot along its throw direction and fading as they spread, and a few dust motes riding the draft
    /// and catching the light. One emitter per slot (local position, length, direction).
    /// </summary>
    public class VentAir : MonoBehaviour
    {
        [System.Serializable]
        public struct Slot { public Vector3 center; public float length; public Vector3 direction; }

        [SerializeField] Slot[] slots;
        [SerializeField] float speed = 0.45f;          // m/s leaving the vent
        [SerializeField] float wispAlpha = 0.035f;
        [SerializeField] float wispRate = 5f, moteRate = 2.5f;   // per slot per second

        static Material wispMat, moteMat;
        static Texture2D soft;

        void Start()
        {
            if (slots == null) return;
            foreach (var s in slots)
            {
                Emitter("Wisps", s, ref wispMat, wispRate, 0.18f, 0.5f, wispAlpha, 3.5f, false);
                Emitter("Motes", s, ref moteMat, moteRate, 0.004f, 0.008f, 0.6f, 6f, true);
            }
        }

        void Emitter(string name, Slot s, ref Material mat, float rate, float size0, float size1, float alpha, float life, bool motes)
        {
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            go.transform.localPosition = s.center;
            var dir = s.direction.sqrMagnitude > 0f ? s.direction.normalized : Vector3.down;
            go.transform.localRotation = Quaternion.LookRotation(dir, Mathf.Abs(dir.y) > 0.9f ? Vector3.forward : Vector3.up);
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(life * 0.6f, life);
            main.startSpeed = new ParticleSystem.MinMaxCurve(speed * 0.6f, speed);
            main.startSize = new ParticleSystem.MinMaxCurve(size0, size1);
            main.startRotation = new ParticleSystem.MinMaxCurve(0f, Mathf.PI * 2f);
            main.startColor = new Color(1f, 1f, 1f, alpha);
            main.gravityModifier = motes ? 0.002f : -0.004f;   // (cool air sinks a touch; motes drift)
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.maxParticles = motes ? 40 : 60;
            var em = ps.emission; em.rateOverTime = rate;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Box; sh.scale = new Vector3(Mathf.Max(0.02f, s.length), 0.02f, 0.01f);
            // the draft slows and spreads as it leaves the vent
            var lim = ps.limitVelocityOverLifetime; lim.enabled = true; lim.limit = speed * 0.25f; lim.dampen = 0.08f;
            var noise = ps.noise; noise.enabled = true; noise.strength = motes ? 0.12f : 0.06f; noise.frequency = 0.35f; noise.scrollSpeed = 0.2f;
            var sol = ps.sizeOverLifetime; sol.enabled = !motes; sol.size = new ParticleSystem.MinMaxCurve(1f, AnimationCurve.Linear(0f, 0.6f, 1f, 2.6f));
            var col = ps.colorOverLifetime; col.enabled = true;
            var g = new Gradient();
            g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) },
                      new[] { new GradientAlphaKey(0f, 0f), new GradientAlphaKey(1f, 0.15f), new GradientAlphaKey(0.6f, 0.6f), new GradientAlphaKey(0f, 1f) });
            col.color = g;
            var rot = ps.rotationOverLifetime; rot.enabled = !motes; rot.z = new ParticleSystem.MinMaxCurve(-0.3f, 0.3f);
            var r = go.GetComponent<ParticleSystemRenderer>();
            if (mat == null)
            {
                mat = new Material(Shader.Find(motes ? "Universal Render Pipeline/Particles/Unlit" : "Universal Render Pipeline/Particles/Simple Lit"));
                mat.SetFloat("_Surface", 1f); mat.SetFloat("_Blend", 0f);
                mat.SetOverrideTag("RenderType", "Transparent"); mat.renderQueue = 3000;
                mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                mat.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
                mat.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
                mat.SetFloat("_ZWrite", 0f);
                mat.SetTexture("_BaseMap", Soft());
                if (!motes) { mat.SetFloat("_SoftParticlesEnabled", 1f); mat.EnableKeyword("_SOFTPARTICLES_ON"); }
            }
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            ps.Play();
        }

        static Texture2D Soft()
        {
            if (soft != null) return soft;
            const int S = 64; soft = new Texture2D(S, S, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            for (int y = 0; y < S; y++) for (int x = 0; x < S; x++)
                {
                    float d = Vector2.Distance(new Vector2(x + 0.5f, y + 0.5f), new Vector2(S / 2f, S / 2f)) / (S / 2f);
                    float a = Mathf.Clamp01(1f - d); a = a * a * (3f - 2f * a);
                    soft.SetPixel(x, y, new Color(1f, 1f, 1f, a));
                }
            soft.Apply();
            return soft;
        }
    }
}
