"""
Room 1202 hero asset: the L-shaped sectional sofa (docs/art/golden-hotel-room.md). Run headless:
    blender -b --factory-startup --python Tools/blender/hotel/sofa.py -- [build|preview|all]
or in Blender: STAGE = "build"; exec(open(r"C:\\Dev\\moon-hopper\\Tools\\blender\\hotel\\sofa.py").read())
Stages: "build" (parts only), "preview" (+ preview renders, no export), "all" (+ export to staging, then previews).
Rebuilds the HotelSofa collection. Blender Z-up, metres. Origin at the floor under the centre of the MAIN run's footprint.
The seating faces -Y (the main run's back is along +Y); the return section is at the +X end, its back on the +X side,
so its seat faces -X and the inside corner opens toward (-X, -Y), into the room.
A low lounge sectional (Minotti / B&B style): a recessed dark metal plinth, an upholstered linen base, slim back and
arm panels, separate seat cushions (3 on the main run, the corner, 2 on the return) and back cushions leaning back,
all rounded solids (not inflated: inflation balloons firm shapes) with crowning and piping; throw pillows inflated.
"""
import sys, math, random
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender")
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender\hotel")
import importlib, bpy, bmesh
from mathutils import Vector, Matrix, noise
import hardsurface as hs, soft, hero
importlib.reload(hs); importlib.reload(soft); importlib.reload(hero)

NAME = "HotelSofa"
ASSET = "SM_HotelSofa"
_argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STAGE = _argv[0] if _argv else globals().get("STAGE", "all")
SHOTS = r"C:\Dev\moon-hopper\Screenshots\agents"
random.seed(1202)

# Remove everything that isn't ours (the factory startup cube, camera and light; earlier previews)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
for c in list(bpy.data.collections):
    if c.name != NAME: bpy.data.collections.remove(c)
hs.clear(NAME)
COLL = hs.collection(NAME)

# Preview colours only: in Unity each name maps to the room's scanned material
LINEN = hs.material("HotelLinen", hs.srgb("#CDBFA8"), roughness=0.88)        # oatmeal upholstery
VELVET = hs.material("HotelVelvet", hs.srgb("#3B4448"), roughness=0.7)       # deep slate velvet pillows
BEDDING = hs.material("HotelBedding", hs.srgb("#EEEAE2"), roughness=0.82)    # white linen pillows
DARK = hs.material("HotelDarkMetal", hs.srgb("#22262A"), metallic=1.0, roughness=0.45)

# ---------------------------------------------------------------------------------------------------------------
# Layout (metres). Main run x -2.55..2.55, y -0.475..0.475 (back at +Y). Return x 1.6..2.55, y -2.525..0.475.
L, D = 5.1, 0.95
X0, X1 = -L / 2, L / 2                  # main run ends
Y0, Y1 = -D / 2, D / 2                  # main run front / back
RX0 = X1 - D                            # return section's inner (seat-front) side, x = 1.6
RY0 = Y1 - 3.0                          # return section's open end, y = -2.525
BACK = 0.18                             # back panel thickness
ARM = 0.18                              # arm panel thickness
PLINTH = 0.06                           # recessed dark plinth height
DECK = 0.255                            # top of the upholstered base (cushions sit here)
SEAT_T = 0.155                          # seat cushion thickness (top ~0.42 with crowning)
BACK_TOP = 0.62                         # back panel top (the back cushions rise to ~0.80)
ARM_TOP = 0.60
SX0, SX1 = X0 + ARM, X1 - BACK          # seat area along the main run: -2.37 .. 2.37
SYB = Y1 - BACK                         # seat area's back (main): 0.295
RSY0 = RY0 + ARM                        # return seat area's open end: -2.345

parts = []


# ---------------------------------------------------------------------------------------------------------------
# Rounded solids: a cube grid whose bands near the edges are mapped onto quarter arcs (an exact rounded box with clean
# quads), then crowned / bulged like a stuffed cushion, then placed by a matrix (object at the origin, so the world-
# space UVs and the join are trivial).
def _axis(H, r, k, n):
    inner = H - r
    band = [inner + r * math.tan(math.radians(45.0 * i / k)) for i in range(1, k + 1)]
    mid = [-inner + 2 * inner * i / n for i in range(n + 1)] if inner > 1e-6 else [0.0]
    return [-b for b in reversed(band)] + mid + band


def _bulge(p, H, B):
    """Stuffing: each face swells by B[(axis, sign)] in the middle, nothing at the edges."""
    d = Vector((0, 0, 0))
    u = [max(-1.0, min(1.0, p[i] / H[i])) for i in range(3)]
    for (a, s), amt in B.items():
        if u[a] * s <= 0: continue
        g = 1.0
        for b in range(3):
            if b != a: g *= max(0.0, 1.0 - u[b] ** 2)
        d[a] += s * amt * (u[a] ** 2) * g
    return d


