using System.Collections;
using System.Collections.Generic;
using Alcax.FX;
using UnityEngine;

namespace Alcax.Combat
{
    /// <summary>
    /// Heads, arms, and legs coming off, and a chest blown open, on a killing or overkill hit (Health.AnyHit: the
    /// hit that kills, or a hit on a body). Each limb has a damage it takes to sever (less once it's crippled); past it
    /// the chance rises with the damage, so a pistol headshot sometimes takes the head and a shotgun at close range
    /// nearly always does. A hit on the forearm or shin cuts at the elbow or knee, higher up at the shoulder or hip.
    /// How a cut is made (on any human model, without pre-cut meshes):
    ///   - the body: the severed bone is collapsed to its joint (its ragdoll parts go inert, its hit colliders off);
    ///   - the piece: a stripped copy of the skeleton with copies of the body's meshes (clothes and all), every bone
    ///     outside the severed part collapsed onto the joint, so only the limb is left; a rigidbody, a collider, and
    ///     a grab handle;
    ///   - both cut ends get a cap of flesh around a bone stub; the stump spurts in pulses that weaken, the piece
    ///     drips; blood bursts out of the cut.
    /// A chest blown open (a very heavy hit to the torso) takes the head and both arms and throws chunks of flesh.
    /// </summary>
    public class Dismemberment : MonoBehaviour
    {
        const int MaxPieces = 24;
        static readonly Queue<GameObject> pieces = new Queue<GameObject>();
        static Material flesh, bone;
        static Mesh dome;

        Animator anim;
        readonly HashSet<HumanBodyBones> cut = new HashSet<HumanBodyBones>();
        bool chestBlown;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        static void ResetStatics() { pieces.Clear(); }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
        static void Boot()
        {
            Health.AnyHit -= OnHit;
            Health.AnyHit += OnHit;
        }

        static void OnHit(HitReport r)
        {
            if (!(r.Killed || r.Corpse) || r.Target == null) return;
            if (r.Target.GetComponent<Alcax.Characters.HumanMotor>() == null) return;
            var a = r.Target.GetComponent<Animator>();
            if (a == null || !a.isHuman) return;
            var limb = Limbs.Of(r.Info.Collider);
            if (limb == Limb.None) return;
            if (!r.Target.TryGetComponent<Dismemberment>(out var d)) d = r.Target.gameObject.AddComponent<Dismemberment>();
            d.Consider(limb, r.Info, r.Corpse);
        }

        // Damage a body has taken per limb since death: shooting a corpse's arm again and again takes it off
        readonly Dictionary<Limb, float> corpseDamage = new Dictionary<Limb, float>();

        void Awake() => anim = GetComponent<Animator>();

        /// <summary>Damage a limb takes to come off (before any chance roll).</summary>
        static float Threshold(Limb l) => l switch
        {
            Limb.Head => 55f,
            Limb.Torso => 85f,
            Limb.LeftArm or Limb.RightArm => 30f,
            _ => 42f,
        };

        void Consider(Limb limb, DamageInfo info, bool corpse)
        {
            var limbs = GetComponent<Limbs>();
            bool weak = limb != Limb.Torso && limbs != null && limbs.IsCrippled(limb);
            float th = Threshold(limb) * (weak ? 0.6f : 1f);
            if (corpse)
            {
                // A body: its wounds add up (each pellet, each round), and past the limb's threshold it comes away;
                // the chest takes a lot more of a beating before it opens
                corpseDamage.TryGetValue(limb, out float sum);
                sum += info.Amount;
                corpseDamage[limb] = sum;
                if (sum >= th * (limb == Limb.Torso ? 1.8f : 1f)) { corpseDamage[limb] = 0f; StartCoroutine(Do(limb, info)); }
                return;
            }
            if (info.Amount < th) return;
            float chance = Mathf.Clamp01(0.35f + (info.Amount - th) / th);
            if (Random.value > chance) return;
            StartCoroutine(Do(limb, info));
        }

