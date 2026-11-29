# Guides

How to build things in this project, by discipline, written for AI agents (and anyone else) so a fresh session doesn't relearn what an earlier one paid for. Each guide opens with **how it's built** and **rules of thumb**, then **lessons**, one per problem we actually hit, in a fixed format:

```
### Short title
- **Symptom:** what you see or measure
- **Cause:** why it happens
- **Fix:** what works (with the numbers that worked)
- **Check:** how to confirm it, in this project
```

Read the guide for the area before working in it. When something costs you a round (a wrong guess, a broken build, a user report you had to chase), add a lesson in that format to the right guide, in the same change.

| # | Guide | Covers |
|---|---|---|
| 0 | [Setup and tools](00-setup-and-tools.md) | The machine, the engine and packages, content tools, asset sources, and the options considered or queued (with status and why) |
| 1 | [Workflow and testing](01-workflow-and-testing.md) | The measure, look, change loop; probes, per-frame recorders, captures; working with the user |
| 2 | [The Unity Editor](02-unity-editor.md) | The CLI, Play mode safety, compiling, evals, statics, serialized values, culling, scripted edits |
| 3 | [Levels and lighting](03-levels-and-lighting.md) | The generated levels, builder materials, lightmaps, bakes per time of day, interior lighting |
| 4 | [Materials and textures](04-materials-and-textures.md) | Poly Haven scans at real scale, tints, greyscale copies, the palette, probing materials |
| 5 | [Modeling in Blender](05-modeling-blender.md) | Scripted modeling, soft goods and cloth, UVs, export, LODs, budgets, orientation |
| 6 | [Characters and NPCs](06-characters-npcs.md) | Human models, materials, clothing, animation import, the motor (gait, feet, arms), weapons, combat, NPC bodies, ragdolls |
| 7 | [AI behavior](07-ai-behavior.md) | Perception, decisions, state ownership, civilians (panic, cower, fight) |
| 8 | [Assets, storage, and git](08-assets-git.md) | LFS, what stays local, licenses, the registry, pushing |

Also see: [agent context](../agent-context.md) (the current state: settings in force, work in progress), [CLAUDE.md](../../CLAUDE.md) (rules), [conventions](../tech/conventions.md), [asset pipeline](../art/asset-pipeline.md).