def rbox(name, size, r, M, mat, k=3, dens=0.2, bulge=None, piping=(), dent=None, pipe_r=0.004, wrinkle=0.0, slump=0.0):
    """A rounded box of size (centred at its local origin), radius r, placed by matrix M.
    bulge: {(axis, sign): metres}. piping: [(axis, sign)] faces whose rim gets a welt. dent: (x, y, depth, sigma)
    in local coords on the top face (a sat-in hollow). wrinkle: amplitude (m) of soft low-frequency lumps in the
    fabric. slump: how far (m) the top of the box sags toward -Y (a soft back cushion folding forward)."""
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
            w = noise.noise(p * 5.5 + seed) + 0.45 * noise.noise(p * 13.0 + seed * 1.7)
            p = p + e * (wrinkle * w)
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

    # Piping: a thin welt along the seam where a face meets its sides (on the 45-degree line of the rounded edge)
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
            seg = max(1, round(math.hypot(eb - sb, ec - sc) / 0.1))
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
            up = side.cross(t).normalized()
            rings.append([bm.verts.new(pts[i] + pipe_r * (math.cos(2 * math.pi * j / sides) * side + math.sin(2 * math.pi * j / sides) * up)) for j in range(sides)])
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


def T(x, y, z): return Matrix.Translation((x, y, z))
def Rz(deg): return Matrix.Rotation(math.radians(deg), 4, 'Z')
def Rx(deg): return Matrix.Rotation(math.radians(deg), 4, 'X')
def Ry(deg): return Matrix.Rotation(math.radians(deg), 4, 'Y')


def block(name, mn, mx, r, mat, **kw):
    """An axis-aligned rounded block between two corners."""
    size = [b - a for a, b in zip(mn, mx)]
    c = [(a + b) / 2 for a, b in zip(mn, mx)]
    return rbox(name, size, r, T(*c), mat, **kw)


# ---------------------------------------------------------------------------------------------------------------
# Plinth: dark metal, recessed 4 cm under the whole L (the sofa floats on a shadow line). First part: at the origin.
ins = 0.045
block("Plinth", (X0 + ins, Y0 + ins, 0.0), (X1 - ins, Y1 - ins, PLINTH + 0.01), 0.006, DARK, k=2, dens=1.0)
block("PlinthReturn", (RX0 + ins, RY0 + ins, 0.0), (X1 - ins, Y0 + ins + 0.002, PLINTH + 0.01), 0.006, DARK, k=2, dens=1.0)

# Upholstered base under the seat cushions (two modules meeting at the corner), a soft rounded edge and slight bulge
up = {(1, -1): 0.004, (0, -1): 0.004}
block("Base", (SX0, Y0, PLINTH), (SX1, SYB + 0.02, DECK), 0.035, LINEN, k=3, dens=0.6, bulge=up)
block("BaseReturn", (RX0, RSY0, PLINTH), (SX1, Y0, DECK), 0.035, LINEN, k=3, dens=0.6, bulge={(0, -1): 0.004, (1, -1): 0.004})

# Back panels (slim, upholstered, full height from the plinth) and arm panels at the open ends
pan = {(2, 1): 0.006, (1, -1): 0.006, (1, 1): 0.004}
block("BackMain", (X0, SYB, PLINTH), (X1 - BACK, Y1, BACK_TOP), 0.05, LINEN, k=3, dens=0.6, bulge=pan, piping=[(2, 1)])
block("BackReturn", (X1 - BACK, RY0, PLINTH), (X1, Y1, BACK_TOP), 0.05, LINEN, k=3, dens=0.6,
      bulge={(2, 1): 0.006, (0, -1): 0.006, (0, 1): 0.004}, piping=[(2, 1)])
block("ArmMain", (X0, Y0, PLINTH), (X0 + ARM, SYB, ARM_TOP), 0.055, LINEN, k=3, dens=0.35,
      bulge={(2, 1): 0.006, (0, 1): 0.006, (0, -1): 0.004}, piping=[(2, 1)])
block("ArmReturn", (RX0, RY0, PLINTH), (X1 - BACK, RY0 + ARM, ARM_TOP), 0.055, LINEN, k=3, dens=0.35,
      bulge={(2, 1): 0.006, (1, 1): 0.006, (1, -1): 0.004}, piping=[(2, 1)])

# ---------------------------------------------------------------------------------------------------------------
# Seat cushions: crowned on top, the front face swelling, piped top and bottom; each a touch off true (real use)
gap = 0.006
seat_bulge = {(2, 1): 0.022, (2, -1): 0.004, (1, -1): 0.016, (1, 1): 0.006, (0, 1): 0.009, (0, -1): 0.009}


