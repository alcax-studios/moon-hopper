# 1. Workflow and testing

## Rules of thumb

- **Measure, then look, then change one thing.** Probe the state with `unity command script eval`, then render a capture, then change a single thing and rebuild. Most real fixes came from a number that contradicted the assumption.
- **The user judges look and feel.** Report what you measured and what changed; they decide whether it feels right. When they describe a problem, measure exactly what they describe before theorizing.
- **Keep fixed before/after views** for any visual work (same positions, same aim), so improvement is visible and comparable.
- **Say what you verified and what you didn't.** A change that compiled is not a change that works.

## Tools

| Tool | What for | How |
|---|---|---|
| Probe (one-off eval) | A state right now: positions, angles, weights, flags, material values | `unity command script eval --file x.cs --timeout 50`, returning a string |
| Per-frame recorder | Peaks and cycles: a punch's highest point, a foot's lowest, a swing's range | Start a coroutine on a scene object inside the eval; record each frame for a few seconds into `PlayerPrefs`; read it back with a second eval |
| Capture | How it looks | A temporary camera (render to texture, save PNG to `Screenshots/`, destroy the camera) or the player camera's view |
| Bare Animator | What a clip does, without any of our code | Instantiate the model, assign the controller, set parameters, call `Animator.Update`, measure bones |

## Lessons

### Spot checks miss the frame that matters
- **Symptom:** Probes said the punches were fine; the user saw punches over their head.
- **Cause:** One-off samples land between the interesting frames.
- **Fix:** A per-frame recorder per event (each punch's peak, each step's lowest point).
- **Check:** The recorder's peaks match what the user describes.

### Test inputs that don't match the game
- **Symptom:** Punch tests showed arms folded across the chest.
- **Cause:** The test threw punches at any distance; the game only punches within 1.25 m.
- **Fix:** Drive tests through the game's own routines where possible (`Civilian.Fight`), or match their conditions.
- **Check:** The test's distances and states match a real playthrough.

### Capture cameras behind walls
- **Symptom:** Captures of a wall, a counter, or a box instead of the subject.
- **Cause:** An offset from the subject that happened to go through geometry.
- **Fix:** Aim from a point you know is open (inside the room, from the player), or check the line with a raycast first.
- **Check:** Look at every capture before drawing conclusions from it.

### Measuring in the wrong frame of reference
- **Symptom:** Arm swing numbers didn't match what the user saw.
- **Cause:** Measured against the root while the body leaned 20 deg forward.
- **Fix:** Measure body parts against each other or in the torso's own frame (shoulder line vs hip line, angles about the torso's side axis).
- **Check:** The numbers move the way the picture does when you change one thing.

## Parallel asset work (helper agents)

Unity and the live Blender (blender-mcp) are single shared instances: two agents driving either one at once trample each other's scenes. Asset building splits cleanly anyway:

| Who | Does | Never touches |
|---|---|---|
| Helper agents (one per asset or small family) | Write `Tools/blender/<area>/<asset>.py`, run it in their **own headless Blender** (`blender.exe -b --factory-startup --python script.py`), render previews (Eevee) to `Screenshots/agents/`, look at them, iterate, export with `hero.export(..., staging=True)` to `SourceArt/_staging/` | Unity, the live Blender, `Assets/`, shared helpers (`hardsurface.py`, `soft.py`, `hero.py`), builders, git |
| The orchestrator | Writes each agent's brief (the room context, footprint, orientation convention, allowed material names, budget, what to report), reviews the previews, adds any new materials, moves staged FBX into `Assets/` while the Editor is stopped, places the pieces in the builder, bakes, verifies in game | Editing an agent's script while it runs |

- **Staging exists for Play-mode safety:** an FBX written straight into `Assets/` is imported whenever Unity refreshes, possibly during the user's session.
- **Give every brief the same conventions:** origin at the floor, which way the front faces in Blender (-Y), material slot names from the builder's list (new ones reported with colour and roughness), the class budget, and a report of bounding box, orientation, slots, triangles per LOD, and for lights where the light source goes.
- **Read the reports, not the transcripts.** Check each staged asset's previews yourself before integrating.
