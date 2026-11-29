# 7. AI behavior

## How it's built

- **Guards and operatives:** `Operative` (the mind: perception, cover, squads, duty; see [combat-ai.md](../design/combat-ai.md)) drives an `IOperativeBody` (the mannequin `OperativeBody` or the human `HumanOperativeBody`).
- **Civilians:** `Npc` (conversation, look target, sit, hands up, punch timing), `AmbientNpc` (daily life: wander, sit, chat; the crowd's panic: flee, huddle), `Civilian` (danger sight, scares, staff panic at posts, brave people's fights). `HumanNpcBody` reads all of them into the human body.

## Rules of thumb

- **Don't handicap the AI for fairness;** balance with design and player tools.
- **Decisions hold:** latch them for a couple of seconds and use hysteresis on thresholds, or behavior flickers.
- **One routine owns a body at a time;** the others stand down until they get it back.
- **Read every source of a state** before deriving behavior from it.

## Lessons

### Line of sight blocked by your own body
- **Symptom:** Up close, civilians flipped between hands up and ducking every frame.
- **Cause:** "Cornered" cast a ray from the player's eyes to the civilian's chest, which hit the civilian's own hit colliders when standing and cleared them when crouched.
- **Fix:** Sight checks ignore the target's own colliders (`Civilian.Seen`), and the decision is latched (`CornerLatch`, 2-3 s).
- **Check:** Sample one civilian's state a dozen times at close range: no flips.

### Flicker at a threshold
- **Symptom:** Shuffling in place toggled crouched and walking.
- **Cause:** One threshold for both directions.
- **Fix:** Hysteresis (moving above 0.35 m/s, still below 0.15).
- **Check:** State over time while idling in place.

### Two routines driving one body
- **Symptom:** Fighting civilians swung with their hands up at close range.
- **Cause:** The danger check kept re-panicking the crowd routine during a fight, so its flee-and-huddle ran alongside.
- **Fix:** A fighter is never re-panicked; `AmbientNpc` ignores panics while suspended and picks them up after; the body ignores hands-up and cover while fighting.
- **Check:** Start a fight and panic the crowd at the same time.

### State read from only one place
- **Symptom:** Huddling crowd members sat on air.
- **Cause:** The body read `Civilian.Panicking`; the crowd's panic is `AmbientNpc.Panicking`.
- **Fix:** Read both.
- **Check:** Panic the crowd and probe both flags.
