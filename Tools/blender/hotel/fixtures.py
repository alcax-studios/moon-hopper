"""
Room 1202 hard-surface fixtures (docs/art/golden-hotel-room.md): the ceiling-hung TV and the air vent grilles.
One asset per run (hero.export saves the .blend), headless:
    blender.exe -b --factory-startup --python Tools/blender/hotel/fixtures.py -- tv [nopreview]
    blender.exe -b --factory-startup --python Tools/blender/hotel/fixtures.py -- ventlinear [nopreview]
    blender.exe -b --factory-startup --python Tools/blender/hotel/fixtures.py -- ventgrille [nopreview]
(the asset names SM_HotelTV, SM_AirVentLinear, SM_AirVentGrille work as the argument too)
Blender Z-up, metres. Material slots are named after the Unity Hotel* materials they map to.

SM_HotelTV: origin at the ceiling attachment (top of the canopy), hanging down -Z; the screen faces -Y. A 65 inch
panel (1.45 x 0.83 m picture), 10 mm bezel, 37 mm deep, its centre 2.30 m below the ceiling (1.50 m above the floor
under a 3.8 m ceiling), on a 44 mm dark pole and a clevis yoke with a tilt pivot. The picture is one quad, slot
Screen, UV 0..1 (u along +X, v up +Z as seen from the front). A tiny WarmLight status LED under the bottom bezel.
SM_AirVentLinear: origin at the centre of the ceiling plane (z = 0), body recessed up +Z, face down -Z. 1.2 m,
three 22 mm slots in a plaster-white flush frame (2.5 mm proud, so it never z-fights the ceiling), dark plenum,
a long angled deflector blade in each slot (outer slots throw outward along the ceiling, the middle one down).
SM_AirVentGrille: origin at the centre of the wall plane (y = 0), face toward -Y, body recessed into +Y.
0.40 x 0.25 m dark metal frame with eleven 45-degree louvers and a dark duct box behind.
After the export a preview step (camera, lights, a ceiling/wall plane) renders Eevee stills to Screenshots/agents/;
none of it is in the exported parts or the saved .blend.
"""
import sys, math, os
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender")
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender\hotel")
import importlib, bpy, bmesh
from mathutils import Vector
import hardsurface as hs, soft, hero
importlib.reload(hs); importlib.reload(soft); importlib.reload(hero)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STAGE = ARGS[0] if ARGS else globals().get("STAGE", "tv")
STAGE = {"sm_hoteltv": "tv", "sm_airventlinear": "ventlinear", "sm_airventgrille": "ventgrille"}.get(STAGE.lower(), STAGE.lower())
PREVIEW = "nopreview" not in ARGS
SHOTS = r"C:\Dev\moon-hopper\Screenshots\agents"

for o in list(bpy.data.objects):          # (factory startup: cube, camera, light)
    bpy.data.objects.remove(o, do_unlink=True)

# Preview colours only: in Unity each slot name maps to the room's material
DARK = hs.material("HotelDarkMetal", hs.srgb("#22262A"), metallic=1.0, roughness=0.45)
PLASTER = hs.material("HotelPlaster", hs.srgb("#E4E0D8"), roughness=0.85)
SCREEN = hs.material("Screen", hs.srgb("#06080A"), roughness=0.08)
GLOW = hs.material("WarmLight", hs.srgb("#FF9E5E"), emission=hs.srgb("#FF9E5E"), strength=6)


parts = []
def P(ob, bevel=0.0, seg=2, angle=35, uv=True):
    hs.finish(ob, bevel, seg, angle)
    t = ob.modifiers.new("Triangulate", 'TRIANGULATE')   # (ngon caps only: FBX tangents need tris and quads)
    t.min_vertices = 5; t.keep_custom_normals = True
    if uv: soft.uv_box(ob)
    parts.append(ob)
    return ob


