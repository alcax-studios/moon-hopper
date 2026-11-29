# Golden test 2a: hotel room 1202 at hero quality

The opening scene of the game (the first base and the tutorial), rebuilt at the highest quality we can reach: every surface, object, light, and interaction holds up at arm's length. It proves interior fidelity for the whole game (test 2a in the [pipeline test plan](../tech/pipeline-test-plan.md)) and follows the [art bible](../design/art-bible.md) (human civil: brutalist-futurist, clean but worn).

## Status (2026-11-28)

- [x] Before shots (six fixed views, kept for the side-by-side: `Screenshots/room1202_before_*.png`, local)
- [ ] Phase 1: shell, materials, lighting. Done: scanned surfaces at real scale (oak floor boards, oak veneer, linen, velvet, limestone, tiles, plaster), an oak-slat feature wall on dark felt, recessed coffers with cove lights, the room baked at 4x the station's lightmap density with denoising. To do: the night state (bake per time of day) and practical lights matching their fixtures (with phase 2)
- [ ] Phase 2: hero furniture. Done: the sofa (`SM_HotelSofa`, 33.8k), island and bar stools (`SM_HotelIsland`, `SM_HotelBarStool`), pendants and table lamps (`SM_HotelPendant`, `SM_HotelTableLamp`, real lights at their diffusers and bulbs), nightstands and coffee table (`SM_HotelNightstand`, `SM_HotelCoffeeTable`), built by four helper agents in parallel (headless Blender, staged exports); furniture stone is a seamless honed slab (`HotelSlab`). Still boxes: the holo table, the chair by the window, the kitchen run, the fridge. Earlier: the bed (`SM_HotelBed`, Furniture class, 36.6k / 18.3k / 9.1k tris over 3 LODs: upholstered frame, channel-tufted velvet headboard, inflated pillows, the duvet, fold, and throw draped by cloth simulation; `Tools/blender/hotel/bed.py`). Next: sofa, kitchen run and island with stools, pendants, nightstands and lamps
- [ ] Phase 3: kitchen and bathroom fittings, water, the mirror, the balcony. Done: the balcony (deck, glass railing, sliding door, lounge chairs, side table, planter of grasses), running taps (kitchen and bathroom: stream shader, splash, mist, sound). To do: the mirror, the shower, the kitchen run and fridge as models
- [ ] Phase 4: props, breakables, decals of use. Done: rugs and paintings (`SM_HotelRugLiving`, `SM_HotelRugBedside`, `SM_HotelPaintingA-C`, generated textures), plants (fig, snake plant, planter grasses), movable stools, balcony chairs, side table, lamps, snake plant; each weapon pushes loose things with its own impulse; switchable lamps: tap E to toggle, hold E to drag (`WeaponData.impactForce`, `Impact`). To do: breakables, decals of use
- [ ] Phase 5: curtains (cloth: air from the balcony door, bodies), the TV broadcast. Done: linen curtains on our own cloth simulation (`CurtainCloth`: hooks that slide on the rail, moved by the door's air, parted by bodies and limbs, pushed by shots, grabbed where you hold E and drawn along the rail), two-faced for a heavier, less sheer fabric, the ceiling-hung TV (a static picture for now), swinging physical pendants, ceiling vents with faint air, light switches (lamps each; the room's main lights by the door, swapping to a lights-off bake). To do: the TV broadcast
- [ ] Phase 6: polish, performance, scorecard against the before shots

Today the room is about 60 box primitives in `AtriumBuilder.BuildHotelRoom` (plus `KitchenFronts` and `BuildRoomFurniture` for the openable units). The layout and every mechanic work; nothing holds up up close.

## Brief

A premium airport-hotel studio on a frontier moon, the night before a business flight. Expensive, designed, a little sterile, but slept in: the bed unmade, his things out, a mug by the sink. Modern with a sci-fi edge: warm oak and pale concrete, dark metal, upholstered fabric, recessed light lines in human energy cyan (sparingly), one wall of glass onto the landing pads, Kelxor, and the gas giant. It should feel like the nicest room you'll see for the rest of the game.

