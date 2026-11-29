using System.Collections.Generic;
using Alcax.Audio;
using UnityEngine;

namespace Alcax.Combat
{
    /// <summary>
    /// A pane of glass on the Glass layer: everyone sees through it (vision rays skip the layer), bodies can't pass it.
    /// Armored (station exterior, safety railings): stops bullets, each hit leaves its own crack
    /// (the AI stops shooting through it once it shows a few). Breakable (interior): bullets pass (weakened) and leave holes; enough damage shatters it,
    /// and the opening becomes passable.
    /// </summary>
    public class GlassPane : MonoBehaviour
    {
        public enum Kind { Armored, Breakable }

        public const int Layer = 9;
        public const int Mask = 1 << Layer;

        [SerializeField] Kind kind = Kind.Armored;
        [SerializeField] float health = 70f;
        [Tooltip("Renderer hidden when it shatters (breakable panes have their own).")]
        [SerializeField] Renderer visual;

        public Kind Type => kind;
        public bool Armored => kind == Kind.Armored;
        public bool Broken { get; private set; }
        /// <summary>Hits it has taken (cracked glass is visibly armored: the AI stops shooting through it).</summary>
        public int Hits { get; private set; }

        readonly List<Transform> marks = new List<Transform>();
        static Material crackMat, holeMat, shardMat;

        /// <summary>A bullet arrives. Returns true if it passes through (with a damage multiplier), false if stopped.</summary>
        public bool OnBulletHit(Vector3 point, Vector3 normal, Vector3 dir, float damage, out float passMultiplier)
        {
            passMultiplier = 0f;
            if (Broken) { passMultiplier = 1f; return true; }
            Hits++;
            if (kind == Kind.Armored)
            {
                Mark(point, normal, false);
                SoundManager.PlayAt(Sfx.CasingTink, point, 0.5f, 0.2f);
                return false;
            }
            Mark(point, normal, true);
            SoundManager.PlayAt(Sfx.CasingTink, point, 0.6f, 0.25f);
            health -= damage;
            if (health <= 0f) Shatter(point, dir);
            passMultiplier = 0.75f;
            return true;
        }

        [Tooltip("Breakable: a body or object striking it with this much momentum (kg·m/s) breaks it (a thrown body, a hurled chair; not someone leaning on it)")]
        [SerializeField] float breakMomentum = 25f;

        void OnCollisionEnter(Collision c)
        {
            if (Broken || kind != Kind.Breakable || c.rigidbody == null || c.rigidbody.isKinematic) return;
            var v = c.relativeVelocity;
            if (v.magnitude * c.rigidbody.mass < breakMomentum) return;
            var p = c.contactCount > 0 ? c.GetContact(0).point : c.transform.position;
            Shatter(p, -v.normalized, Mathf.Clamp(v.magnitude * c.rigidbody.mass / 30f, 1f, 3.5f));   // (burst out with the body)
            // It goes on through: most of the speed it had (the glass took the rest)
            c.rigidbody.linearVelocity = -v * 0.8f;
        }

        void Mark(Vector3 point, Vector3 normal, bool hole)
        {
            // Each hit its own mark where it landed (no growing: a crack scaled up just looked like the same decal swelling)
            if (marks.Count > 40) return;
            // One unscaled holder per mark (so the pane's scale doesn't stretch it), with a face on each side
            var n = normal.sqrMagnitude > 0.01f ? normal.normalized : -transform.forward;
            var holder = new GameObject(hole ? "BulletHole" : "Crack").transform;
            holder.position = point;
            holder.rotation = Quaternion.LookRotation(-n) * Quaternion.Euler(0f, 0f, Random.Range(0f, 360f));
            float size = hole ? Random.Range(0.12f, 0.18f) : Random.Range(0.22f, 0.34f);
            holder.localScale = Vector3.one * size;
            var mat = hole ? HoleMaterial() : CrackMaterial();
            for (int side = 0; side < 2; side++)
            {
                var q = GameObject.CreatePrimitive(PrimitiveType.Quad);
                Destroy(q.GetComponent<Collider>());
                q.transform.SetParent(holder, false);
                q.transform.localPosition = new Vector3(0f, 0f, side == 0 ? -0.004f / size : 0.004f / size);
                q.transform.localRotation = side == 0 ? Quaternion.identity : Quaternion.Euler(0f, 180f, 0f);
                q.GetComponent<MeshRenderer>().sharedMaterial = mat;
            }
            marks.Add(holder);
        }

