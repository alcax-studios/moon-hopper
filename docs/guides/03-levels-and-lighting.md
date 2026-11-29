# 3. Levels and lighting

## How it's built

- Levels are generated: `AtriumBuilder` (Atrium.unity), `KelxorBuilder`, `PlaygroundBuilder`. Static geometry goes through `Add`/`AddRot` into per-material mesh accumulators, merged once (`FlushMeshes`, one mesh per material key); props, furniture, and people are GameObjects added after.
- Materials are built by key in `BuildMaterials` (`PBR(...)`, `Flat(...)`). Hero models are placed with `HeroModel(class, asset, position, yaw)`, which maps each submesh to the builder material its slot is named after.
- Lighting: baked GI (Progressive GPU), one `LightingSettings` asset. `AtriumLighting` bakes per time of day and stores each bake's lightmaps, probes, and reflections in its `TimeOfDayProfile`; `TimeOfDay.Set(preset)` swaps them at runtime.

## Rules of thumb

- **Change the builder, never the scene.**
- **Builder material keys are global.** A local overhaul gets its own keys (the hotel room uses `Hotel*`), which also gives it its own meshes.
- **Light the space you test:** at night, interiors are lit only by their own fixtures, which is the real test of interior lighting.
- **Every fixture that glows needs a real light at it** (lamp: a point light; pendant: a spot pointing down).

## Lessons

### Geometry added after the merge never appears
- **Symptom:** Kitchen fronts silently missing.
- **Cause:** Added after `FlushMeshes`.
- **Fix:** Build static geometry before the flush; later steps use GameObjects. The builder logs an error for late geometry.
- **Check:** No `[AtriumBuilder] static geometry added after FlushMeshes` in the console.

### Black blotches in corners up close
- **Symptom:** Smudgy black patches along floors, corners, and boxes.
- **Cause:** 8 texels/m lightmaps, baked AO reaching 1.2 m, no denoiser.
- **Fix:** Denoise direct, indirect, and AO (Open Image Denoise, advanced filtering), AO reach 0.5 m; give rooms seen up close 4x density (`m_ScaleInLightmap` on their renderers).
- **Check:** Close captures after the bake; remaining blotches only on old low-density geometry.

### A ceiling that stays muddy
- **Symptom:** A light plaster ceiling rendered dark brown.
- **Cause:** All lights faced down; the ceiling got only the warm oak floor's bounce, and a dropped panel's underside gets nothing.
- **Fix:** Real recessed coffers with up-facing cove lights inside (`AreaLight(..., up: true)`); area lights are one-sided.
- **Check:** Probe the material (its base map average was 0.79: the texture wasn't the problem), then look at the bake.

### A hotel room that reads as an office at night
- **Symptom:** Even, cool, flat light everywhere.
- **Cause:** Neutral white panels at full strength, lamps that were only emissive shapes.
- **Fix:** Warm white (`StWarmWhite`) and dimmer overheads; baked point lights at lamps (`StLampGlow`), spots under pendants (`Practical(...)`).
- **Check:** Night captures show pools of light and darker corners.

### Bakes that take too long to iterate
- **Symptom:** Three bakes per test.
- **Cause:** All-times bakes (night, dusk, day).
- **Fix:** Bake only the time you test (`Alcax > Bake Atrium Lighting (Night Only)`; the rebuild follows `AtriumBuilder.BakeNightOnBuild`). About 3 minutes for the station.
- **Check:** `bake_state` polling reports done; the night capture uses the new lightmaps.

### Switching baked lights
- **Symptom:** The ceiling panels and coves couldn't be turned off (they're baked area lights; URP has no real-time area lights).
- **Cause:** A baked light can't change at runtime.
- **Fix:** Bake the time of day twice, once with the switched group off (`LightmapVariant`, `AtriumLighting.BakeNight`), and let the switch swap lightmaps, probes, and reflections. Lights that move or switch on their own (pendants, lamps) are real-time; their fixtures' emissive parts dim with them. Give a room's glowing strips their own material so a switch dims only them.
- **Check:** The lightmap's asset path flips between `Lighting/Variants/...` and `Lighting/Atrium/Night/...`.

### Anything that moves can't be static
- **Symptom:** (avoided) a pushed stool or a swinging pendant would keep its baked light and shadow where it started.
- **Cause:** Static lightmapped objects are baked in place.
- **Fix:** Movable models get no static flags (`HeroModel(..., movable: true)`) and are lit by the room's light probes; check a probe grid covers the space.
- **Check:** The renderer's lightmap index is -1 and it looks right at night.

## Lessons: interactive props

