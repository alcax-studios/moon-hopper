using System.Collections.Generic;
using Alcax.Combat;
using Alcax.AI;
using Alcax.Core;
using UnityEngine;
using UnityEngine.Rendering.Universal;

namespace Alcax.FX
{
    /// <summary>
    /// Blood, for every hit on a person (Health.AnyHit; the player and human NPCs, alive or dead):
    ///   - spray: droplets thrown back from the entry and forward out of the exit, falling under gravity; where one
    ///     lands (floor, wall, furniture) it leaves a drop (a decal), stretched along the way it was flying;
    ///   - spatter: a round that goes through sprays the surface behind (a directional decal, sized by the hit);
    ///   - wounds: the hurt keep bleeding a little, drops falling under them as they move (Bleeder);
    ///   - pools: a body that comes to rest bleeds a pool that spreads under it, and leaves a smear when dragged.
    /// Decals are URP decal projectors from a pool; past the budget the oldest are reused. Stains on things that
    /// move (a stool) ride along with them. Grounded, not cartoon: dark blood, modest amounts.
    /// </summary>
    public class Gore : MonoBehaviour
    {
        const int MaxDecals = 220, MaxDropDecalsPerSecond = 45;
        // Decal boxes are thin (a few cm either side of the surface) and fade on surfaces turned away: blood stains
        // the floor or wall it lands on, not a body lying in it or the shoes of someone standing in it
        public const float DropDepth = 0.1f, PoolDepth = 0.07f;

        static Gore instance;
        GoreSettings settings;
        ParticleSystem drops;
        readonly List<ParticleCollisionEvent> events = new List<ParticleCollisionEvent>();
        readonly List<DecalProjector> decals = new List<DecalProjector>();
        int next;
        float budgetT; int budgetN;
        int worldMask;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Boot()
        {
            Health.AnyHit -= OnHit;
            Health.AnyHit += OnHit;
        }

        static Gore I
        {
            get
            {
                if (instance == null)
                {
                    var go = new GameObject("Gore");
                    instance = go.AddComponent<Gore>();
                }
                return instance;
            }
        }

        void Awake()
        {
            settings = GoreSettings.Load();
            worldMask = ~((1 << 2) | (1 << 8));   // (not the player's Ignore Raycast, not characters)
            drops = gameObject.AddComponent<ParticleSystem>();
            drops.Stop(true, ParticleSystemStopBehavior.StopEmittingAndClear);
            var main = drops.main;
            main.playOnAwake = false; main.loop = false;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.maxParticles = 1200;
            main.gravityModifier = 1f;
            var em = drops.emission; em.enabled = false;
            var sh = drops.shape; sh.enabled = false;
            var col = drops.collision;
            col.enabled = true;
            col.type = ParticleSystemCollisionType.World;
            col.mode = ParticleSystemCollisionMode.Collision3D;
            col.collidesWith = worldMask;
            col.quality = ParticleSystemCollisionQuality.Medium;
            col.lifetimeLoss = 1f;          // (a drop that lands is gone: it's the stain now)
            col.bounce = 0f;
            col.sendCollisionMessages = true;
            var r = GetComponent<ParticleSystemRenderer>();
            r.sharedMaterial = FXManager.ParticleMaterial;
            r.renderMode = ParticleSystemRenderMode.Stretch;   // (streaks in flight)
            r.velocityScale = 0.025f; r.lengthScale = 1.2f;
            r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
            r.receiveShadows = false;
            drops.Play();
        }

        static bool Bleeds(Health h) =>
            h != null && (h.GetComponent<Alcax.Characters.HumanMotor>() != null || h.GetComponent<Alcax.Player.PlayerController>() != null);

        static void OnHit(HitReport r)
        {
            if (!Bleeds(r.Target)) return;
            var g = I;
            var d = r.Info;
            float dmg = Mathf.Max(d.Amount, r.Corpse ? 15f : 0f);
            var dir = d.Direction.sqrMagnitude > 1e-4f ? d.Direction.normalized : Vector3.down;
            g.Spray(d.Point, dir, dmg);
            g.Spatter(d.Point, dir, dmg);
            if (!r.Corpse)
            {
                if (!r.Target.TryGetComponent<Bleeder>(out var b)) b = r.Target.gameObject.AddComponent<Bleeder>();
                b.Wound(dmg, r.Target.IsDead);
            }
        }

        // ---------- in flight ----------

        /// <summary>Blood thrown from a point (a wound, a stump): mostly along dir, sized by the damage.</summary>
        public static void Burst(Vector3 at, Vector3 dir, float dmg) => I.Spray(at, dir.normalized, dmg);

