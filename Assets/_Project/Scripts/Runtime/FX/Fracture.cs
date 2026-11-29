using System.Collections.Generic;
using UnityEngine;

namespace Alcax.FX
{
    /// <summary>
    /// Breaks a mesh into pieces at runtime by slicing it with planes: any model, no pre-cut versions. Each cut
    /// splits every triangle it crosses and closes the cut with a cap where the cross-section is a solid outline
    /// (a lamp base); where it's a ring inside a ring (a mug's wall, a shade) the pieces stay open shells, which is what
    /// thin ceramic and glass look like broken. Caps use the inner material (the last submesh).
    /// </summary>
    public static class Fracture
    {
        public struct V { public Vector3 p, n; public Vector2 uv; }

        /// <summary>A piece: triangles per submesh (non-indexed: every three vertices are one triangle).</summary>
        public class Part
        {
            public List<V>[] subs;
            public Part(int submeshes) { subs = new List<V>[submeshes]; for (int i = 0; i < submeshes; i++) subs[i] = new List<V>(); }
            public int Triangles { get { int t = 0; foreach (var s in subs) t += s.Count / 3; return t; } }
            public Bounds Bounds()
            {
                bool any = false; var b = new Bounds();
                foreach (var s in subs) foreach (var v in s) { if (!any) { b = new Bounds(v.p, Vector3.zero); any = true; } else b.Encapsulate(v.p); }
                return b;
            }
        }

        const float Eps = 1e-5f;

        /// <summary>Split a part by a plane into the side the normal points to and the other.</summary>
        public static void Slice(Part src, Plane pl, int capSub, float capTile, out Part pos, out Part neg)
        {
            int S = src.subs.Length;
            pos = new Part(S); neg = new Part(S);
            var segs = new List<(Vector3 a, Vector3 b)>();
            var poly = new List<V>(4); var outP = new List<V>(5); var outN = new List<V>(5);
            for (int s = 0; s < S; s++)
            {
                var list = src.subs[s];
                for (int i = 0; i + 2 < list.Count; i += 3)
                {
                    float d0 = pl.GetDistanceToPoint(list[i].p), d1 = pl.GetDistanceToPoint(list[i + 1].p), d2 = pl.GetDistanceToPoint(list[i + 2].p);
                    if (d0 >= -Eps && d1 >= -Eps && d2 >= -Eps) { pos.subs[s].Add(list[i]); pos.subs[s].Add(list[i + 1]); pos.subs[s].Add(list[i + 2]); continue; }
                    if (d0 <= Eps && d1 <= Eps && d2 <= Eps) { neg.subs[s].Add(list[i]); neg.subs[s].Add(list[i + 1]); neg.subs[s].Add(list[i + 2]); continue; }
                    poly.Clear(); poly.Add(list[i]); poly.Add(list[i + 1]); poly.Add(list[i + 2]);
                    Clip(poly, pl, true, outP); Clip(poly, pl, false, outN);
                    Fan(outP, pos.subs[s]); Fan(outN, neg.subs[s]);
                    // The cut through this triangle: the two points of the positive piece lying on the plane
                    Vector3 a = default, b = default; int k = 0;
                    foreach (var v in outP) if (Mathf.Abs(pl.GetDistanceToPoint(v.p)) <= Eps * 4f) { if (k == 0) a = v.p; else if (k == 1) b = v.p; k++; }
                    if (k == 2 && (a - b).sqrMagnitude > 1e-12f) segs.Add((a, b));
                }
            }
            Caps(segs, pl, capSub, capTile, pos, neg);
        }

