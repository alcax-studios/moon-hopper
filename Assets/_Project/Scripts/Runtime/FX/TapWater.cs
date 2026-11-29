using UnityEngine;

namespace Alcax.FX
{
    /// <summary>
    /// Water running from a tap: a falling stream from this object (the spout) down to the basin, splashing droplets
    /// and a little mist where it lands, and the sound of running water. Off until Running is set (the Sink turns it
    /// on and off); it starts and stops over a moment, like a real tap.
    /// </summary>
    public class TapWater : MonoBehaviour
    {
        [SerializeField] float fall = 0.28f;          // spout to basin (m)
        [SerializeField] float radius = 0.0065f;      // the stream at the spout (it narrows as it falls)
        [SerializeField] float volume = 0.35f;

        public bool Running { get; set; }

        float flow;   // 0 off, 1 full
        MeshRenderer stream;
        ParticleSystem splash, mist;
        AudioSource sound;
        static AudioClip waterClip;
        static Material streamMat, dropMat, mistMat;

        void Awake()
        {
            // The stream: a tapering tube, UV u around, v along it
            var go = new GameObject("Stream", typeof(MeshFilter), typeof(MeshRenderer));
            go.transform.SetParent(transform, false);
            go.GetComponent<MeshFilter>().sharedMesh = Tube(fall, radius, 10, 16);
            stream = go.GetComponent<MeshRenderer>();
            if (streamMat == null) streamMat = new Material(Shader.Find("Alcax/Water Stream"));
            stream.sharedMaterial = streamMat;
            stream.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            stream.enabled = false;

            splash = Particles("Splash", ref dropMat, 0.006f, 0.012f, 0.35f, 1.2f, 0.6f, 60f, true);
            mist = Particles("Mist", ref mistMat, 0.03f, 0.07f, 0.9f, 0.1f, 0.15f, 14f, false);

            sound = gameObject.AddComponent<AudioSource>();
            sound.clip = waterClip != null ? waterClip : (waterClip = RunningWater());
            sound.loop = true; sound.spatialBlend = 1f; sound.minDistance = 0.6f; sound.maxDistance = 9f; sound.volume = 0f;
            sound.playOnAwake = false;
        }

        void Update()
        {
            flow = Mathf.MoveTowards(flow, Running ? 1f : 0f, Time.deltaTime / (Running ? 0.35f : 0.25f));
            bool on = flow > 0.01f;
            if (stream.enabled != on) stream.enabled = on;
            stream.transform.localScale = new Vector3(Mathf.Lerp(0.3f, 1f, flow), 1f, Mathf.Lerp(0.3f, 1f, flow));
            var e1 = splash.emission; e1.rateOverTime = 60f * flow;
            var e2 = mist.emission; e2.rateOverTime = 14f * flow;
            if (on && !sound.isPlaying) sound.Play();
            sound.volume = volume * flow;
            if (!on && sound.isPlaying) sound.Stop();
        }

