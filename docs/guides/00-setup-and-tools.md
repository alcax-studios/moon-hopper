# 0. Setup and tools

What the project runs on, what each tool is used for, and the options considered or queued, with where each stands. Detail on the art tools is in [asset-pipeline.md](../art/asset-pipeline.md); the engine process is in [production-plan.md](../tech/production-plan.md). Keep this page current when a tool is added, dropped, or decided.

## The machine

- Windows 11, an RTX 5080 (GPU lightmapper, local AI models later). The project lives at `C:/Dev/moon-hopper`, outside synced folders.

## In use

### Engine

| Tool | Version | Used for |
|---|---|---|
| Unity | 6000.6.10f1, URP (PC and Mobile renderer assets) | The game |
| Unity Pipeline (`com.unity.pipeline`) + Unity CLI | 1.0.1 | Driving the live Editor: status, Play mode, compile, eval C#, captures |
| Input System | 1.20.1 | All input |
| Cinemachine | 6.6.0 | Player and title cameras; cutscenes later |
| AI Navigation | 2.0.17 | NavMesh for every NPC |
| Animation Rigging | 6.6.0 | Installed; our IK is custom (`HumanMotor`, `HumanWeaponRig`) |
| Timeline | 6.6.0 | Cutscenes and scripted sequences (golden test 5) |
| Visual Effect Graph | 17.6.0 | Large effects (blowing sand); Shuriken for small physics effects |
| ProBuilder | 6.1.4 | Greybox |
| Cloth module | built in | Candidate for the room's curtains |
| Unity AI Assistant and Inference | preview | Installed, not part of the pipeline |
| Unreal Engine | 5.8 (installed) | The engine bake-off, after the Unity golden tests |

### Content creation

| Tool | Version | Used for | Notes |
|---|---|---|---|
| Blender + blender-mcp | 5.3, add-on 2.0 | All modeling, cloth shaping, UVs, LODs, export, by script | blender-mcp's libraries (Poly Haven, Sketchfab, Poly Pizza) and generators (Rodin, Hunyuan3D, Tripo, Meshy) are off; Rodin's bundled trial was out of credit |
| Moon Hopper Export | project (`Tools/blender/moon_hopper_export.py`) | FBX export with fixed settings, checks, the `.blend` copy | The copy installed as a Blender add-on is old; scripts load the project's by path |
| MPFB | 2.0.18 | Human base meshes, faces, bodies, clothes, the game rig | Add-on GPL; the characters and MakeHuman asset packs are CC0 |
| Gaea 2 | Community | Terrain heightmaps and masks | Community is evaluation only (1024 max, no commercial use): fine for now; Indie ($99, perpetual) before shipping. Our own Python terrain synth (`TerrainSynth`) is the fallback |
| Material Maker | 1.7 | Procedural tileable materials | Free (MIT); outputs are ours |

### Asset sources

| Source | License | Used for |
|---|---|---|
| Poly Haven | CC0 | Surface scans (room 1202, Kelxor ground, concrete), rock scans, look-dev HDRIs |
| Quaternius Universal Animation Library (UAL) | CC0 | Every human animation clip |
| MPFB / MakeHuman packs | CC0 | Human models and clothes |
| freesound (user-downloaded) | per file, kept local | Ambience (gitignored, never committed) |

### Project tooling

- **Builders** (`Alcax >` menus): the levels, weapons, items, characters, animation assets, materials. **Validators:** `[ArtCheck]` budgets on import.
- **Git + Git LFS**, GitHub (alcax-studios/moon-hopper).
- **Documentation for agents:** [guides](README.md), [agent context](../agent-context.md), [CLAUDE.md](../../CLAUDE.md).

## Considered or queued

| Option | For | Status | Why |
|---|---|---|---|
| Unreal 5.8 (Nanite, Lumen, MetaHuman, Niagara, PCG, Sequencer) | The engine decision | **Queued:** golden test 6 rebuilds tests 1-5 in Unreal, scored on the scorecard, then an ADR | Unity first because every system already runs there; judge both on the same time budget |
| Megascans (Fab) | Hero scans: rocks, surfaces, kits | **Later** | Free in Unreal Engine only; Poly Haven covers us in Unity. Becomes the obvious choice if Unreal wins |
| Character Creator 5 ($299) | Hero humans | **Not needed yet** | MPFB2 holds up; revisit for close dialogue shots (skin, eyes, hair) |
| MetaHuman | Hero humans in Unreal | **Part of the bake-off** | Its face, skin, and hair stack is the key comparison |
| Mixamo, AccuRIG | Quick rigs and clips | **Fallback** | UAL covers the clips; check each source's license before shipping |
| Cascadeur (free tier) | Physically plausible animation polish | **Queued** | For cutscene and hero animation |
| Marvelous Designer | Clothing with real folds | **If needed** | Blender's cloth simulation shaped the bedding well enough |
| Substance 3D Painter / Designer | Hero texturing, materials | **If needed** | Scans plus the Blender wear toolkit and Material Maker so far |
| Houdini (Indie), EmberGen | Destruction, fluids, smoke flipbooks | **Queued for the reactive world test (2b)** | Blender's simulations are the free start |
| AI 3D generators (Meshy, Tripo, Rodin, Hunyuan3D; local Hunyuan3D or TRELLIS) | Props, organic shapes | **Off** | Free tiers publish models as CC BY; scripted modeling has held the quality bar so far |
| Auto-Rig Pro (about $40) | Rigging | **If game export gets painful** | MPFB's game rig works as a Humanoid |
| Motion matching | Locomotion | **Later** | Unity has none built in; the procedural motor covers it for now |
| Ink (dialogue) | Branching dialogue | **Recommended** | Plain text, diffable, agent-writable; articy:draft only if it outgrows Ink |
| Gaea Indie ($99) | Shipping terrain | **Before release** | Community is evaluation only |