        /// <summary>Sever a limb now (tests, scripted scenes).</summary>
        public static void Force(GameObject character, Limb limb, Vector3 dir, float dmg = 80f, bool lower = false)
        {
            if (!character.TryGetComponent<Dismemberment>(out var d)) d = character.AddComponent<Dismemberment>();
            d.StartCoroutine(d.Do(limb, new DamageInfo { Amount = dmg, Direction = dir, Point = character.transform.position + Vector3.up }, lower));
        }

        IEnumerator Do(Limb limb, DamageInfo info, bool? lowerOverride = null)
        {
            yield return new WaitForFixedUpdate();   // (the ragdoll is built on death: cut it, not the animated body)
            var dir = info.Direction.sqrMagnitude > 1e-4f ? info.Direction.normalized : -transform.forward;
            string n = info.Collider != null ? info.Collider.name : "";
            bool lower = lowerOverride ?? (n.Contains("Fore") || n.Contains("Shin") || n.Contains("Hand") || n.Contains("Foot"));
            switch (limb)
            {
                case Limb.Head: Sever(HumanBodyBones.Head, dir, info.Amount); break;
                case Limb.LeftArm: Sever(lower ? HumanBodyBones.LeftLowerArm : HumanBodyBones.LeftUpperArm, dir, info.Amount); break;
                case Limb.RightArm: Sever(lower ? HumanBodyBones.RightLowerArm : HumanBodyBones.RightUpperArm, dir, info.Amount); break;
                case Limb.LeftLeg: Sever(lower ? HumanBodyBones.LeftLowerLeg : HumanBodyBones.LeftUpperLeg, dir, info.Amount); break;
                case Limb.RightLeg: Sever(lower ? HumanBodyBones.RightLowerLeg : HumanBodyBones.RightUpperLeg, dir, info.Amount); break;
                case Limb.Torso: BlowChest(dir, info.Amount); break;
            }
        }

        void BlowChest(Vector3 dir, float dmg)
        {
            if (chestBlown) return;
            chestBlown = true;
            var chest = anim.GetBoneTransform(HumanBodyBones.Chest) ?? anim.GetBoneTransform(HumanBodyBones.Spine);
            var at = chest != null ? chest.position : transform.position + Vector3.up * 1.2f;
            Sever(HumanBodyBones.Head, (dir + Vector3.up).normalized, dmg);
            Sever(HumanBodyBones.LeftUpperArm, (dir - transform.right).normalized, dmg);
            Sever(HumanBodyBones.RightUpperArm, (dir + transform.right).normalized, dmg);
            for (int i = 0; i < 4; i++) Gore.Burst(at, Vector3.Slerp(dir, Random.onUnitSphere, 0.5f), 70f);
            // Chunks of flesh thrown out of the wound
            for (int i = 0; i < 7; i++)
            {
                var g = new GameObject("Gib");
                g.transform.position = at + Random.insideUnitSphere * 0.12f;
                g.transform.rotation = Random.rotation;
                float s = Random.Range(0.035f, 0.075f);
                g.transform.localScale = new Vector3(s, s * Random.Range(0.6f, 1.1f), s * Random.Range(0.8f, 1.3f));
                g.AddComponent<MeshFilter>().sharedMesh = Dome();
                g.AddComponent<MeshRenderer>().sharedMaterial = Flesh();
                var c = g.AddComponent<SphereCollider>(); c.radius = 0.6f;
                var rb = g.AddComponent<Rigidbody>(); rb.mass = 0.3f;
                rb.linearVelocity = Vector3.Slerp(dir, Random.onUnitSphere, 0.45f) * Random.Range(2f, 6f) + Vector3.up * 1.5f;
                rb.angularVelocity = Random.insideUnitSphere * 12f;
                Track(g);
            }
        }

