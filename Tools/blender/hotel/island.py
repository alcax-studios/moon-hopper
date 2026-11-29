"""
Room 1202 hero assets: the kitchen island and its counter stool (docs/art/golden-hotel-room.md).
Headless, one asset per run (each export saves its own source .blend):
    blender -b --factory-startup --python Tools/blender/hotel/island.py -- island          (build + export SM_HotelIsland)
    blender -b --factory-startup --python Tools/blender/hotel/island.py -- stool           (build + export SM_HotelBarStool)
    blender -b --factory-startup --python Tools/blender/hotel/island.py -- preview         (build both, render, no export)
In a live Blender: set STAGE = "island" | "stool" | "preview" and exec(open(path).read()).

SM_HotelIsland: 1.4 (X) x 3.6 (Y) x 0.92 m. A 50 mm pale stone top with waterfall stone ends; an oak-veneer body with
handle-less fronts (two full-length dark-metal grip channels, 3 mm reveals) on the -X working side; the seating side is
+X, where the top overhangs the body by 0.25 m over a knee space with reveal-jointed oak panels. Dark plinth recessed
70 mm. Origin at the floor under the centre.
SM_HotelBarStool: seat top at 0.66 m, slate velvet cushion with piping on an oak pan, low curved velvet back, a slim
tapered dark-metal frame with a footrest ring. Faces -Y (back at +Y). Origin at the floor under the seat centre.
Material slots are named after the Unity Hotel* materials they map to (colours here are previews only).
"""
import sys, math, os
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender")
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender\hotel")
import importlib, bpy, bmesh
from mathutils import Vector, Matrix
import hardsurface as hs, soft, hero
importlib.reload(hs); importlib.reload(soft); importlib.reload(hero)

_args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STAGE = _args[0] if _args else globals().get("STAGE", "preview")
SHOTS = r"C:\Dev\moon-hopper\Screenshots\agents"

if bpy.app.background:   # factory startup: drop the default cube, light and camera
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)

STONE = hs.material("HotelStone", hs.srgb("#DCD5C8"), roughness=0.45)       # pale limestone / composite
OAK = hs.material("HotelOak", hs.srgb("#9C7650"), roughness=0.55)
DARK = hs.material("HotelDarkMetal", hs.srgb("#22262A"), metallic=1.0, roughness=0.45)
VELVET = hs.material("HotelVelvet", hs.srgb("#3B4448"), roughness=0.7)


# ---------------------------------------------------------------- helpers (local to this script)
def _link(name, bm, mat):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    (hs.COLL or bpy.context.scene.collection).objects.link(ob)
    me.materials.append(mat)
    return ob


def rod(name, p0, p1, r0, r1, mat, segs=16):
    """A capped (tapered) round rod from p0 (radius r0) to p1 (radius r1)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r0, radius2=r1, depth=d.length)
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation((p0 + p1) / 2) @ rot, verts=bm.verts)
    return _link(name, bm, mat)


def rrect(cx, cy, hx, hy, r, n=6):
    """Points of a rounded rectangle (half sizes hx, hy, corner radius r), counter-clockwise."""
    pts = []
    for qx, qy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        ox, oy = cx + qx * (hx - r), cy + qy * (hy - r)
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return pts


def loop_tube(name, pts, radius, mat, res=2):
    """A closed tube through 3D points (rings, rails, piping)."""
    cu = bpy.data.curves.new(name + "_c", 'CURVE'); cu.dimensions = '3D'
    cu.bevel_depth = radius; cu.bevel_resolution = res
    sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts): p.co = (*c, 1.0)
    sp.use_cyclic_u = True
    tmp = bpy.data.objects.new(name + "_t", cu); bpy.context.scene.collection.objects.link(tmp)
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    me.name = name
    ob = bpy.data.objects.new(name, me); (hs.COLL or bpy.context.scene.collection).objects.link(ob)
    me.materials.append(mat)
    return ob


def pad(name, mn, mx, mat, crown=0.0, cuts=7):
    """An upholstered block: a subdivided box whose top is crowned (filled padding), for a bevel and smooth shading."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    # (cut in plan only: short edges down the sides would clamp the bevel to nothing)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 0.5], cuts=cuts, use_grid_fill=True)
    c = [(a + b) / 2 for a, b in zip(mn, mx)]; s = [b - a for a, b in zip(mn, mx)]
    for v in bm.verts:
        x, y, z = v.co
        dz = crown * (1 - (2 * x) ** 2) * (1 - (2 * y) ** 2) if z > 0.49 else 0.0
        v.co = Vector((c[0] + x * s[0], c[1] + y * s[1], c[2] + z * s[2] + dz))
    return _link(name, bm, mat)


