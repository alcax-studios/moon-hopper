# Agent context

The current state, for an agent picking the project up: what's in progress, which temporary settings are in force, and the working agreements with the user. Update it whenever any of these change (the devlog keeps the history; this page keeps only what's true now). Last updated 2026-11-28.

## Working agreements

- The user playtests look and feel; the agent builds by judgment and verifies by measurement and captures.
- Stopping the user's Play mode is allowed (say so). Never edit, compile, build, or test during it, and never test inside their session.
- Commit and push only when asked, on `main`. Licensed audio and `SourceArt/` never go in.
- Enemy AI is not handicapped for fairness.
- Bake only what's being tested (night for now).

## Temporary settings in force

| Setting | Where | Why | Revert when |
|---|---|---|---|
| The rebuild bakes Night only | `AtriumBuilder.BakeNightOnBuild = true` | Testing interior lights; a bake is about 3 minutes | The room overhaul's lighting is signed off (set false, or bake all times) |
| Day and Dusk show the night bake | (no per-time copies) | Only Night has been baked since the room changes | An all-times bake |
| The night bake is two bakes | `AtriumLighting.BakeNight` with a `LightSwitch` in the scene | The room's lights-off variant is baked first | Permanent while the room has a main switch (an all-times bake doesn't make variants yet) |
| One Hit Kills may be on | The user's saved admin settings (PlayerPrefs) | Their choice | Theirs (don't change it) |

## In progress

- **Golden test 2a: room 1202 at hero quality** ([brief](art/golden-hotel-room.md)).
  - Phase 1 (shell, materials, lighting): scanned surfaces, coffers with cove light, finer bake, warm night lighting with practical lights. Open: per-time-of-day lighting sign-off.
  - Phase 2 (hero furniture): **done for the bed, sofa, island and stools, pendants, table lamps, nightstands, coffee table** (helper agents, integrated). Still boxes: the holo table, the window chair, the kitchen run, the fridge.
  - Core mechanics (phases 3-5, in part): **balcony and sliding door, cloth curtains, swinging pendants, running taps, vents with air, TV (static picture), rugs, paintings, plants, movable furniture, lamp and main light switches** done. Open: the TV broadcast, the mirror, the shower, breakables, decals of use.
  - Phases 3-6: bathroom and kitchen fittings and water, the balcony door; props, breakables, decals; curtains (cloth: air from the balcony, bodies) and the TV; polish and scoring against the before shots.
- **Then:** the short story loop with cutscenes and scripted animation (golden test 5, start small).

## Open follow-ups

- Running feel: the user signed off; the forward punch cap and its gentler sideways correction weren't verified close up.
- One ragdoll in a test kept sliding with its forearms in its hips (likely on a ledge); not reproduced.
- The installed Blender export add-on is an old copy; scripts load the project's by path.
- Not yet committed: the work since `32e84ab` (hotbar, room phase 1, phase 2 furniture, the guides).

## Where things are

- Guides by discipline: [guides/](guides/README.md). Rules: [CLAUDE.md](../CLAUDE.md). History: [devlog.md](devlog.md).
- Golden tests: [pipeline-test-plan.md](tech/pipeline-test-plan.md); engine decision: [production-plan.md](tech/production-plan.md).
- Before/after captures of the room: `Screenshots/room1202_before_*`, `_p1_*`, `_night_*` (local).
