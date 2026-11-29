using System.Collections.Generic;
using Alcax.Audio;
using Alcax.FX;
using UnityEngine;

namespace Alcax.Combat
{
    /// <summary>
    /// Something that breaks: ceramic (a mug, a lamp) or glass. A shot or a swing hard enough (Impact.Push passes its
    /// impulse), or a knock hard enough (dropped, thrown, hit by something heavy), shatters it into pieces made from
    /// its own mesh (Fracture): they fly from the blow, tumble, and settle; it sounds like what it is. Its lights go
    /// out with it. Pieces are tidied up past a budget (the oldest first).
    /// </summary>
    [RequireComponent(typeof(Rigidbody))]
    public class Breakable : MonoBehaviour
    {
        public enum Kind { Ceramic, Glass, Wood }

        [SerializeField] Kind kind = Kind.Ceramic;
        [Tooltip("Impulse that breaks it (N·s): a pistol round is 8")]
        [SerializeField] float strength = 5f;
        [Tooltip("Impact speed that breaks it (m/s): a fall from a table is about 4")]
        [SerializeField] float breakSpeed = 4.5f;
        [SerializeField] int pieces = 8;
        [Tooltip("The broken surface inside (empty: plain ceramic, or the glass itself)")]
        [SerializeField] Material inner;
        [Tooltip("Only this part breaks (materials whose name contains this: a pendant's glass diffuser); the rest stays, its lights out")]
        [SerializeField] string partMaterial;
        [Tooltip("Blows add up to this (N·s) before it gives (0: only a single blow past strength breaks it). A crate: a few rounds, punches, or kicks")]
        [SerializeField] float toughness;
        [Tooltip("Sealed inside (inactive, unreachable) until it breaks: then they drop out where it stood")]
        [SerializeField] GameObject[] contents;
        float taken;

        const int MaxShards = 160;
        static readonly Queue<GameObject> shards = new Queue<GameObject>();
        static Material ceramicInner;
        bool broken, gone;
        /// <summary>Destroyed: it broke whole (a part breaking leaves the rest, still pushable).</summary>
        public bool Gone => gone;
        float born;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetStatics() => shards.Clear();

        void Start() => born = Time.time;

        /// <summary>A blow (a round, a swing): breaks it if strong enough.</summary>
        public void Hit(float impulse, Vector3 point, Vector3 dir)
        {
            if (broken) return;
            taken += impulse;
            if (impulse >= strength || (toughness > 0f && taken >= toughness)) Break(point, dir, Mathf.Max(impulse, 8f));
            else if (kind == Kind.Wood) SoundManager.PlayAt(Sfx.BluntHit, point, 0.35f, 0.25f);   // (a knock on the planks)
        }

        void OnCollisionEnter(Collision c)
        {
            if (broken || Time.time - born < 1.5f) return;   // (settling where it was placed)
            // Debris doesn't break things (no chain reactions from flying shards); nor does anything feather-light
            if (c.rigidbody != null && (c.rigidbody.GetComponent<BrokenPiece>() != null || c.rigidbody.mass < 0.2f)) return;
            float v = c.relativeVelocity.magnitude;
            // A heavy thing landing on it counts more than a feather
            float mass = c.rigidbody != null ? c.rigidbody.mass : GetComponent<Rigidbody>().mass;   // (the floor or a wall: as hard as itself, no more; a pushed crate against a wall stays whole)
            if (v * Mathf.Clamp(Mathf.Sqrt(mass / Mathf.Max(0.05f, GetComponent<Rigidbody>().mass)), 0.6f, 2f) < breakSpeed) return;
            var p = c.contactCount > 0 ? c.GetContact(0).point : transform.position;
            Break(p, -c.relativeVelocity.normalized, v * 0.5f);
        }

