# 5. Modeling in Blender

## How it's built

- Every asset is a reproducible script: `Tools/blender/<area>/<asset>.py`, rerun whole after any change, run with `exec(open(path).read())` through blender-mcp (set `STAGE` first when the script has stages).
- Helpers: `hardsurface.py` (collections, boxes, profiles, tubes, cylinders, boolean cutters, `finish` = angle-limited bevel with hardened normals + weighted normals, `material`), `hotel/soft.py` (cloth: inflate, drape, freeze, thicken; real-scale UVs), `hotel/hero.py` (join, LODs, export for furniture), `texturing.py` (wear materials, bakes, atlases).
- Export with the project's `moon_hopper_export.py` (load it by path): FBX to `Assets/_Project/Art/Models/<Class>/<Asset>/`, the `.blend` to `SourceArt/<Class>/<Asset>/` (local).
- Examples: the plasma carbine (`assets/plasma_carbine.py`, hard surface), the hotel bed (`hotel/bed.py`, soft goods), the humans (`characters/human_npc.py`, MPFB).

## Rules of thumb

- **Real units:** metres, Z up, origin at the floor under the centre (weapons: at the grip).
- **Name material slots after the Unity builder material keys** (`HotelLinen`, `HotelOak`, ...): `HeroModel` maps them by name, so models share the room's scanned materials.
- **UVs at real scale:** one UV unit is one repeat of the material's scan (`soft.TILE`, `soft.uv_box`, `soft.grid`).
- **One mesh per asset, a slot per surface:** one renderer in Unity, a submesh each. Apply rotation and scale before export.
- **LODs by decimation, about 50% and 25%, named `_LOD0`, `_LOD1`, `_LOD2`:** Unity builds the LOD group.
- **Budgets per class** (`AssetBudgets.cs`, the pipeline doc). Hero interior furniture is `Furniture` (40k, LODs above 5k, lightmap UVs). Fix every `[ArtCheck]` warning.
- **Look at it** with `look` (angles, material or rendered shading) after every stage.

## Soft goods: settings that work

| Thing | Method | Settings |
|---|---|---|
| Pillow, cushion with ears | `soft.inflate` on a flat subdivided box | cloth tension 120, pressure 4, 12 frames, no gravity |
| Mattress, seat block, headboard channel | A box with a big bevel | `finish` bevel 4-6 cm, 6 segments |
| Duvet, throw, sheet | `soft.drape` a subdivided grid onto colliders | tension 40-45, bending 1-2, self-collision on, 40-45 frames, a temporary floor collider |
| After any simulation | `soft.freeze`, then `soft.thicken` | 8-12 mm |

## Lessons

### A modeling bug that was the default cube
- **Symptom:** A huge white block filled the bed.
- **Cause:** Blender's startup cube at the origin.
- **Fix:** Remove stray scene objects; list the collection's objects and sizes when a shape looks wrong.
- **Check:** `get_scene_info`; every object is yours.

### Inflation balloons firm shapes
- **Symptom:** A 0.26 m mattress grew to 1.5 m; headboard channels pinched to slivers.
- **Cause:** Pressure inflates a closed shell until the cloth holds it; soft cloth doesn't.
- **Fix:** Firm shapes are bevelled solids. Inflate only flat things (pillows), with stiff cloth.
- **Check:** Print each part's dimensions after the simulation.

### Draped fabric pooling on the floor or falling forever
- **Symptom:** The duvet's foot end hung to the floor and pooled; bounds went 0.6 m below the floor.
- **Cause:** Soft cloth (tension 10) stretches under its own weight; nothing stopped overhangs.
- **Fix:** Tension about 45; a temporary floor collider during the simulation.
- **Check:** The lowest vertex is at about 0.

### A cloth panel landing on the wrong thing
- **Symptom:** The duvet's turned-down fold lay across the pillows.
- **Cause:** The panel's start position overlapped the pillows.
- **Fix:** Place each panel where it should end up (the fold just in front of the pillows), then drop it.
- **Check:** A look from two angles.

### The FBX export flips X
- **Symptom:** A model placed with yaw 0 faces the wrong way.
- **Cause:** The axis conversion (Blender Z-up to Unity Y-up) mirrors X.
- **Fix:** Probe where a known part landed in the imported mesh (the headboard came out at -X) and set the placement yaw from it (the bed: 180).
- **Check:** `bed_axes` style eval on the imported FBX.

### The export tool that wasn't the project's
- **Symptom:** "class must be one of [...]" without the new class.
- **Cause:** Blender imported an older copy of `moon_hopper_export` installed as an add-on.
- **Fix:** Load the project's file by path (`hotel/hero.py` does).
- **Check:** The class list printed by the error, or a print of the module's `__file__`.

### UVs lost when parts are joined
- **Symptom:** A painting's canvas rendered as flat colour after the parts were joined.
- **Cause:** In Blender 5.3, bmesh's `uv.verify()` names a new UV layer "Float2"; parts with differently named UV layers lose UVs when joined.
- **Fix:** One UV layer named "UVMap" on every part (`soft._one_uvmap`, called by `uv_box` and `grid`).
- **Check:** After a join, the mesh has one UV layer, and a textured slot shows its texture in a preview.

### Backslashes eaten in scripted edits
- **Symptom:** A Windows path became `C:Devmoon-hopper...`.
- **Cause:** Shell `sed` dropped the backslashes.
- **Fix:** Edit paths with the Edit tool; use raw strings in Python.
- **Check:** Read the line back.

### Plants and decimation
- **Symptom:** Decimated LODs wreck leaf cards and grass grids.
- **Fix:** Build plant LODs from the same seeds with fewer leaves and segments (as `plants.py` does), not by decimation.

### Pipes in a perl substitution
- **Symptom:** A line of code appeared glued to the top of the file.
- **Cause:** In `perl -pi -e 's|...|...|'` an escaped `\|` in the pattern becomes regex alternation, and the empty alternative matched at the start of the file.
- **Fix:** Use the Edit tool for any change containing `||`, or another delimiter (`s#...#...#`).
- **Check:** `head -2` the file after a scripted edit.