        void OnDestroy()
        {
            foreach (var m in marks) if (m != null) Destroy(m.gameObject);
        }

        void Shatter(Vector3 point, Vector3 dir, float force = 1f)
        {
            Broken = true;
            if (visual != null) visual.enabled = false;
            foreach (var c in GetComponents<Collider>()) c.enabled = false;
            var obstacle = GetComponent<UnityEngine.AI.NavMeshObstacle>();
            if (obstacle != null) obstacle.enabled = false;   // the opening is walkable now
            foreach (var m in marks) if (m != null) Destroy(m.gameObject);
            marks.Clear();
            var b = visual != null ? visual.bounds : new Bounds(transform.position, Vector3.one);
            var glass = ShardGlass(visual != null ? visual.sharedMaterial : null);
            // Irregular thin shards (three to five sided, 2 to 15 cm), most of them around where it broke, thrown the
            // way it went; the bigger the pane the more of them
            var sz = b.size; float area = Mathf.Max(sz.x * sz.y, Mathf.Max(sz.x * sz.z, sz.y * sz.z));
            int count = Mathf.Clamp(Mathf.RoundToInt(14 + area * 4f), 14, 48);
            for (int i = 0; i < count; i++)
            {
                var s = new GameObject("Shard") { layer = 2 };   // debris: never blocks bullets or sight
                var at = new Vector3(Random.Range(b.min.x, b.max.x), Random.Range(b.min.y, b.max.y), Random.Range(b.min.z, b.max.z));
                if (i % 3 != 0) at = Vector3.Lerp(at, point, Random.Range(0.45f, 0.95f));
                float near = 1f - Mathf.Clamp01((at - point).magnitude / 2f);
                float size = Mathf.Lerp(Random.Range(0.06f, 0.15f), Random.Range(0.02f, 0.06f), near);   // (smaller near the blow)
                s.transform.position = at;
                s.transform.rotation = Random.rotation;
                s.transform.localScale = new Vector3(size, size * Random.Range(0.6f, 1.4f), 1f);
                var mesh = ShardMesh(Random.Range(0, ShardVariants));
                s.AddComponent<MeshFilter>().sharedMesh = mesh;
                var mr = s.AddComponent<MeshRenderer>(); mr.sharedMaterial = glass; mr.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                var bc = s.AddComponent<BoxCollider>(); bc.size = new Vector3(1.4f, 1.4f, 0.008f);
                var rb = s.AddComponent<Rigidbody>();
                rb.mass = 0.02f + size * 0.2f;
                rb.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
                rb.linearVelocity = dir.normalized * (Random.Range(0.8f, 2.6f) * (1f + near * 1.5f) * force) + Random.insideUnitSphere * 0.8f;
                rb.angularVelocity = Random.insideUnitSphere * 14f;
                Destroy(s, Random.Range(18f, 26f));
            }
            // And the grit: hundreds of tiny pieces glinting as they spray out, bounce, and lie where they land
            Grit.Spray(b, point, dir.normalized * force, GritGlass(glass), Mathf.Clamp(Mathf.RoundToInt(120 + area * 70f), 120, 520));
            SoundManager.PlayAt(Sfx.GlassBreak, point, 1f, 0.1f);
            if (area > 2f) SoundManager.PlayAt(Sfx.GlassBreak, point + Random.insideUnitSphere * 0.8f, 0.8f, 0.15f);   // (a big pane: a longer spill)
        }

        // ---------- Broken glass: shard shapes, their glass, the grit ----------