def box2(name, mn, mx, mats, pick):
    """A box with a material per face: pick(normal) -> index into mats."""
    ob = hs.box(name, mn, mx, mats[0])
    for m in mats[1:]: ob.data.materials.append(m)
    for p in ob.data.polygons: p.material_index = pick(p.normal)
    return ob


def lathe(name, pts, mat, segs=48):
    """Spin a closed (r, z) profile around Z."""
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0.0, z)) for r, z in pts]
    es = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 0, 1), steps=segs, angle=2 * math.pi, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return hs._obj(name, bm, mat)


def frame(name, x0, x1, z0, z1, w, y0, y1, mat):
    """A rectangular ring in the XZ plane (outer x0..x1, z0..z1, border w), y0..y1 deep, one closed mesh."""
    bm = bmesh.new()
    def ring(y):
        o = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        i = [(x0 + w, z0 + w), (x1 - w, z0 + w), (x1 - w, z1 - w), (x0 + w, z1 - w)]
        return [bm.verts.new((x, y, z)) for x, z in o], [bm.verts.new((x, y, z)) for x, z in i]
    fo, fi = ring(y0); bo, bi = ring(y1)
    for k in range(4):
        n = (k + 1) % 4
        bm.faces.new((fo[k], fo[n], fi[n], fi[k]))      # front
        bm.faces.new((bo[k], bi[k], bi[n], bo[n]))      # back
        bm.faces.new((fo[k], bo[k], bo[n], fo[n]))      # outer side
        bm.faces.new((fi[k], fi[n], bi[n], bi[k]))      # inner side
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return hs._obj(name, bm, mat)