def P(parts, ob, bevel=0.0, seg=3, angle=40, soft_goods=False):
    if soft_goods:   # upholstery: a round bevel with plain smooth normals (hardened normals band on padding)
        if bevel > 0:
            b = ob.modifiers.new("Bevel", 'BEVEL'); b.width = bevel; b.segments = seg
            b.limit_method = 'ANGLE'; b.angle_limit = math.radians(angle); b.use_clamp_overlap = True
        for p in ob.data.polygons: p.use_smooth = True
    else:
        hs.finish(ob, bevel, seg, angle)
    soft.uv_box(ob)
    parts.append(ob)
    return ob


# ---------------------------------------------------------------- SM_HotelIsland
def build_island():
    hs.clear("HotelIsland"); coll = hs.collection("HotelIsland")
    parts = []
    W, L, H, T = 1.4, 3.6, 0.92, 0.05            # width X, length Y, counter height, stone thickness
    x0, x1 = -W / 2, W / 2                       # stone edges; seating overhang on +X
    xf = x0 + 0.02                               # working-side front plane (fronts 20 mm under the stone edge)
    xb = x1 - 0.25                               # seating-side body face (0.25 m overhang = knee space)
    yi = L / 2 - T                               # inner faces of the waterfall ends
    zt = H - T                                   # underside of the top
    zp = 0.10                                    # plinth height
    rv = 0.003                                   # reveal

    # Stone: the top and two waterfall ends (separate slabs: their eased edges meet in a fine mitre line)
    P(parts, hs.box("Top", (x0, -L / 2, zt), (x1, L / 2, H), mat=STONE), 0.004, 3, 40)
    for s in (-1, 1):
        ya, yb = sorted((s * yi, s * L / 2))
        P(parts, hs.box(f"Waterfall{'N' if s > 0 else 'S'}", (x0, ya, 0.0), (x1, yb, zt), mat=STONE), 0.004, 3, 40)

    # Plinth: dark, recessed 70 mm from both body faces
    P(parts, hs.box("Plinth", (xf + 0.07, -yi, 0.0), (xb - 0.07, yi, zp), mat=DARK), 0.002, 2)
    # Carcass core: dark (only seen through the 3 mm reveals, so they read as shadow lines)
    P(parts, hs.box("Carcass", (xf + 0.04, -yi, zp), (xb - 0.02, yi, zt), mat=DARK), 0.0)

    # Working side (-X): handle-less fronts. Two full-length grip channels (dark metal liners, 40 mm deep),
    # four bays of a shallow drawer over a deep pan drawer, 19 mm fronts, 3 mm reveals.
    ch_top = (zt - 0.05, zt)                      # under the stone
    ch_mid = (0.505, 0.555)
    for nm, (za, zb) in (("ChannelTop", ch_top), ("ChannelMid", ch_mid)):
        P(parts, hs.box(nm, (xf + 0.037, -yi, za), (xf + 0.06, yi, zb), mat=DARK), 0.0015, 2)
        # the channel's return lip: a thin dark flange at the bottom of the recess, flush with the fronts' back
        P(parts, hs.box(nm + "Lip", (xf + 0.019, -yi, za), (xf + 0.04, yi, za + 0.012), mat=DARK), 0.001, 2)
    rows = [(ch_mid[1] + rv, ch_top[0] - 0.0), (zp + rv, ch_mid[0] - 0.0)]
    bays = 4; bw = 2 * yi / bays
    for b in range(bays):
        ya, yb = -yi + b * bw + rv / 2, -yi + (b + 1) * bw - rv / 2
        if b == 0: ya += rv / 2
        if b == bays - 1: yb -= rv / 2
        for r, (za, zb) in enumerate(rows):
            P(parts, hs.box(f"Front{b}{r}", (xf, ya, za), (xf + 0.019, yb, zb), mat=OAK), 0.0008, 2)

    # Seating side (+X): knee space under the overhang, oak panels with fine vertical reveals (5 mm shadow behind)
    n = 7; pw = 2 * yi / n
    for i in range(n):
        ya, yb = -yi + i * pw + rv / 2, -yi + (i + 1) * pw - rv / 2
        P(parts, hs.box(f"Panel{i}", (xb - 0.019, ya, zp + rv), (xb, yb, zt - 0.0), mat=OAK), 0.0008, 2)
    print(f"HotelIsland: {len(parts)} parts, {hs.tris(parts)} tris")
    return parts, coll