        const int ShardVariants = 8;
        static Mesh[] shardMeshes;
        static readonly Dictionary<Material, Material> shardGlass = new Dictionary<Material, Material>();

        /// <summary>A thin glass shard (unit size in x and y, 6 mm thick): a jagged three to five sided plate.</summary>
        static Mesh ShardMesh(int k)
        {
            if (shardMeshes == null) shardMeshes = new Mesh[ShardVariants];
            if (shardMeshes[k] != null) return shardMeshes[k];
            var rnd = new System.Random(500 + k * 37);
            int n = 3 + k % 3;
            var ring = new Vector3[n];
            float a0 = (float)rnd.NextDouble() * 6.28f;
            for (int i = 0; i < n; i++)
            {
                float a = a0 + (i + (float)rnd.NextDouble() * 0.6f - 0.3f) / n * Mathf.PI * 2f;
                float r = 0.35f + (float)rnd.NextDouble() * 0.4f;
                ring[i] = new Vector3(Mathf.Cos(a) * r * (i == 0 ? 1.4f : 1f), Mathf.Sin(a) * r, 0f);   // (one sharp point)
            }
            const float t = 0.003f;
            var v = new List<Vector3>(); var nm = new List<Vector3>(); var tri = new List<int>();
            void Face(Vector3 a, Vector3 b, Vector3 c, Vector3 normal) { int s = v.Count; v.Add(a); v.Add(b); v.Add(c); nm.Add(normal); nm.Add(normal); nm.Add(normal); tri.Add(s); tri.Add(s + 1); tri.Add(s + 2); }
            for (int i = 1; i + 1 < n; i++)
            {
                Face(ring[0] + Vector3.back * t, ring[i + 1] + Vector3.back * t, ring[i] + Vector3.back * t, Vector3.back);
                Face(ring[0] + Vector3.forward * t, ring[i] + Vector3.forward * t, ring[i + 1] + Vector3.forward * t, Vector3.forward);
            }
            for (int i = 0; i < n; i++)
            {
                var a = ring[i]; var c = ring[(i + 1) % n];
                var side = Vector3.Cross(c - a, Vector3.forward).normalized;
                Face(a + Vector3.back * t, c + Vector3.back * t, c + Vector3.forward * t, side);
                Face(a + Vector3.back * t, c + Vector3.forward * t, a + Vector3.forward * t, side);
            }
            var m = new Mesh { name = "GlassShard" + k };
            m.SetVertices(v); m.SetNormals(nm); m.SetTriangles(tri, 0); m.RecalculateBounds();
            return shardMeshes[k] = m;
        }

        /// <summary>The pane's own glass, a little denser: broken glass catches the light at its edges and thickness.</summary>
        static Material ShardGlass(Material pane)
        {
            if (pane == null) return ShardMaterial();
            if (shardGlass.TryGetValue(pane, out var g) && g != null) return g;
            g = new Material(pane) { name = pane.name + " (shard)" };
            if (g.HasProperty("_BaseColor")) { var c = g.GetColor("_BaseColor"); c.a = Mathf.Max(c.a, 0.3f); g.SetColor("_BaseColor", c); }
            if (g.HasProperty("_Smoothness")) g.SetFloat("_Smoothness", 0.98f);
            g.enableInstancing = true;
            return shardGlass[pane] = g;
        }


        static Material gritGlass;

        /// <summary>Grit: pale and mirror-smooth (tiny pieces of the tinted pane glass read as dark flecks on a floor;
        /// real glass grit sparkles).</summary>
        static Material GritGlass(Material shard)
        {
            if (gritGlass != null) return gritGlass;
            gritGlass = new Material(shard) { name = "GlassGrit" };
            if (gritGlass.HasProperty("_BaseColor")) gritGlass.SetColor("_BaseColor", new Color(0.86f, 0.92f, 0.96f, 0.18f));
            if (gritGlass.HasProperty("_Smoothness")) gritGlass.SetFloat("_Smoothness", 1f);
            if (gritGlass.HasProperty("_Metallic")) gritGlass.SetFloat("_Metallic", 0.2f);
            return gritGlass;
        }
        /// <summary>Glass grit: tiny shards as particles (one system per glass), colliding, bouncing, lying a while.</summary>
        static class Grit
        {
            static readonly Dictionary<Material, ParticleSystem> systems = new Dictionary<Material, ParticleSystem>();

