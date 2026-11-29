"""
Room 1202 balcony set (docs/art/golden-hotel-room.md): two lounge chairs, a side table and the planter box along the
balcony edge. One asset per run (hero.export saves the .blend):
    blender -b --factory-startup --python balcony.py -- chair [preview]
    blender -b --factory-startup --python balcony.py -- table [preview]
    blender -b --factory-startup --python balcony.py -- planter [preview]
Blender Z-up, metres, origin at the floor under the centre.
  SM_BalconyChair: 0.76 (X) x ~0.84 (Y) x ~0.75; the seat faces -Y. A low, deep terrace lounge chair: two closed
    side loops of powder-coated square tube (sled base, front post, arm, rear post) with oak arm caps, a reclined
    oak-slatted back on dark-metal stiles, a thick linen seat cushion (top ~0.38) and back cushion (top ~0.75), piped,
    and a slate velvet lumbar pillow (inflated).
  SM_BalconySideTable: 0.46 round x 0.50; a honed stone top on a dark-metal reveal, a slim column on a heavy
    chamfered base disc (it has to stand in the wind).
  SM_BalconyPlanter: 1.6 (X) x 0.4 (Y) x 0.45; folded dark-metal box with a capping flange and a recessed plinth,
    a base reveal line, soil at 0.40 (0.05 below the rim) for the plants placed on top.
Materials are named after the Unity Hotel* materials they map to (preview colours only); Soil exists in Unity.
"""
import sys, math, random
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender")
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender\hotel")
import importlib, bpy, bmesh
from mathutils import Vector, Matrix, noise
import hardsurface as hs, soft, hero
importlib.reload(hs); importlib.reload(soft); importlib.reload(hero)

_args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STAGE = globals().get("STAGE", _args[0] if _args else "chair")   # "chair", "table" or "planter"
PREVIEW = globals().get("PREVIEW", "preview" in _args)
random.seed(1202)

if bpy.app.background:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)

LINEN = hs.material("HotelLinen", hs.srgb("#CDBFA8"), roughness=0.88)
VELVET = hs.material("HotelVelvet", hs.srgb("#3B4448"), roughness=0.7)
OAK = hs.material("HotelOak", hs.srgb("#9C7650"), roughness=0.55)
STONE = hs.material("HotelStone", hs.srgb("#D9D2C3"), roughness=0.7)
DARK = hs.material("HotelDarkMetal", hs.srgb("#22262A"), metallic=1.0, roughness=0.45)
SOIL = hs.material("Soil", hs.srgb("#3A2C22"), roughness=0.95)

ASSET = {"chair": "SM_BalconyChair", "table": "SM_BalconySideTable", "planter": "SM_BalconyPlanter"}[STAGE]
COLL_NAME = ASSET[3:]
hs.clear(COLL_NAME)
COLL = hs.collection(COLL_NAME)
parts = []


def P(ob, bevel=0.0, seg=3, angle=40):
    hs.finish(ob, bevel, seg, angle)
    soft.uv_box(ob)
    parts.append(ob)
    return ob


def T(x, y, z): return Matrix.Translation((x, y, z))
def Rx(deg): return Matrix.Rotation(math.radians(deg), 4, 'X')


# ---------------------------------------------------------------------------------------------------------------
# Square tube: a rounded-rectangle section swept along a filleted polyline (the powder-coated frame).
def fillet(pts, r, segs=6, closed=True):
    """Round every corner of a polyline with a quadratic arc of about radius r."""
    pts = [Vector(p) for p in pts]
    n = len(pts)
    out = []
    for i in range(n):
        if not closed and (i == 0 or i == n - 1):
            out.append(pts[i]); continue
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        a = (p1 - p0).normalized(); b = (p2 - p1).normalized()
        ang = a.angle(b)
        if ang < 1e-4:
            out.append(p1); continue
        d = min(r * math.tan(ang / 2), 0.45 * (p1 - p0).length, 0.45 * (p2 - p1).length)
        s, e = p1 - a * d, p1 + b * d
        for k in range(segs + 1):
            t = k / segs
            out.append((1 - t) ** 2 * s + 2 * (1 - t) * t * p1 + t ** 2 * e)
    return out