def seat(name, x0, x1, y0, y1, yaw=0.0, dent=None, front_axis="y"):
    """A seat cushion over [x0,x1]x[y0,y1] on the deck. front_axis 'x' = a return cushion (faces -X)."""
    if front_axis == "y":
        size = (x1 - x0 - gap, y1 - y0, SEAT_T)
        M = T((x0 + x1) / 2 + random.uniform(-0.004, 0.004), (y0 + y1) / 2 - 0.012, DECK + SEAT_T / 2) @ Rz(yaw)
    else:   # build facing -Y, then turn so the front faces -X
        size = (y1 - y0 - gap, x1 - x0, SEAT_T)
        M = T((x0 + x1) / 2 - 0.012, (y0 + y1) / 2 + random.uniform(-0.004, 0.004), DECK + SEAT_T / 2) @ Rz(-90 + yaw)
    return rbox(name, size, 0.062, M, LINEN, k=3, dens=0.12, bulge=seat_bulge, piping=[(2, 1), (2, -1)], dent=dent,
                wrinkle=0.008)


cw = (RX0 - SX0) / 3
seat("Seat0", SX0, SX0 + cw, Y0, SYB, yaw=0.5, dent=(0.1, 0.0, 0.012, 0.28))
seat("Seat1", SX0 + cw, SX0 + 2 * cw, Y0, SYB, yaw=-0.3)
seat("Seat2", SX0 + 2 * cw, RX0, Y0, SYB, yaw=0.4, dent=(-0.15, 0.05, 0.008, 0.25))
seat("SeatCorner", RX0, SX1, Y0, SYB, yaw=0.0)
rl = (Y0 - RSY0) / 2
seat("SeatR0", RX0, SX1, Y0 - rl, Y0, yaw=-0.5, front_axis="x")
seat("SeatR1", RX0, SX1, RSY0, Y0 - rl, yaw=0.6, front_axis="x", dent=(0.05, 0.0, 0.01, 0.26))

# Back cushions: soft, fat at the front, leaning back ~10 deg onto the back panels, bottoms tucked into the seats
BT, BH = 0.21, 0.40
back_bulge = {(1, -1): 0.04, (1, 1): 0.01, (2, 1): 0.015, (0, 1): 0.012, (0, -1): 0.012}


def back(name, a0, a1, side="main", lean=10.0, yaw=0.0):
    """A back cushion spanning a0..a1 along its run (x for the main run, y for the return), resting on its panel."""
    w = a1 - a0 - gap
    # local: bottom-back edge at the origin, front toward -Y; lean back = top toward +Y
    M0 = Rx(-lean) @ T(0, -BT / 2, BH / 2)
    if side == "main":
        M = T((a0 + a1) / 2, SYB + 0.03, DECK + SEAT_T - 0.03) @ Rz(yaw) @ M0
    else:
        M = T(X1 - BACK + 0.03, (a0 + a1) / 2, DECK + SEAT_T - 0.03) @ Rz(-90 + yaw) @ M0
    return rbox(name, (w, BT, BH), 0.085, M, LINEN, k=3, dens=0.14, bulge=back_bulge, piping=[(1, -1)],
                wrinkle=0.009, slump=0.03)


back("Back0", SX0, SX0 + cw, lean=11, yaw=0.6)
back("Back1", SX0 + cw, SX0 + 2 * cw, lean=9.5, yaw=-0.4)
back("Back2", SX0 + 2 * cw, RX0, lean=10.5, yaw=0.3)
back("BackCorner", RX0, X1 - BACK - BT + 0.01, lean=10)
back("BackRC", Y0, SYB - BT + 0.01, side="ret", lean=10)
back("BackR0", Y0 - rl, Y0, side="ret", lean=9, yaw=0.5)
back("BackR1", RSY0, Y0 - rl, side="ret", lean=11, yaw=-0.5)


# ---------------------------------------------------------------------------------------------------------------
# Throw pillows: inflated thin boxes (guide 05: tension 120, pressure 4, 12 frames), tumbled into the corners
def pillow(nm, size, loc, rot, m, press=4.0):
    p = soft.soft_box(nm, size, (0, 0, 0), m, COLL, levels=3)
    soft.inflate(p, pressure=press, frames=12)
    sm = p.modifiers.new("Smooth", 'SMOOTH'); sm.factor = 0.5; sm.iterations = 3   # (irons the faceted creases at the ears)
    soft.freeze(p)
    p.rotation_euler = [math.radians(a) for a in rot]
    p.location = loc
    hs.finish(p, 0.0); parts.append(p)
    return p