        ParticleSystem Particles(string name, ref Material mat, float size0, float size1, float life, float speed, float gravity, float rate, bool stretch)
        {
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            go.transform.localPosition = Vector3.down * fall;
            go.transform.localRotation = Quaternion.LookRotation(Vector3.up);
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.startLifetime = new ParticleSystem.MinMaxCurve(life * 0.5f, life);
            main.startSpeed = new ParticleSystem.MinMaxCurve(speed * 0.4f, speed);
            main.startSize = new ParticleSystem.MinMaxCurve(size0, size1);
            main.gravityModifier = gravity;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.maxParticles = 200;
            main.startColor = new Color(0.85f, 0.92f, 1f, stretch ? 0.8f : 0.18f);
            var em = ps.emission; em.rateOverTime = 0f;
            var sh = ps.shape; sh.shapeType = ParticleSystemShapeType.Cone; sh.angle = stretch ? 55f : 80f; sh.radius = 0.01f;
            var col = ps.colorOverLifetime; col.enabled = true;
            var g = new Gradient(); g.SetKeys(new[] { new GradientColorKey(Color.white, 0f), new GradientColorKey(Color.white, 1f) }, new[] { new GradientAlphaKey(1f, 0f), new GradientAlphaKey(0f, 1f) });
            col.color = g;
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.renderMode = stretch ? ParticleSystemRenderMode.Stretch : ParticleSystemRenderMode.Billboard;
            r.velocityScale = 0.04f; r.lengthScale = 1.5f;
            if (mat == null)
            {
                mat = new Material(Shader.Find("Universal Render Pipeline/Particles/Unlit"));
                mat.SetFloat("_Surface", 1f); mat.SetFloat("_Blend", 0f);
                mat.SetOverrideTag("RenderType", "Transparent");
                mat.renderQueue = 3000;
                mat.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
                mat.SetFloat("_SrcBlend", (float)UnityEngine.Rendering.BlendMode.SrcAlpha);
                mat.SetFloat("_DstBlend", (float)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
                mat.SetFloat("_ZWrite", 0f);
                mat.SetTexture("_BaseMap", SoftDot());
            }
            r.sharedMaterial = mat;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            ps.Play();
            return ps;
        }

        static Mesh Tube(float length, float r0, int around, int along)
        {
            var m = new Mesh { name = "TapStream" };
            var v = new Vector3[(around + 1) * (along + 1)]; var n = new Vector3[v.Length]; var uv = new Vector2[v.Length];
            var t = new int[around * along * 6];
            for (int j = 0; j <= along; j++)
            {
                float k = j / (float)along;
                float r = r0 * Mathf.Lerp(1f, 0.55f, Mathf.Sqrt(k));   // (it narrows as it speeds up)
                for (int i = 0; i <= around; i++)
                {
                    float a = i / (float)around * Mathf.PI * 2f;
                    var d = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
                    int idx = j * (around + 1) + i;
                    v[idx] = d * r + Vector3.down * (k * length); n[idx] = d; uv[idx] = new Vector2(i / (float)around, k);
                }
            }
            int q = 0;
            for (int j = 0; j < along; j++)
                for (int i = 0; i < around; i++)
                {
                    int a = j * (around + 1) + i, b = a + 1, c = a + around + 1, d = c + 1;
                    t[q++] = a; t[q++] = c; t[q++] = b; t[q++] = b; t[q++] = c; t[q++] = d;
                }
            m.vertices = v; m.normals = n; m.uv = uv; m.triangles = t; m.RecalculateBounds();
            return m;
        }

        static Texture2D SoftDot()
        {
            const int S = 32; var tex = new Texture2D(S, S, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            for (int y = 0; y < S; y++) for (int x = 0; x < S; x++)
                {
                    float d = Vector2.Distance(new Vector2(x + 0.5f, y + 0.5f), new Vector2(S / 2f, S / 2f)) / (S / 2f);
                    tex.SetPixel(x, y, new Color(1f, 1f, 1f, Mathf.Clamp01(1f - d) * Mathf.Clamp01(1f - d)));
                }
            tex.Apply();
            return tex;
        }

        // A seamless 2 s loop of running water: brown-ish noise, band-limited, with a slow wobble
        static AudioClip RunningWater()
        {
            const int rate = 22050; int n = rate * 2;
            var data = new float[n]; var rnd = new System.Random(1202);
            float lp = 0f, hp = 0f, prev = 0f;
            for (int i = 0; i < n; i++)
            {
                float w = (float)(rnd.NextDouble() * 2 - 1);
                lp += (w - lp) * 0.18f;                  // low-pass
                hp = lp - prev; prev = lp;               // a touch of high-pass: hiss and patter
                float wob = 0.75f + 0.25f * Mathf.Sin(i / (float)rate * Mathf.PI * 2f * 3f);
                data[i] = (lp * 0.7f + hp * 2.2f) * wob * 0.6f;
            }
            for (int i = 0; i < 600; i++) { float k = i / 600f; data[i] *= k; data[n - 1 - i] *= k; }   // (no click at the loop)
            var clip = AudioClip.Create("RunningWater", n, 1, rate, false);
            clip.SetData(data, 0);
            return clip;
        }
    }
}