def sweep(name, pts, up, w=0.03, h=0.03, rr=0.006, closed=True, mat=None, csegs=2):
    """Sweep a w x h rounded rectangle (w along `up`, the frame's plane normal) along pts."""
    up = Vector(up).normalized()
    prof = []
    for cx, cy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for k in range(csegs + 1):
            a = math.radians(a0 + 90 * k / csegs)
            prof.append((cx * (w / 2 - rr) + rr * math.cos(a), cy * (h / 2 - rr) + rr * math.sin(a)))
    bm = bmesh.new()
    n = len(pts)
    rings = []
    for i in range(n):
        if closed:
            t = (pts[(i + 1) % n] - pts[i - 1]).normalized()
        else:
            t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        side = (up - t * up.dot(t)).normalized()
        nrm = t.cross(side).normalized()
        rings.append([bm.verts.new(pts[i] + side * u + nrm * v) for u, v in prof])
    m = len(prof)
    for i in range(n if closed else n - 1):
        r0, r1 = rings[i], rings[(i + 1) % n]
        for j in range(m):
            bm.faces.new((r0[j], r1[j], r1[(j + 1) % m], r0[(j + 1) % m]))
    if not closed:
        bm.faces.new(rings[0]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if not closed:
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    return hs._obj(name, bm, mat)


def mbox(name, mn, mx, M, mat):
    """A box in a local frame, placed by matrix M (baked into the mesh)."""
    ob = hs.box(name, mn, mx, mat=mat)
    ob.data.transform(M)
    return ob


def cone_z(name, r0, r1, z0, z1, segs=48, mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r0, radius2=r1, depth=z1 - z0)
    bmesh.ops.translate(bm, vec=Vector((0, 0, (z0 + z1) / 2)), verts=bm.verts)
    return hs._obj(name, bm, mat)


# ---------------------------------------------------------------------------------------------------------------
# Rounded, stuffed cushion solids (as the sofa's rbox): a cube grid whose edge bands map onto quarter arcs, crowned.
def _axis(H, r, k, n):
    inner = H - r
    band = [inner + r * math.tan(math.radians(45.0 * i / k)) for i in range(1, k + 1)]
    mid = [-inner + 2 * inner * i / n for i in range(n + 1)] if inner > 1e-6 else [0.0]
    return [-b for b in reversed(band)] + mid + band


def _bulge(p, H, B):
    d = Vector((0, 0, 0))
    u = [max(-1.0, min(1.0, p[i] / H[i])) for i in range(3)]
    for (a, s), amt in B.items():
        if u[a] * s <= 0: continue
        g = 1.0
        for b in range(3):
            if b != a: g *= max(0.0, 1.0 - u[b] ** 2)
        d[a] += s * amt * (u[a] ** 2) * g
    return d


def rbox(name, size, r, M, mat, k=3, dens=0.12, bulge=None, piping=(), dent=None, pipe_r=0.004, wrinkle=0.0, slump=0.0):
    H = [s / 2 for s in size]
    R = [min(r, 0.95 * h) for h in H]
    co = [_axis(H[i], R[i], k, max(1, round((size[i] - 2 * R[i]) / dens))) for i in range(3)]
    B = bulge or {}
    inner = [H[i] - R[i] for i in range(3)]
    seed = Vector((random.uniform(-50, 50), random.uniform(-50, 50), random.uniform(-50, 50)))

    def shape(p):
        q = Vector([max(-inner[i], min(inner[i], p[i])) for i in range(3)])
        e = Vector([(p[i] - q[i]) / R[i] for i in range(3)])
        if e.length > 1e-9:
            e.normalize()
            p = q + Vector([e[i] * R[i] for i in range(3)])
        if wrinkle and e.length > 1e-9:
            wv = noise.noise(p * 5.5 + seed) + 0.45 * noise.noise(p * 13.0 + seed * 1.7)
            p = p + e * (wrinkle * wv)
        p = p + _bulge(p, H, B)
        if slump:
            t = (p.z / H[2] + 1) / 2
            p.y -= slump * t ** 3
        if dent:
            dx, dy, dd, sg = dent
            if p.z > 0: p.z -= dd * math.exp(-((p.x - dx) ** 2 + (p.y - dy) ** 2) / sg ** 2) * min(1.0, p.z / H[2]) ** 2
        return p

    bm = bmesh.new()
    nx, ny, nz = (len(c) for c in co)
    V = {}

    def v(i, j, kk):
        key = (i, j, kk)
        if key not in V: V[key] = bm.verts.new(shape(Vector((co[0][i], co[1][j], co[2][kk]))))
        return V[key]

    for i in (0, nx - 1):
        for j in range(ny - 1):
            for kk in range(nz - 1): bm.faces.new((v(i, j, kk), v(i, j + 1, kk), v(i, j + 1, kk + 1), v(i, j, kk + 1)))
    for j in (0, ny - 1):
        for i in range(nx - 1):
            for kk in range(nz - 1): bm.faces.new((v(i, j, kk), v(i + 1, j, kk), v(i + 1, j, kk + 1), v(i, j, kk + 1)))
    for kk in (0, nz - 1):
        for i in range(nx - 1):
            for j in range(ny - 1): bm.faces.new((v(i, j, kk), v(i + 1, j, kk), v(i + 1, j + 1, kk), v(i, j + 1, kk)))

    for (a, s) in piping:
        b, c = [x for x in range(3) if x != a]
        c45 = math.cos(math.radians(45))
        pa = s * (inner[a] + R[a] * c45)
        rb, rc = R[b] * c45, R[c] * c45
        path = []
        corners = [(inner[b], inner[c], 0), (-inner[b], inner[c], 90), (-inner[b], -inner[c], 180), (inner[b], -inner[c], 270)]
        for ci, (qb, qc, a0) in enumerate(corners):
            for t in range(5):
                ang = math.radians(a0 + 90 * t / 4)
                path.append((qb + rb * math.cos(ang), qc + rc * math.sin(ang)))
            nb, nc, _ = corners[(ci + 1) % 4]
            ang = math.radians(a0 + 90)
            sb, sc = qb + rb * math.cos(ang), qc + rc * math.sin(ang)
            eb, ec = nb + rb * math.cos(ang), nc + rc * math.sin(ang)
            seg = max(1, round(math.hypot(eb - sb, ec - sc) / 0.08))
            for t in range(1, seg):
                path.append((sb + (eb - sb) * t / seg, sc + (ec - sc) * t / seg))
        pts = []
        for pb, pc in path:
            p = Vector((0, 0, 0)); p[a] = pa; p[b] = pb; p[c] = pc
            pts.append(shape(p))
        n = len(pts); sides = 5
        rings = []
        for i in range(n):
            t = (pts[(i + 1) % n] - pts[i - 1]).normalized()
            out = Vector((0, 0, 0)); out[a] = s
            side = t.cross(out).normalized()
            upv = side.cross(t).normalized()
            rings.append([bm.verts.new(pts[i] + pipe_r * (math.cos(2 * math.pi * j / sides) * side + math.sin(2 * math.pi * j / sides) * upv)) for j in range(sides)])
        for i in range(n):
            r0, r1 = rings[i], rings[(i + 1) % n]
            for j in range(sides):
                bm.faces.new((r0[j], r1[j], r1[(j + 1) % sides], r0[(j + 1) % sides]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.transform(M)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); COLL.objects.link(ob)
    me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    soft.uv_box(ob)
    hs.finish(ob, 0.0)
    parts.append(ob)
    return ob


# ---------------------------------------------------------------------------------------------------------------
def build_chair():
    TS = 0.03                       # square tube section
    SX = 0.365                      # side loop centre line (outer width 0.76)
    FY, BY = -0.38, 0.38            # front / rear posts (centre line)
    ZB, ZA = TS / 2, 0.565          # sled and arm centre lines (arm top 0.58)
    # Side loops: sled on the floor, front post, arm, rear post; one closed bent tube each
    for sx, nm in ((-SX, "SideL"), (SX, "SideR")):
        path = fillet([(sx, BY, ZB), (sx, FY, ZB), (sx, FY, ZA), (sx, BY, ZA)], 0.04, segs=5)
        P(sweep(nm, path, (1, 0, 0), TS, TS, 0.006, mat=DARK))
        # Oak arm cap with a shallow round-over, screwed on from below
        P(hs.box(nm + "ArmCap", (sx - 0.036, FY - 0.022, ZA + TS / 2), (sx + 0.036, BY + 0.022, ZA + TS / 2 + 0.022), mat=OAK), 0.005, 3)
        # Nylon glides are hidden; a dark-metal foot pad shows under each sled end
        for y in (FY + 0.03, BY - 0.03):
            P(hs.box(nm + f"Glide{y:+.2f}", (sx - 0.014, y - 0.03, -0.0), (sx + 0.014, y + 0.03, 0.004), mat=DARK), 0.0015, 2)
    # Cross rails (between the posts) carrying the seat pan, a rear upper rail carrying the back
    ix = SX - TS / 2
    P(hs.box("RailFront", (-ix, FY - 0.012, 0.200), (ix, FY + 0.012, 0.232), mat=DARK), 0.003, 2)
    P(hs.box("RailRear", (-ix, BY - 0.012, 0.200), (ix, BY + 0.012, 0.232), mat=DARK), 0.003, 2)
    P(hs.box("RailBack", (-ix, BY - 0.012, 0.490), (ix, BY + 0.012, 0.520), mat=DARK), 0.003, 2)
    # Seat pan: perforated-look slatted sheet, three dark slats under the cushion
    for i, y0 in enumerate((-0.37, -0.12, 0.13)):
        P(hs.box(f"SeatSlat{i}", (-ix, y0, 0.232), (ix, y0 + 0.24, 0.245), mat=DARK), 0.002, 2)
    # Reclined back: two stiles leaning back LEAN deg, their rear faces bearing on the upper rail, oak slats in front
    LEAN = 18.0
    tl = math.tan(math.radians(LEAN))
    zb = 0.245
    yr = (BY - 0.012) - (0.505 - zb) * tl        # rear face at the seat pan so it touches the rail front at z 0.505
    plen = (0.735 - zb) / math.cos(math.radians(LEAN))
    M = T(0, yr, zb) @ Rx(-LEAN)                  # local: z up the back, -y toward the seat, rear face at y = 0
    SW = 0.025
    for sx in (-0.30, 0.30):
        P(mbox(f"Stile{sx:+.2f}", (sx - SW / 2, -SW, -0.0), (sx + SW / 2, 0.0, plen), M, DARK), 0.004, 2)
    nsl = 6
    sh = (plen - 0.04) / nsl
    for i in range(nsl):
        z0 = 0.03 + i * sh
        P(mbox(f"BackSlat{i}", (-0.325, -SW - 0.018, z0), (0.325, -SW, z0 + sh - 0.022), M, OAK), 0.003, 2)
    # Seat cushion: thick outdoor linen, crowned, piped top and bottom, a faint sat-in hollow
    front = (FY - TS / 2) - 0.005
    sy1 = yr - SW - 0.018 + 0.01
    ST = 0.13
    seat_bulge = {(2, 1): 0.014, (1, -1): 0.012, (0, 1): 0.006, (0, -1): 0.006}
    rbox("SeatCushion", (2 * (ix - 0.004), sy1 - front, ST), 0.05, T(0, (front + sy1) / 2, zb + ST / 2), LINEN,
         k=3, dens=0.13, bulge=seat_bulge, piping=[(2, 1), (2, -1)], dent=(0.0, -0.02, 0.01, 0.22), wrinkle=0.006)
    # Back cushion: leans on the slats, its bottom tucked onto the seat's rear
    BT, BH = 0.13, 0.39
    zc = zb + ST - 0.02
    yc = yr - (SW + 0.018) / math.cos(math.radians(LEAN)) + (zc - zb) * tl
    M0 = Rx(-LEAN + 2.0) @ T(0, -BT / 2, BH / 2)
    back_bulge = {(1, -1): 0.03, (1, 1): 0.008, (2, 1): 0.012, (0, 1): 0.008, (0, -1): 0.008}
    rbox("BackCushion", (2 * (ix - 0.012), BT, BH), 0.055, T(0, yc, zc) @ M0, LINEN, k=3, dens=0.13,
         bulge=back_bulge, piping=[(1, -1), (1, 1)], wrinkle=0.007, slump=0.012)
    # Lumbar pillow, slate velvet, inflated (guide 05: tension 120, pressure 4, 12 frames), leaning on the back
    p = soft.soft_box("Lumbar", (0.46, 0.28, 0.04), (0, 0, 0), VELVET, COLL, levels=3)
    soft.inflate(p, pressure=4.0, frames=12)
    sm = p.modifiers.new("Smooth", 'SMOOTH'); sm.factor = 0.5; sm.iterations = 3
    soft.freeze(p)
    seat_top = zb + ST + 0.01
    p.rotation_euler = (math.radians(74), math.radians(1.5), math.radians(-4))
    zl = seat_top + 0.135
    yl = yc - BT - 0.03 + (zl - zc) * tl - 0.055
    p.location = (0.02, yl, zl)
    bpy.context.view_layer.update()
    soft.uv_box(p)
    hs.finish(p, 0.0); parts.append(p)


def build_table():
    H, R = 0.50, 0.23
    # Heavy base disc (weighted for the wind), chamfered top edge, on a recessed foot ring (a shadow line at the floor)
    P(hs.cylz("FootRing", 0.15, 0.0, 0.006, segs=64, mat=DARK), 0.0015, 2)
    P(cone_z("Base", 0.165, 0.158, 0.006, 0.024, segs=64, mat=DARK), 0.003, 3)
    # Column with a turned flare into the base and a collar under the top
    P(cone_z("Flare", 0.05, 0.026, 0.024, 0.07, segs=40, mat=DARK), 0.002, 2)
    P(hs.cylz("Column", 0.024, 0.07, 0.43, segs=40, mat=DARK))
    P(cone_z("Collar", 0.026, 0.06, 0.42, 0.445, segs=40, mat=DARK), 0.002, 2)
    P(hs.cylz("Spider", 0.15, 0.445, 0.453, segs=64, mat=DARK), 0.0015, 2)
    # Dark-metal reveal, then the honed stone top with eased arrises
    ts = 0.036
    P(hs.cylz("Reveal", 0.19, 0.452, H - ts + 0.001, segs=64, mat=DARK), 0.001, 2)
    P(hs.cylz("Top", R, H - ts, H, segs=96, mat=STONE), 0.006, 4, 40)


def build_planter():
    L, W, H = 1.6, 0.4, 0.45
    t = 0.012                       # wall plate
    zp = 0.035                      # recessed plinth height (the box floats on a shadow line)
    zg0, zg1 = 0.085, 0.091         # base reveal groove
    zf = H - 0.012                  # capping flange underside
    x0, x1, y0, y1 = -L / 2, L / 2, -W / 2, W / 2
    P(hs.box("Plinth", (x0 + 0.03, y0 + 0.03, 0.0), (x1 - 0.03, y1 - 0.03, zp), mat=DARK), 0.002, 2)
    P(hs.box("Floor", (x0 + t, y0 + t, zp), (x1 - t, y1 - t, zp + t), mat=DARK))

    def ring(nm, z0, z1, out, wall, bev):
        """A seamless rectangular shell (folded, welded and ground plate): an outer box minus the inside."""
        ob = hs.box(nm, (x0 - out, y0 - out, z0), (x1 + out, y1 + out, z1), mat=DARK)
        c = hs.cutter(nm + "Cut", (x0 - out + wall, y0 - out + wall, z0 - 0.01), (x1 + out - wall, y1 + out - wall, z1 + 0.01))
        c.data.materials.append(DARK)   # (an unmaterialled cutter adds an empty slot to the joined mesh)
        hs.cut(ob, [c])
        return P(ob, bev, 2)
    ring("Base", zp, zg0, 0.0, t, 0.0015)
    ring("Groove", zg0 - 0.001, zg1 + 0.001, -0.004, t - 0.004, 0.0)
    ring("Wall", zg1, zf, 0.0, t, 0.0015)
    # Capping flange: a 40 mm folded lip all round, 3 mm proud of the walls
    ring("Cap", zf, H, 0.003, 0.043, 0.0025)
    # Soil: 0.05 below the rim, lumpy, slightly raised in the middle, tucked 3 mm into the walls
    zs = H - 0.05
    sx, sy = L - 2 * t + 0.006, W - 2 * t + 0.006
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=56, y_segments=14, size=0.5)
    seed = Vector((13.1, 7.7, 2.9))
    for v in bm.verts:
        u, w = v.co.x, v.co.y          # -0.5..0.5
        v.co.x = u * sx; v.co.y = w * sy
        edge = min(1.0, (0.5 - abs(u)) * sx / 0.05, (0.5 - abs(w)) * sy / 0.05)
        p = Vector((v.co.x, v.co.y, 0))
        lump = 0.006 * noise.noise(p * 9.0 + seed) + 0.003 * noise.noise(p * 31.0 + seed * 2.0)
        mound = 0.006 * (1 - (2 * u) ** 2) * (1 - (2 * w) ** 2)
        v.co.z = zs + (lump + mound) * max(0.25, edge)
    for f in bm.faces: f.smooth = True
    soil = hs._obj("Soil", bm, SOIL)
    P(soil)
    # A few clods / pebbles of grit at the surface read the soil scale at close range
    for i in range(18):
        x = random.uniform(x0 + 0.05, x1 - 0.05); y = random.uniform(y0 + 0.04, y1 - 0.04)
        bmc = bmesh.new()
        bmesh.ops.create_icosphere(bmc, subdivisions=1, radius=1.0)
        r = random.uniform(0.006, 0.014)
        sc = Vector((r * random.uniform(0.9, 1.4), r * random.uniform(0.8, 1.2), r * random.uniform(0.45, 0.7)))
        for v in bmc.verts:
            v.co = Vector((v.co.x * sc.x, v.co.y * sc.y, v.co.z * sc.z))
        bmc.transform(Matrix.Rotation(random.uniform(0, 6.28), 4, 'Z'))
        bmesh.ops.translate(bmc, vec=Vector((x, y, zs + 0.002)), verts=bmc.verts)
        P(hs._obj(f"Clod{i}", bmc, SOIL))


{"chair": build_chair, "table": build_table, "planter": build_planter}[STAGE]()
bpy.context.view_layer.update()
print(f"{COLL_NAME}: {len(parts)} parts, {hs.tris(parts)} tris")

fbx, problems = hero.export(parts, COLL, ASSET, staging=True)
lod0 = bpy.data.objects[f"{ASSET}_LOD0"]
bb = [lod0.matrix_world @ v.co for v in lod0.data.vertices]
mn = [round(min(p[i] for p in bb), 4) for i in range(3)]
mx = [round(max(p[i] for p in bb), 4) for i in range(3)]
print(f"bbox {ASSET}: min {mn} max {mx} origin {tuple(lod0.location)}")


def preview():
    """Preview renders (never saved: the .blend was written by hero.export before this)."""
    import os
    out = r"C:\Dev\moon-hopper\Screenshots\agents"
    os.makedirs(out, exist_ok=True)
    for o in COLL.objects:
        if not o.name.endswith("_LOD0"): o.hide_render = True
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try: sc.render.engine = eng; break
        except TypeError: pass
    sc.render.resolution_x, sc.render.resolution_y = 1280, 800
    vts = [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items]
    sc.view_settings.view_transform = "AgX" if "AgX" in vts else "Filmic"
    w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (*hs.srgb("#E7B88E"), 1); bg.inputs[1].default_value = 0.35   # desert sky haze
    deck = hs.material("PreviewDeck", hs.srgb("#B9B2A6"), roughness=0.9)
    hs.box("PreviewGround", (-6, -6, -0.01), (6, 6, 0.0), mat=deck)
    sd = bpy.data.lights.new("Sun", 'SUN'); sd.energy = 4.0; sd.color = (1.0, 0.86, 0.68); sd.angle = math.radians(3)
    so = bpy.data.objects.new("Sun", sd); sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(50), 0, math.radians(-35))

    def area(nm, loc, energy, size, col=(1.0, 0.93, 0.85)):
        ld = bpy.data.lights.new(nm, 'AREA'); ld.energy = energy; ld.size = size; ld.color = col
        lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo); lo.location = loc
        d = Vector((0, 0, 0.3)) - Vector(loc); lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    s = 1.5 if STAGE == "planter" else 1.0
    area("Fill", (2.5 * s, -1.6 * s, 1.2 * s), 120 * s * s, 2.0 * s, (0.85, 0.9, 1.0))
    area("Rim", (0.5 * s, 2.5 * s, 2.0 * s), 150 * s * s, 1.5 * s)
    cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("PreviewCam", cd); sc.collection.objects.link(cam)
    sc.camera = cam
    views = {
        "chair": {"threequarter": ((-1.5, -1.9, 1.15), (0.0, 0.0, 0.38), 40),
                  "closeup": ((-0.75, -0.75, 0.7), (-0.25, -0.2, 0.45), 45),
                  "back": ((1.4, 1.6, 0.95), (0.0, 0.1, 0.4), 40),
                  "side": ((-2.4, 0.0, 0.45), (0.0, 0.0, 0.38), 50)},
        "table": {"threequarter": ((-1.0, -1.3, 0.95), (0.0, 0.0, 0.26), 40),
                  "closeup": ((-0.4, -0.5, 0.62), (-0.08, -0.12, 0.46), 45),
                  "low": ((0.8, -0.8, 0.15), (0.0, 0.0, 0.2), 38)},
        "planter": {"threequarter": ((-1.9, -2.3, 1.5), (0.0, 0.0, 0.25), 40),
                    "closeup": ((-1.1, -0.65, 0.75), (-0.65, -0.12, 0.38), 45),
                    "front": ((0.0, -3.0, 0.4), (0.0, 0.0, 0.22), 45)},
    }[STAGE]
    for nm, (loc, tgt, lens) in views.items():
        cam.location = loc; cd.lens = lens
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(out, f"{ASSET}_{nm}.png")
        bpy.ops.render.render(write_still=True)
        print("preview:", sc.render.filepath)


if PREVIEW: preview()
