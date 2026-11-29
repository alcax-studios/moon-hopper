using System.Collections.Generic;
using Alcax.Combat;
using Alcax.Items;
using Unity.Burst;
using Unity.Collections;
using Unity.Jobs;
using Unity.Mathematics;
using UnityEngine;

namespace Alcax.FX
{
    /// <summary>
    /// A linen curtain panel on a rail, simulated here (position-based cloth, not Unity's Cloth, which can't be
    /// grabbed or shot at a point). The top row hangs on hooks that slide along the rail, so pulling the fabric
    /// sideways draws the curtain and the hooks bunch up. The fabric keeps its pleats (bending links measured on the
    /// pleated shape), hangs from its hooks under gravity, rests on the floor, and can't pass the glass behind it.
    ///   - Air coming in through an open door (the balcony) billows it into the room, harder when the wind is strong.
    ///   - People part it: the player's capsule and every character collider (limbs) push the fabric aside.
    ///   - Shots and swings that pass through push the fabric around where they went through (Impact.Along).
    ///   - The player grabs it where they aim (hold E; PlayerGrabber): that point follows the hand, the rest follows it.
    /// The solver and the skinning run as Burst jobs (a 2,400-point panel costs well under a millisecond a step); at
    /// rest, with nobody near and the door shut, the panel sleeps and costs nothing. The mesh is generated here (width
    /// x height, two faces a few millimetres apart), so no model is needed.
    /// </summary>
    [RequireComponent(typeof(MeshFilter), typeof(MeshRenderer))]
    public class CurtainCloth : MonoBehaviour
    {
        [SerializeField] float width = 2.1f, height = 3.4f;
        [SerializeField] int columns = 28, rows = 34;
        [SerializeField] float pleatDepth = 0.06f, pleatWidth = 0.16f;
        [Tooltip("How far the hooks slide along the rail, local x from this point (both 0: just the panel's width)")]
        [SerializeField] float railMin, railMax;
        [Tooltip("The glass behind the curtain, local +z from the rail (m)")]
        [SerializeField] float backLimit = 0.3f;
        [Tooltip("The door whose opening lets the air in (optional)")]
        [SerializeField] SlidingDoor door;
        [Tooltip("Which way the air blows when the door is open (world, into the room)")]
        [SerializeField] Vector3 airIn = new Vector3(0f, 0f, -1f);
        [SerializeField] float airStrength = 3.2f;    // m/s2 on fabric facing the air, door fully open, normal wind
        [SerializeField] float flutter = 1.6f;        // gusty part of the air, m/s2
        [SerializeField] float thickness = 0.004f;    // between the two faces (m)
        [Range(0f, 1f)] [SerializeField] float bendStiffness = 0.3f;
        [Tooltip("Velocity kept per step: lower is heavier, calmer fabric")]
        [Range(0.9f, 1f)] [SerializeField] float damping = 0.982f;
        [SerializeField] int iterations = 8;

        const float Step = 1f / 60f, Margin = 0.025f, GrabSpeed = 7f;
        const int MaxCaps = 64, MaxBoxes = 32;
        static readonly List<CurtainCloth> all = new List<CurtainCloth>();
        static readonly Collider[] found = new Collider[128];

        public struct Link { public int a, b; public float len, k; }
        public struct Capsule { public float3 a, b; public float r; }
        public struct Box { public float3 c, x, y, z, h; }   // centre, unit axes, half extents (local to the curtain)

        int cw, n;                     // particles per row, particles
        NativeArray<float3> pos, prev, start, normals, verts, vnorms, box;
        NativeArray<float> weight, tether, maxMove;
        NativeArray<Link> links;
        NativeArray<Capsule> capBuf;
        NativeArray<Box> boxBuf;
        float hookGap;                 // rest spacing of the hooks along the rail
        Mesh mesh;
        MeshRenderer rend;
        float acc, still, nextGather, floorY;
        bool asleep, ready;
        int grabbed = -1;
        Vector3 grabTarget;            // local
        readonly List<Collider> bodies = new List<Collider>();   // characters, props, and cloth-only volumes near the fabric
        readonly List<Box> boxes = new List<Box>();
        int movers;                    // of the shapes, how many can move the fabric on their own (people, things in motion)
        readonly List<Capsule> caps = new List<Capsule>();
        CharacterController player;