        /// <summary>The bone below a severed bone (where the limb runs to) and the cut's radius.</summary>
        (Transform end, float radius, float mass, string label) Info(HumanBodyBones b) => b switch
        {
            HumanBodyBones.Head => (null, 0.055f, 5f, "HEAD"),
            HumanBodyBones.LeftUpperArm => (anim.GetBoneTransform(HumanBodyBones.LeftHand), 0.05f, 3.5f, "ARM"),
            HumanBodyBones.RightUpperArm => (anim.GetBoneTransform(HumanBodyBones.RightHand), 0.05f, 3.5f, "ARM"),
            HumanBodyBones.LeftLowerArm => (anim.GetBoneTransform(HumanBodyBones.LeftHand), 0.04f, 1.6f, "ARM"),
            HumanBodyBones.RightLowerArm => (anim.GetBoneTransform(HumanBodyBones.RightHand), 0.04f, 1.6f, "ARM"),
            HumanBodyBones.LeftUpperLeg => (anim.GetBoneTransform(HumanBodyBones.LeftFoot), 0.085f, 10f, "LEG"),
            HumanBodyBones.RightUpperLeg => (anim.GetBoneTransform(HumanBodyBones.RightFoot), 0.085f, 10f, "LEG"),
            HumanBodyBones.LeftLowerLeg => (anim.GetBoneTransform(HumanBodyBones.LeftFoot), 0.055f, 4.5f, "LEG"),
            _ => (anim.GetBoneTransform(HumanBodyBones.RightFoot), 0.055f, 4.5f, "LEG"),
        };

        void Sever(HumanBodyBones b, Vector3 dir, float dmg)
        {
            var boneT = anim.GetBoneTransform(b);
            if (boneT == null || cut.Contains(b)) return;
            foreach (var c in cut) { var ct = anim.GetBoneTransform(c); if (ct != null && boneT.IsChildOf(ct)) return; }   // (already gone with a bigger cut)
            cut.Add(b);
            var (end, radius, mass, label) = Info(b);
            var joint = boneT.position;
            Vector3 along = b == HumanBodyBones.Head
                ? (boneT.position - (anim.GetBoneTransform(HumanBodyBones.Neck) ?? boneT.parent).position).normalized
                : ((end != null ? end.position : boneT.position + boneT.up * 0.3f) - joint).normalized;
            if (along.sqrMagnitude < 0.5f) along = Vector3.up;

            var piece = MakePiece(boneT, b, end, along, radius, mass, label, dir, dmg);

            // The body: the part goes inert and collapses to the joint
            foreach (var j in boneT.GetComponentsInChildren<Joint>(true)) Destroy(j);
            foreach (var rb in boneT.GetComponentsInChildren<Rigidbody>(true)) { rb.isKinematic = true; rb.detectCollisions = false; rb.interpolation = RigidbodyInterpolation.None; }
            foreach (var c in boneT.GetComponentsInChildren<Collider>(true)) c.enabled = false;
            foreach (var g in boneT.GetComponentsInChildren<Alcax.Items.Grabbable>(true)) g.enabled = false;
            boneT.localScale = Vector3.one * 1e-4f;

            Cap(boneT.parent, joint, along, radius, true);
            if (piece != null) Cap(piece.transform, joint, -along, radius, false);
            Gore.Burst(joint, (along + dir * 0.6f).normalized, 70f);
            Gore.Burst(joint, (-along + dir * 0.3f).normalized, 35f);
        }