INFO = {}
if STAGE == "tv":
    NAME, ASSET = "HotelTV", "SM_HotelTV"
    hs.clear(NAME); COLL = hs.collection(NAME)
    ZC = -2.30                    # screen centre: 1.50 m above the floor under a 3.8 m ceiling
    AW, AH = 1.45, 0.83           # active picture
    BZ = 0.010                    # bezel
    HW, HH = AW / 2 + BZ, AH / 2 + BZ
    YF = -0.083                   # front of the bezel (the TV's front face)
    YS = YF + 0.0015              # the picture, 1.5 mm behind the bezel's front
    YB = -0.056                   # back of the thin panel body
    # Ceiling canopy: a slim dark disc, a collar where the pole enters
    P(lathe("Canopy", [(0, 0), (0.075, 0), (0.075, -0.020), (0.071, -0.024), (0, -0.024)], DARK, 64), 0.0012)
    P(lathe("Collar", [(0, -0.024), (0.030, -0.024), (0.030, -0.040), (0.027, -0.043), (0, -0.043)], DARK, 40), 0.0008)
    # Pole: 44 mm, down behind the panel to the yoke hub
    ZH = -2.085
    P(lathe("Pole", [(0, -0.043), (0.022, -0.043), (0.022, ZH + 0.02), (0, ZH + 0.02)], DARK, 32))
    P(lathe("Hub", [(0, ZH + 0.025), (0.031, ZH + 0.025), (0.033, ZH + 0.02), (0.033, ZH + 0.003), (0.030, ZH), (0, ZH)], DARK, 40), 0.0008)
    # Yoke: a crossbar under the hub, two clevis cheeks hanging from its ends, the tilt pivot through them
    XY = 0.15                     # cheek centres
    ZP = -2.175                   # pivot axis
    YP = -0.022
    P(hs.box("Crossbar", (-XY - 0.006, -0.032, ZH - 0.018), (XY + 0.006, 0.014, ZH)), 0.0015)
    parts[-1].data.materials.append(DARK)
    for s in (-1, 1):
        cheek = hs.profile(f"Cheek{s}", [(0.014, ZH - 0.018), (-0.032, ZH - 0.018), (-0.038, ZP + 0.012), (-0.038, ZP - 0.016),
                                          (-0.024, ZP - 0.026), (-0.006, ZP - 0.016)], 0.008, x=s * XY, mat=DARK)
        P(cheek, 0.0012)
        P(hs.cylx(f"PivotKnob{s}", 0.016, s * (XY + 0.004), s * (XY + 0.016), y=YP, z=ZP, segs=28, mat=DARK), 0.0015)
        P(hs.cylx(f"PivotBolt{s}", 0.0075, s * (XY - 0.022), s * (XY + 0.004), y=YP, z=ZP, segs=16, mat=DARK))
        # The TV's tilt tab inside the cheek, from the mounting plate back to the pivot
        P(hs.profile(f"Tab{s}", [(YB + 0.010, ZP - 0.06), (YB + 0.010, ZP + 0.012), (YP - 0.004, ZP + 0.014), (YP + 0.012, ZP),
                                 (YP + 0.004, ZP - 0.016), (YB + 0.016, ZP - 0.06)], 0.010, x=s * (XY - 0.011), mat=DARK), 0.0012)
    # Mounting plate (VESA) on the back hump, two rails
    P(hs.box("Plate", (-0.21, YB + 0.010, ZC - 0.16), (0.21, YB + 0.015, ZC + 0.16), DARK), 0.0015)
    for s in (-1, 1):
        P(hs.box(f"Rail{s}", (s * 0.17 - 0.015, YB + 0.015, ZC - 0.20), (s * 0.17 + 0.015, YB + 0.024, ZP - 0.04), DARK), 0.0015)
    # Panel: the thin body, the back hump for the electronics (lower half, as real sets), the bezel ring
    P(hs.box("Body", (-HW + 0.001, YF + 0.003, ZC - HH + 0.001), (HW - 0.001, YB, ZC + HH - 0.001), DARK), 0.003, 3, 30)
    P(hs.box("Hump", (-0.52, YB - 0.002, ZC - 0.34), (0.52, YB + 0.010, ZC + 0.24), DARK), 0.006, 3, 30)
    P(frame("Bezel", -HW, HW, ZC - HH, ZC + HH, BZ, YF, YF + 0.004, DARK), 0.0012, 2, 30)
    # Status LED: a 4 x 1.5 mm window on the underside of the bottom bezel, near the front, right of centre
    P(hs.box("LED", (0.30, YF + 0.0015, ZC - HH - 0.0006), (0.304, YF + 0.003, ZC - HH + 0.001), GLOW))
    # The picture: one quad, UV 0..1 (u along +X, v up +Z, seen from the front)
    bm = bmesh.new()
    vs = [bm.verts.new((x, YS, z)) for x, z in ((-AW / 2, ZC - AH / 2), (AW / 2, ZC - AH / 2), (AW / 2, ZC + AH / 2), (-AW / 2, ZC + AH / 2))]
    f = bm.faces.new(vs)
    bm.normal_update()
    if f.normal.y > 0: f.normal_flip()
    uv = bm.loops.layers.uv.verify()
    for l in f.loops:
        l[uv].uv = ((l.vert.co.x + AW / 2) / AW, (l.vert.co.z - (ZC - AH / 2)) / AH)
    scr = hs._obj("Screen", bm, SCREEN)
    P(scr, uv=False)
    INFO["screen"] = dict(corners_xyz={"bottom_left": (-AW / 2, YS, ZC - AH / 2), "bottom_right": (AW / 2, YS, ZC - AH / 2),
                                       "top_right": (AW / 2, YS, ZC + AH / 2), "top_left": (-AW / 2, YS, ZC + AH / 2)},
                          centre=(0, YS, ZC), size=(AW, AH), normal=(0, -1, 0))
    INFO["led"] = (0.302, YF + 0.0022, ZC - HH - 0.0006)