        /// <summary>The grabbed point was pulled further than the fabric reaches: the hand lost it.</summary>
        public bool Slipped { get; private set; }

        void Awake()
        {
            if (railMax <= railMin) { railMin = -width * 0.5f; railMax = width * 0.5f; }
            cw = columns + 1; n = cw * (rows + 1);
            var A = Allocator.Persistent;
            pos = new NativeArray<float3>(n, A); prev = new NativeArray<float3>(n, A); start = new NativeArray<float3>(n, A);
            normals = new NativeArray<float3>(n, A); verts = new NativeArray<float3>(n * 2, A); vnorms = new NativeArray<float3>(n * 2, A);
            box = new NativeArray<float3>(2, A);
            weight = new NativeArray<float>(n, A); tether = new NativeArray<float>(n, A); maxMove = new NativeArray<float>(1, A);
            capBuf = new NativeArray<Capsule>(MaxCaps, A);
            boxBuf = new NativeArray<Box>(MaxBoxes, A);
            float dy = height / rows;
            hookGap = width / columns;
            floorY = -height - 0.03f;
            for (int r = 0; r <= rows; r++)
                for (int c = 0; c <= columns; c++)
                {
                    float x = (c / (float)columns - 0.5f) * width;
                    float z = Mathf.Sin(x / pleatWidth * Mathf.PI) * pleatDepth;   // (pleats in from the rail)
                    int i = r * cw + c;
                    pos[i] = prev[i] = start[i] = new float3(x, -r * dy, z);
                    normals[i] = new float3(0f, 0f, -1f);
                    tether[i] = r * dy * 1.015f;
                }
            BuildLinks();
            BuildMesh();
            rend = GetComponent<MeshRenderer>();
            var pc = FindAnyObjectByType<Alcax.Player.PlayerController>();
            if (pc != null) player = pc.GetComponent<CharacterController>();
            ready = true;
        }

        void OnDestroy()
        {
            if (!ready) return;
            ready = false;
            pos.Dispose(); prev.Dispose(); start.Dispose(); normals.Dispose(); verts.Dispose(); vnorms.Dispose(); box.Dispose();
            weight.Dispose(); tether.Dispose(); maxMove.Dispose(); links.Dispose(); capBuf.Dispose(); boxBuf.Dispose();
        }

        void OnEnable() { all.Add(this); Impact.Passed += OnShot; }
        void OnDisable() { all.Remove(this); Impact.Passed -= OnShot; grabbed = -1; }

        void BuildLinks()
        {
            var l = new List<Link>();
            void Add(int a, int b, float k) => l.Add(new Link { a = a, b = b, len = math.distance(start[a], start[b]), k = k });
            // Down the fabric first (top to bottom, so one pass carries the weight up to the hooks), then across,
            // the diagonals (shear), and links two apart (bending, on the pleated shape: it keeps its pleats)
            for (int r = 0; r < rows; r++) for (int c = 0; c <= columns; c++) Add(r * cw + c, (r + 1) * cw + c, 1f);
            for (int r = 1; r <= rows; r++) for (int c = 0; c < columns; c++) Add(r * cw + c, r * cw + c + 1, 1f);
            for (int r = 0; r < rows; r++)
                for (int c = 0; c < columns; c++)
                {
                    Add(r * cw + c, (r + 1) * cw + c + 1, 0.5f);
                    Add(r * cw + c + 1, (r + 1) * cw + c, 0.5f);
                }
            for (int r = 0; r <= rows; r++) for (int c = 0; c + 2 <= columns; c++) Add(r * cw + c, r * cw + c + 2, bendStiffness);
            for (int r = 0; r + 2 <= rows; r++) for (int c = 0; c <= columns; c++) Add(r * cw + c, (r + 2) * cw + c, bendStiffness);
            links = new NativeArray<Link>(l.ToArray(), Allocator.Persistent);
        }