        void Spray(Vector3 at, Vector3 dir, float dmg)
        {
            float k = Mathf.Clamp01(dmg / 40f);
            var p = new ParticleSystem.EmitParams { applyShapeToPosition = false };
            // Out of the exit: a forward cone, fast; back out of the entry: fewer, slower
            int fwd = Mathf.RoundToInt(Mathf.Lerp(6f, 26f, k)), back = Mathf.RoundToInt(Mathf.Lerp(3f, 9f, k));
            for (int i = 0; i < fwd + back; i++)
            {
                bool exit = i < fwd;
                var d = exit ? Vector3.Slerp(dir, Random.onUnitSphere, 0.22f) : Vector3.Slerp(-dir, Random.onUnitSphere, 0.5f);
                p.position = at + d * 0.04f;
                p.velocity = d.normalized * (exit ? Random.Range(2.5f, 6.5f) : Random.Range(0.8f, 2.6f)) + Vector3.up * Random.Range(0f, 0.8f);
                p.startSize = Random.Range(0.008f, 0.02f) * (exit ? 1f : 1.3f);
                p.startLifetime = 2.5f;
                p.startColor = Color.Lerp(Palette.Blood, new Color(0.25f, 0.01f, 0.012f), Random.value);
                drops.Emit(p, 1);
            }
        }

        void OnParticleCollision(GameObject other)
        {
            int n = drops.GetCollisionEvents(other, events);
            for (int i = 0; i < n; i++)
            {
                if (!Budget()) return;
                var e = events[i];
                var v = e.velocity;
                // A drop landing at an angle stretches along its way; straight down, round
                float slant = 1f - Mathf.Abs(Vector3.Dot(v.normalized, e.normal));
                float size = Random.Range(0.025f, 0.075f);
                var along = Vector3.ProjectOnPlane(v, e.normal);
                Place(Pick(settings?.splats), e.intersection, e.normal, along, new Vector2(size, size * (1f + slant * 1.6f)), e.colliderComponent as Collider);
            }
        }

        bool Budget()
        {
            if (Time.time - budgetT > 1f) { budgetT = Time.time; budgetN = 0; }
            return ++budgetN <= MaxDropDecalsPerSecond;
        }

        // ---------- on surfaces ----------

        void Spatter(Vector3 at, Vector3 dir, float dmg)
        {
            if (dmg < 8f || settings == null) return;
            if (!Physics.Raycast(at + dir * 0.25f, dir, out var hit, 2.6f, worldMask, QueryTriggerInteraction.Ignore)) return;
            // Further away: wider and fainter; a heavier hit: bigger
            float k = Mathf.Clamp01(dmg / 45f), dist = hit.distance;
            float size = Mathf.Lerp(0.22f, 0.6f, k) * (0.8f + dist * 0.25f);
            var along = Vector3.ProjectOnPlane(dir, hit.normal);
            if (along.sqrMagnitude < 1e-3f) along = Vector3.ProjectOnPlane(Random.onUnitSphere, hit.normal);
            var dp = Place(Pick(settings.sprays), hit.point, hit.normal, along, new Vector2(size * 0.8f, size), hit.collider);
            if (dp != null) dp.fadeFactor = Mathf.Lerp(1f, 0.6f, dist / 2.6f);
        }

        /// <summary>A blood decal on a surface: its +Y along `along` (the streaks), pressed into the surface.</summary>
        public static DecalProjector Place(Material mat, Vector3 point, Vector3 normal, Vector3 along, Vector2 size, Collider on = null, float depth = DropDepth)
        {
            if (mat == null) return null;
            var g = I;
            var dp = g.Next();
            if (along.sqrMagnitude < 1e-4f) along = Vector3.ProjectOnPlane(Random.onUnitSphere, normal);
            var t = dp.transform;
            // Things that move carry their stains
            var rb = on != null ? on.attachedRigidbody : null;
            t.SetParent(rb != null && !rb.isKinematic ? rb.transform : g.transform, true);
            t.position = point + normal * (depth * 0.25f);
            t.rotation = Quaternion.LookRotation(-normal, along.normalized);
            dp.material = mat;
            dp.size = new Vector3(size.x, size.y, depth);
            dp.pivot = Vector3.zero;
            dp.fadeFactor = 1f;
            dp.enabled = true;
            return dp;
        }

        DecalProjector Next()
        {
            if (decals.Count < MaxDecals) { var dp = Create(); decals.Add(dp); return dp; }
            // Over budget: the oldest goes (not one a pool is still growing; one destroyed with its object is replaced)
            for (int i = 0; i < decals.Count; i++)
            {
                int idx = next;
                next = (next + 1) % decals.Count;
                var dp = decals[idx];
                if (dp == null) { dp = Create(); decals[idx] = dp; return dp; }
                if (!dp.TryGetComponent<Reserved>(out _)) return dp;
            }
            return decals[0];
        }

        DecalProjector Create()
        {
            var go = new GameObject("Blood");
            go.transform.SetParent(transform, false);
            var dp = go.AddComponent<DecalProjector>();
            dp.drawDistance = 60f;
            dp.fadeScale = 0.25f;   // (full strength through the thin box: only its far end fades)
            dp.startAngleFade = 35f; dp.endAngleFade = 65f;   // (only surfaces facing the decal take it)
            return dp;
        }

        static Material Pick(Material[] set) => set != null && set.Length > 0 ? set[Random.Range(0, set.Length)] : null;