        GameObject MakePiece(Transform boneT, HumanBodyBones b, Transform end, Vector3 along, float radius, float mass, string label, Vector3 dir, float dmg)
        {
            var hips = anim.GetBoneTransform(HumanBodyBones.Hips);
            if (hips == null) return null;
            // A copy of the skeleton in its current pose, stripped to bare transforms
            var copy = Instantiate(hips.gameObject, hips.position, hips.rotation);
            copy.transform.localScale = hips.lossyScale;
            Strip(copy);
            var map = new Dictionary<Transform, Transform>();
            Map(hips, copy.transform, map);
            if (!map.TryGetValue(boneT, out var root)) { Destroy(copy); return null; }

            // The piece is the severed bone and what hangs off it; everything else collapses onto the joint, inside it
            root.SetParent(null, true);
            var rest = new List<Transform>();
            foreach (var t in map.Values) if (t != null && t != root && !t.IsChildOf(root)) rest.Add(t);
            foreach (var t in rest) t.SetParent(root, false);
            foreach (var t in rest) { t.localPosition = Vector3.zero; t.localRotation = Quaternion.identity; t.localScale = Vector3.one * 1e-4f; }
            root.gameObject.name = "Severed " + label.ToLowerInvariant();

            // The body's meshes (only the ones that reach this part), skinned to the copy
            var used = new HashSet<Transform>();
            foreach (var t in boneT.GetComponentsInChildren<Transform>(true)) used.Add(t);
            var mpb = new MaterialPropertyBlock();
            foreach (var smr in GetComponentsInChildren<SkinnedMeshRenderer>())
            {
                if (smr.sharedMesh == null || !Reaches(smr, used)) continue;
                var go = new GameObject(smr.name);
                go.transform.SetParent(root, false);
                go.layer = smr.gameObject.layer;
                var n = go.AddComponent<SkinnedMeshRenderer>();
                n.sharedMesh = smr.sharedMesh;
                n.sharedMaterials = smr.sharedMaterials;
                var bones = smr.bones;
                var nb = new Transform[bones.Length];
                for (int i = 0; i < bones.Length; i++) nb[i] = bones[i] != null && map.TryGetValue(bones[i], out var m) ? m : root;
                n.bones = nb;
                n.rootBone = smr.rootBone != null && map.TryGetValue(smr.rootBone, out var rb0) ? rb0 : root;
                n.updateWhenOffscreen = true;
                for (int i = 0; i < smr.sharedMesh.blendShapeCount; i++) n.SetBlendShapeWeight(i, smr.GetBlendShapeWeight(i));
                if (smr.HasPropertyBlock()) { smr.GetPropertyBlock(mpb); n.SetPropertyBlock(mpb); }
            }

            // Physics: a little ragdoll of its own (upper and lower segments hinged at the knee or elbow, the hand or
            // foot with a collider of its own), so it folds and lies on the floor instead of sticking through it.
            // It flies off with the hit and can be shot, pushed, and dragged
            root.gameObject.layer = 0;
            Transform C(HumanBodyBones hb) { var t = anim.GetBoneTransform(hb); return t != null && map.TryGetValue(t, out var c) ? c : null; }
            bool leftSide = b == HumanBodyBones.LeftUpperArm || b == HumanBodyBones.LeftLowerArm || b == HumanBodyBones.LeftUpperLeg || b == HumanBodyBones.LeftLowerLeg;
            bool arm = b == HumanBodyBones.LeftUpperArm || b == HumanBodyBones.RightUpperArm || b == HumanBodyBones.LeftLowerArm || b == HumanBodyBones.RightLowerArm;
            bool twoPart = b == HumanBodyBones.LeftUpperArm || b == HumanBodyBones.RightUpperArm || b == HumanBodyBones.LeftUpperLeg || b == HumanBodyBones.RightUpperLeg;
            var was = boneT.GetComponent<Rigidbody>();
            var v0 = was != null && !was.isKinematic ? was.linearVelocity : Vector3.zero;
            var fly = v0 + dir * Mathf.Clamp(dmg / 25f, 1.5f, 5f) + along * 1.2f + Vector3.up * 0.8f;
            var spin = Random.insideUnitSphere * 6f;

            var body = Body(root.gameObject, twoPart ? mass * 0.6f : mass, fly, spin);
            if (b == HumanBodyBones.Head)
            {
                var col = new GameObject("Collider");
                col.transform.SetParent(root, false);
                col.transform.position = boneT.position + along * 0.09f;
                var sc = col.AddComponent<SphereCollider>(); sc.radius = 0.11f / Mathf.Max(0.01f, root.lossyScale.x);
            }
            else
            {
                var hand = C(arm ? (leftSide ? HumanBodyBones.LeftHand : HumanBodyBones.RightHand) : (leftSide ? HumanBodyBones.LeftFoot : HumanBodyBones.RightFoot));
                var lower = twoPart ? C(arm ? (leftSide ? HumanBodyBones.LeftLowerArm : HumanBodyBones.RightLowerArm) : (leftSide ? HumanBodyBones.LeftLowerLeg : HumanBodyBones.RightLowerLeg)) : null;
                if (lower != null && hand != null)
                {
                    Capsule(root, root.position, lower.position, radius * 1.05f);
                    Capsule(lower, lower.position, hand.position, radius * 0.85f);
                    var lowerBody = Body(lower.gameObject, mass * 0.4f, fly, spin);
                    // The hinge: the same joint frame the person's ragdoll used for this knee or elbow
                    var j = lower.gameObject.AddComponent<CharacterJoint>();
                    j.connectedBody = body;
                    var src = anim.GetBoneTransform(arm ? (leftSide ? HumanBodyBones.LeftLowerArm : HumanBodyBones.RightLowerArm) : (leftSide ? HumanBodyBones.LeftLowerLeg : HumanBodyBones.RightLowerLeg));
                    var sj = src != null ? src.GetComponent<CharacterJoint>() : null;
                    j.axis = sj != null ? sj.axis : lower.InverseTransformDirection(transform.right);
                    j.swingAxis = sj != null ? sj.swingAxis : lower.InverseTransformDirection(transform.forward);
                    // Limits count from the pose now (a body's knee is often bent already): it can straighten fully
                    // and bend to about 130 deg in all, never fold flat on itself
                    float bent = Vector3.Angle(lower.position - root.position, hand.position - lower.position);
                    j.lowTwistLimit = new SoftJointLimit { limit = -Mathf.Max(8f, 130f - bent), contactDistance = 4f };
                    j.highTwistLimit = new SoftJointLimit { limit = Mathf.Min(bent + 5f, 177f), contactDistance = 4f };
                    j.swing1Limit = new SoftJointLimit { limit = 5f, contactDistance = 4f };
                    j.swing2Limit = new SoftJointLimit { limit = arm ? 10f : 5f, contactDistance = 4f };
                    j.enableProjection = true; j.projectionAngle = 30f; j.projectionDistance = 0.05f;
                    _ = lowerBody;
                }
                else if (hand != null) Capsule(root, root.position, hand.position, radius * 0.95f);
                else Capsule(root, root.position, root.position + along * 0.35f, radius);
                // The hand or the foot: its own shape (a foot is long and flat, it's what was poking through the floor)
                if (hand != null)
                {
                    if (arm)
                    {
                        var hc = new GameObject("HandCollider"); hc.transform.SetParent(hand, false);
                        hc.transform.position = hand.position + along * 0.07f;
                        var sc = hc.AddComponent<SphereCollider>(); sc.radius = 0.045f / Mathf.Max(0.01f, hand.lossyScale.x);
                    }
                    else
                    {
                        var toes = C(leftSide ? HumanBodyBones.LeftToes : HumanBodyBones.RightToes);
                        var tip = toes != null ? toes.position : hand.position + (hand.position - root.position).normalized * 0.12f;
                        var fwd = tip - hand.position;
                        var fc = new GameObject("FootCollider"); fc.transform.SetParent(hand, false);
                        fc.transform.position = (hand.position + tip) * 0.5f;
                        fc.transform.rotation = Quaternion.LookRotation(fwd.sqrMagnitude > 1e-4f ? fwd : along, Vector3.Cross(fwd, along).sqrMagnitude > 1e-6f ? Vector3.Cross(Vector3.Cross(fwd, along), fwd) : Vector3.up);
                        var bc = fc.AddComponent<BoxCollider>();
                        float s = Mathf.Max(0.01f, hand.lossyScale.x);
                        bc.size = new Vector3(0.1f, 0.09f, fwd.magnitude + 0.1f) / s;
                    }
                }
            }
            var grab = root.gameObject.AddComponent<Alcax.Items.Grabbable>();
            grab.label = label; grab.carryMass = Mathf.Min(mass, 12f);
            Track(root.gameObject);
            return root.gameObject;
        }