elif STAGE == "ventlinear":
    NAME, ASSET = "AirVentLinear", "SM_AirVentLinear"
    hs.clear(NAME); COLL = hs.collection(NAME)
    L, B = 0.60, 0.069            # half length, half width (1.20 x 0.138 m)
    SW, MW = 0.022, 0.014         # slot width, mullion width
    BRD = 0.022                   # flange border
    ZF = -0.0025                  # the face: 2.5 mm proud of the ceiling
    DEP = 0.050                   # slot throat height
    XI = L - BRD
    slots = [-(SW + MW), 0.0, SW + MW]      # slot centre lines (y)
    face = lambda n: 0 if n.z < -0.5 else 1  # face down: frame; the rest: dark interior
    # Flange border (frame), its inner returns dark where seen inside the slots
    yi = slots[-1] + SW / 2                 # inner edge of the long border
    for s in (-1, 1):
        P(box2(f"Long{s}", (-L, min(s * yi, s * B), ZF), (L, max(s * yi, s * B), 0.0), [PLASTER, DARK], lambda n, s=s: 1 if n.y * s < -0.5 else 0), 0.0008)
        P(box2(f"End{s}", (min(s * XI, s * L), -yi, ZF), (max(s * XI, s * L), yi, 0.0), [PLASTER, DARK], lambda n, s=s: 1 if n.x * s < -0.5 else 0), 0.0008)
    # Mullions between the slots: plaster nose, dark cheeks up into the throat
    for k in range(2):
        yc = (slots[k] + slots[k + 1]) / 2
        P(box2(f"Mullion{k}", (-XI, yc - MW / 2, ZF), (XI, yc + MW / 2, DEP), [PLASTER, DARK], face), 0.0008)
    # Throat walls, end walls and the plenum lid (dark)
    for s in (-1, 1):
        P(hs.box(f"Throat{s}", (-XI, min(s * yi, s * (yi + 0.002)), 0.0), (XI, max(s * yi, s * (yi + 0.002)), DEP), DARK))
        P(hs.box(f"EndWall{s}", (min(s * XI, s * (XI + 0.002)), -yi - 0.002, 0.0), (max(s * XI, s * (XI + 0.002)), yi + 0.002, DEP), DARK))
    P(hs.box("Plenum", (-XI - 0.002, -yi - 0.002, DEP), (XI + 0.002, yi + 0.002, DEP + 0.004), DARK))
    # Deflector blades: a long curved airfoil in each slot, tilted to throw the air; spacer bridges every ~190 mm
    INFO["air"] = []
    for k, yc in enumerate(slots):
        tilt = (-1, 0, 1)[k]                     # outer slots throw outward (-Y / +Y), the middle straight down
        a = -math.radians(32) * tilt             # (rotation about X: the blade's lower edge leans toward the throw)
        # cross-section: a bowed airfoil 2.4 mm thick, 20 mm chord, its rounded lower edge 3 mm above the face
        z0, z1 = 0.0030, 0.0230
        mid = Vector((0, yc, (z0 + z1) / 2))
        sec = [(-0.0006, z0), (0.0, z0 - 0.0006), (0.0006, z0), (0.0014, z0 + 0.006), (0.0018, (z0 + z1) / 2),
               (0.0012, z1 - 0.004), (0.0004, z1), (-0.0004, z1), (-0.0006, z1 - 0.004), (-0.0002, (z0 + z1) / 2),
               (-0.0006, z0 + 0.006)]
        pts = []
        for dy, z in sec:
            dz = z - mid.z
            # rotate about X (blade leaning so its lower edge points the throw direction)
            pts.append((yc + dy * math.cos(a) + dz * math.sin(a), mid.z - dy * math.sin(a) + dz * math.cos(a)))
        P(hs.profile(f"Blade{k}", pts, 2 * XI - 0.004, mat=DARK), 0.0004)
        d = Vector((0, tilt * math.sin(abs(a)), -math.cos(a))).normalized()   # (along the blade, out of the slot)
        INFO["air"].append(dict(slot=k, centre=(0, round(yc, 4), ZF), length=round(2 * XI, 3), width=SW, direction=tuple(round(c, 3) for c in d)))
    for j in range(7):
        x = -XI + (j + 0.5) * (2 * XI / 7)
        P(hs.box(f"Spacer{j}", (x - 0.0015, -yi, 0.010), (x + 0.0015, yi, 0.020), DARK))