seat_top = DECK + SEAT_T + 0.012
pillow("PillowCornerVelvet", (0.5, 0.5, 0.04), (1.86, 0.02, seat_top + 0.25), (68, 0, -24), VELVET)
pillow("PillowCornerLinen", (0.48, 0.48, 0.04), (2.08, -0.36, seat_top + 0.24), (66, 8, -62), BEDDING)
pillow("PillowArmVelvet", (0.5, 0.5, 0.04), (-2.12, -0.04, seat_top + 0.25), (64, -6, 34), VELVET)
pillow("PillowLumbarLinen", (0.6, 0.34, 0.04), (2.05, -2.0, seat_top + 0.17), (62, 4, -112), BEDDING, press=3.5)

bpy.context.view_layer.update()
print(f"{NAME}: {len(parts)} parts, {hs.tris(parts)} tris (stage {STAGE})")
for o in parts:
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    mn = [min(c[i] for c in bb) for i in range(3)]; mx = [max(c[i] for c in bb) for i in range(3)]
    print(f"  {o.name:20s} {hs.tris([o]):6d} tris min {tuple(round(a, 3) for a in mn)} max {tuple(round(a, 3) for a in mx)}")


# ---------------------------------------------------------------------------------------------------------------
def preview(objs):
    """Camera, lights, floor and two walls in their own collection (never exported); Eevee renders to Screenshots."""
    import os
    os.makedirs(SHOTS, exist_ok=True)
    pc = bpy.data.collections.new("SofaPreview"); bpy.context.scene.collection.children.link(pc)
    floor_m = hs.material("PreviewFloor", hs.srgb("#8C7A66"), roughness=0.6)
    wall_m = hs.material("PreviewWall", hs.srgb("#C9C4BC"), roughness=0.9)

    def plane(nm, mn, mx, m):
        o = hs.box(nm, mn, mx, m); COLL.objects.unlink(o); pc.objects.link(o); return o
    plane("PFloor", (-8, -8, -0.02), (8, 8, 0.0), floor_m)
    plane("PWallN", (-8, Y1 + 0.03, 0), (8, Y1 + 0.08, 3.0), wall_m)
    plane("PWallE", (X1 + 0.03, -8, 0), (X1 + 0.08, 8, 3.0), wall_m)
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try: sc.render.engine = eng; break
        except TypeError: pass
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    try: sc.eevee.taa_render_samples = 64
    except AttributeError: pass
    try: sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError: pass
    w = bpy.data.worlds.new("PW"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.55, 0.58, 0.62, 1); bg.inputs[1].default_value = 0.35

    def light(nm, kind, loc, rot, energy, size=1.0, color=(1, 0.95, 0.88)):
        d = bpy.data.lights.new(nm, kind); d.energy = energy; d.color = color
        if kind == 'AREA': d.size = size
        if kind == 'SUN': d.angle = math.radians(3)
        o = bpy.data.objects.new(nm, d); o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]
        pc.objects.link(o); return o
    light("Sun", 'SUN', (0, 0, 5), (58, 0, -50), 2.2)
    light("Key", 'AREA', (-2.5, -4.0, 3.0), (55, 0, -30), 350, 3.0)
    light("Fill", 'AREA', (3.5, -4.5, 2.0), (65, 0, 35), 120, 3.0, (0.85, 0.9, 1.0))

    cam_d = bpy.data.cameras.new("PCam"); cam = bpy.data.objects.new("PCam", cam_d); pc.objects.link(cam)
    sc.camera = cam

    def shot(view, loc, target, lens):
        cam.location = loc; cam_d.lens = lens
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(SHOTS, f"{ASSET}_{view}.png")
        bpy.ops.render.render(write_still=True)
        print("rendered", sc.render.filepath)
    shot("threequarter", (-2.9, -4.9, 1.7), (0.5, -0.8, 0.35), 24)
    shot("front", (0.2, -6.5, 1.1), (0.2, -0.6, 0.4), 22)
    shot("corner", (0.7, -1.9, 1.05), (2.1, -0.1, 0.45), 30)
    shot("arm", (-1.2, -1.5, 0.85), (-2.3, 0.0, 0.42), 30)
    shot("return_end", (0.2, -3.6, 0.9), (2.0, -2.2, 0.42), 28)
    shot("top", (0.5, -1.0, 9.0), (0.5, -1.0, 0.0), 26)


if STAGE == "all":
    fbx, problems = hero.export(parts, COLL, ASSET, staging=True)
    lod0 = bpy.data.objects.get(f"{ASSET}_LOD0")
    bb = [lod0.matrix_world @ Vector(c) for c in lod0.bound_box]
    print("LOD0 bounds min", tuple(round(min(c[i] for c in bb), 3) for i in range(3)),
          "max", tuple(round(max(c[i] for c in bb), 3) for i in range(3)), "origin", tuple(lod0.location))
    for i in (1, 2):
        o = bpy.data.objects.get(f"{ASSET}_LOD{i}")
        if o: o.hide_render = True
    preview([lod0])
elif STAGE == "preview":
    preview(parts)