        static Rigidbody Body(GameObject g, float mass, Vector3 v, Vector3 w)
        {
            var rb = g.AddComponent<Rigidbody>();
            rb.mass = mass;
            rb.linearDamping = 0.1f; rb.angularDamping = 0.8f;
            rb.interpolation = RigidbodyInterpolation.Interpolate;
            rb.collisionDetectionMode = CollisionDetectionMode.ContinuousSpeculative;
            rb.solverIterations = 12; rb.solverVelocityIterations = 4;
            rb.linearVelocity = v; rb.angularVelocity = w;
            return rb;
        }

        /// <summary>A capsule on a bone from a to b (world), radius r (world).</summary>
        static void Capsule(Transform on, Vector3 a, Vector3 b, float r)
        {
            var g = new GameObject("Collider");
            g.transform.SetParent(on, false);
            g.transform.position = (a + b) * 0.5f;
            var d = b - a;
            g.transform.rotation = Quaternion.FromToRotation(Vector3.up, d.sqrMagnitude > 1e-6f ? d : Vector3.up);
            var cc = g.AddComponent<CapsuleCollider>();
            float s = Mathf.Max(0.01f, g.transform.lossyScale.x);
            cc.direction = 1; cc.radius = r / s; cc.height = (d.magnitude + r * 2f) / s;
        }

