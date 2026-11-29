# 6. Characters and NPCs

## How it's built

| Layer | Where | What it does |
|---|---|---|
| Models | `Tools/blender/characters/human_npc.py` (MPFB2, CC0) | Presets (`SK_Human_Security01-03`, `SK_Human_Civ01-08`): seeded face shaping, body fit, skin, hair, clothes. Export splits each worn piece into `<Name>_Outfit_<Slot>` and writes an `OutfitMask` UV channel (which slots cover each vertex) |
| Materials | `CharacterMaterials.cs`, `Art/Shaders/Characters/SkinLit.shader`, `HairLit.shader` | Skin with wrapped light and a scatter mask, pore normals; skin under worn pieces clipped by `_HideMask` (all passes, so no poke-through or wrong shadows); underwear drawing off (`_UnderwearOn`) |
| Clothing | `CharacterOutfit` | Slots Chest, Pants, Shoes, Gloves, Head; tints per person; on death the worn pieces go into the body's loot (taking one off the corpse removes it) |
| Animation assets | `HumanAnimationAssets` (Quaternius UAL, CC0) | Imports the library as Humanoid (in place, clean names, heading fixes) and builds `AC_Human`: Base (locomotion by `Speed` and `Crouch`, `Dir` plays it backwards; idle poses, sitting, interact, death), Upper (additive hit reactions), Arms (override: boxing guard and punches), Torso (additive: the punches' body motion) |
| The motor | `HumanMotor` | Gait matched to the real speed (blend, tempo from a real cadence, stride warp by foot IK), feet planted on the real floor, posture and lean, gaze, twist budget, run style (arms, heel kick, rock and twist damping), relaxed or open hands, per-person variation |
| The upper body | `HumanWeaponRig` | Weapons posed from the aim (two-bone arm IK onto the grips, hand frames calibrated per model), holster and draw, per-person handling style, fists (clips, aimed), hands up, hands over the head, hit interruptions, flinch |
| Bodies | `IOperativeBody`, `HumanOperativeBody`, `HumanNpcBody` | What a mind drives: guards run the operative AI through `HumanOperativeBody`; civilians keep their logic (`Npc`, `AmbientNpc`, `Civilian`) and `HumanNpcBody` turns it into the body |
| Scene setup | `HumanOperativeAssets` (guard prefabs), `HumanCivilians` (re-skins the scene's people) | Hit colliders per bone, the components above |
| Death | `HumanRagdoll` | Rigidbodies and limited joints on the hit-collider bones, grabbable, settles and sleeps |

## Rules of thumb

- **Measure clips on a bare Animator before blaming our code** (hips heading, body yaw, bend), and fix clip problems at import.
- **Procedural corrections run in `LateUpdate` after the Animator:** the motor, then the weapon rig. Skip frames the Animator didn't pose (`AnimatedThisFrame`), or corrections stack.
- **Every person varies:** tempo, lean, stride start, arm style, kick, flail, pace, all seeded per person, so a crowd never moves in unison.
- **One system owns a body at a time** (see [AI behavior](07-ai-behavior.md)).

## Lessons: models and clothing

### Civilians in T-pose after a re-skin
- **Symptom:** Some people stood in T-pose.
- **Cause:** The old model's skeleton stayed under the root next to the new one.
- **Fix:** `HumanCivilians` drops children starting with `SK_Human_`, `Human_`, or named `root` before adding the new model.
- **Check:** Count skeletons per person (one) and unbound renderers (none).

### Hair classified as clothing
- **Symptom:** A hair asset ("short03") exported as shorts.
- **Cause:** Slot detection by name matched every asset.
- **Fix:** Classify only the clothes listed in the preset.
- **Check:** The export's slot list per character.

### Loot with only the shoes
- **Symptom:** A dead body's loot held only shoes.
- **Cause:** The container had fewer slots than the outfit.
- **Fix:** `LootContainer.AddGrow` adds slots as needed.
- **Check:** Loot a body: every worn piece is there.

### Hair and clothes vanishing up close on corpses
- **Symptom:** Crouching near a body, its hair or clothes disappeared.
- **Cause:** Skinned mesh bounds stay where the animated pose was; the ragdolled limbs leave them and get culled.
- **Fix:** `updateWhenOffscreen = true` on the corpse's skinned meshes.
- **Check:** Walk around a corpse at arm's length.

## Lessons: animation import

### Runners heading sideways
- **Symptom:** People ran one way with hips, torso, and legs pointing another.
- **Cause:** The library's jog runs with the pelvis 29 deg off its line (sprint 20, walk 5).
- **Fix:** Per-clip `rotationOffset` at import (`HumanAnimationAssets.HeadingFix`: Jog +29, Sprint +20, Walk_Formal +5). The first try had the sign backwards and doubled it.
- **Check:** Bare Animator at each speed: hips 0 deg (a few of sway).

### Squatting when punching or hit
- **Symptom:** Every punch and hit squatted the whole body and raised both arms.
- **Cause:** The boxing and hit clips start from a crouched stance; an override layer with the body in its mask replaced the walk with that stance.
- **Fix:** Arms on an override layer (the real arm motion) plus the same clip on an additive torso layer (only the change from the first frame: the crouch cancels). Hit reactions additive too.
- **Check:** Hips height stays at standing height through a punch (per-frame recorder).

### Punch arms like sticks
- **Symptom:** An arms-only punch looked like two sticks moving.
- **Cause:** No torso, shoulder, or weight shift.
- **Fix:** The additive torso layer above; the guard is the jab's first frame held.
- **Check:** Side captures: shoulder turns into the punch.

### A trigger only one layer sees
- **Symptom:** The torso layer missed punches.
- **Cause:** A trigger is consumed by the first transition that uses it.
- **Fix:** A trigger per layer (`Punch` and `PunchBody`).
- **Check:** Both layers' states during a punch.

## Lessons: locomotion

### Heavy, snapping steps
- **Symptom:** Feet slammed down and snapped onto the floor.
- **Cause:** Foot locks engaging and releasing abruptly.
- **Fix:** Blend the lock weight in and out over time; pin only across the ground (height and roll from the clip).
- **Check:** Foot slide under 1 cm while planted, no pops.

### Walking on the toes
- **Symptom:** Feet tipped onto the toes all through the step.
- **Cause:** The library lifts the heel early and holds it.
- **Fix:** Ease the foot toward flat (planted 85%, swinging 35%), never more than 32 deg from flat (`plantFlatten`, `footMaxTilt`).
- **Check:** Foot pitch average and peak per step.

### Shoes floating above the floor
- **Symptom:** Planted shoes hovered.
- **Cause:** Turning the foot about the ankle lifted the sole; only one point touched.
- **Fix:** Calibrate the sole (heel and toe points) at rest; place the ankle so the lowest sole point touches the floor, about 1 cm in (weighted).
- **Check:** The lowest shoe vertex against a ray to the floor (visible characters only: culled ones float with the root).

### Toes splayed out
- **Symptom:** Feet pointed off to the sides.
- **Cause:** The library splays the toes 10-13 deg.
- **Fix:** Turn moving feet toward the direction of travel, keeping 4 deg out (`toeOut`).
- **Check:** Planted toe direction against the velocity.

### Running that floats, hops, or is too slow
- **Symptom:** A slow, floaty bounding jog, or each step a hop.
- **Cause:** The clip's own cadence (129 steps a minute jogging) and its vertical bounce; longer, slower strides add flight time.
- **Fix:** Tempo from a real cadence for the speed (`Cadence`: about 100 walking, 170-190 running), stride stretch by foot IK, bounce smoothed. Keep running cadence quick: slowing it for longer strides brought the hop back. Walking can take longer steps (no flight).
- **Check:** Tempo and stride stretch per runner; the stretch stays under its cap (walking 1.55, running 1.35) or feet slide.

### Torso swinging and rocking like a robot
- **Symptom:** The chest twisted 45-70 deg against the hips and rocked side to side each stride.
- **Cause:** The library sprint's own motion.
- **Fix:** `DampTorsoTwist`: take 90% of the twist and the sideways rock out while running, spread over the spine.
- **Check:** Chest vs hip yaw (about 8 deg left), spine tilt (within 3 deg), neck side movement (2 cm).

### Stiff pendulum arms close to the body
- **Symptom:** Arms swung a little, straight, hugging the torso.
- **Cause:** The clip's swing is small and behind the body; one rotation had its sign backwards (it pulled the arms in).
- **Fix:** `RunArms`: re-center the swing and stretch it per person (x4.4-5.3, forward capped), drive the forward swing in toward the chest, take the arms out from the shoulder (22-32 deg), bend the elbows further, add irregular jerks when panicking.
- **Check:** Swing range and elbow distance from the body (about 10 cm), measured in the torso frame.

### Legs scissoring straight
- **Symptom:** "Two fingers running on a table."
- **Cause:** The lower swing removed the knee fold.
- **Fix:** A heel kick: lift the trailing foot (each person 6-14 cm), so the knee folds about 130 deg.
- **Check:** Knee bend range per stride.

### A head that snaps back
- **Symptom:** Past its range, the head snapped back to the front.
- **Cause:** Look-at weight dropped to zero instantly.
- **Fix:** Turn the gaze direction toward its target at a limited rate, easing back to the front.
- **Check:** Walk around a watching NPC.

## Lessons: the upper body and weapons

### Hands not reaching the gun
- **Symptom:** Hands short of the grips while aiming.
- **Cause:** `Mathf.SmoothStep(a, b, t)` used as if it eased `t` (it interpolates between a and b).
- **Fix:** `Ease(Mathf.InverseLerp(...))`.
- **Check:** Hand to grip distance while aiming (0).

### Fists when surrendering
- **Symptom:** Hands up with closed fists.
- **Cause:** The fingers came from whatever clip was playing.
- **Fix:** Open, flat hands through Humanoid muscles (`OpenHands`, `HumanPoseHandler`; put the hips back after).
- **Check:** Close capture of the raised hands.

### Hands over the head facing the wrong way
- **Symptom:** Palms turned out, then on the neck, then backs of the hands on the head.
- **Cause:** Guessed hand orientations; the head bone pivots at the base of the skull.
- **Fix:** Set the pose explicitly: wrists at the back sides of the skull, fingers wrapping in, palms pressed forward and down (index side derived from the palm and fingers).
- **Check:** Captures from the side and from behind (from behind you see the backs of the hands).

### Punches over the head and to the side
- **Symptom:** Some punches flew over the player's head or off to the side.
- **Cause:** The library punches at a taller opponent's head; the hook swings in from the side.
- **Fix:** Aim at the player's face; cap any fist in front of the body at the aim line; turn the arm gently onto the shoulder-to-face line as it lands; straight punches only.
- **Check:** Per-punch peak height (now 0.1-0.2 m under the eyes).

## Lessons: civilians' poses

### Sitting on air, squatting while sliding
- **Symptom:** Huddling people sat on nothing; some slid across the floor crouched; one punched from a squat.
- **Cause:** The huddle's crouch value (0.55) was read as sitting; the crowd's panic lives in `AmbientNpc`; a fight started mid-huddle kept the crouch.
- **Fix:** A seat pose only with the agent off (on a seat), never in a fight; crouch only while standing still; a fight starts from standing.
- **Check:** Probe sit value, crouch, agent, and velocity together.

### Crouching in a chair
- **Symptom:** Ducking from a seat crouched into the chair.
- **Cause:** The duck began in place.
- **Fix:** Stand up and step clear (a free NavMesh spot beside or behind), then crouch.
- **Check:** Panic a seated person.

## Lessons: ragdolls

### Corpses that can't be moved
- **Symptom:** Bodies couldn't be picked up like other objects.
- **Fix:** A `Grabbable` on every ragdoll bone.

### A head wobbling forever
- **Symptom:** Corpses' heads jittered nonstop.
- **Cause:** First, overlapping colliders at the neck pushing forever; then, a slumped head resting past its joint limit, the solver bouncing it.
- **Fix:** Joined parts never collide; the neck limit widened (swing 60, twist 50) with a soft contact margin; projection only for real separation; the whole body sleeps once the trunk is still (never while dragged).
- **Check:** After 14 s, every head asleep (23 of 25 in the last test).

### Limbs sinking into the body
- **Symptom:** Arms deep in the chest, a leg through the other.
- **Cause:** Self-collision fully off.
- **Fix:** Self-collision on except joined parts, the torso and thighs (they meet across the hips), and parts overlapping at death until they come apart.
- **Check:** Count deep overlaps (over 3 cm) between unjoined parts after settling.

### Guards running in a squat
- **Symptom:** Guards ran with bent knees and hips low, both feet off the ground (goofy legs).
- **Cause:** Their run speed (4.1 m/s) sits in a band the human gait handles badly: the jog clip sped up and its stride shortened. Civilians flee at 5.8-7.2 m/s, where it looks right.
- **Fix:** Guards run at 6.2 and sprint at 7.2 (`ARC_Guard`). Still to do: tune the motor's 3.5-6 m/s band itself.
- **Check:** Side-on frames of a guard running to an open spot: one foot planted, upright, heel kicking.

## Blood (gore, phase 1)

- **How it's built:** every hit on someone raises `Health.AnyHit` (a `HitReport`: target, damage info with the struck collider, killed, corpse); hits on bodies come in through `Health.HitCorpse`. `Gore` reacts for people (anything with a `HumanMotor` or the player): droplets (a world-colliding particle system) that leave drops where they land, spatter on the surface behind (directional decals), `Bleeder` for drips from the wounded, a pool under a body at rest, and smears when it's dragged.
- **Decals:** URP decal projectors (the decal renderer feature is on `PC_Renderer`), pooled at 220 and recycled oldest first, except growing pools. Stains on moving rigidbodies ride along. Textures are generated (`GoreAssets`, Alcax > Art > Build Gore Assets) into `Resources/GoreSettings`.
- **Spatter shape:** in real spatter the tail of each drop points the way it flew (away from the source); fine drops near the source, longer streaks further out.

## Crippling (gore, phase 2)

- **How it's built:** `Limbs` (added by `HumanMotor` to anyone with `Health`) keeps health per limb, found from the hit collider's name (`Limbs.Of`). Shares of max health: head 0.5, arms 0.35, legs 0.45 (torso and hips stay with the body).
- **Effects:** a leg: a limp and no running (the agent's speed is capped at 1.2 m/s by `Limbs` itself, late in the frame, so every mind obeys it); both legs: down on the spot (kept crouched, can still shoot); the gun (right) arm: aim error x2.4, the other x1.5 (`Operative` reads `AimScale`); a free arm hangs; the head: a daze for 7 s (any head knock rattles briefly).
- **Pose:** `HumanMotor.Injuries`: the hips sag onto the bad leg while it carries weight (the lower foot) and the torso leans over it; hanging arms are pointed straight down; a daze sways the spine and drops the head.

## Dismemberment (gore, phase 3)

- **When:** only a killing hit or a hit on a body (`Health.AnyHit` with Killed or Corpse). Thresholds: head 55, arm 30, leg 42, torso 85 (a chest blown open), x0.6 for a crippled limb; above it the chance is 0.35 plus the overkill share. Forearm or shin hits cut at the elbow or knee.
- **How a cut is made:** the body's bone is collapsed to its joint (`localScale` ~0; its ragdoll bodies go kinematic without collisions, its joints and hit colliders off; the ragdoll keeps its list intact). The piece is a stripped copy of the skeleton (joints, behaviours, renderers, colliders, bodies removed, in that order) with copies of the meshes that reach the part (bone weights checked), every other bone collapsed onto the joint inside the piece. Caps (a lumpy flesh dome and a bone stub) close both ends; `Spurter` pulses blood from the stump for 7 s, the piece for 2.5 s. At most 24 pieces and gibs; the oldest go.
- **Testing:** `Dismemberment.Force(character, limb, dir)`.

### A severed leg stiff as a plank
- **Symptom:** A cut-off leg lay rigid, and rolling on the floor its foot went through it.
- **Cause:** One rigidbody with one capsule from hip to foot: no knee, and the foot outside the capsule.
- **Fix:** Pieces are small ragdolls: upper and lower segments on a hinge (the frame copied from the person's ragdoll joint), a box for the foot, a sphere for the hand. Joint limits count from the pose at creation, so they're set from the knee's current bend (straighten fully, about 130 deg in all).
- **Check:** On the floor the knee bends naturally (73 deg in the test) and no vertex is below the floor.

### Bodies that wouldn't come apart
- **Symptom:** Shooting a corpse's arm or leg never severed it.
- **Cause:** Each shot was judged alone; a pistol round on an arm is about 17 against a threshold of 30, and pellets count one by one.
- **Fix:** A body's damage adds up per limb since death (the chest takes 1.8x its threshold); killing blows keep the chance roll.
- **Check:** Three pistol-strength hits on a corpse's thigh take the leg off.
