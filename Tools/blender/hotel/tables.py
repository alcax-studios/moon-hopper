"""
Room 1202 hero furniture: the nightstand (beside the bed) and the living-area coffee table
(docs/art/golden-hotel-room.md). One asset per run (hero.export saves the .blend):
    blender -b --factory-startup --python tables.py -- nightstand [preview]
    blender -b --factory-startup --python tables.py -- coffee [preview]
or in a live Blender: STAGE = "nightstand"; exec(open(r"C:\\Dev\\moon-hopper\\Tools\\blender\\hotel\\tables.py").read())
Rebuilds the asset's collection. Blender Z-up, metres, origin at the floor under the centre.
  SM_HotelNightstand: 0.70 (X) x 0.55 (Y) x 0.50; the drawer front faces -Y. Matches the bed: oak on a recessed
    dark-metal plinth with a warm underglow; a lockable drawer (dark-metal edge pull, keyhole plate), an open shelf
    on a limestone slab below it; the top is clear for the table lamp.
  SM_HotelCoffeeTable: 2.4 (X, long axis) x 1.2 (Y) x 0.36; a thick limestone slab on a reeded oak plinth, a
    dark-metal shadow reveal under the slab and a dark-metal toe shoe at the floor (it floats on the rug).
Materials are named after the Unity Hotel* materials they map to (preview colours only).
"""
import sys, math
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender")
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender\hotel")
import importlib, bpy, bmesh
import hardsurface as hs, soft, hero
importlib.reload(hs); importlib.reload(soft); importlib.reload(hero)

_args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STAGE = globals().get("STAGE", _args[0] if _args else "nightstand")   # "nightstand" or "coffee"
PREVIEW = globals().get("PREVIEW", "preview" in _args)               # render preview PNGs after export (headless)

# Start clean in a headless run (the factory startup cube, camera and light)
if bpy.app.background:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)

OAK = hs.material("HotelOak", hs.srgb("#9C7650"), roughness=0.55)
STONE = hs.material("HotelStone", hs.srgb("#D9D2C3"), roughness=0.7)
DARK = hs.material("HotelDarkMetal", hs.srgb("#22262A"), metallic=1.0, roughness=0.45)
GLOW = hs.material("WarmLight", hs.srgb("#FF9E5E"), emission=hs.srgb("#FF9E5E"), strength=6)

parts = []
def P(ob, bevel=0.0, seg=3, angle=40):
    hs.finish(ob, bevel, seg, angle)
    soft.uv_box(ob)
    parts.append(ob)
    return ob