        /// <summary>Does this mesh have vertices bound mostly to the severed part (worth copying)?</summary>
        static bool Reaches(SkinnedMeshRenderer smr, HashSet<Transform> part)
        {
            var bones = smr.bones;
            var inPart = new bool[bones.Length];
            bool any = false;
            for (int i = 0; i < bones.Length; i++) if (bones[i] != null && part.Contains(bones[i])) { inPart[i] = true; any = true; }
            if (!any) return false;
            var w = smr.sharedMesh.boneWeights;
            for (int i = 0; i < w.Length; i++)
            {
                var bw = w[i];
                if ((inPart[bw.boneIndex0] && bw.weight0 > 0.3f) || (inPart[bw.boneIndex1] && bw.weight1 > 0.3f)) return true;
            }
            return false;
        }

        static void Strip(GameObject g)
        {
            // Joints first, then behaviours and renderers, then colliders, then bodies (what depends on what)
            foreach (var j in g.GetComponentsInChildren<Joint>(true)) DestroyImmediate(j);
            foreach (var m in g.GetComponentsInChildren<MonoBehaviour>(true)) DestroyImmediate(m);
            foreach (var r in g.GetComponentsInChildren<Renderer>(true)) DestroyImmediate(r);
            foreach (var f in g.GetComponentsInChildren<MeshFilter>(true)) DestroyImmediate(f);
            foreach (var c in g.GetComponentsInChildren<Collider>(true)) DestroyImmediate(c);
            foreach (var rb in g.GetComponentsInChildren<Rigidbody>(true)) DestroyImmediate(rb);
            foreach (var l in g.GetComponentsInChildren<Light>(true)) DestroyImmediate(l);
            foreach (var p in g.GetComponentsInChildren<ParticleSystem>(true)) DestroyImmediate(p.gameObject);
        }

        static void Map(Transform o, Transform c, Dictionary<Transform, Transform> map)
        {
            if (o == null || c == null) return;
            map[o] = c;
            int k = Mathf.Min(o.childCount, c.childCount);
            for (int i = 0; i < k; i++) Map(o.GetChild(i), c.GetChild(i), map);
        }

        /// <summary>A cut end: a dome of flesh around a bone stub, facing out of the cut. The stump spurts.</summary>
        void Cap(Transform parent, Vector3 at, Vector3 outward, float radius, bool stump)
        {
            if (parent == null) return;
            var cap = new GameObject(stump ? "Stump" : "Cut");
            cap.transform.SetParent(parent, true);
            cap.transform.position = at;
            cap.transform.rotation = Quaternion.FromToRotation(Vector3.up, outward);
            var meat = new GameObject("Flesh");
            meat.transform.SetParent(cap.transform, false);
            meat.transform.localScale = new Vector3(radius * 2.1f, radius * 0.9f, radius * 2.1f);
            SetWorldScale(meat.transform);
            meat.AddComponent<MeshFilter>().sharedMesh = Dome();
            meat.AddComponent<MeshRenderer>().sharedMaterial = Flesh();
            var stub = GameObject.CreatePrimitive(PrimitiveType.Cylinder);
            Destroy(stub.GetComponent<Collider>());
            stub.name = "Bone";
            stub.transform.SetParent(cap.transform, false);
            stub.transform.localPosition = Vector3.up * radius * 0.35f;
            stub.transform.localScale = new Vector3(radius * 0.55f, radius * 0.45f, radius * 0.55f);
            SetWorldScale(stub.transform);
            stub.GetComponent<MeshRenderer>().sharedMaterial = Bone();
            var s = cap.AddComponent<Spurter>();
            s.Begin(stump ? 7f : 2.5f, stump ? 55f : 18f);
        }

