"""
Room 1202 hero light fixtures (docs/art/golden-hotel-room.md): the kitchen-island pendant and the bedside table lamp.
One asset per run (hero.export saves the .blend), headless:
    blender.exe -b --factory-startup --python Tools/blender/hotel/lights.py -- pendant
    blender.exe -b --factory-startup --python Tools/blender/hotel/lights.py -- lamp [nopreview]
or in a live Blender: STAGE = "pendant"; exec(open(r"C:\\Dev\\moon-hopper\\Tools\\blender\\hotel\\lights.py").read())
Blender Z-up, metres. Materials are named after the Unity Hotel* materials they map to.

SM_HotelPendant: origin at the ceiling attachment (top of the canopy), hanging down -Z; the shade bottom is 1.74 m
below the ceiling (2.06 m above the floor under a 3.8 m ceiling). A dark metal drum, brushed brass interior and lip,
an opal diffuser recessed 12 mm into the bottom (WarmLight), on a thin cable from a slim canopy.
SM_HotelTableLamp: origin at the bottom of the base (z = 0, stands on the nightstand top). A limestone puck on a dark
shadow-gap plinth, a brushed brass stem and socket, a tapered linen drum shade with a frosted diffuser closing its
bottom (WarmLight) and a globe bulb (WarmLight) seen through the open top.
After the export a preview step (camera, dim world, ground, the real light at the reported position) renders Eevee
stills to Screenshots/agents/; none of it is in the exported parts or the saved .blend.
"""
import sys, math, os
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender")
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender\hotel")
import importlib, bpy, bmesh
from mathutils import Vector
import hardsurface as hs, soft, hero
importlib.reload(hs); importlib.reload(soft); importlib.reload(hero)

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STAGE = ARGS[0] if ARGS else globals().get("STAGE", "pendant")      # "pendant" or "lamp"
PREVIEW = "nopreview" not in ARGS
SHOTS = r"C:\Dev\moon-hopper\Screenshots\agents"

# A fresh scene: nothing but ours (factory startup brings a cube, a camera and a light)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

# Preview colours only: in Unity each name maps to the room's material (HotelBrass, HotelLampShade are new)
DARK = hs.material("HotelDarkMetal", hs.srgb("#22262A"), metallic=1.0, roughness=0.45)
BRASS = hs.material("HotelBrass", hs.srgb("#B8955A"), metallic=1.0, roughness=0.32)
STONE = hs.material("HotelStone", hs.srgb("#D9D2C3"), roughness=0.75)
SHADE = hs.material("HotelLampShade", hs.srgb("#E9DFCB"), roughness=0.9,
                    emission=hs.srgb("#FFC890"), strength=0.35)   # (a hint of the light glowing through the linen)