elif STAGE == "ventgrille":
    NAME, ASSET = "AirVentGrille", "SM_AirVentGrille"
    hs.clear(NAME); COLL = hs.collection(NAME)
    W, H = 0.20, 0.125            # half size (0.40 x 0.25 m)
    BRD = 0.020
    YF = -0.004                   # the face: 4 mm proud of the wall
    DEP = 0.080                   # duct box depth into the wall
    WI, HI = W - BRD, H - BRD
    # Frame: a ring with an eased front edge, returning 30 mm into the wall
    P(frame("Frame", -W, W, -H, H, BRD, YF, 0.0, DARK), 0.0015, 2, 30)
    P(frame("Return", -WI - 0.0015, WI + 0.0015, -HI - 0.0015, HI + 0.0015, 0.0015, 0.0, 0.030, DARK))
    # Duct box behind (dark), open toward the face
    P(frame("Duct", -WI - 0.0015, WI + 0.0015, -HI - 0.0015, HI + 0.0015, 0.002, 0.030, DEP, DARK))
    P(hs.box("DuctBack", (-WI - 0.0015, DEP, -HI - 0.0015), (WI + 0.0015, DEP + 0.003, HI + 0.0015), DARK))
    # Louvers: eleven fixed blades at 45 degrees, rising into the wall (a standing person can't see in);
    # the air leaves along them, forward and down
    n = 11
    pitch = 2 * HI / n
    chord, th = 0.026, 0.0016
    ang = math.radians(45)
    for k in range(n):
        zc = -HI + (k + 0.5) * pitch
        yc = 0.010
        c, s = math.cos(ang), math.sin(ang)
        hc = chord / 2
        sec = [(-hc, -th / 2), (hc, -th / 2), (hc, th / 2), (-hc, th / 2)]   # (along the chord, across)
        pts = [(yc + u * c - v * s, zc + u * s + v * c) for u, v in sec]
        # a small bent lip at the front edge so the blade reads as formed sheet, not a flat plank
        P(hs.profile(f"Louver{k}", pts, 2 * WI - 0.001, mat=DARK), 0.0004)
    # A vertical stiffener bar behind the louvers at the middle
    P(hs.box("Stiffener", (-0.003, 0.022, -HI), (0.003, 0.030, HI), DARK))
    d = Vector((0, -1, -1)).normalized()
    INFO["air"] = [dict(opening_centre=(0, YF, 0), opening_size=(2 * WI, 2 * HI), direction_supply=tuple(round(c, 3) for c in d),
                        direction_return=tuple(round(-c, 3) for c in d))]
else:
    raise ValueError(f"STAGE must be tv, ventlinear or ventgrille, not {STAGE}")


def bbox(objs):
    mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
    deps = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        e = o.evaluated_get(deps); me = e.to_mesh()
        for v in me.vertices:
            p = o.matrix_world @ v.co
            mn = Vector(map(min, mn, p)); mx = Vector(map(max, mx, p))
        e.to_mesh_clear()
    return mn, mx

mn, mx = bbox(parts)
print(f"{NAME}: {len(parts)} parts, {hs.tris(parts)} tris; bbox min {tuple(round(c, 4) for c in mn)} max {tuple(round(c, 4) for c in mx)}")
print(f"{NAME}: tris per part", sorted(((hs.tris([o]), o.name) for o in parts), reverse=True)[:12])
print(f"{NAME}: info {INFO}")

# Export. These fixtures hang from (TV, ceiling vent) or centre on (wall grille) their origin, so the check
# "put the base at z = 0" doesn't apply (filtered for these assets only, the rest of the check stays).
_orig = hero._exporter
def _exporter():
    mh = _orig(); chk = mh.check
    mh.check = lambda objs, c, n: [p for p in chk(objs, c, n) if not p.startswith("lowest point")]
    return mh