            public static void Spray(Bounds b, Vector3 point, Vector3 push, Material glass, int count)
            {
                if (!systems.TryGetValue(glass, out var ps) || ps == null) systems[glass] = ps = Make(glass);
                var e = new ParticleSystem.EmitParams { applyShapeToPosition = false };
                for (int i = 0; i < count; i++)
                {
                    var at = new Vector3(Random.Range(b.min.x, b.max.x), Random.Range(b.min.y, b.max.y), Random.Range(b.min.z, b.max.z));
                    if (i % 2 == 0) at = Vector3.Lerp(at, point, Random.Range(0.5f, 1f));
                    float near = 1f - Mathf.Clamp01((at - point).magnitude / 1.6f);
                    e.position = at;
                    e.velocity = push * Random.Range(0.6f, 2.4f) * (1f + near) + Random.insideUnitSphere * 1.2f;
                    float gs = Random.Range(0.008f, 0.03f);
                    e.startSize = gs;   // (first: the collision radius comes from it; unset, grit rested 30 cm above the floor)
                    e.startSize3D = new Vector3(gs, gs * Random.Range(0.6f, 1.4f), gs);   // (all three small: the collision radius takes the largest)
                    e.rotation3D = new Vector3(Random.Range(0f, 360f), Random.Range(0f, 360f), Random.Range(0f, 360f));
                    e.angularVelocity3D = Vector3.zero;   // (no spin: settled grit would keep spinning on the floor)
                    e.startLifetime = Random.Range(25f, 35f);
                    e.startColor = Color.white;
                    ps.Emit(e, 1);
                }
            }

            static ParticleSystem Make(Material glass)
            {
                var go = new GameObject("GlassGrit");
                var ps = go.AddComponent<ParticleSystem>();
                ps.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
                var main = ps.main;
                main.playOnAwake = false; main.loop = false;
                main.simulationSpace = ParticleSystemSimulationSpace.World;
                main.maxParticles = 3000;
                main.gravityModifier = 1f;
                main.startSize3D = true; main.startRotation3D = true;
                var em = ps.emission; em.enabled = false;
                var sh = ps.shape; sh.enabled = false;
                var col = ps.collision;
                col.enabled = true;
                col.type = ParticleSystemCollisionType.World;
                col.mode = ParticleSystemCollisionMode.Collision3D;
                col.collidesWith = ~((1 << 2) | (1 << 8));
                col.bounce = 0.25f; col.dampen = 0.55f;
                col.quality = ParticleSystemCollisionQuality.High;   // (exact: the cached medium quality let fast grit through the floor)
                col.radiusScale = 0.6f;
                var rot = ps.rotationOverLifetime; rot.enabled = false;
                var lv = ps.limitVelocityOverLifetime; lv.enabled = true; lv.dampen = 0.05f; lv.limit = 12f;
                var r = go.GetComponent<ParticleSystemRenderer>();
                r.renderMode = ParticleSystemRenderMode.Mesh;
                r.mesh = ShardMesh(0);
                r.SetMeshes(new[] { ShardMesh(0), ShardMesh(2), ShardMesh(4), ShardMesh(6) });
                r.sharedMaterial = glass;
                r.alignment = ParticleSystemRenderSpace.World;
                r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                ps.Play();
                return ps;
            }
        }

        // ---------- Materials (made once, procedurally) ----------