### A door that never closes
- **Symptom:** The room's sliding door stayed open after the player walked through, with nobody near it.
- **Cause:** `AutoDoor.Occupied()` answered "occupied less than 0.12 s ago" between its physics scans, and each yes refreshed that time: the answer fed itself every frame.
- **Fix:** Cache the last scan's actual result between scans, never a timestamp the cache itself updates.
- **Check:** Probe the door's private state in your own Play session: walk through, step away, `t` returns to 0 within a second.

### Shots that don't move anything
- **Symptom:** Stools, chairs, and pendants barely reacted to shots.
- **Cause:** The push came from damage (about 2 N·s), a nudge for a 7 kg stool.
- **Fix:** Each weapon has its own impulse (`WeaponData.impactForce`, N·s per round, pellet, bolt, or swing), applied through `Impact.Push`, which caps the speed change at 4.5 m/s so light things don't fly off. Fixture masses are real (a pendant: 3.5 kg).
- **Check:** Shoot a stool with the pistol (it slides) and the shotgun (it tips or skids); a pendant swings about 40° from a pistol round and settles within seconds.

### Cloth you can't grab or shoot
- **Symptom:** Unity's Cloth curtains moved with air and bodies but ignored shots and couldn't be held.
- **Cause:** Unity Cloth collides only with capsules and spheres, takes no impulse at a point, and exposes no vertex to pin.
- **Fix:** Our own position-based cloth (`CurtainCloth`): hooks that slide on the rail, pleats kept by bending links, tethers so it can't stretch, capsules from every character collider, shots through `Impact.Along`, and a grabbed point that follows the hand (`PlayerGrabber.GrabCloth`).
- **Check:** Hold E on a curtain and pull: the fabric follows from that point, and pulling sideways draws it along the rail.

### Sheer that reads as plastic film
- **Symptom:** A one-sided transparent sheet at alpha 0.62 looked like thin silk film.
- **Fix:** Two faces a few millimetres apart (each lit on its own side, back faces culled) at alpha 0.7: about 0.9 opacity together, a heavier linen.

### A pendant that swings forever
- **Symptom:** A shot pendant kept dangling for 15+ seconds; raising its angular damping changed almost nothing.
- **Cause:** Its centre of mass is the shade at the end of the cable, so a swing is the shade moving in a circle: linear velocity. Angular damping only acts on spin about the centre of mass.
- **Fix:** Damp the linear velocity (`HangingFixture.swingDamping`, 0.9), plus extra friction near rest so it stops instead of creeping.
- **Check:** Record the angle every 0.25 s after a push: a pistol round peaks at about 20-30° and is still within about 5 s.

### A renamed default that doesn't show up
- **Symptom:** A new default on a component field didn't apply after a recompile.
- **Cause:** Components already in the open scene keep their serialized value (in memory too) through domain reloads.
- **Fix:** Rebuild the level (builders add the components fresh), never patch the scene.
- **Check:** Read the value back in Play (`rb.linearDamping`).

### A wall band that flickers
- **Symptom:** The upper half of the room's door wall flickered, a wavy darker band above the door.
- **Cause:** The landing's ceiling slab ran 0.4 m into the wall, so its end face lay exactly on the room-side wall face: two surfaces at the same depth (z-fighting).
- **Fix:** End slabs and boxes at the wall they meet; never let two boxes share a visible face.
- **Check:** A capture of the wall from two nearby positions shows no band.

### Transparent cloth showing tubes
- **Symptom:** From some angles the curtain's pleats looked like tubes.
- **Cause:** The two transparent faces of the same mesh sorted against each other.
- **Fix:** Opaque heavy linen (both faces, back faces culled). Transparency is only for real sheers, one face, one layer.

### Cloth too slow in C#
- **Symptom:** A 2,400-point curtain cost 6.3 ms a step (Release code in the editor).
- **Fix:** The solver, skinning, and picking as Burst jobs (`IJob.Run()` on `NativeArray`s): 0.8 ms; panels sleep at rest.
- **Check:** Time 30 `Simulate` calls by reflection in your own Play session.

