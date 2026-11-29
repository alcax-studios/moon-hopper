"""
Room 1202 hero asset: the king bed (docs/art/golden-hotel-room.md). Run in Blender:
    exec(open(r"C:\\Dev\\moon-hopper\\Tools\\blender\\hotel\\bed.py").read())
Rebuilds the HotelBed collection. Blender Z-up, metres, origin at the floor under the centre; the head is toward +X
(it stands against the room's east wall). Materials are named after the Unity Hotel* materials they map to.
The bedding is shaped by cloth simulation (pillows inflated, the duvet and throw draped) and frozen: static in game.
"""
import sys, math, random
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender")
sys.path.append(r"C:\Dev\moon-hopper\Tools\blender\hotel")
import importlib, bpy, bmesh
import hardsurface as hs, soft
importlib.reload(hs); importlib.reload(soft)

NAME = "HotelBed"
STAGE = globals().get("STAGE", "all")   # "hard" (frame, mattress, headboard, pillows) or "all" (+ duvet and throw)
random.seed(1202)
hs.clear(NAME)
COLL = hs.collection(NAME)

# Preview colours only: in Unity each name maps to the room's scanned material
LINEN = hs.material("HotelLinen", hs.srgb("#D2C8B8"), roughness=0.85)       # upholstered frame
BEDDING = hs.material("HotelBedding", hs.srgb("#F2EFEA"), roughness=0.8)    # sheets, pillows, duvet (white linen)
VELVET = hs.material("HotelVelvet", hs.srgb("#3B4448"), roughness=0.7)      # headboard channels, throw
OAK = hs.material("HotelOak", hs.srgb("#9C7650"), roughness=0.55)
DARK = hs.material("HotelDarkMetal", hs.srgb("#22262A"), metallic=1.0, roughness=0.45)
GLOW = hs.material("WarmLight", hs.srgb("#FF9E5E"), emission=hs.srgb("#FF9E5E"), strength=6)

# King: mattress 2.0 x 1.8; frame 2.2 x 2.0; the base floats on a recessed plinth with a warm underglow
L, W = 2.2, 2.0
parts = []
def P(ob, bevel=0.0, seg=3, angle=40):
    hs.finish(ob, bevel, seg, angle)
    soft.uv_box(ob)
    parts.append(ob)
    return ob

P(hs.box("Plinth", (-L / 2 + 0.22, -W / 2 + 0.22, 0.0), (L / 2 - 0.22, W / 2 - 0.22, 0.12), mat=DARK), 0.004)
P(hs.box("Underglow", (-L / 2 + 0.24, -W / 2 + 0.24, 0.112), (L / 2 - 0.24, W / 2 - 0.24, 0.118), mat=GLOW))
P(hs.box("Platform", (-L / 2, -W / 2, 0.12), (L / 2, W / 2, 0.2), mat=OAK), 0.006)
# Upholstered frame: four padded rails around the mattress (soft, rounded edges)
rail = 0.1
for nm, mn, mx in [("RailFoot", (-L / 2, -W / 2, 0.2), (-L / 2 + rail, W / 2, 0.42)),
                   ("RailHead", (L / 2 - rail, -W / 2, 0.2), (L / 2, W / 2, 0.42)),
                   ("RailLeft", (-L / 2 + rail, -W / 2, 0.2), (L / 2 - rail, -W / 2 + rail, 0.42)),
                   ("RailRight", (-L / 2 + rail, W / 2 - rail, 0.2), (L / 2 - rail, W / 2, 0.42))]:
    P(hs.box(nm, mn, mx, mat=LINEN), 0.035, 4, 30)

# Mattress: sits in the frame, its top 4 cm proud of the rails, well-rounded edges (a solid: inflating ballooned it)
P(hs.box("Mattress", (-1.0, -0.9, 0.2), (1.0, 0.9, 0.46), mat=BEDDING), 0.06, 6, 30)

# Headboard: channel-tufted velvet, ten vertical channels on an oak back, against the wall (+X)
hb_x0, hb_x1 = L / 2, L / 2 + 0.12
P(hs.box("HeadboardBack", (hb_x0 + 0.06, -W / 2 - 0.08, 0.2), (hb_x1, W / 2 + 0.08, 1.28), mat=OAK), 0.006)
n = 10; cw = (W + 0.16) / n
for i in range(n):
    y0 = -W / 2 - 0.08 + i * cw
    # each channel a padded bar: rounded hard, deep seams between them where the fabric is sewn down
    P(hs.box(f"Channel{i}", (hb_x0 - 0.03, y0 + 0.004, 0.26), (hb_x0 + 0.06, y0 + cw - 0.004, 1.22), mat=VELVET), 0.04, 6, 30)