        static void Clip(List<V> poly, Plane pl, bool keepPositive, List<V> o)
        {
            o.Clear();
            int n = poly.Count;
            for (int i = 0; i < n; i++)
            {
                var c = poly[i]; var nx = poly[(i + 1) % n];
                float dc = pl.GetDistanceToPoint(c.p), dn = pl.GetDistanceToPoint(nx.p);
                bool cin = keepPositive ? dc >= -Eps : dc <= Eps;
                if (cin) o.Add(c);
                if ((dc > Eps && dn < -Eps) || (dc < -Eps && dn > Eps))
                {
                    float t = dc / (dc - dn);
                    o.Add(new V { p = Vector3.Lerp(c.p, nx.p, t), n = Vector3.Lerp(c.n, nx.n, t).normalized, uv = Vector2.Lerp(c.uv, nx.uv, t) });
                }
            }
        }

        static void Fan(List<V> poly, List<V> to)
        {
            for (int i = 1; i + 1 < poly.Count; i++) { to.Add(poly[0]); to.Add(poly[i]); to.Add(poly[i + 1]); }
        }

        /// <summary>Join the cut segments into outlines and close the solid ones on both pieces.</summary>
        static void Caps(List<(Vector3 a, Vector3 b)> segs, Plane pl, int capSub, float tile, Part pos, Part neg)
        {
            if (segs.Count < 3 || capSub < 0) return;
            // Outlines: walk from segment to segment through shared end points
            Vector3Int Key(Vector3 p) => new Vector3Int(Mathf.RoundToInt(p.x * 2e4f), Mathf.RoundToInt(p.y * 2e4f), Mathf.RoundToInt(p.z * 2e4f));
            var byEnd = new Dictionary<Vector3Int, List<int>>();
            for (int i = 0; i < segs.Count; i++)
            {
                foreach (var e in new[] { Key(segs[i].a), Key(segs[i].b) })
                {
                    if (!byEnd.TryGetValue(e, out var l)) byEnd[e] = l = new List<int>(2);
                    l.Add(i);
                }
            }
            var used = new bool[segs.Count];
            var loops = new List<List<Vector3>>();
            for (int i = 0; i < segs.Count; i++)
            {
                if (used[i]) continue;
                used[i] = true;
                var loop = new List<Vector3> { segs[i].a };
                var at = segs[i].b;
                for (int guard = 0; guard < segs.Count; guard++)
                {
                    loop.Add(at);
                    int nextSeg = -1;
                    if (byEnd.TryGetValue(Key(at), out var cands)) foreach (int c in cands) if (!used[c]) { nextSeg = c; break; }
                    if (nextSeg < 0) break;
                    used[nextSeg] = true;
                    at = Key(segs[nextSeg].a) == Key(at) ? segs[nextSeg].b : segs[nextSeg].a;
                }
                if (loop.Count >= 3) loops.Add(loop);
            }
            if (loops.Count == 0) return;

            // In the plane's 2D: an outline inside another (a ring: a mug wall) leaves both open
            var n = pl.normal;
            var u = Vector3.Cross(n, Mathf.Abs(n.y) < 0.9f ? Vector3.up : Vector3.right).normalized;
            var w = Vector3.Cross(n, u);
            var flat = new List<Vector2[]>();
            foreach (var l in loops) { var f = new Vector2[l.Count]; for (int i = 0; i < l.Count; i++) f[i] = new Vector2(Vector3.Dot(l[i], u), Vector3.Dot(l[i], w)); flat.Add(f); }
            for (int i = 0; i < loops.Count; i++)
            {
                bool nested = false;
                for (int j = 0; j < loops.Count && !nested; j++)
                    if (i != j && (Inside(flat[i][0], flat[j]) || Inside(flat[j][0], flat[i]))) nested = true;
                if (nested) continue;
                var l = loops[i];
                var c = Vector3.zero; foreach (var p in l) c += p; c /= l.Count;
                Cap(l, c, -n, u, w, tile, pos.subs[capSub]);   // (the positive piece's cut faces the other way)
                Cap(l, c, n, u, w, tile, neg.subs[capSub]);
            }
        }