        public static Material PoolMaterial => I.settings != null ? I.settings.pool : null;
        public static Material SmearMaterial => I.settings != null ? I.settings.smear : null;
        public static Material DropMaterial => I.settings != null ? Pick(I.settings.splats) : null;
        public static int WorldMask => I.worldMask;

        /// <summary>Marks a decal as in use by something that keeps changing it (a spreading pool): not recycled.</summary>
        public class Reserved : MonoBehaviour { }
    }

    /// <summary>
    /// A person's wounds after being hit: they bleed for a while (more after bigger hits), drops falling under them
    /// as they go. Dead, a body that comes to rest bleeds a pool that spreads under it; dragged, it leaves a smear.
    /// </summary>
    public class Bleeder : MonoBehaviour
    {
        float bleed;            // how hard they're bleeding (0..1), easing off over time
        bool dead;
        Transform hips;
        Vector3 lastDrop, poolAt, lastSmear;
        float restT, poolSize, poolMax, poolLeft = 1.4f, smearLeft = 9f;
        UnityEngine.Rendering.Universal.DecalProjector pool;

        public void Wound(float dmg, bool died)
        {
            bleed = Mathf.Clamp01(bleed + dmg / 60f);
            if (died && !dead)
            {
                dead = true;
                poolMax = Mathf.Lerp(0.7f, 1.5f, Mathf.Clamp01(bleed + 0.3f));
            }
            if (hips == null)
            {
                var a = GetComponent<Animator>();
                hips = a != null && a.isHuman ? a.GetBoneTransform(HumanBodyBones.Hips) : transform;
                lastDrop = lastSmear = hips.position;
            }
        }

        void Update()
        {
            if (hips == null) return;
            var p = hips.position;
            if (!dead)
            {
                // Walking wounded: a drop every so often, more often while bleeding hard
                bleed = Mathf.Max(0f, bleed - Time.deltaTime * 0.012f);
                if (bleed > 0.05f && (p - lastDrop).sqrMagnitude > Mathf.Lerp(2.5f, 0.35f, bleed) && Random.value < 0.6f)
                {
                    lastDrop = p;
                    Drip(p + Random.insideUnitSphere.Flat() * 0.15f, Random.Range(0.03f, 0.07f) * (0.6f + bleed));
                }
                if (bleed <= 0f) Destroy(this);
                return;
            }

            // A body: a pool when it lies still; dragged, a smear along the way (until it's bled out)
            bool still = (p - poolAt).sqrMagnitude < 0.0016f;
            poolAt = Vector3.Lerp(poolAt, p, 0.5f);
            if (still) restT += Time.deltaTime; else restT = 0f;
            if (pool != null && (p - pool.transform.position).Flat().magnitude > 0.35f)
            {
                // Moved off the pool: it stops growing where it is
                Object.Destroy(pool.GetComponent<Gore.Reserved>());
                pool = null;
                poolSize = 0f;
            }
            if (pool == null && restT > 1.2f && poolLeft > 0.1f && Physics.Raycast(p + Vector3.up * 0.3f, Vector3.down, out var hit, 1.5f, Gore.WorldMask, QueryTriggerInteraction.Ignore))
            {
                pool = Gore.Place(Gore.PoolMaterial, hit.point, hit.normal, Vector3.ProjectOnPlane(transform.forward, hit.normal), Vector2.one * 0.15f, hit.collider, Gore.PoolDepth);
                if (pool != null) pool.gameObject.AddComponent<Gore.Reserved>();
                poolSize = 0.15f;
            }
            if (pool != null)
            {
                // Spreads fast at first, then slower, to its full size over about half a minute
                float grow = (poolMax - poolSize) * Time.deltaTime * 0.08f;
                poolSize += grow; poolLeft -= grow * 0.6f;
                pool.size = new Vector3(poolSize, poolSize, Gore.PoolDepth);
            }
            if (!still && smearLeft > 0f && (p - lastSmear).sqrMagnitude > 0.09f && poolLeft > 0.05f)
            {
                var step = p - lastSmear;
                if (Physics.Raycast(p + Vector3.up * 0.3f, Vector3.down, out var h2, 0.9f, Gore.WorldMask, QueryTriggerInteraction.Ignore) && step.Flat().sqrMagnitude > 0.04f)
                {
                    var mid = (p + lastSmear) * 0.5f;
                    Gore.Place(Gore.SmearMaterial, new Vector3(mid.x, h2.point.y, mid.z), h2.normal, step.Flat(), new Vector2(0.32f, step.Flat().magnitude + 0.15f), h2.collider);
                    smearLeft -= step.magnitude;
                }
                lastSmear = p;
            }
        }

        void Drip(Vector3 from, float size)
        {
            if (!Physics.Raycast(from + Vector3.up * 0.2f, Vector3.down, out var hit, 2.5f, Gore.WorldMask, QueryTriggerInteraction.Ignore)) return;
            Gore.Place(Gore.DropMaterial, hit.point, hit.normal, Vector3.zero, new Vector2(size, size), hit.collider);
        }
    }
}