# ---------------------------------------------------------------- SM_HotelBarStool
def build_stool():
    hs.clear("HotelBarStool"); coll = hs.collection("HotelBarStool")
    parts = []
    SEAT = 0.66
    sw, sd = 0.44, 0.42                          # seat width (X), depth (Y)
    z_pan, z_cush = 0.576, 0.598                 # oak pan bottom, cushion bottom
    top_xy, bot_xy, z_glide = (0.165, 0.155), (0.200, 0.190), 0.008
    z_leg_top = z_pan - 0.012

    def leg_at(z, sx, sy):
        t = (z - z_glide) / (z_leg_top - z_glide)
        return (sx * (bot_xy[0] + (top_xy[0] - bot_xy[0]) * t), sy * (bot_xy[1] + (top_xy[1] - bot_xy[1]) * t))

    # Frame: four tapered legs (22 -> 15 mm), splayed; glides; a seat ring under the pan; the footrest ring
    for sx in (-1, 1):
        for sy in (-1, 1):
            lb, lt = leg_at(z_glide, sx, sy), leg_at(z_leg_top, sx, sy)
            P(parts, rod(f"Leg{sx:+d}{sy:+d}", (*lb, z_glide), (*lt, z_leg_top), 0.0085, 0.0115, DARK, 16), 0.0012, 2, 40)
            P(parts, hs.cylz(f"Glide{sx:+d}{sy:+d}", 0.009, 0.0, z_glide + 0.001, x=lb[0], y=lb[1], segs=16, mat=DARK), 0.0015, 2)
    zr = z_leg_top - 0.002
    hx, hy = leg_at(zr, 1, 1)
    P(parts, loop_tube("SeatRing", [(*p, zr) for p in rrect(0, 0, hx, hy, 0.03)], 0.0075, DARK), 0.0)
    zf = 0.255
    fx, fy = leg_at(zf, 1, 1)
    P(parts, loop_tube("Footrest", [(*p, zf) for p in rrect(0, 0, fx + 0.002, fy + 0.002, 0.035)], 0.0095, DARK), 0.0)

    # Seat: oak pan, then the velvet cushion (65 mm, soft rounded edges) with a piping welt at its upper seam
    P(parts, hs.box("SeatPan", (-sw / 2 + 0.008, -sd / 2 + 0.008, z_pan), (sw / 2 - 0.008, sd / 2 - 0.008, z_cush), mat=OAK), 0.004, 3)
    crown = 0.008
    cush = pad("Cushion", (-sw / 2, -sd / 2, z_cush), (sw / 2, sd / 2, SEAT - crown), VELVET, crown)
    P(parts, cush, 0.024, 6, 30, soft_goods=True)
    zpipe = SEAT - crown - 0.020
    P(parts, loop_tube("Piping", [(*p, zpipe) for p in rrect(0, 0, sw / 2 - 0.001, sd / 2 - 0.001, 0.024, 4)], 0.0032, VELVET, 1), 0.0, soft_goods=True)

    # Low back: a velvet pad curved around the sitter (radius 0.42) and reclined 12 degrees, on two slim posts
    bw, bh, bt, R = 0.40, 0.15, 0.05, 0.42
    yb_face = sd / 2 - 0.035                     # back face of the pad, at its bottom
    zb0 = SEAT + 0.04
    tilt = math.radians(12)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.5], cuts=3, use_grid_fill=True)
    for v in bm.verts: v.co = Vector((v.co.x * bw, v.co.y * bt - bt / 2, (v.co.z + 0.5) * bh))   # y in [-bt, 0]
    for i in range(1, 16):
        x = -bw / 2 + bw * i / 16
        g = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=g, plane_co=(x, 0, 0), plane_no=(1, 0, 0))
    for v in bm.verts:
        x, y, z = v.co
        a, r = x / R, R + y
        y2 = r * math.cos(a) - R
        x2 = r * math.sin(a)
        # recline about the bottom edge, then place
        y3 = y2 * math.cos(tilt) + z * math.sin(tilt)
        z3 = -y2 * math.sin(tilt) + z * math.cos(tilt)
        v.co = Vector((x2, yb_face + y3, zb0 + z3))
    back = _link("BackPad", bm, VELVET)
    P(parts, back, 0.02, 5, 30, soft_goods=True)

    def back_pt(x, z_rel):   # a point on the pad's back face (curved, reclined)
        a = x / R
        y2 = R * math.cos(a) - R
        return (R * math.sin(a), yb_face + y2 * math.cos(tilt) + z_rel * math.sin(tilt), zb0 - y2 * math.sin(tilt) + z_rel * math.cos(tilt))
    for sx in (-1, 1):
        xp = sx * 0.12
        pa = back_pt(xp, bh * 0.6)
        top = (pa[0], pa[1] - 0.015, pa[2])      # (ends inside the padding: the post disappears into the pad)
        base = (sx * 0.13, hy - 0.004, zr)        # on the seat ring's rear rail
        P(parts, rod(f"BackPost{'R' if sx > 0 else 'L'}", base, top, 0.008, 0.0075, DARK, 12), 0.001, 2, 40)
    print(f"HotelBarStool: {len(parts)} parts, {hs.tris(parts)} tris")
    return parts, coll