        void BuildMesh()
        {
            mesh = new Mesh { name = "Curtain", indexFormat = n * 2 > 65000 ? UnityEngine.Rendering.IndexFormat.UInt32 : UnityEngine.Rendering.IndexFormat.UInt16 };
            mesh.MarkDynamic();
            var uv = new Vector2[n * 2];
            for (int r = 0; r <= rows; r++)
                for (int c = 0; c <= columns; c++)
                {
                    int i = r * cw + c;
                    uv[i] = uv[i + n] = new Vector2(c / (float)columns * width / 0.27f, r / (float)rows * height / 0.27f);   // (linen at its real scale)
                }
            var tri = new List<int>(rows * columns * 12);
            for (int r = 0; r < rows; r++)
                for (int c = 0; c < columns; c++)
                {
                    int a = r * cw + c, b = a + 1, d = a + cw, e = d + 1;
                    tri.Add(a); tri.Add(b); tri.Add(d); tri.Add(b); tri.Add(e); tri.Add(d);                          // room side (-z)
                    tri.Add(a + n); tri.Add(d + n); tri.Add(b + n); tri.Add(b + n); tri.Add(d + n); tri.Add(e + n);   // window side
                }
            Skin();
            mesh.uv = uv;
            mesh.SetTriangles(tri, 0);
            GetComponent<MeshFilter>().sharedMesh = mesh;
        }

        void Skin()
        {
            new SkinJob { pos = pos, normals = normals, verts = verts, vnorms = vnorms, box = box, cw = cw, rows = rows, columns = columns, n = n, half = thickness * 0.5f }.Run();
            mesh.SetVertices(verts);
            mesh.SetNormals(vnorms);
            var b = new Bounds(); b.SetMinMax(box[0], box[1]); b.Expand(0.05f);
            mesh.bounds = b;
        }

        // ---------- simulation ----------

        void Update()
        {
            if (Time.time >= nextGather) { nextGather = Time.time + 0.15f; GatherBodies(); }
            bool active = grabbed >= 0 || movers > 0 || (door != null && door.Openness > 0.01f);
            if (active) { asleep = false; still = 0f; }
            if (asleep) return;
            acc = Mathf.Min(acc + Time.deltaTime, Step * 3f);
            bool stepped = false;
            while (acc >= Step) { acc -= Step; Simulate(); stepped = true; }
            if (stepped) Skin();
        }

        void Simulate()
        {
            // The air through the door: a steady push, gusting, plus a flutter that moves over the fabric
            float open = door != null ? door.Openness : 0f;
            float wind = WindManager.Instance != null ? Mathf.Lerp(0.6f, 2.2f, Mathf.InverseLerp(0f, 2f, WindManager.Instance.strength)) : 1f;
            var airW = airIn.normalized;
            if (WindManager.Instance != null) airW = (airW + Vector3.ProjectOnPlane(WindManager.Instance.direction.normalized, Vector3.up) * 0.35f).normalized;
            float gust = 0.65f + 0.7f * Mathf.PerlinNoise(Time.time * 0.5f, transform.position.x * 0.13f);
            float push = airStrength * wind * gust * open;

            float3 grip = 0f;
            if (grabbed >= 0)
            {
                Vector3 g0 = pos[grabbed];
                var gp = Vector3.MoveTowards(g0, ReachableTarget(), GrabSpeed * Step);
                if (grabbed < cw) gp = new Vector3(Mathf.Clamp(gp.x, railMin, railMax), 0f, start[grabbed].z);
                grip = gp;
            }
            int k = Mathf.Min(caps.Count, MaxCaps);
            for (int i = 0; i < k; i++) capBuf[i] = caps[i];
            int kb = Mathf.Min(boxes.Count, MaxBoxes);
            for (int i = 0; i < kb; i++) boxBuf[i] = boxes[i];

            new StepJob
            {
                pos = pos, prev = prev, start = start, normals = normals, weight = weight, tether = tether, links = links, caps = capBuf, boxes = boxBuf, maxMove = maxMove,
                capCount = k, boxCount = kb, cw = cw, n = n, rows = rows, columns = columns, iterations = iterations, grabbed = grabbed, grip = grip,
                gravity = transform.InverseTransformDirection(Physics.gravity), air = transform.InverseTransformDirection(airW),
                push = push, flick = flutter * wind * open, time = Time.time, damping = damping, dt = Step,
                railMin = railMin, railMax = railMax, hookGap = hookGap, floorY = floorY, backLimit = backLimit, margin = Margin,
            }.Run();

            if (grabbed < 0 && movers == 0 && push <= 0f)
            {
                still = maxMove[0] < 1e-8f ? still + Step : 0f;
                if (still > 1.2f) asleep = true;
            }
        }