        static Material Transparent(Texture2D tex, Color tint)
        {
            var sh = Shader.Find("Universal Render Pipeline/Unlit") ?? Shader.Find("Unlit/Transparent");
            var m = new Material(sh);
            m.SetFloat("_Surface", 1f); m.SetFloat("_Blend", 0f);
            m.SetOverrideTag("RenderType", "Transparent");
            m.SetInt("_SrcBlend", (int)UnityEngine.Rendering.BlendMode.SrcAlpha);
            m.SetInt("_DstBlend", (int)UnityEngine.Rendering.BlendMode.OneMinusSrcAlpha);
            m.SetInt("_ZWrite", 0);
            m.EnableKeyword("_SURFACE_TYPE_TRANSPARENT");
            m.renderQueue = 3000;
            m.SetTexture("_BaseMap", tex); m.mainTexture = tex;
            m.SetColor("_BaseColor", tint); m.color = tint;
            return m;
        }

        /// <summary>The crack decal glass shows (shared: a TV screen cracks the same way).</summary>
        public static Material CrackMaterialShared => CrackMaterial();

        static Material CrackMaterial()
        {
            if (crackMat != null) return crackMat;
            const int n = 128;
            var tex = new Texture2D(n, n, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            var px = new Color[n * n];
            var rng = new System.Random(11);
            // Radial cracks with a few concentric breaks
            for (int r = 0; r < 14; r++)
            {
                float a = (float)(rng.NextDouble() * Mathf.PI * 2f), len = 0.25f + (float)rng.NextDouble() * 0.25f;
                for (float t = 0f; t < len; t += 0.003f)
                {
                    a += (float)(rng.NextDouble() - 0.5f) * 0.08f;
                    int x = (int)((0.5f + Mathf.Cos(a) * t) * n), y = (int)((0.5f + Mathf.Sin(a) * t) * n);
                    if (x >= 0 && y >= 0 && x < n && y < n) px[y * n + x] = new Color(1f, 1f, 1f, 0.85f * (1f - t / len) + 0.15f);
                }
            }
            foreach (float rad in new[] { 0.08f, 0.17f, 0.26f })
                for (float a = 0f; a < Mathf.PI * 2f; a += 0.01f)
                {
                    if (rng.NextDouble() < 0.35) continue;
                    int x = (int)((0.5f + Mathf.Cos(a) * rad) * n), y = (int)((0.5f + Mathf.Sin(a) * rad) * n);
                    if (x >= 0 && y >= 0 && x < n && y < n) px[y * n + x] = new Color(1f, 1f, 1f, 0.55f);
                }
            for (int y = n / 2 - 3; y < n / 2 + 3; y++) for (int x = n / 2 - 3; x < n / 2 + 3; x++) px[y * n + x] = new Color(1f, 1f, 1f, 0.9f);
            tex.SetPixels(px); tex.Apply();
            crackMat = Transparent(tex, new Color(0.92f, 0.96f, 1f, 1f));
            return crackMat;
        }

        static Material HoleMaterial()
        {
            if (holeMat != null) return holeMat;
            const int n = 64;
            var tex = new Texture2D(n, n, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
            var px = new Color[n * n];
            for (int y = 0; y < n; y++)
                for (int x = 0; x < n; x++)
                {
                    float d = Vector2.Distance(new Vector2(x, y), new Vector2(n * 0.5f, n * 0.5f)) / (n * 0.5f);
                    float a = d < 0.12f ? 0.95f : d < 0.45f ? 0.35f * (1f - d) * ((x * 7 + y * 13) % 5 == 0 ? 2f : 0.6f) : 0f;
                    px[y * n + x] = d < 0.12f ? new Color(0.05f, 0.05f, 0.06f, a) : new Color(1f, 1f, 1f, a);
                }
            tex.SetPixels(px); tex.Apply();
            holeMat = Transparent(tex, Color.white);
            return holeMat;
        }

        static Material ShardMaterial()
        {
            if (shardMat != null) return shardMat;
            var tex = new Texture2D(2, 2);
            tex.SetPixels(new[] { Color.white, Color.white, Color.white, Color.white }); tex.Apply();
            shardMat = Transparent(tex, new Color(0.75f, 0.9f, 1f, 0.45f));
            return shardMat;
        }
    }
}