# ---------------------------------------------------------------- report, preview, export
def bounds(parts, label):
    deps = bpy.context.evaluated_depsgraph_get()
    mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
    for o in parts:
        e = o.evaluated_get(deps); m = e.to_mesh()
        for v in m.vertices:
            w = o.matrix_world @ v.co
            mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
        e.to_mesh_clear()
    print(f"{label} bounds min=({mn.x:.4f}, {mn.y:.4f}, {mn.z:.4f}) max=({mx.x:.4f}, {mx.y:.4f}, {mx.z:.4f}) size=({mx.x - mn.x:.4f}, {mx.y - mn.y:.4f}, {mx.z - mn.z:.4f})")


def instance(parts, name, loc, rot_z=0.0):
    """A preview copy of an asset (linked meshes in the Preview collection)."""
    pc = bpy.data.collections.get("Preview")
    for o in parts:
        c = o.copy(); pc.objects.link(c)
        c.matrix_world = Matrix.Translation(loc) @ Matrix.Rotation(rot_z, 4, 'Z') @ o.matrix_world


def preview(shots):
    sc = bpy.context.scene
    pc = bpy.data.collections.new("Preview"); sc.collection.children.link(pc)
    def add(ob): pc.objects.link(ob); return ob
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try: sc.render.engine = eng; break
        except TypeError: pass
    sc.render.resolution_x, sc.render.resolution_y = 1400, 900
    try: sc.eevee.taa_render_samples = 64
    except AttributeError: pass
    try: sc.view_settings.view_transform = 'AgX'
    except TypeError: pass
    w = bpy.data.worlds.new("PW"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.55, 0.56, 0.58, 1); bg.inputs[1].default_value = 0.6
    gm = hs.material("PreviewFloor", hs.srgb("#8E8A84"), roughness=0.8)
    me = bpy.data.meshes.new("Ground"); bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=12); bm.to_mesh(me); bm.free()
    me.materials.append(gm); add(bpy.data.objects.new("Ground", me))
    for nm, loc, energy, size in (("Key", (-3.5, -4.0, 4.5), 900, 3.0), ("Fill", (4.0, -1.5, 3.0), 300, 4.0), ("Rim", (1.0, 5.0, 3.5), 400, 2.0)):
        ld = bpy.data.lights.new(nm, 'AREA'); ld.energy = energy; ld.size = size
        lo = add(bpy.data.objects.new(nm, ld)); lo.location = loc
        lo.rotation_euler = (Vector((0, 0, 0.5)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd = bpy.data.cameras.new("Cam"); cam = add(bpy.data.objects.new("Cam", cd)); sc.camera = cam
    os.makedirs(SHOTS, exist_ok=True)
    for fn, loc, tgt, lens in shots:
        cam.location = loc; cd.lens = lens
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(SHOTS, fn)
        bpy.ops.render.render(write_still=True)
        print("rendered", sc.render.filepath)
    for o in list(pc.objects): bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(pc)


if STAGE == "island":
    parts, coll = build_island(); bounds(parts, "SM_HotelIsland")
    hero.export(parts, coll, "SM_HotelIsland", staging=True)
elif STAGE == "stool":
    parts, coll = build_stool(); bounds(parts, "SM_HotelBarStool")
    hero.export(parts, coll, "SM_HotelBarStool", staging=True)
elif STAGE == "preview":
    ip, ic = build_island(); bounds(ip, "SM_HotelIsland")
    sp, sc_ = build_stool(); bounds(sp, "SM_HotelBarStool")
    which = _args[1] if len(_args) > 1 else "all"
    # stools as they'd stand at the seating side (+X), facing the island (their -Y front turned toward -X)
    bpy.data.collections.new("Preview"); bpy.context.scene.collection.children.link(bpy.data.collections["Preview"])
    sc_.hide_render = True
    for y in (-1.0, 0.0, 1.0):
        instance(sp, "Stool", (0.78, y, 0.0), math.radians(-90))
    pcol = bpy.data.collections["Preview"]; pcol.name = "PreviewStools"
    shots = []
    if which in ("all", "island"):
        shots += [("SM_HotelIsland_threequarter.png", (-3.6, -4.4, 2.1), (0.0, 0.0, 0.5), 35),
                  ("SM_HotelIsland_seating.png", (3.6, -3.6, 1.5), (0.2, 0.0, 0.5), 35),
                  ("SM_HotelIsland_closeup.png", (-1.25, -2.35, 1.15), (-0.62, -1.62, 0.7), 50),
                  ("SM_HotelIsland_kneespace.png", (1.9, -2.6, 0.75), (0.55, -1.5, 0.55), 40)]
    stool_shots = [("SM_HotelBarStool_threequarter.png", (-1.4, -1.9, 1.15), (0.0, 0.0, 0.45), 50),
                   ("SM_HotelBarStool_back.png", (1.2, 1.5, 1.2), (0.0, 0.0, 0.5), 50),
                   ("SM_HotelBarStool_closeup.png", (-0.5, -0.75, 0.95), (0.05, 0.05, 0.62), 50)]
    if which in ("all", "island"):
        preview(shots)
    if which in ("all", "stool"):
        # the stool alone, away from the island
        ic.hide_render = True; pcol.hide_render = True; sc_.hide_render = False
        preview(stool_shots)