        public void Break(Vector3 point, Vector3 dir, float impulse)
        {
            if (broken) return;
            broken = true;
            var body = GetComponent<Rigidbody>();
            var v0 = body.linearVelocity;
            if (kind == Kind.Wood)
            {
                BreakIntoBoards(point, dir, impulse, v0);
                SoundManager.PlayAt(Sfx.WoodBreak, point, 0.9f, 0.12f);
                gone = true;
                Release(point);
                Destroy(gameObject);
                return;
            }

            // The visible meshes (the second LOD when there is one: plenty for pieces, half the cutting)
            var renderers = new List<MeshRenderer>();
            var lods = GetComponent<LODGroup>();
            if (lods != null && lods.lodCount > 0)
            {
                var ls = lods.GetLODs();
                foreach (var r in ls[Mathf.Min(1, ls.Length - 1)].renderers) if (r is MeshRenderer mr) renderers.Add(mr);
            }
            if (renderers.Count == 0) foreach (var mr in GetComponentsInChildren<MeshRenderer>()) if (mr.enabled) renderers.Add(mr);

            var mats = new List<Material>();
            bool partial = !string.IsNullOrEmpty(partMaterial);
            var whole = Gather(renderers, mats, partial ? partMaterial : null);
            if (whole == null) { if (!partial) { gone = true; Destroy(gameObject); } return; }
            var innerMat = inner != null ? inner : kind == Kind.Glass ? (mats.Count > 0 ? mats[0] : null) : kind == Kind.Wood ? WoodInner() : CeramicInner();
            int capSub = mats.Count; mats.Add(innerMat);
            var grown = new Fracture.Part(mats.Count);
            for (int s = 0; s < whole.subs.Length; s++) grown.subs[s].AddRange(whole.subs[s]);

            var rnd = new System.Random(Random.Range(int.MinValue, int.MaxValue));
            var parts = Fracture.Shatter(grown, Mathf.Clamp(pieces + Mathf.RoundToInt(impulse / 10f), 3, 16), capSub, 0.08f, rnd);
            float totalVol = 0f; foreach (var p in parts) { var e = p.Bounds().size; totalVol += e.x * e.y * e.z; }

            var local = Vector3.zero;
            var matArr = mats.ToArray();
            for (int i = 0; i < matArr.Length; i++) matArr[i] = Unlit(matArr[i]);   // (a broken shade doesn't glow)
            foreach (var part in parts)
            {
                if (part.Triangles == 0) continue;
                var mesh = Fracture.ToMesh(part, out var centre);
                var g = new GameObject(name + " piece") { layer = gameObject.layer };
                g.transform.SetPositionAndRotation(transform.TransformPoint(centre), transform.rotation);
                g.transform.localScale = transform.lossyScale;
                g.AddComponent<MeshFilter>().sharedMesh = mesh;
                var r = g.AddComponent<MeshRenderer>(); r.sharedMaterials = matArr;
                var ext = mesh.bounds.extents;
                if (Mathf.Min(ext.x, ext.y, ext.z) * transform.lossyScale.x < 0.004f || ext.magnitude * transform.lossyScale.x < 0.02f)
                {
                    var bc = g.AddComponent<BoxCollider>(); bc.size = Vector3.Max(mesh.bounds.size, Vector3.one * 0.004f);
                }
                else { var mc = g.AddComponent<MeshCollider>(); mc.convex = true; mc.sharedMesh = mesh; }
                var rb = g.AddComponent<Rigidbody>();
                var sz = part.Bounds().size;
                rb.mass = Mathf.Max(0.01f, (partial ? 0.4f : body.mass) * (sz.x * sz.y * sz.z) / Mathf.Max(1e-9f, totalVol));
                rb.interpolation = RigidbodyInterpolation.Interpolate;
                rb.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
                // Away from the blow, faster for small pieces and hard hits; spinning
                var from = g.transform.position - point;
                var kick = (dir.normalized * 0.7f + from.normalized * 0.6f + Vector3.up * 0.25f).normalized * Mathf.Clamp(impulse * 0.25f, 0.6f, 4.5f);
                rb.linearVelocity = v0 + kick * Random.Range(0.6f, 1.2f);
                rb.angularVelocity = Random.insideUnitSphere * 10f;
                if (rb.mass >= 0.05f) { var grab = g.AddComponent<Alcax.Items.Grabbable>(); grab.label = "PIECE"; grab.carryMass = 6f; }   // (pick up the pieces)
                g.AddComponent<BrokenPiece>();
                if (partial) foreach (var own in GetComponentsInChildren<Collider>()) foreach (var pc in g.GetComponents<Collider>()) Physics.IgnoreCollision(own, pc, true);   // (born inside what it broke from)
                shards.Enqueue(g);
            }
            while (shards.Count > MaxShards) { var old = shards.Dequeue(); if (old != null) Destroy(old); }

            SoundManager.PlayAt(kind == Kind.Glass ? Sfx.GlassBreak : kind == Kind.Wood ? Sfx.WoodBreak : Sfx.CeramicBreak, point, 0.9f, 0.12f);
            if (partial) { RemovePart(); return; }
            gone = true;
            Release(point);
            Destroy(gameObject);   // (its lights and switch go with it)
        }

