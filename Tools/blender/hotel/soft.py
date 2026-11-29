"""
Soft goods for the hotel room (golden test 2a): cushions and pillows inflated by cloth pressure, fabric draped by
cloth simulation, then frozen to plain meshes (nothing simulates in the game). Plus real-scale UVs: one UV unit is one
repeat of the scanned texture the Unity material uses (the scan's real size), so the room's Hotel* materials line up
on models without extra tiling.
"""
import math
import bmesh
import bpy
from mathutils import Vector

# Real sizes of the room's scans (metres per repeat), as in AtriumBuilder.TileFor
TILE = {"HotelLinen": 0.27, "HotelBedding": 0.27, "HotelVelvet": 0.28, "HotelOak": 1.83, "HotelFloor": 1.7,
        "HotelStone": 1.5, "HotelTile": 1.9, "HotelPlaster": 1.0, "HotelDarkMetal": 1.0}


def _link(ob, coll):
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def tile_of(ob):
    m = ob.data.materials[0] if ob.data.materials else None
    return TILE.get(m.name, 1.0) if m else 1.0


def uv_box(ob, tile=None):
    """Box-project UVs in world metres, scaled to the material's scan size (1 UV = one texture repeat)."""
    tile = tile or tile_of(ob)
    me = ob.data
    bm = bmesh.new(); bm.from_mesh(me)
    uv = bm.loops.layers.uv.verify()
    mw = ob.matrix_world
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            p = mw @ l.vert.co
            if ax == 0: u, v = p.y, p.z
            elif ax == 1: u, v = p.x, p.z
            else: u, v = p.x, p.y
            l[uv].uv = (u / tile, v / tile)
    bm.to_mesh(me); bm.free()
    _one_uvmap(me)


def grid(name, size_x, size_y, cuts_x, cuts_y, loc, mat, coll):
    """A flat cloth panel (XY, facing up) with UVs at the material's real scale."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=cuts_x, y_segments=cuts_y, size=0.5)
    for v in bm.verts:
        v.co.x *= size_x; v.co.y *= size_y
    uv = bm.loops.layers.uv.verify()
    t = TILE.get(mat.name, 1.0)
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = ((l.vert.co.x + size_x / 2) / t, (l.vert.co.y + size_y / 2) / t)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); _one_uvmap(me)
    ob = bpy.data.objects.new(name, me); ob.location = loc
    me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    return _link(ob, coll)


def soft_box(name, size, loc, mat, coll, levels=3):
    """A box subdivided for inflating (cushions, pillows, mattresses)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2 ** levels - 1, use_grid_fill=True)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); ob.location = loc
    me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    _link(ob, coll)
    uv_box(ob)
    return ob


def collider(ob, thickness=0.004, friction=8.0):
    c = ob.modifiers.new("Collision", 'COLLISION')
    ob.collision.thickness_outer = thickness
    ob.collision.cloth_friction = friction
    return ob


def _run(objs, frames):
    sc = bpy.context.scene
    sc.frame_start = 1; sc.frame_end = frames + 1
    for ob in objs:
        for m in ob.modifiers:
            if m.type == 'CLOTH':
                m.point_cache.frame_start = 1; m.point_cache.frame_end = frames + 1
    for f in range(1, frames + 2):
        sc.frame_set(f)


def freeze(ob):
    """Apply every modifier at the current frame (the simulated shape becomes the mesh)."""
    deps = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(deps)
    me = bpy.data.meshes.new_from_object(ev)
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    if old.users == 0: bpy.data.meshes.remove(old)
    return ob


def inflate(ob, pressure=4.0, frames=12, tension=120.0, shrink=0.0):
    """Puff a flat soft box like a stuffed pillow: stiff cloth with internal pressure, no gravity (the corners pinch
    into ears). Too soft or too much pressure balloons it (a 0.26 m mattress went to 1.5 m)."""
    c = ob.modifiers.new("Cloth", 'CLOTH')
    s = c.settings
    s.quality = 8
    s.mass = 0.3
    s.tension_stiffness = tension; s.compression_stiffness = tension; s.shear_stiffness = tension * 0.5; s.bending_stiffness = 0.5
    s.use_pressure = True
    s.uniform_pressure_force = pressure
    s.shrink_min = shrink
    s.effector_weights.gravity = 0.0
    c.collision_settings.use_collision = False
    c.collision_settings.use_self_collision = False
    _run([ob], frames)
    freeze(ob)
    return ob


def drape(ob, colliders, frames=40, stiff=8.0, bend=0.4, mass=0.4, pin_group=None):
    """Drop a cloth panel onto colliders under gravity and freeze it where it settles."""
    for co in colliders:
        if not any(m.type == 'COLLISION' for m in co.modifiers): collider(co)
    c = ob.modifiers.new("Cloth", 'CLOTH')
    s = c.settings
    s.quality = 8
    s.mass = mass
    s.tension_stiffness = stiff; s.compression_stiffness = stiff; s.shear_stiffness = stiff * 0.5
    s.bending_stiffness = bend
    s.air_damping = 1.0
    if pin_group: s.vertex_group_mass = pin_group
    cs = c.collision_settings
    cs.use_collision = True; cs.distance_min = 0.004
    cs.use_self_collision = True; cs.self_distance_min = 0.003
    _run([ob], frames)
    freeze(ob)
    for co in colliders:
        for m in list(co.modifiers):
            if m.type == 'COLLISION': co.modifiers.remove(m)
    return ob


def thicken(ob, t=0.012):
    m = ob.modifiers.new("Solidify", 'SOLIDIFY'); m.thickness = t; m.offset = 0.0
    return freeze(ob)


def smooth(ob, levels=1):
    m = ob.modifiers.new("Subsurf", 'SUBSURF'); m.levels = levels; m.render_levels = levels
    return freeze(ob)


def _one_uvmap(me):
    """One UV layer named UVMap. bmesh's verify() names a new layer "Float2" in Blender 5.3, and joining parts whose
    layers have different names drops UVs (a painting's canvas came out flat colour)."""
    if not me.uv_layers:
        return
    keep = me.uv_layers.active or me.uv_layers[0]
    for l in list(me.uv_layers):
        if l != keep:
            me.uv_layers.remove(l)
    keep.name = "UVMap"