        Vector3 ReachableTarget()
        {
            if (grabbed < cw) return grabTarget;
            Vector3 hook = pos[grabbed % cw];
            var d = grabTarget - hook;
            float max = tether[grabbed];
            return d.magnitude > max ? hook + d.normalized * max : grabTarget;
        }

        [BurstCompile]
        struct StepJob : IJob
        {
            public NativeArray<float3> pos, prev, normals;
            [ReadOnly] public NativeArray<float3> start;
            [ReadOnly] public NativeArray<float> tether;
            public NativeArray<float> weight, maxMove;
            [ReadOnly] public NativeArray<Link> links;
            [ReadOnly] public NativeArray<Capsule> caps;
            [ReadOnly] public NativeArray<Box> boxes;
            public int capCount, boxCount, cw, n, rows, columns, iterations, grabbed;
            public float3 grip, gravity, air;
            public float push, flick, time, damping, dt, railMin, railMax, hookGap, floorY, backLimit, margin;

            public void Execute()
            {
                float dt2 = dt * dt, mm = 0f;
                for (int i = 0; i < n; i++)
                {
                    var p = pos[i];
                    var v = (p - prev[i]) * damping;
                    var a = gravity;
                    if (push > 0f)
                    {
                        // Fabric square to the air catches it; edge-on fabric barely does
                        float facing = math.abs(math.dot(normals[i], air));
                        float wave = noise.cnoise(new float2(time * 1.7f + (i % cw) * 0.11f, time * 0.9f + (i / cw) * 0.07f)) * 0.5f + 0.15f;
                        a += air * (push * (0.25f + 0.75f * facing)) + normals[i] * (flick * wave * 2f);
                    }
                    prev[i] = p;
                    pos[i] = p + v + a * dt2;
                    mm = math.max(mm, math.lengthsq(v));
                }
                maxMove[0] = mm;

                // Hooks: they hang on the rail (no gravity), held by a little friction
                for (int c = 0; c <= columns; c++)
                {
                    pos[c] = new float3(prev[c].x + (pos[c].x - prev[c].x) * 0.4f, 0f, start[c].z);
                    weight[c] = 0f;
                }
                for (int i = cw; i < n; i++) weight[i] = 1f;
                if (grabbed >= 0)
                {
                    pos[grabbed] = grip;
                    weight[grabbed] = 0f;
                    // A fistful, not a single thread: the fabric around the grip follows it harder
                    int gr = grabbed / cw, gc = grabbed % cw;
                    for (int dr = -1; dr <= 1; dr++)
                        for (int dc = -1; dc <= 1; dc++)
                        {
                            int r = gr + dr, c = gc + dc;
                            if ((dr != 0 || dc != 0) && r >= 1 && r <= rows && c >= 0 && c <= columns) weight[r * cw + c] = 0.3f;
                        }
                }

                for (int it = 0; it < iterations; it++)
                {
                    for (int k = 0; k < links.Length; k++)
                    {
                        var l = links[k];
                        float wa = weight[l.a], wb = weight[l.b], ws = wa + wb;
                        if (ws <= 0f) continue;
                        var d = pos[l.b] - pos[l.a];
                        float len = math.length(d);
                        if (len < 1e-6f) continue;
                        var corr = d * ((len - l.len) / (len * ws) * l.k);
                        pos[l.a] += corr * wa;
                        pos[l.b] -= corr * wb;
                    }
                    Hooks();
                }
                Tether();
                Collide();
                Tether();
            }