        /// <summary>A part broke: take its triangles out of every LOD's mesh, and put out the lights (for good: off the
        /// room's switch too).</summary>
        void RemovePart()
        {
            foreach (var mf in GetComponentsInChildren<MeshFilter>())
            {
                var r = mf.GetComponent<MeshRenderer>();
                var mesh = mf.sharedMesh;
                if (r == null || mesh == null || !mesh.isReadable) continue;
                var shared = r.sharedMaterials;
                bool any = false;
                for (int s = 0; s < mesh.subMeshCount && s < shared.Length; s++) if (shared[s] != null && shared[s].name.Contains(partMaterial)) any = true;
                if (!any) continue;
                var copy = Instantiate(mesh);
                copy.name = mesh.name + " (broken)";
                for (int s = 0; s < copy.subMeshCount && s < shared.Length; s++)
                    if (shared[s] != null && shared[s].name.Contains(partMaterial)) copy.SetTriangles(System.Array.Empty<int>(), s);
                mf.sharedMesh = copy;
            }
            foreach (var l in GetComponentsInChildren<Light>()) l.enabled = false;
            foreach (var s in GetComponentsInChildren<SwitchableLight>()) Destroy(s);
            foreach (var s in GetComponentsInChildren<Alcax.Items.LampSwitch>()) s.enabled = false;
        }

        /// <summary>The renderers' triangles in this object's space, one submesh per distinct material.</summary>
        Fracture.Part Gather(List<MeshRenderer> renderers, List<Material> mats, string only)
        {
            var subs = new List<List<Fracture.V>>();
            foreach (var r in renderers)
            {
                var mf = r.GetComponent<MeshFilter>();
                var mesh = mf != null ? mf.sharedMesh : null;
                if (mesh == null) continue;
                if (!mesh.isReadable) { Debug.LogWarning($"[Breakable] {name}: mesh {mesh.name} isn't readable (enable Read/Write on its import)"); continue; }
                var toLocal = transform.worldToLocalMatrix * r.transform.localToWorldMatrix;
                var vs = mesh.vertices; var ns = mesh.normals; var uv = mesh.uv;
                var shared = r.sharedMaterials;
                for (int s = 0; s < mesh.subMeshCount; s++)
                {
                    var m = s < shared.Length ? shared[s] : null;
                    if (only != null && (m == null || !m.name.Contains(only))) continue;
                    int idx = mats.IndexOf(m);
                    if (idx < 0) { idx = mats.Count; mats.Add(m); subs.Add(new List<Fracture.V>()); }
                    var tris = mesh.GetTriangles(s);
                    var to = subs[idx];
                    foreach (int t in tris)
                        to.Add(new Fracture.V
                        {
                            p = toLocal.MultiplyPoint3x4(vs[t]),
                            n = ns.Length > t ? toLocal.MultiplyVector(ns[t]).normalized : Vector3.up,
                            uv = uv.Length > t ? uv[t] : Vector2.zero,
                        });
                }
            }
            if (subs.Count == 0) return null;
            var part = new Fracture.Part(subs.Count);
            for (int i = 0; i < subs.Count; i++) part.subs[i] = subs[i];
            return part;
        }

        static readonly Dictionary<Material, Material> unlit = new Dictionary<Material, Material>();

        /// <summary>The material without its glow (lamp shades, screens: dead once broken). Cached per material.</summary>
        static Material Unlit(Material m)
        {
            if (m == null || !m.IsKeywordEnabled("_EMISSION")) return m;
            if (unlit.TryGetValue(m, out var u) && u != null) return u;
            u = new Material(m) { name = m.name + " (broken)" };
            u.DisableKeyword("_EMISSION");
            u.SetColor("_EmissionColor", Color.black);
            u.globalIlluminationFlags = MaterialGlobalIlluminationFlags.EmissiveIsBlack;
            unlit[m] = u;
            return u;
        }