The layout stays (it's built around the tutorial beats): kitchen west, living in the middle, sleeping east, the bathroom in the south-east corner behind the one door, the glass wall north. New: a small balcony outside the glass wall, through a sliding glass door, with a railing and two chairs, looking over the landing pads.

## Assets

| Zone | Hero pieces | Moves or reacts |
|---|---|---|
| Shell | Wall panels (oak slats, upholstered headboard wall, concrete), floor (wide oak boards or polished concrete with a rug), coffered ceiling with cove lights, the glass wall (mullions, sill, head), entry door and frame | Glass cracks (armored, as now) |
| Balcony | A sliding glass door in the glass wall, a shallow balcony (deck, glass-and-steel railing, two chairs, a side table), the curtains along the glass wall inside | The door slides open; air comes in and moves the curtains; the curtains part around anyone walking through them |
| Kitchen | Cabinet run with real fronts, handles, and reveals; stone or composite top; induction cooktop; sink and faucet; tall fridge; island with three stools; pendants; a coffee machine and kettle | Every unit opens (containers, as now); fridge door; faucet runs; pendants swing when hit |
| Living | L sofa with cushions, low table, rug, holo table, a wall TV, a floor lamp, a plant in a real pot | Cushions shift; lamp tips and breaks; TV plays the news |
| Sleeping | Floating bed with mattress, sheets, duvet, pillows (folds and drape shaped in Blender, static); nightstands with lamps; the safe | Safe and locked nightstand (as now); sleep (as now) |
| Bathroom | Vanity with basin and mirror, walk-in shower with glass and a rain head, toilet, towels, tiles | Faucet and shower run; the mirror reflects; glass breaks |
| Props | Glasses, bottles, a mug, plates, his bag, the data pad, keycard, cap, safe key | All physical; glass and ceramic break into pieces |
| Use | Coffee ring, a spill, scuffs at the door, fingerprints on the glass, a towel on the floor | Decals |

## Approach

| Part | How |
|---|---|
| Modeling | Hero pieces scripted in Blender like the carbine (one reproducible script per asset family: `Tools/blender/hotel/`), bevelled and weighted for close range, with LODs. CC0 models from Poly Haven where one fits and holds up (cleaned and re-materialed). Logged in the asset registry |
| Materials | Scanned CC0 surfaces (Poly Haven fabrics, woods, stone, metals, tiles) plus the Blender material toolkit for wear; trim sheets for repeated detail; one texel density for the room |
| Lighting | Baked GI with reflection probes per zone (the mirror and glass need them), practical lights that match their fixtures (pendants, lamps, coves, the TV), the sunset through the glass, and the night state (the sleep mechanic changes the time) |
| Mirror | A planar reflection on the bathroom mirror (only while you're in the bathroom); no fogging |
| Water | A water shader (refraction, ripples) for the basin and the shower tray; the running stream as particles with splashes |
| Cloth | Bed sheets and duvet: shaped in Blender's cloth sim (folds, drape), static in game. Curtains along the glass wall: real-time cloth (Unity Cloth or our own verlet), still with the balcony door shut, billowing and flapping with the air when it's open (strength from the wind outside, so a sandstorm blows them hard), and colliding with bodies so they part around the player and NPCs |
| TV | A looping news broadcast on a render texture (the story's Kelxor news), its light on the room |
| Breakables | Pre-fractured with Blender cell fracture (glass, ceramic, the lamp), swapped in on break, with sound and pieces |
| Decals | URP decal projectors for use and wear |
| Build | The room stays builder-generated (`AtriumBuilder`), with the new assets placed by it, so a rebuild keeps everything |

## Mechanics that must keep working

Kitchen units as containers, the fridge door with physical items inside, both sinks giving water, the floor safe and the locked nightstand opening with the safe key from the bed, sleeping on the bed (time of day), the bathroom door, the armored glass wall, the items placed in the room (data pad, keycard, mug, cap), theft rules, the room's seat points.

## Done when

- It holds up at arm's length everywhere you look, in the evening and at night.
- Every object reacts to touch and weapons (pushes, breaks, spills, swings).
- Water runs in both sinks and the shower; the mirror reflects; opening the balcony door sets the curtains moving, and they part around you; the TV plays.
- All the mechanics above still work, and the tutorial beats play through.
- It holds the frame-rate target on this PC (measured), and it beats the before shots side by side.