            /// The hooks slide along the rail with the fabric below them; the gaps between them can close (the
            /// curtain bunches as it's drawn) but never open wider than the fabric between.
            void Hooks()
            {
                for (int c = 0; c <= columns; c++)
                {
                    if (c == grabbed) continue;
                    var h = pos[c];
                    float pull = pos[cw + c].x - h.x;
                    if (math.abs(pull) > 0.04f) { h.x += (pull - math.sign(pull) * 0.04f) * 0.25f; pos[c] = h; }   // (static friction first)
                }
                float min = hookGap * 0.18f;
                for (int c = 0; c < columns; c++)
                {
                    float gap = pos[c + 1].x - pos[c].x;
                    if (gap > hookGap) { float f = (gap - hookGap) * 0.5f; Shift(c, f); Shift(c + 1, -f); }
                    else if (gap < min) { float f = (gap - min) * 0.5f; Shift(c, f); Shift(c + 1, -f); }
                }
                for (int c = 0; c <= columns; c++) { var h = pos[c]; h.x = math.clamp(h.x, railMin, railMax); pos[c] = h; }
            }

            void Shift(int hook, float dx) { if (hook == grabbed) return; var h = pos[hook]; h.x += dx; pos[hook] = h; }

            /// No point of the fabric can be further from its hook than the fabric between them.
            void Tether()
            {
                for (int i = cw; i < n; i++)
                {
                    if (i == grabbed) continue;
                    var hook = pos[i % cw];
                    var d = pos[i] - hook;
                    float m = math.lengthsq(d), max = tether[i];
                    if (m > max * max) pos[i] = hook + d * (max / math.sqrt(m));
                }
            }

            void Collide()
            {
                for (int i = cw; i < n; i++)
                {
                    var p = pos[i];
                    if (p.y < floorY) { p.y = floorY; var v = p - prev[i]; prev[i] = p - new float3(v.x * 0.3f, 0f, v.z * 0.3f); }   // (the hem drags on the floor)
                    if (p.z > backLimit) p.z = backLimit;
                    for (int k = 0; k < capCount; k++)
                    {
                        var cp = caps[k];
                        var ab = cp.b - cp.a;
                        float s = math.saturate(math.dot(p - cp.a, ab) / math.max(1e-6f, math.lengthsq(ab)));
                        var q = cp.a + ab * s;
                        var d = p - q;
                        float rr = cp.r + margin, m = math.lengthsq(d);
                        if (m >= rr * rr) continue;
                        float len = math.sqrt(m);
                        p = len > 1e-5f ? q + d * (rr / len) : q + normals[i] * rr;
                    }
                    for (int k = 0; k < boxCount; k++)
                    {
                        // Inside the box (plus the margin): out through the nearest face
                        var bx = boxes[k];
                        var d = p - bx.c;
                        float lx = math.dot(d, bx.x), ly = math.dot(d, bx.y), lz = math.dot(d, bx.z);
                        float ox = bx.h.x + margin - math.abs(lx), oy = bx.h.y + margin - math.abs(ly), oz = bx.h.z + margin - math.abs(lz);
                        if (ox <= 0f || oy <= 0f || oz <= 0f) continue;
                        if (ox <= oy && ox <= oz) p += bx.x * (math.sign(lx) * ox);
                        else if (oy <= oz) p += bx.y * (math.sign(ly) * oy);
                        else p += bx.z * (math.sign(lz) * oz);
                    }
                    pos[i] = p;
                }
            }
        }