        static void Cap(List<Vector3> loop, Vector3 c, Vector3 facing, Vector3 u, Vector3 w, float tile, List<V> to)
        {
            V Mk(Vector3 p) => new V { p = p, n = facing, uv = new Vector2(Vector3.Dot(p, u), Vector3.Dot(p, w)) / tile };
            for (int i = 0; i < loop.Count; i++)
            {
                var a = loop[i]; var b = loop[(i + 1) % loop.Count];
                if ((a - b).sqrMagnitude < 1e-12f) continue;
                if (Vector3.Dot(Vector3.Cross(a - c, b - c), facing) >= 0f) { to.Add(Mk(c)); to.Add(Mk(a)); to.Add(Mk(b)); }
                else { to.Add(Mk(c)); to.Add(Mk(b)); to.Add(Mk(a)); }
            }
        }

        static bool Inside(Vector2 p, Vector2[] poly)
        {
            bool inside = false;
            for (int i = 0, j = poly.Length - 1; i < poly.Length; j = i++)
                if (((poly[i].y > p.y) != (poly[j].y > p.y)) && p.x < (poly[j].x - poly[i].x) * (p.y - poly[i].y) / (poly[j].y - poly[i].y + 1e-12f) + poly[i].x)
                    inside = !inside;
            return inside;
        }

        /// <summary>Cut a part into about `count` pieces: the biggest piece is split again and again by planes through
        /// it at random angles (near its middle, so pieces come out similar in size).</summary>
        public static List<Part> Shatter(Part whole, int count, int capSub, float capTile, System.Random rnd)
        {
            var parts = new List<Part> { whole };
            for (int it = 0; it < count * 2 && parts.Count < count; it++)
            {
                int bi = 0; float bv = -1f;
                for (int i = 0; i < parts.Count; i++) { var e = parts[i].Bounds().size; float vol = e.x * e.y * e.z + 1e-9f; if (vol > bv) { bv = vol; bi = i; } }
                var p = parts[bi];
                var b = p.Bounds();
                var centre = b.center + Vector3.Scale(b.extents, new Vector3((float)rnd.NextDouble() - 0.5f, (float)rnd.NextDouble() - 0.5f, (float)rnd.NextDouble() - 0.5f) * 0.6f);
                var dirN = new Vector3((float)rnd.NextDouble() * 2f - 1f, (float)rnd.NextDouble() * 2f - 1f, (float)rnd.NextDouble() * 2f - 1f);
                // Cut across the longest side more often (no slivers)
                var sz = b.size;
                dirN += (sz.x >= sz.y && sz.x >= sz.z ? Vector3.right : sz.y >= sz.z ? Vector3.up : Vector3.forward) * 1.2f * ((float)rnd.NextDouble() < 0.5f ? 1f : -1f);
                if (dirN.sqrMagnitude < 1e-4f) dirN = Vector3.up;
                Slice(p, new Plane(dirN.normalized, centre), capSub, capTile, out var a, out var c);
                if (a.Triangles == 0 || c.Triangles == 0) continue;
                parts[bi] = a; parts.Add(c);
            }
            return parts;
        }

        /// <summary>A part as a mesh centred on its own middle (returned in `centre`, in the part's space).</summary>
        public static Mesh ToMesh(Part p, out Vector3 centre)
        {
            var b = p.Bounds(); centre = b.center;
            var verts = new List<Vector3>(); var norms = new List<Vector3>(); var uvs = new List<Vector2>();
            var m = new Mesh { name = "Piece" };
            int total = 0; foreach (var s in p.subs) total += s.Count;
            if (total > 65000) m.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
            var tris = new List<int>[p.subs.Length];
            for (int s = 0; s < p.subs.Length; s++)
            {
                tris[s] = new List<int>(p.subs[s].Count);
                foreach (var v in p.subs[s]) { tris[s].Add(verts.Count); verts.Add(v.p - centre); norms.Add(v.n); uvs.Add(v.uv); }
            }
            m.SetVertices(verts); m.SetNormals(norms); m.SetUVs(0, uvs);
            m.subMeshCount = p.subs.Length;
            for (int s = 0; s < p.subs.Length; s++) m.SetTriangles(tris[s], s);
            m.RecalculateBounds();
            return m;
        }
    }
}