        /// <summary>
        /// Wood comes apart along its boards (a crate falls into its planks): each part of the model becomes a piece,
        /// long ones often snapped in two at an angle, each with a box collider that fits it (slicing a hollow crate
        /// into chunks gave convex colliders that filled its inside, jammed together, and buried what it held).
        /// </summary>
        void BreakIntoBoards(Vector3 point, Vector3 dir, float impulse, Vector3 v0)
        {
            var body = GetComponent<Rigidbody>();
            var rs = new List<MeshRenderer>();
            foreach (var r in GetComponentsInChildren<MeshRenderer>()) if (r.enabled) rs.Add(r);
            float total = 0f;
            foreach (var r in rs) { var s = r.bounds.size; total += s.x * s.y * s.z; }
            var rnd = new System.Random(Random.Range(int.MinValue, int.MaxValue));
            foreach (var r in rs)
            {
                var mats = new List<Material>();
                var whole = Gather(new List<MeshRenderer> { r }, mats, null);
                if (whole == null) continue;
                int capSub = mats.Count; mats.Add(WoodInner());
                var part = new Fracture.Part(mats.Count);
                for (int s = 0; s < whole.subs.Length; s++) part.subs[s].AddRange(whole.subs[s]);
                var bnd = part.Bounds(); var sz = bnd.size;
                var pieces = new List<Fracture.Part> { part };
                float longest = Mathf.Max(sz.x, Mathf.Max(sz.y, sz.z));
                if (longest > 0.3f && rnd.NextDouble() < 0.6)
                {
                    // Snapped across, at a slant, somewhere along its middle
                    var axis = sz.x >= sz.y && sz.x >= sz.z ? Vector3.right : sz.y >= sz.z ? Vector3.up : Vector3.forward;
                    var n = (axis + Random.insideUnitSphere * 0.35f).normalized;
                    var at = bnd.center + axis * ((float)rnd.NextDouble() - 0.5f) * longest * 0.4f;
                    Fracture.Slice(part, new Plane(n, at), capSub, 0.08f, out var a, out var b);
                    if (a.Triangles > 0 && b.Triangles > 0) pieces = new List<Fracture.Part> { a, b };
                }
                var matArr = mats.ToArray();
                foreach (var pc in pieces)
                {
                    var mesh = Fracture.ToMesh(pc, out var centre);
                    var g = new GameObject("Plank") { layer = gameObject.layer };
                    g.transform.SetPositionAndRotation(transform.TransformPoint(centre), transform.rotation);
                    g.transform.localScale = transform.lossyScale;
                    g.AddComponent<MeshFilter>().sharedMesh = mesh;
                    g.AddComponent<MeshRenderer>().sharedMaterials = matArr;
                    var bc = g.AddComponent<BoxCollider>(); bc.center = mesh.bounds.center; bc.size = Vector3.Max(mesh.bounds.size, Vector3.one * 0.01f);
                    var rb = g.AddComponent<Rigidbody>();
                    var ps = pc.Bounds().size;
                    rb.mass = Mathf.Max(0.1f, body.mass * (ps.x * ps.y * ps.z) / Mathf.Max(1e-9f, total));
                    rb.interpolation = RigidbodyInterpolation.Interpolate;
                    rb.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
                    var from = g.transform.position - transform.position; from.y = Mathf.Max(from.y, 0f);
                    var kick = (dir.normalized * 0.6f + from.normalized * 0.8f + Vector3.up * 0.3f).normalized * Mathf.Clamp(impulse * 0.18f, 0.8f, 3.5f);
                    rb.linearVelocity = v0 + kick * Random.Range(0.6f, 1.2f);
                    rb.angularVelocity = Random.insideUnitSphere * 6f;
                    var gr = g.AddComponent<Alcax.Items.Grabbable>(); gr.label = "PLANK"; gr.carryMass = 6f;
                    g.AddComponent<BrokenPiece>();
                    shards.Enqueue(g);
                }
            }
            while (shards.Count > MaxShards) { var old = shards.Dequeue(); if (old != null) Destroy(old); }
        }
        /// <summary>What was sealed inside drops out where it stood (an item to take now).</summary>
        void Release(Vector3 point)
        {
            if (contents == null) return;
            var v = GetComponent<Rigidbody>().linearVelocity;
            foreach (var c in contents)
            {
                if (c == null) continue;
                c.transform.SetParent(transform.parent, true);
                c.transform.position = transform.position + Vector3.up * 0.15f;
                c.SetActive(true);
                if (c.TryGetComponent<Rigidbody>(out var rb)) { rb.linearVelocity = v + Vector3.up * 1.2f + Random.insideUnitSphere * 0.4f; rb.WakeUp(); }
            }
        }

        static Material woodInner;

        static Material WoodInner()
        {
            if (woodInner != null) return woodInner;
            woodInner = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = "SplinteredWood" };
            woodInner.SetColor("_BaseColor", new Color(0.78f, 0.62f, 0.42f));   // (raw pale wood inside the weathered planks)
            woodInner.SetFloat("_Smoothness", 0.1f);
            return woodInner;
        }

        static Material CeramicInner()
        {
            if (ceramicInner != null) return ceramicInner;
            ceramicInner = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = "BrokenCeramic" };
            ceramicInner.SetColor("_BaseColor", new Color(0.86f, 0.84f, 0.8f));
            ceramicInner.SetFloat("_Smoothness", 0.15f);
            return ceramicInner;
        }
    }
}

namespace Alcax.Combat
{
    /// <summary>Marks a piece of something broken (it doesn't break other things by hitting them).</summary>
    public class BrokenPiece : MonoBehaviour { }
}