        [BurstCompile]
        struct SkinJob : IJob
        {
            [ReadOnly] public NativeArray<float3> pos;
            public NativeArray<float3> normals, verts, vnorms, box;
            public int cw, rows, columns, n;
            public float half;

            public void Execute()
            {
                float3 min = pos[0], max = pos[0];
                for (int r = 0; r <= rows; r++)
                    for (int c = 0; c <= columns; c++)
                    {
                        int i = r * cw + c;
                        var dx = pos[r * cw + math.min(c + 1, columns)] - pos[r * cw + math.max(c - 1, 0)];
                        var dy = pos[math.min(r + 1, rows) * cw + c] - pos[math.max(r - 1, 0) * cw + c];
                        var nm = math.cross(dx, dy);
                        float l2 = math.lengthsq(nm);
                        nm = l2 > 1e-12f ? nm * math.rsqrt(l2) : new float3(0f, 0f, -1f);
                        normals[i] = nm;
                        var p = pos[i];
                        verts[i] = p + nm * half; vnorms[i] = nm;
                        verts[i + n] = p - nm * half; vnorms[i + n] = -nm;
                        min = math.min(min, p); max = math.max(max, p);
                    }
                box[0] = min; box[1] = max;
            }
        }

        // What the fabric meets: the player's capsule, every character collider (their limbs), the props near it
        // (capsule, sphere, and box colliders: furniture, pots, a pushed stool), and cloth-only volumes (ClothCollider:
        // a plant's canopy). Walls, floors, and the glass are left out (big, or mesh colliders): the rail's limits and
        // the floor and glass planes cover those. Found a few times a second; the shapes are refreshed every frame
        void GatherBodies()
        {
            bodies.Clear();
            var area = Area();
            int k = Physics.OverlapBoxNonAlloc(area.center, area.extents, found, Quaternion.identity, ~(1 << 2), QueryTriggerInteraction.Collide);
            for (int i = 0; i < k; i++)
            {
                var c = found[i];
                if (c is MeshCollider || c is TerrainCollider || c is CharacterController) continue;
                if (c.isTrigger && !c.TryGetComponent<ClothCollider>(out _)) continue;
                var e = c.bounds.extents;
                if (c.gameObject.layer != 8 && (e.x > 2.5f || e.y > 2.5f || e.z > 2.5f)) continue;   // (structure)
                bodies.Add(c);
            }
            UpdateCaps(area);
        }

        Bounds Area()
        {
            var area = rend != null ? rend.bounds : new Bounds(transform.position, Vector3.one * 4f);
            area.Expand(new Vector3(1.2f, 0.4f, 1.2f));
            return area;
        }

