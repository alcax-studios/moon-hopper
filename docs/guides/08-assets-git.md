# 8. Assets, storage, and git

## How it's set up

- Git on `main`, remote `origin` (GitHub, alcax-studios/moon-hopper). Binaries go through Git LFS (`.gitattributes`: models, images, EXR lightmaps, `.blend`).
- Stays local (gitignored): `SourceArt/` (Blender working files, about 18 GB; back it up separately), licensed or unverified audio (`Audio/Ambience/`, `Audio/Overrides/`), `Screenshots/`, and the regenerable lighting copies (`Lighting/Atrium/`: the time-of-day profiles' lightmaps; `Lighting/Variants/`: lights-off bakes; about 336 MB each). The scene's own lightmaps (`Scenes/Atrium/`) are committed. A fresh clone needs one Atrium rebuild to restore time-of-day lighting and the room switch's lights-off bake.
- Every imported or generated asset is logged in [asset-registry.md](../art/asset-registry.md) with its source, authors, and license. CC0 sources in use: Poly Haven, Quaternius UAL, MPFB. Megascans (Fab) is free only in Unreal Engine.

## Rules of thumb

- **Commit and push only when asked.**
- **Check the size before pushing art** (total LFS bytes by folder), and ask about anything heavy.
- **Never commit licensed audio,** secrets, or test captures.

## Lessons

### A 2 GB first art push
- **Symptom:** A push would have uploaded about 2 GB through LFS.
- **Cause:** Blender sources (91 MB rock `.blend` files) and baked lightmaps alongside the game's assets.
- **Fix:** Keep `SourceArt/` local; commit the game's assets (models, terrain, lightmaps, scenes); about 940 MB went up.
- **Check:** Sum LFS-tracked file sizes per folder before committing; confirm no audio, screenshots, or secrets are staged.