def reeded_prism(name, sx, sy, z0, z1, pitch=0.032, depth=0.009, seg=6, mat=None):
    """A rectangular block (centred, sx by sy) whose four faces are reeded: convex half-round flutes running
    vertically, about `pitch` apart, standing `depth` proud of the core. Open top and bottom (hidden: the slab
    sits on it, the floor shoe under it)."""
    bm = bmesh.new()
    pts = []
    hx, hy = sx / 2, sy / 2
    # walk the four sides counter-clockwise (seen from above), each side a run of arcs bulging outward
    sides = [((-hx, -hy), (hx, -hy), (0, -1)), ((hx, -hy), (hx, hy), (1, 0)),
             ((hx, hy), (-hx, hy), (0, 1)), ((-hx, hy), (-hx, -hy), (-1, 0))]
    for (ax, ay), (bx, by), (nx, ny) in sides:
        ln = math.hypot(bx - ax, by - ay)
        n = max(1, round(ln / pitch))
        for i in range(n):
            for k in range(seg):
                t = (i + k / seg) / n
                a = math.pi * k / seg
                bulge = depth * math.sin(a)
                pts.append((ax + (bx - ax) * t + nx * bulge, ay + (by - ay) * t + ny * bulge))
    lo = [bm.verts.new((x, y, z0)) for x, y in pts]
    hi = [bm.verts.new((x, y, z1)) for x, y in pts]
    m = len(pts)
    for i in range(m):
        j = (i + 1) % m
        bm.faces.new((lo[i], lo[j], hi[j], hi[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # recalc may flip an open tube inward: make sure normals point away from the axis
    bm.faces.ensure_lookup_table()
    f = bm.faces[m // 8]
    c = f.calc_center_median()
    if f.normal.x * c.x + f.normal.y * c.y < 0:
        for fc in bm.faces: fc.normal_flip()
    ob = hs._obj(name, bm, mat)
    return ob


def build_nightstand():
    W, D, H = 0.70, 0.55, 0.50
    x0, x1, y0, y1 = -W / 2, W / 2, -D / 2, D / 2
    t = 0.025                      # carcass board thickness
    zb = 0.08                      # carcass underside (it floats on a recessed plinth)
    # Recessed dark-metal plinth and a warm LED line under the carcass (as the bed)
    P(hs.box("Plinth", (x0 + 0.07, y0 + 0.08, 0.0), (x1 - 0.07, y1 - 0.05, zb - 0.004), mat=DARK), 0.003)
    P(hs.box("Underglow", (x0 + 0.03, y0 + 0.04, zb - 0.008), (x1 - 0.03, y1 - 0.03, zb - 0.001), mat=GLOW))
    # Carcass: bottom, two sides, back; each board its own block so the joints read as fine bevelled seams
    P(hs.box("Bottom", (x0, y0, zb), (x1, y1, zb + t), mat=OAK), 0.002)
    zt = H - 0.032                 # underside of the top slab
    zr = zt - 0.008                # dark-metal shadow reveal under the top
    P(hs.box("SideL", (x0, y0, zb + t), (x0 + t, y1, zr), mat=OAK), 0.002)
    P(hs.box("SideR", (x1 - t, y0, zb + t), (x1, y1, zr), mat=OAK), 0.002)
    P(hs.box("Back", (x0 + t, y1 - 0.018, zb + t), (x1 - t, y1, zr), mat=OAK), 0.0015)
    P(hs.box("Reveal", (x0 + 0.008, y0 + 0.008, zr - 0.002), (x1 - 0.008, y1 - 0.004, zt + 0.001), mat=DARK), 0.001)
    P(hs.box("Top", (x0, y0, zt), (x1, y1, H), mat=OAK), 0.003, 3)
    # Open shelf: a limestone slab on the bottom board, set back a centimetre from the face
    zs = zb + t + 0.016
    P(hs.box("ShelfStone", (x0 + t, y0 + 0.012, zb + t), (x1 - t, y1 - 0.018, zs), mat=STONE), 0.0025)
    # Divider between the shelf and the drawer
    zd0 = 0.268; zd1 = zd0 + 0.02
    P(hs.box("Divider", (x0 + t, y0, zd0), (x1 - t, y1 - 0.018, zd1), mat=OAK), 0.0015)
    # Drawer: the front sits in the opening with a 3 mm reveal all round, 3 mm back from the carcass face
    g = 0.003
    fx0, fx1, fz0, fz1 = x0 + t + g, x1 - t - g, zd1 + g, zr - g
    fy0 = y0 + 0.003
    P(hs.box("DrawerFront", (fx0, fy0, fz0), (fx1, fy0 + 0.02, fz1), mat=OAK), 0.002)
    P(hs.box("DrawerBody", (fx0 + 0.012, fy0 + 0.02, fz0 + 0.008), (fx1 - 0.012, y1 - 0.03, fz1 - 0.01), mat=OAK), 0.0015)
    # Edge pull: a dark-metal lip over the top edge of the drawer front (an L: a cap on the top edge and a lip in front)
    pw = 0.18
    P(hs.box("PullCap", (-pw / 2, fy0 - 0.001, fz1 - 0.003), (pw / 2, fy0 + 0.018, fz1 + 0.0015), mat=DARK), 0.0008, 2)
    P(hs.box("PullLip", (-pw / 2, fy0 - 0.011, fz1 - 0.021), (pw / 2, fy0 - 0.001, fz1 + 0.0015), mat=DARK), 0.0012, 2)
    # Keyhole plate: a round escutcheon below the pull, the key slot cut through it
    kz = fz1 - 0.06
    plate = hs.cyl("KeyPlate", 0.0108, fy0 - 0.0025, fy0 + 0.002, x=0.0, z=kz, segs=32, mat=DARK, r1=0.012)
    # (2 mm deep, floored with metal; unmaterialled cutters leave an empty slot on the joined mesh)
    slot_c = hs.cyl("KeyCutRound", 0.0022, fy0 - 0.01, fy0 - 0.0005, x=0.0, z=kz + 0.0015, segs=12, mat=DARK)
    slot_b = hs.cutter("KeyCutSlot", (-0.0011, fy0 - 0.01, kz - 0.0055), (0.0011, fy0 - 0.0005, kz + 0.001))
    slot_b.data.materials.append(DARK)
    hs.cut(plate, [slot_c, slot_b])
    plate.modifiers.new("Tri", 'TRIANGULATE')   # (the cut caps are n-gons: FBX has no tangents for those)
    P(plate)   # (no bevel: a bevel round the cut smeared the cap shading; the plate is tapered instead)
    plate.modifiers.remove(plate.modifiers["WeightedNormal"])   # (flat shaded: a 2 cm disc, the cap stays flat)
    for p in plate.data.polygons: p.use_smooth = False


def build_coffee():
    L, W, H = 2.4, 1.2, 0.36
    ts = 0.095                     # limestone slab thickness
    zt = H - ts
    zr = zt - 0.018                # dark-metal reveal under the slab
    zs = 0.025                     # dark-metal toe shoe at the floor
    bx, by = 1.92, 0.80            # oak plinth footprint (the slab overhangs 0.24 / 0.20)
    P(hs.box("Shoe", (-bx / 2 + 0.018, -by / 2 + 0.018, 0.0), (bx / 2 - 0.018, by / 2 - 0.018, zs), mat=DARK), 0.002)
    core = hs.box("PlinthCore", (-bx / 2 + 0.002, -by / 2 + 0.002, zs), (bx / 2 - 0.002, by / 2 - 0.002, zr), mat=OAK)
    P(core)
    P(reeded_prism("PlinthReeds", bx, by, zs, zr, pitch=0.032, depth=0.009, seg=6, mat=OAK))
    P(hs.box("Reveal", (-bx / 2 + 0.03, -by / 2 + 0.03, zr - 0.002), (bx / 2 - 0.03, by / 2 - 0.03, zt + 0.001), mat=DARK), 0.0015)
    # The slab: eased arrises, a soft 7 mm round on every edge
    P(hs.box("Slab", (-L / 2, -W / 2, zt), (L / 2, W / 2, H), mat=STONE), 0.007, 4, 40)


COLL_NAME = {"nightstand": "HotelNightstand", "coffee": "HotelCoffeeTable"}[STAGE]
ASSET = {"nightstand": "SM_HotelNightstand", "coffee": "SM_HotelCoffeeTable"}[STAGE]
hs.clear(COLL_NAME)
COLL = hs.collection(COLL_NAME)
(build_nightstand if STAGE == "nightstand" else build_coffee)()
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
    from mathutils import Vector
    out = r"C:\Dev\moon-hopper\Screenshots\agents"
    os.makedirs(out, exist_ok=True)
    for o in COLL.objects:
        if not o.name.endswith("_LOD0"): o.hide_render = True
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try: sc.render.engine = eng; break
        except TypeError: pass
    sc.render.resolution_x, sc.render.resolution_y = 1280, 800
    sc.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
    w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (0.05, 0.05, 0.055, 1); bg.inputs[1].default_value = 1.0
    rug = hs.material("PreviewRug", hs.srgb("#2E2D2B"), roughness=0.95)
    gp = hs.box("PreviewGround", (-6, -6, -0.01), (6, 6, 0.0), mat=rug)
    def area(nm, loc, energy, size, col=(1.0, 0.93, 0.85)):
        ld = bpy.data.lights.new(nm, 'AREA'); ld.energy = energy; ld.size = size; ld.color = col
        lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo); lo.location = loc
        d = Vector((0, 0, 0.25)) - Vector(loc); lo.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    s = 1.0 if STAGE == "nightstand" else 2.5
    area("Key", (-1.8 * s, -2.2 * s, 2.2 * s), 250 * s * s, 1.5 * s)
    area("Fill", (2.5 * s, -1.0 * s, 1.2 * s), 120 * s * s, 2.0 * s, (0.85, 0.9, 1.0))
    area("Rim", (0.5 * s, 2.5 * s, 2.0 * s), 200 * s * s, 1.5 * s)
    cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("PreviewCam", cd); sc.collection.objects.link(cam)
    sc.camera = cam
    if STAGE == "nightstand":
        views = {"threequarter": ((-1.05, -1.35, 0.95), (0.0, 0.0, 0.25), 40),
                 "closeup": ((-0.22, -0.55, 0.52), (-0.05, -0.27, 0.40), 50),
                 "low": ((0.9, -0.9, 0.18), (0.0, 0.0, 0.2), 38)}
    else:
        views = {"threequarter": ((-2.6, -3.0, 1.7), (0.0, 0.0, 0.18), 40),
                 "closeup": ((-1.55, -1.05, 0.55), (-1.05, -0.45, 0.22), 45),
                 "side": ((0.0, -3.4, 0.45), (0.0, 0.0, 0.18), 50)}
    for nm, (loc, tgt, lens) in views.items():
        cam.location = loc; cd.lens = lens
        cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = os.path.join(out, f"{ASSET}_{nm}.png")
        bpy.ops.render.render(write_still=True)
        print("preview:", sc.render.filepath)

if PREVIEW: preview()