        void UpdateCaps(Bounds area)
        {
            caps.Clear(); boxes.Clear(); movers = 0;
            if (player != null && player.enabled && area.Contains(player.bounds.center))
            {
                var tr = player.transform;
                float half = Mathf.Max(0f, player.height * 0.5f - player.radius);
                var c = tr.TransformPoint(player.center);
                caps.Add(Local(c - tr.up * half, c + tr.up * half, player.radius + 0.02f));
                movers++;
            }
            foreach (var col in bodies)
            {
                if (col == null || !col.enabled || !col.gameObject.activeInHierarchy) continue;
                var rb = col.attachedRigidbody;
                if (col.gameObject.layer == 8 || (rb != null && !rb.isKinematic && !rb.IsSleeping())) movers++;   // (people, things in motion: they wake the fabric)
                if (col is SphereCollider sp)
                {
                    var tr = sp.transform; var sc = tr.lossyScale;
                    var c = tr.TransformPoint(sp.center);
                    caps.Add(Local(c, c, sp.radius * Mathf.Max(Mathf.Abs(sc.x), Mathf.Abs(sc.y), Mathf.Abs(sc.z))));
                }
                else if (col is BoxCollider bx && col.gameObject.layer != 8)
                {
                    var tr = bx.transform; var sc = tr.lossyScale;
                    var inv = Quaternion.Inverse(transform.rotation);
                    boxes.Add(new Box
                    {
                        c = transform.InverseTransformPoint(tr.TransformPoint(bx.center)),
                        x = inv * tr.right, y = inv * tr.up, z = inv * tr.forward,
                        h = new float3(Mathf.Abs(bx.size.x * sc.x), Mathf.Abs(bx.size.y * sc.y), Mathf.Abs(bx.size.z * sc.z)) * 0.5f,
                    });
                }
                else if (col is CapsuleCollider cc)
                {
                    var tr = cc.transform;
                    var ax = cc.direction == 0 ? Vector3.right : cc.direction == 1 ? Vector3.up : Vector3.forward;
                    var sc = tr.lossyScale;
                    float r = cc.radius * Mathf.Max(Mathf.Abs(sc.x), Mathf.Abs(sc.y), Mathf.Abs(sc.z));
                    float half = Mathf.Max(0f, cc.height * 0.5f * Mathf.Abs(Vector3.Dot(sc, ax)) - r);
                    var c = tr.TransformPoint(cc.center); var w = tr.TransformDirection(ax).normalized;
                    caps.Add(Local(c - w * half, c + w * half, r));
                }
                else
                {
                    var b = col.bounds;
                    float r = Mathf.Min(b.extents.x, b.extents.z);
                    float half = Mathf.Max(0f, b.extents.y - r);
                    caps.Add(Local(b.center - Vector3.up * half, b.center + Vector3.up * half, r));
                }
            }
        }

        Capsule Local(Vector3 a, Vector3 b, float r) => new Capsule { a = transform.InverseTransformPoint(a), b = transform.InverseTransformPoint(b), r = r };

        void LateUpdate()
        {
            if (!asleep || bodies.Count > 0 || player != null) UpdateCaps(Area());
        }

        // ---------- shots ----------

        void OnShot(Vector3 origin, Vector3 dir, float length, float impulse)
        {
            if (!ready) return;
            var b = rend.bounds; b.Expand(0.3f);
            if (!b.IntersectRay(new Ray(origin, dir), out float enter) || enter > length) return;
            float3 o = transform.InverseTransformPoint(origin);
            float3 dl = transform.InverseTransformDirection(dir);
            // The fabric around where it went through takes the push (it gives way; a heavier round pushes more)
            float kick = Mathf.Clamp(impulse * 0.55f, 1.5f, 7f);
            bool any = false;
            for (int i = cw; i < n; i++)
            {
                var p = pos[i];
                float s = math.clamp(math.dot(p - o, dl), 0f, length);
                float d2 = math.lengthsq(o + dl * s - p);
                if (d2 > 0.36f) continue;
                float f = math.exp(-d2 / (0.25f * 0.25f));
                prev[i] -= dl * (kick * f * Step);
                any = true;
            }
            if (any) { asleep = false; still = 0f; }
        }

        // ---------- grabbing ----------

        /// <summary>The curtain point a ray from the eye lands on first (within maxDist), if any.</summary>
        public static bool Pick(Vector3 origin, Vector3 dir, float maxDist, out CurtainCloth cloth, out int vertex, out Vector3 point)
        {
            cloth = null; vertex = -1; point = default;
            float best = maxDist;
            foreach (var c in all)
            {
                if (!c.ready) continue;
                var b = c.rend.bounds; b.Expand(0.05f);
                if (!b.IntersectRay(new Ray(origin, dir), out float enter) || enter > best) continue;
                if (c.Raycast(origin, dir, best, out float dist, out int v)) { best = dist; cloth = c; vertex = v; point = origin + dir * dist; }
            }
            return cloth != null;
        }

