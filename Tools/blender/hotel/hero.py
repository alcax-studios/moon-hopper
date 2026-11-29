"""
Shared export for the room's hero furniture: join the parts into one mesh (a material slot per surface: one renderer,
a submesh each), apply transforms, make LODs by decimation (about 50% and 25%, named _LOD0-2 so Unity builds the LOD
group), save the source .blend under SourceArt/Furniture (local), and export with the project's export tool.
Material slot names must match the Unity builder's material keys (AtriumBuilder.HeroModel maps them by name).
"""
import os
import bpy
import importlib.util as ilu
import soft


def _exporter():
    # The project's copy of the export tool (an older one may be installed as a Blender add-on)
    spec = ilu.spec_from_file_location("mh_project", r"C:\Dev\moon-hopper\Tools\blender\moon_hopper_export.py")
    mh = ilu.module_from_spec(spec); spec.loader.exec_module(mh)
    return mh


STAGING = r"C:\Dev\moon-hopper\SourceArt\_staging"   # (helper agents export here; see export())


def export(parts, coll, asset, lods=((1, 0.5), (2, 0.25)), cls="Furniture", staging=False):
    """staging=True (helper agents): write the FBX under SourceArt/_staging/Assets/... instead of the live project,
    so Unity never imports mid-session; the orchestrator moves it into Assets/ while the Editor is stopped."""
    mh = _exporter()
    if staging: mh.PROJECT = STAGING
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.convert(target='MESH')                       # (bake any leftover modifiers)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.join()
    lod0 = bpy.context.view_layer.objects.active
    lod0.name = lod0.data.name = f"{asset}_LOD0"
    out = [lod0]
    for i, ratio in lods:
        d = lod0.copy(); d.data = lod0.data.copy(); coll.objects.link(d)
        d.name = d.data.name = f"{asset}_LOD{i}"
        m = d.modifiers.new("Decimate", 'DECIMATE'); m.ratio = ratio
        soft.freeze(d); out.append(d)
    src = rf"C:\Dev\moon-hopper\SourceArt\{cls}\{asset}\{asset}.blend"
    os.makedirs(os.path.dirname(src), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=src)
    fbx, problems = mh.export_asset(cls, asset, out)
    tris = [sum(len(p.vertices) - 2 for p in o.data.polygons) for o in out]
    print(f"export: {fbx} problems={problems} slots={[m.name for m in lod0.data.materials]} tris={tris}")
    return fbx, problems