hero._exporter = _exporter
fbx, problems = hero.export(parts, COLL, ASSET, staging=True)
lods = [bpy.data.objects[f"{ASSET}_LOD{i}"] for i in range(3)]
mn, mx = bbox(lods[:1])
print(f"{ASSET}: LOD tris {[hs.tris([o]) for o in lods]}; LOD0 bbox min {tuple(round(c, 4) for c in mn)} max {tuple(round(c, 4) for c in mx)}")
for o in lods:   # per LOD: triangles per slot (the Screen must survive decimation)
    per = {}
    for p in o.data.polygons:
        k = o.data.materials[p.material_index].name; per[k] = per.get(k, 0) + len(p.vertices) - 2
    print(f"{o.name}: slots {per}")
if STAGE == "tv":
    me = lods[0].data; uvl = me.uv_layers.active.data
    si = [i for i, m in enumerate(me.materials) if m.name == "Screen"][0]
    for p in me.polygons:
        if p.material_index == si:
            print("screen poly", [(tuple(round(c, 4) for c in me.vertices[me.loops[li].vertex_index].co), tuple(round(c, 3) for c in uvl[li].uv)) for li in p.loop_indices])


# ---- Preview (after the save: nothing here reaches the .blend or the FBX) ----
def look_at(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def render(view, loc, target, lens, res):
    cam = bpy.data.objects.get("PrevCam")
    if cam is None:
        cam = bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam"))
        bpy.context.scene.collection.objects.link(cam)
    cam.location = loc; look_at(cam, target); cam.data.lens = lens
    cam.data.clip_start = 0.005
    sc = bpy.context.scene; sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = os.path.join(SHOTS, f"{ASSET}_{view}.png")
    bpy.ops.render.render(write_still=True)
    print("preview:", sc.render.filepath)


if PREVIEW:
    os.makedirs(SHOTS, exist_ok=True)
    for o in lods[1:]: o.hide_render = True
    sc = bpy.context.scene
    try: sc.render.engine = 'BLENDER_EEVEE'
    except TypeError: sc.render.engine = 'BLENDER_EEVEE_NEXT'
    try: sc.eevee.taa_render_samples = 48
    except AttributeError: pass
    try: sc.view_settings.view_transform = 'AgX'
    except TypeError: pass
    w = bpy.data.worlds.new("PrevWorld"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.06, 0.055, 0.05, 1); bg.inputs[1].default_value = 1.0
    wall = hs.material("PrevWall", hs.srgb("#CFCAC0"), roughness=0.9)
    oak = hs.material("PrevOak", hs.srgb("#9C7650"), roughness=0.55)
    def plane(nm, mn, mx, m):
        b = hs.box(nm, mn, mx, m); bpy.context.scene.collection.objects.link(b); COLL.objects.unlink(b); return b
    def add_light(kind, loc, energy, color=(1.0, 0.82, 0.62), rot=None, **kw):
        L = bpy.data.lights.new("Prev" + kind, kind); L.energy = energy; L.color = color
        for k, v in kw.items(): setattr(L, k, v)
        o = bpy.data.objects.new("Prev" + kind, L); o.location = loc; sc.collection.objects.link(o)
        if rot: o.rotation_euler = [math.radians(r) for r in rot]
        return o
    if STAGE == "tv":
        plane("PrevCeiling", (-4, -4, 0), (4, 4, 0.05), wall)
        plane("PrevFloor", (-4, -4, -3.85), (4, 4, -3.8), oak)
        plane("PrevBackWall", (-4, 1.6, -3.8), (4, 1.65, 0), wall)
        add_light('AREA', (1.8, -2.6, -1.0), 260, size=2.5, rot=(65, 0, 35))
        add_light('AREA', (-2.0, 0.8, -1.2), 80, color=(0.8, 0.88, 1.0), size=2.0, rot=(60, 0, -120))
        add_light('SPOT', (0.6, -1.2, -0.05), 120, spot_size=math.radians(70), spot_blend=0.7, rot=(0, 0, 0))
        render("front", (0.9, -3.6, -2.55), (0, 0, -1.9), 28, (1200, 1400))
        render("threequarter", (2.2, -2.2, -2.0), (0, 0, -1.7), 30, (1200, 1300))
        render("yoke", (0.85, 0.75, -2.05), (0, -0.03, -2.2), 40, (1200, 1000))
        render("back", (-1.0, 1.45, -2.75), (0, 0, -2.15), 30, (1200, 1000))
        render("led", (0.42, -0.45, -2.95), (0.30, -0.08, -2.72), 50, (1200, 800))
        # UV check: the picture shows a test card (red grows to the right = +u, green grows up = +v, a white
        # marker in the top-left corner) glowing like a live TV
        p = next(n for n in SCREEN.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        nt = SCREEN.node_tree
        tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        com = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(tc.outputs["UV"], sep.inputs[0])
        nt.links.new(sep.outputs[0], com.inputs[0]); nt.links.new(sep.outputs[1], com.inputs[1])
        com.inputs[2].default_value = 0.35
        nt.links.new(com.outputs[0], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = 1.5
        render("uvcheck", (0.0, -3.0, -2.3), (0, 0, -2.3), 35, (1200, 800))
    elif STAGE == "ventlinear":
        plane("PrevCeiling", (-3, -3, 0), (3, 3, 0.05), wall)
        lods[0]  # (the ceiling has its opening under the flange in Unity; here the flange hides a cut-out)
        cl = bpy.data.objects["PrevCeiling"]
        hole = hs.box("PrevHole", (-0.59, -0.065, -0.01), (0.59, 0.065, 0.06)); sc.collection.objects.link(hole); COLL.objects.unlink(hole)
        m = cl.modifiers.new("Hole", 'BOOLEAN'); m.object = hole; m.operation = 'DIFFERENCE'; hole.hide_render = True
        plane("PrevFloor", (-4, -4, -3.85), (4, 4, -3.8), oak)
        add_light('AREA', (1.5, -2.0, -2.5), 600, size=3.0, rot=(-35, 0, 35))
        add_light('AREA', (-1.5, 1.5, -2.8), 250, color=(0.8, 0.88, 1.0), size=2.0, rot=(-145, 0, -40))
        add_light('POINT', (0.3, -0.5, -0.9), 40, shadow_soft_size=0.2)   # (a room lamp below, glinting on the blades)
        render("below", (0.5, -1.4, -1.9), (0, 0, 0), 35, (1400, 900))
        render("closeup", (0.35, -0.22, -0.30), (0.1, 0, 0.0), 40, (1400, 900))
        render("straightup", (0.15, -0.05, -0.45), (0.15, 0.0, 0.0), 35, (1400, 900))    else:
        plane("PrevWall", (-3, 0, -0.4), (3, 0.3, 2.5), wall)
        wl = bpy.data.objects["PrevWall"]
        hole = hs.box("PrevHole", (-0.19, -0.01, -0.115), (0.19, 0.31, 0.115)); sc.collection.objects.link(hole); COLL.objects.unlink(hole)
        m = wl.modifiers.new("Hole", 'BOOLEAN'); m.object = hole; m.operation = 'DIFFERENCE'; hole.hide_render = True
        plane("PrevFloor", (-3, -3, -0.45), (3, 0.3, -0.4), oak)
        add_light('AREA', (0.8, -1.6, 1.6), 120, size=2.5, rot=(55, 0, 30))
        add_light('AREA', (-1.2, -1.0, 0.2), 30, color=(0.8, 0.88, 1.0), size=1.5, rot=(80, 0, -50))
        render("front", (0.25, -0.9, 0.05), (0, 0, 0), 45, (1200, 900))
        render("standing", (0.35, -1.0, 1.25), (0, 0, 0), 40, (1200, 900))
        render("closeup", (0.22, -0.30, -0.05), (0.06, 0, 0), 40, (1200, 900))
        render("side", (0.55, -0.12, 0.0), (0.0, 0.02, 0), 40, (1200, 900))