        bool Raycast(Vector3 origin, Vector3 dir, float maxDist, out float dist, out int vertex)
        {
            var o = (float3)transform.InverseTransformPoint(origin);
            var d = (float3)transform.InverseTransformDirection(dir);
            var res = new NativeArray<float>(2, Allocator.TempJob);
            new PickJob { pos = pos, o = o, d = d, best = maxDist, cw = cw, rows = rows, columns = columns, result = res }.Run();
            dist = res[0]; vertex = (int)res[1];
            res.Dispose();
            return vertex >= 0;
        }

        [BurstCompile]
        struct PickJob : IJob
        {
            [ReadOnly] public NativeArray<float3> pos;
            public float3 o, d;
            public float best;
            public int cw, rows, columns;
            public NativeArray<float> result;   // distance, vertex (-1: none)

            public void Execute()
            {
                int vertex = -1;
                for (int r = 0; r < rows; r++)
                    for (int c = 0; c < columns; c++)
                    {
                        int a = r * cw + c, b = a + 1, e = a + cw, f = e + 1;
                        Tri(a, b, e, ref vertex);
                        Tri(b, f, e, ref vertex);
                    }
                result[0] = best; result[1] = vertex;
            }

            void Tri(int i0, int i1, int i2, ref int vertex)
            {
                float3 p0 = pos[i0], e1 = pos[i1] - p0, e2 = pos[i2] - p0;
                var pv = math.cross(d, e2);
                float det = math.dot(e1, pv);
                if (math.abs(det) < 1e-9f) return;
                float inv = 1f / det;
                var tv = o - p0;
                float u = math.dot(tv, pv) * inv;
                if (u < 0f || u > 1f) return;
                var q = math.cross(tv, e1);
                float v = math.dot(d, q) * inv;
                if (v < 0f || u + v > 1f) return;
                float t = math.dot(e2, q) * inv;
                if (t <= 0f || t >= best) return;
                best = t;
                float w0 = 1f - u - v;
                vertex = u >= v && u >= w0 ? i1 : v >= w0 ? i2 : i0;
            }
        }

        public void BeginGrab(int vertex, Vector3 handWorld)
        {
            grabbed = Mathf.Clamp(vertex, 0, n - 1);
            grabTarget = transform.InverseTransformPoint(handWorld);
            Slipped = false; asleep = false; still = 0f;
        }

        /// <summary>Where the hand is now (world). Pulled well past what the fabric reaches, the grip slips.</summary>
        public void SetGrabTarget(Vector3 handWorld)
        {
            if (grabbed < 0) return;
            grabTarget = transform.InverseTransformPoint(handWorld);
            if (grabbed < cw) { if (grabTarget.x < railMin - 0.9f || grabTarget.x > railMax + 0.9f) Slipped = true; return; }
            Vector3 hook = pos[grabbed % cw];
            if ((grabTarget - hook).magnitude > tether[grabbed] + 0.9f) Slipped = true;
        }

        /// <summary>Let go; a flick of the hand carries into the fabric around the grip.</summary>
        public void EndGrab(Vector3 worldVelocity = default)
        {
            if (grabbed < 0) return;
            float3 v = transform.InverseTransformDirection(Vector3.ClampMagnitude(worldVelocity, 4f));
            if (math.any(v != 0f))
            {
                int gr = grabbed / cw, gc = grabbed % cw;
                for (int dr = -2; dr <= 2; dr++)
                    for (int dc = -2; dc <= 2; dc++)
                    {
                        int r = gr + dr, c = gc + dc;
                        if (r >= 1 && r <= rows && c >= 0 && c <= columns) prev[r * cw + c] -= v * (Step / (1f + Mathf.Abs(dr) + Mathf.Abs(dc)));
                    }
            }
            grabbed = -1; Slipped = false;
        }

        public bool IsGrabbed => grabbed >= 0;
        public Vector3 GrabPointWorld => grabbed >= 0 ? transform.TransformPoint(pos[grabbed]) : transform.position;
    }
}