# Pillows: two sleeping pillows against the headboard, two square accent pillows in front, slightly tumbled
def pillow(nm, size, loc, rot, m, press):
    p = soft.soft_box(nm, size, loc, m, COLL, levels=3)
    soft.inflate(p, pressure=press, frames=12)
    p.rotation_euler = rot
    hs.finish(p, 0.0); parts.append(p)
    return p

top = 0.2 + 0.26 + 0.02
for i, y in enumerate((-0.45, 0.45)):
    pillow(f"Pillow{i}", (0.5, 0.74, 0.04), (L / 2 - rail - 0.3, y, top + 0.1), (0.0, math.radians(-62 + random.uniform(-4, 4)), math.radians(random.uniform(-3, 3))), BEDDING, 4.0)
for i, y in enumerate((-0.32, 0.32)):
    pillow(f"Accent{i}", (0.45, 0.45, 0.04), (L / 2 - rail - 0.52, y, top + 0.08), (0.0, math.radians(-55 + random.uniform(-5, 5)), math.radians(random.uniform(-8, 8))), VELVET, 3.5)

if STAGE == "all":
    # The duvet, slept in: dropped onto the mattress a little askew and pulled down off the pillows, the top edge folded
    # back on itself (a second, narrower panel on top), hanging over the sides; then a velvet throw across the foot.
    # Everything below and the pillows are the colliders.
    cols = [o for o in parts if o.name.startswith(("Mattress", "Rail", "Platform", "Pillow", "Accent", "Plinth"))]
    floor = hs.box("FloorTmp", (-2.0, -2.0, -0.05), (2.0, 2.0, 0.0)); cols.append(floor)   # (overhangs land on the floor)
    duv = soft.grid("Duvet", 1.85, 2.35, 56, 70, (-0.42, 0.04, 0.62), BEDDING, COLL)   # (top edge at the pillows' base)
    duv.rotation_euler = (0.0, 0.0, math.radians(3.5))
    soft.drape(duv, cols, frames=45, stiff=45.0, bend=1.2, mass=0.5)   # (stiff: duvet fabric barely stretches; softer pooled it on the floor)
    fold = soft.grid("DuvetFold", 0.32, 2.33, 12, 70, (0.34, 0.06, 0.66), BEDDING, COLL)
    fold.rotation_euler = (0.0, 0.0, math.radians(3.5))
    soft.drape(fold, cols + [duv], frames=40, stiff=45.0, bend=1.2, mass=0.5)
    throw = soft.grid("Throw", 0.55, 2.32, 18, 70, (-0.74, -0.02, 0.7), VELVET, COLL)
    throw.rotation_euler = (0.0, 0.0, math.radians(-2.0))
    soft.drape(throw, cols + [duv], frames=40, stiff=40.0, bend=2.0, mass=0.7)
    bpy.data.objects.remove(floor, do_unlink=True)
    for o in (duv, fold, throw):
        soft.thicken(o, 0.012 if o is not throw else 0.008)
        hs.finish(o, 0.0); parts.append(o)

print(f"{NAME}: {len(parts)} parts, {hs.tris(parts)} tris (stage {STAGE})")

if STAGE == "all":
    # One mesh for Unity (a material slot per surface: one renderer, a submesh each), transforms applied, then export
    # (the project's copy of the export tool, not an older one installed as a Blender add-on)
    import importlib.util as ilu
    spec = ilu.spec_from_file_location("mh_project", r"C:\Dev\moon-hopper\Tools\blender\moon_hopper_export.py")
    mh = ilu.module_from_spec(spec); spec.loader.exec_module(mh)
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.convert(target='MESH')                       # (bake any leftover modifiers)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.join()
    lod0 = bpy.context.view_layer.objects.active
    lod0.name = lod0.data.name = "SM_HotelBed_LOD0"
    # LODs: about 50% and 25% (collapse decimation keeps the silhouette and the UVs); Unity groups them by name
    lods = [lod0]
    for i, ratio in ((1, 0.5), (2, 0.25)):
        d = lod0.copy(); d.data = lod0.data.copy(); COLL.objects.link(d)
        d.name = d.data.name = f"SM_HotelBed_LOD{i}"
        m = d.modifiers.new("Decimate", 'DECIMATE'); m.ratio = ratio
        soft.freeze(d); lods.append(d)
    src = r"C:\Dev\moon-hopper\SourceArt\Furniture\SM_HotelBed\SM_HotelBed.blend"
    import os; os.makedirs(os.path.dirname(src), exist_ok=True)
    if not bpy.data.filepath or "SM_HotelBed" in bpy.data.filepath: bpy.ops.wm.save_as_mainfile(filepath=src)
    fbx, problems = mh.export_asset("Furniture", "SM_HotelBed", lods)
    print("export:", fbx, problems, "slots:", [m.name for m in lod0.data.materials], "tris:", [hs.tris([o]) for o in lods])
