# 2. The Unity Editor

## How it's driven

- The Unity CLI talks to the running Editor through `com.unity.pipeline`: `unity command editor status`, `unity command editor.playmode start|stop`, `unity recompile --timeout 580`, `unity command script eval --file x.cs --timeout N`, `unity command capture game_view`.
- Builders (`Alcax > ...` menus) generate scenes and assets; call them from an eval (`Alcax.EditorTools.AtriumBuilder.Build()`).
- Temporary eval scripts live outside the project (the agent's temp folder).

## Rules of thumb

- **Read the Play state before every edit, compile, build, or test,** and gate each scripted step on it. Stopping the user's Play mode is allowed; say so. Never run a test inside the user's session.
- **Compile only when stopped,** then confirm the compile output is clean before entering Play.
- **Pass `--timeout`** for anything longer than 30 s, and poll for completion rather than re-running.
- **Never save a scene with test objects in it** (grep the `.unity` for `_Cam`).

## Lessons

### Editing or compiling during the user's Play session
- **Symptom:** A compile ran mid-session; a test killed civilians in the user's game; Play was stopped without warning.
- **Cause:** A script ran the next step without re-reading the Play state, or assumed it.
- **Fix:** Check `editor status` right before each step; if playing, stop it (and say so) or wait. Make every script abort when the state isn't what it expects.
- **Check:** Scripts print the state they read and refuse to continue otherwise.

### `script eval` timing out while the work continues
- **Symptom:** "did not complete within its 30 s timeout" on a build.
- **Cause:** The default eval timeout is 30 s.
- **Fix:** `--timeout 580` for builds; poll the effect (`Lightmapping.isRunning`, `AtriumLighting.Running`, scene dirty) every 20 s.
- **Check:** The poll reports done; the console has no new errors.

### Statics survive between Play sessions
- **Symptom:** Left click did nothing at the start of a session (for 138 s).
- **Cause:** Play mode starts without a domain reload, so statics keep last session's values while `Time.time` restarts at 0 (a stale "released at 138 s" blocked attacks).
- **Fix:** Reset statics in `[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]`; treat timestamps in the future as stale.
- **Check:** Probe the static right after entering Play.

### A changed default that never arrives
- **Symptom:** A new `[SerializeField]` default (foot flatness, posture lean) had no effect.
- **Cause:** Objects already in a scene store the old value; the code default only applies to new objects.
- **Fix:** Set the value from the builder, or rename the field so every object takes the new default. Fields added after the scene was saved take the code default.
- **Check:** `grep fieldName: Scenes/Atrium.unity` shows what the scene holds.

### Culled Animators lie to probes
- **Symptom:** Layer weight stuck at 0, feet floating 8 cm, hands not raised, in probes only.
- **Cause:** `CullUpdateTransforms`: off camera, bones don't update and IK and `LateUpdate` corrections that wait for an animated frame don't run.
- **Fix:** Set test subjects to `AlwaysAnimate`, or sample only visible characters.
- **Check:** Include `isVisible` and the motor's `AnimatedThisFrame` in probes.

### Scripted replaces hitting the wrong line
- **Symptom:** Compile errors in unrelated methods after a `sed` edit.
- **Cause:** The same line existed elsewhere (another helper's light rotation, another method's loop).
- **Fix:** Constrain replaces to a line range, then grep that exactly the intended line changed; use the Edit tool for anything multi-line. The Edit tool needs a fresh Read after a shell edit.
- **Check:** `grep -n` the new text: one hit, in the right place.

### Test-only objects saved into a scene
- **Symptom:** A stray capture camera rendered over the player's view.
- **Cause:** A temporary object existed when the scene was saved.
- **Fix:** Create and destroy test objects inside one eval (try/finally); prefer Play mode for tests (nothing there is saved).
- **Check:** `grep -c "m_Name: _Cam$"` on the scenes is 0.