        /// <summary>Keep a child's intended local scale in world units under a scaled parent.</summary>
        static void SetWorldScale(Transform t)
        {
            var ps = t.parent != null ? t.parent.lossyScale : Vector3.one;
            var want = t.localScale;
            t.localScale = new Vector3(want.x / Mathf.Max(1e-4f, Mathf.Abs(ps.x)), want.y / Mathf.Max(1e-4f, Mathf.Abs(ps.y)), want.z / Mathf.Max(1e-4f, Mathf.Abs(ps.z)));
        }

        static void Track(GameObject g)
        {
            pieces.Enqueue(g);
            while (pieces.Count > MaxPieces) { var old = pieces.Dequeue(); if (old != null) Destroy(old); }
        }

        static Material Flesh()
        {
            if (flesh != null) return flesh;
            flesh = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = "Flesh" };
            flesh.SetColor("_BaseColor", new Color(0.33f, 0.035f, 0.035f));
            flesh.SetFloat("_Smoothness", 0.72f);
            return flesh;
        }

        static Material Bone()
        {
            if (bone != null) return bone;
            bone = new Material(Shader.Find("Universal Render Pipeline/Lit")) { name = "Bone" };
            bone.SetColor("_BaseColor", new Color(0.82f, 0.76f, 0.66f));
            bone.SetFloat("_Smoothness", 0.35f);
            return bone;
        }

        /// <summary>A lumpy unit dome (radius 0.5 at the base, height 1), base at y = 0.</summary>
        static Mesh Dome()
        {
            if (dome != null) return dome;
            const int seg = 14, rings = 6;
            var v = new List<Vector3>(); var tri = new List<int>();
            for (int r = 0; r <= rings; r++)
            {
                float a = r / (float)rings * Mathf.PI * 0.5f;
                for (int s = 0; s <= seg; s++)
                {
                    float b = s / (float)seg * Mathf.PI * 2f;
                    float lump = 1f + (Mathf.PerlinNoise(s * 0.7f, r * 0.9f) - 0.5f) * 0.35f * Mathf.Sin(a + 0.3f);
                    v.Add(new Vector3(Mathf.Cos(b) * Mathf.Cos(a) * 0.5f * lump, Mathf.Sin(a) * lump, Mathf.Sin(b) * Mathf.Cos(a) * 0.5f * lump));
                }
            }
            for (int r = 0; r < rings; r++)
                for (int s = 0; s < seg; s++)
                {
                    int i0 = r * (seg + 1) + s, i1 = i0 + 1, i2 = i0 + seg + 1, i3 = i2 + 1;
                    tri.Add(i0); tri.Add(i2); tri.Add(i1); tri.Add(i1); tri.Add(i2); tri.Add(i3);
                }
            dome = new Mesh { name = "GoreDome" };
            dome.SetVertices(v); dome.SetTriangles(tri, 0);
            dome.RecalculateNormals(); dome.RecalculateBounds();
            return dome;
        }
    }

    /// <summary>A cut end bleeding: pulses of blood (an artery), weakening until they stop.</summary>
    public class Spurter : MonoBehaviour
    {
        float until, strength, next, start;

        public void Begin(float seconds, float power)
        {
            start = Time.time; until = Time.time + seconds; strength = power; next = Time.time + 0.2f;
        }

        void Update()
        {
            if (Time.time > until) { enabled = false; return; }
            if (Time.time < next) return;
            float k = 1f - (Time.time - start) / Mathf.Max(0.1f, until - start);
            next = Time.time + Mathf.Lerp(0.9f, 0.5f, k);   // (the heart slowing)
            Gore.Burst(transform.position + transform.up * 0.02f, (transform.up + Random.insideUnitSphere * 0.25f).normalized, strength * k);
        }
    }
}