GLOW = hs.material("WarmLight", hs.srgb("#FF9E5E"), emission=hs.srgb("#FF9E5E"), strength=6)
# (WarmLight as defined in bed.py; the opal diffuser reads paler, so the preview tints it a little whiter)
next(n for n in GLOW.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Emission Color"].default_value = (*hs.srgb("#FFB57A"), 1)


def lathe(name, pts, mats, segs=64, pick=None):
    """Spin a closed (r, z) profile around Z into a solid of revolution; pick(face) -> material index."""
    bm = bmesh.new()
    vs = [bm.verts.new((r, 0.0, z)) for r, z in pts]
    es = [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
    bmesh.ops.spin(bm, geom=vs + es, cent=(0, 0, 0), axis=(0, 0, 1), steps=segs, angle=2 * math.pi, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if pick:
        for f in bm.faces:
            f.material_index = pick(f)
    ob = hs._obj(name, bm)
    for m in mats:
        ob.data.materials.append(m)
    return ob


parts = []
def P(ob, bevel=0.0, seg=2, angle=35):
    hs.finish(ob, bevel, seg, angle)
    t = ob.modifiers.new("Triangulate", 'TRIANGULATE')   # (ngon caps only: FBX tangents need tris and quads)
    t.min_vertices = 5; t.keep_custom_normals = True
    soft.uv_box(ob)
    parts.append(ob)
    return ob


def radial(f):
    c = f.calc_center_median()
    r = math.hypot(c.x, c.y)
    rd = Vector((c.x / r, c.y / r, 0)) if r > 1e-6 else Vector((0, 0, 0))
    return c, r, f.normal.dot(rd)


if STAGE == "pendant":
    NAME, ASSET = "HotelPendant", "SM_HotelPendant"
    hs.clear(NAME); COLL = hs.collection(NAME)
    ZB = -1.74                       # shade bottom (2.06 m above the floor, ceiling at 3.8 m)
    RO, RI, H = 0.13, 0.1235, 0.20   # 260 mm drum, 6.5 mm wall, 200 mm tall

    # Canopy: a slim dark disc tight to the ceiling, a brass cord grip under it
    P(lathe("Canopy", [(0, 0), (0.055, 0), (0.055, -0.022), (0.051, -0.026), (0, -0.026)], [DARK], 64), 0.0015)
    P(lathe("CordGrip", [(0, -0.026), (0.0075, -0.026), (0.0075, -0.040), (0.0045, -0.046), (0, -0.046)], [BRASS], 24), 0.0006)
    # Cable: black braided cord (dark), from the grip down into the shade's gland
    top = ZB + H
    P(hs.cylz("Cable", 0.0022, top + 0.034, -0.044, segs=8, mat=DARK))
    # Gland on the shade's crown: brass, a stepped turned piece
    P(lathe("Gland", [(0, top - 0.002), (0.016, top - 0.002), (0.016, top + 0.012), (0.011, top + 0.016),
                      (0.011, top + 0.028), (0.0055, top + 0.036), (0, top + 0.036)], [BRASS], 32), 0.0008)
    # Shade: a dark metal drum, softly radiused shoulder, the inside brushed brass and the bottom lip brass
    shade = [(RI, ZB), (RO, ZB), (RO, top - 0.016), (RO - 0.004, top - 0.005), (RO - 0.014, top), (0.0, top),
             (0.0, top - 0.005), (RI - 0.012, top - 0.005), (RI - 0.002, top - 0.012), (RI, top - 0.020)]
    def shade_pick(f):
        c, r, nr = radial(f)
        if c.z < ZB + 0.0005 and f.normal.z < -0.5: return 1                 # the lip: brass
        if nr < -0.3 or (f.normal.z < -0.5 and c.z > ZB + 0.05): return 1   # the inside: brass
        return 0
    P(lathe("Shade", shade, [DARK, BRASS], 72, shade_pick), 0.0012, 2, 30)
    # A fine brass band 2 mm proud near the bottom (the drum's one detail line)
    P(lathe("Band", [(RO - 0.001, ZB + 0.018), (RO + 0.0015, ZB + 0.018), (RO + 0.0015, ZB + 0.024), (RO - 0.001, ZB + 0.024)], [BRASS], 72), 0.0005)
    # Opal diffuser: recessed 12 mm, a shallow dome bowing down a few mm (WarmLight)
    P(lathe("Diffuser", [(0, ZB + 0.008), (0.06, ZB + 0.0095), (0.11, ZB + 0.0125), (RI, ZB + 0.014), (RI, ZB + 0.020), (0, ZB + 0.020)], [GLOW], 72))
    # Light: a spot pointing -Z just below the diffuser's centre
    LIGHT = ("SPOT", Vector((0, 0, ZB + 0.004)))

elif STAGE == "lamp":
    NAME, ASSET = "HotelTableLamp", "SM_HotelTableLamp"
    hs.clear(NAME); COLL = hs.collection(NAME)
    # Plinth: a dark recessed disc (the shadow gap that makes the stone float), felt underneath
    P(lathe("Plinth", [(0, 0), (0.068, 0), (0.068, 0.006), (0, 0.006)], [DARK], 40), 0.0008)
    # Base: a honed limestone puck, 170 mm, the top edge eased round and the bottom crisp
    base = [(0, 0.006), (0.084, 0.006), (0.085, 0.009), (0.085, 0.056), (0.0835, 0.062), (0.079, 0.0665), (0.073, 0.068), (0, 0.068)]
    P(lathe("Base", base, [STONE], 48), 0.0015, 2, 30)
    # Brass collar where the stem meets the stone, then the stem
    P(lathe("Collar", [(0, 0.067), (0.019, 0.067), (0.019, 0.073), (0.012, 0.082), (0.0075, 0.084), (0, 0.084)], [BRASS], 24), 0.0006)
    P(lathe("Stem", [(0, 0.083), (0.0065, 0.083), (0.0065, 0.300), (0, 0.300)], [BRASS], 20))
    # Shade fitter under the diffuser (holds the shade on the stem), the socket and its rotary switch
    P(lathe("Fitter", [(0, 0.284), (0.012, 0.284), (0.014, 0.290), (0.014, 0.300), (0, 0.300)], [BRASS], 24), 0.0006)
    P(lathe("Socket", [(0, 0.300), (0.0165, 0.300), (0.0165, 0.352), (0.0145, 0.357), (0.0105, 0.360), (0, 0.360)], [BRASS], 24), 0.0008)
    P(hs.cylx("SwitchStem", 0.0025, 0.0160, 0.0235, z=0.333, segs=12, mat=BRASS))
    P(lathe("SwitchKnob", [(0, -0.004), (0.0055, -0.004), (0.0055, 0.004), (0, 0.004)], [BRASS], 20), 0.0008)
    k = parts[-1]
    for v in k.data.vertices:   # (turned about Y to lie on its side, then moved to the socket's flank)
        x, y, z = v.co; v.co = (z + 0.0275, y, -x + 0.333)
    soft.uv_box(k)
    # Bulb: a 60 mm globe on a short neck (WarmLight, seen through the open top)
    bulb = [(0, 0.360), (0.0105, 0.360), (0.0105, 0.375)]
    bulb += [(0.030 * math.cos(math.radians(a)), 0.402 + 0.030 * math.sin(math.radians(a))) for a in range(-60, 90, 15)]
    bulb.append((0, 0.432))
    P(lathe("Bulb", bulb, [GLOW], 24))
    # Shade: a tapered linen drum, 330 mm at the bottom, 300 at the top, 220 tall; 3 mm walls, the top and bottom
    # edges bound in a slightly proud rolled bead (one turned profile: wall and beads)
    zb, zt, rb, rt, t = 0.300, 0.520, 0.165, 0.150, 0.003
    s = (rt - rb) / (zt - zb)
    rw = lambda z: rb + s * (z - zb)          # (the outer wall's radius at height z)
    shade = [(rb - t - 0.001, zb - 0.001), (rb + 0.0008, zb - 0.001), (rb + 0.0015, zb + 0.0015),
             (rw(zb + 0.0075) + 0.0015, zb + 0.0075), (rw(zb + 0.0095), zb + 0.0095),
             (rw(zt - 0.0095), zt - 0.0095), (rw(zt - 0.0075) + 0.0015, zt - 0.0075), (rt + 0.0015, zt - 0.0015),
             (rt + 0.0008, zt + 0.001), (rt - t - 0.001, zt + 0.001), (rt - t - 0.001, zt - 0.008),
             (rw(zt - 0.0095) - t, zt - 0.0095), (rw(zb + 0.0095) - t, zb + 0.0095), (rb - t - 0.001, zb + 0.008)]
    P(lathe("Shade", shade, [SHADE], 64))
    # Frosted diffuser closing the bottom of the shade (WarmLight), on the fitter around the stem
    P(lathe("Diffuser", [(0.0066, 0.300), (rb - t, 0.300), (rb - t, 0.304), (0.0066, 0.304)], [GLOW], 64))
    # Top: a fine brass wire ring inside the top edge with three spokes to a hub over the bulb (the spider)
    ring = hs.torus("TopRing", rt - t - 0.002, 0.0016, 0.0, mat=BRASS, segs=40, minor_segs=6)
    for v in ring.data.vertices:   # (the helper builds it in XZ; lay it flat at the top)
        x, y, z = v.co; v.co = (x, z, y + zt - 0.010)
    P(ring)
    hub_z = zt - 0.012
    P(lathe("Hub", [(0, hub_z - 0.003), (0.010, hub_z - 0.003), (0.010, hub_z + 0.003), (0.006, hub_z + 0.006), (0, hub_z + 0.006)], [BRASS], 24), 0.0005)
    for i in range(3):
        a = math.radians(90 + 120 * i)
        r0, r1 = 0.009, rt - t - 0.003
        P(hs.tube(f"Spoke{i}", [(r0 * math.cos(a), r0 * math.sin(a), hub_z), (r1 * math.cos(a), r1 * math.sin(a), zt - 0.010)], 0.0013, mat=BRASS, segs=6))
    LIGHT = ("POINT", Vector((0, 0, 0.402)))
else:
    raise ValueError(f"STAGE must be pendant or lamp, not {STAGE}")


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
print(f"{NAME}: tris per part", sorted(((hs.tris([o]), o.name) for o in parts), reverse=True))
print(f"{NAME}: light {LIGHT[0]} at {tuple(round(c, 4) for c in LIGHT[1])}")

# Export. The pendant hangs from its origin, so its lowest point is 1.75 m below it by design: the export check
# "put the base at z = 0" doesn't apply (filtered for this asset only, the rest of the check stays).
_orig = hero._exporter
def _exporter():
    mh = _orig(); chk = mh.check
    if STAGE == "pendant":
        mh.check = lambda objs, c, n: [p for p in chk(objs, c, n) if not p.startswith("lowest point")]
    return mh
hero._exporter = _exporter
fbx, problems = hero.export(parts, COLL, ASSET, staging=True)
lods = [bpy.data.objects[f"{ASSET}_LOD{i}"] for i in range(3)]
mn, mx = bbox(lods[:1])
print(f"{ASSET}: LOD tris {[hs.tris([o]) for o in lods]}; LOD0 bbox min {tuple(round(c, 4) for c in mn)} max {tuple(round(c, 4) for c in mx)}")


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
    cam.data.clip_start = 0.01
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
    plaster = hs.material("PrevPlaster", hs.srgb("#D8D4CC"), roughness=0.9)
    oak = hs.material("PrevOak", hs.srgb("#9C7650"), roughness=0.55)
    def plane(nm, mn, mx, m):
        b = hs.box(nm, mn, mx, m); bpy.context.scene.collection.objects.link(b); COLL.objects.unlink(b); return b
    def add_light(kind, loc, energy, color=(1.0, 0.78, 0.55), **kw):
        L = bpy.data.lights.new("Prev" + kind, kind); L.energy = energy; L.color = color
        for k, v in kw.items(): setattr(L, k, v)
        o = bpy.data.objects.new("Prev" + kind, L); o.location = loc; sc.collection.objects.link(o); return o
    if STAGE == "pendant":
        plane("PrevCeiling", (-3, -3, 0), (3, 3, 0.05), plaster)
        plane("PrevFloor", (-4, -4, -3.85), (4, 4, -3.8), oak)       # (floor 3.8 m below the ceiling)
        plane("PrevIsland", (-1.2, -0.5, -3.8), (1.2, 0.5, -3.8 + 0.92), STONE)
        add_light('SPOT', LIGHT[1], 60, spot_size=math.radians(110), spot_blend=0.6, shadow_soft_size=0.11)
        add_light('AREA', (2.5, -2.5, -0.8), 25, color=(0.85, 0.9, 1.0), size=2.0).rotation_euler = (math.radians(70), 0, math.radians(45))
        render("full", (2.6, -3.4, -2.2), (0, 0, -1.9), 30, (800, 1200))
        render("closeup", (0.42, -0.62, -1.82), (0, 0, -1.65), 50, (1200, 900))
        render("below", (0.3, -0.6, -2.35), (0, 0, -1.72), 35, (1200, 900))
    else:
        plane("PrevNightstand", (-0.3, -0.25, -0.5), (0.3, 0.25, 0.0), oak)
        plane("PrevFloor", (-4, -4, -0.55), (4, 4, -0.5), oak)
        plane("PrevWall", (0.32, -3, -0.5), (0.36, 3, 2.5), plaster)
        lods[0].visible_shadow = False   # (as in Unity: the lamp casts no shadow from its own bulb, see the report)
        add_light('POINT', LIGHT[1], 25, shadow_soft_size=0.03)
        add_light('AREA', (-2.0, -2.2, 1.4), 18, color=(0.85, 0.9, 1.0), size=2.0).rotation_euler = (math.radians(60), 0, math.radians(-40))
        render("full", (-0.95, -1.2, 0.55), (0, 0, 0.26), 40, (1000, 1200))
        render("closeup", (-0.3, -0.4, 0.95), (0, 0, 0.40), 40, (1200, 1000))
        render("low", (-0.5, -0.65, 0.12), (0, 0, 0.32), 35, (1200, 1000))