### Cloth passing through a plant
- **Symptom:** The curtains, blown in by the balcony air, went straight through the fig by the window.
- **Cause:** The cloth only met characters; the fig's one collider was its pot.
- **Fix:** The cloth also meets props near it (capsule, sphere, and box colliders; walls, floors, glass, and mesh colliders are left out), and cloth-only volumes: a trigger with `ClothCollider` (the fig's crown) shapes the fabric without stopping bullets or the player. Static shapes don't wake a sleeping panel; people and moving rigidbodies do.
- **Check:** With the door open, no cloth point is inside the crown capsule and the fabric bends around the plant in a side capture.

### Breakables
- **How it's built:** `Breakable` (ceramic or glass) on a rigidbody. A blow through `Impact.Push` (rounds, swings) breaks it past `strength` (N·s; a pistol round is 8); a knock past `breakSpeed` (m/s, scaled by what hit it) breaks it too. `Fracture` slices its own mesh (the second LOD if any) with planes: the biggest piece again and again, mostly across its longest side; solid cross-sections get caps in the inner material, rings (a mug wall, a shade) stay open shells. Pieces get convex mesh colliders (tiny ones boxes), mass by volume, a kick away from the blow. Lights go with the object; glowing materials are copied without emission. Sounds: `Sfx.GlassBreak`, `Sfx.CeramicBreak` (synthesized). At most 160 pieces.
- **Models:** the mesh must be readable: the builder turns on Read/Write for breakable models (`Readable(...)`) at the start of the room, before placing anything.
- **Testing:** move a rigidbody through `rb.position` and `WakeUp()` (setting the transform on a sleeping body leaves it hanging in the air).
- **Partial breaks:** `partMaterial` breaks only the submeshes whose material matches (a pendant's `WarmLight` diffuser): their triangles leave every LOD's mesh, the lights go out for good (the `SwitchableLight` is removed, so the room switch can't relight it), and the rest stays and still swings.
- **Shot targets:** static things with no health or rigidbody react through `IShotTarget` (`ShotTargets.Notify` from every weapon's world hit): the TV's `ScreenBreak` kills the picture and cracks the glass.

### A chain reaction of breaking pendants
- **Symptom:** Shooting one pendant broke all three.
- **Cause:** The diffuser's pieces were born inside the pendant's collider and were thrown out violently into the neighbours.
- **Fix:** Pieces of a partial break ignore the object they came from; breakables ignore hits from broken pieces (`BrokenPiece`) and anything under 0.2 kg.
- **Check:** Shoot the middle pendant: only it goes dark; flip the room switch off and on: the other two relight, it doesn't.

### Bodies through windows
- **How:** the killing blow throws the whole ragdoll (`HumanRagdoll.Blowback`: speed = damage x knockback / 20, 0.6 to 6 m/s, the upper body more); a breakable pane struck with momentum over `breakMomentum` (25 kg·m/s) shatters, the shards burst out with it, and the body part keeps 80% of its speed. Room 1202's view panes are breakable (60 health: three pistol rounds, one shotgun blast; a melee swing counts 1.5x its damage; a thrown chair or stool, 25 kg·m/s, breaks it too).
- **Variance:** a body that pitches down can catch on the sill; a harder blast clears it more often.

### Glass that broke into blue plastic squares
- **Symptom:** A shattered pane turned into stretched cubes in an opaque bright blue.
- **Fix:** Irregular thin shards (three to five sided plates, 2 to 15 cm, smaller near the blow) in the pane's own glass made a little denser (30%), plus grit: hundreds of tiny shards as mesh particles in a pale, mirror-smooth glass (18%) that bounce and lie on the floor for about half a minute.
- **Particle collisions:** use High quality (Medium's cached collisions let fast grit fall through the floor), and keep every axis of `startSize3D` small: the collision radius takes the largest (a 1 m depth left grit hovering 30 cm up).

### Cracks that grew
- **Symptom:** Repeated hits near one spot scaled one crack decal up: it looked like the same decal swelling.
- **Fix:** Every hit leaves its own crack (glass panes, the TV).

### Faster rebuilds: one bake, not two
- **How:** a rebuild bakes Night only, and reuses room 1202's lights-off bake (the switch's) when the lightmapped geometry is the same (a fingerprint stored with it, `LightmapVariant.geometryKey`); otherwise it bakes it too. `Alcax > Bake Atrium Lighting (Night + Lights-Off Variants)` forces both.
- **Why the check:** the lights-off bake is a full set of station lightmaps; after a geometry change the atlas packs differently and an old one would be misaligned everywhere.
- **Crates with something inside:** `SupplyCrate(parent, pos, yaw, itemId)` in the builder: planks and battens, one box collider, draggable, `Breakable` wood with `toughness` (blows add up: 30 N·s, about four pistol rounds or punches; a bat or a shotgun blast at once). The item is a normal world item made switched off (no cost: inactive objects don't render, simulate, or run) listed in `contents`; when the crate breaks it's switched on at the crate's centre with a small pop. Nothing is simulated inside the crate (nobody can see in).
